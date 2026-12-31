// What Blood can't do for Core Audio: run on its realtime thread. An IOProc moves a device's
// first channels (or, recording, the ones picked) to or from a ring that one Blood thread fills or
// empties, and wakes that thread each cycle. The ring is stereo, or wider for Relay's engine device.
// Property listeners count changes for Blood to poll.
#include <CoreAudio/CoreAudio.h>
#include <dispatch/dispatch.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef struct RelayIo {
    AudioObjectID device;
    AudioDeviceIOProcID proc;
    int input;
    // Channels per frame in the ring, at most MOST_WIDTH.
    uint32_t width;
    // A recording takes `take` channels (0: `width`) from the device's channel `first`, counting
    // from 0. Set before the IOProc starts (relay_io_pick).
    uint32_t first, take;
    float *ring;
    uint64_t room;
    _Atomic uint64_t written, taken;
    _Atomic uint64_t cycles, lost, missed;
    // Set when the device dies or changes its rate: the stream has to be opened again.
    _Atomic uint32_t failed;
    // Frames the device moves each cycle.
    _Atomic uint32_t period;
    dispatch_semaphore_t wake;
} RelayIo;

#define MOST_WIDTH 16

// Up to `most` channels of an AudioBufferList after the first `skip`: where each starts and how far
// apart its samples are.
static int channels_of(const AudioBufferList *list, uint32_t skip, int most, float **at, uint32_t *stride, uint32_t *frames) {
    int n = 0;
    uint32_t seen = 0;
    *frames = 0;
    if (!list) return 0;
    for (UInt32 b = 0; b < list->mNumberBuffers && n < most; b++) {
        const AudioBuffer *buf = &list->mBuffers[b];
        if (!buf->mData || buf->mNumberChannels == 0) { seen += buf->mNumberChannels; continue; }
        uint32_t f = buf->mDataByteSize / (sizeof(float) * buf->mNumberChannels);
        if (*frames == 0 || f < *frames) *frames = f;
        for (UInt32 c = 0; c < buf->mNumberChannels && n < most; c++, seen++) {
            if (seen < skip) continue;
            at[n] = (float *)buf->mData + c;
            stride[n] = buf->mNumberChannels;
            n++;
        }
    }
    return n;
}

static void silence(AudioBufferList *list) {
    if (!list) return;
    for (UInt32 b = 0; b < list->mNumberBuffers; b++)
        if (list->mBuffers[b].mData) memset(list->mBuffers[b].mData, 0, list->mBuffers[b].mDataByteSize);
}

static OSStatus io_proc(AudioObjectID device, const AudioTimeStamp *now, const AudioBufferList *in, const AudioTimeStamp *in_time,
                        AudioBufferList *out, const AudioTimeStamp *out_time, void *client) {
    (void)device; (void)now; (void)in_time; (void)out_time;
    RelayIo *io = client;
    float *at[MOST_WIDTH];
    uint32_t stride[MOST_WIDTH], frames;
    uint32_t w_ch = io->width;
    if (io->input) {
        uint32_t take = io->take && io->take < w_ch ? io->take : w_ch;
        int n = channels_of(in, io->first, (int)take, at, stride, &frames);
        uint64_t w = atomic_load_explicit(&io->written, memory_order_relaxed);
        uint64_t t = atomic_load_explicit(&io->taken, memory_order_acquire);
        uint64_t free_frames = io->room - (w - t);
        uint64_t count = frames < free_frames ? frames : free_frames;
        if (count < frames) atomic_fetch_add_explicit(&io->lost, frames - count, memory_order_relaxed);
        for (uint64_t i = 0; i < count; i++) {
            float *to = io->ring + (w + i) % io->room * w_ch;
            if (w_ch == 2) {
                float l = n > 0 ? at[0][i * stride[0]] : 0.0f;
                to[0] = l;
                to[1] = n > 1 ? at[1][i * stride[1]] : l;
            } else {
                for (uint32_t c = 0; c < w_ch; c++) to[c] = (int)c < n ? at[c][i * stride[c]] : 0.0f;
            }
        }
        atomic_store_explicit(&io->written, w + count, memory_order_release);
        atomic_store_explicit(&io->period, frames, memory_order_relaxed);
    } else {
        silence(out);
        int n = channels_of(out, 0, (int)w_ch, at, stride, &frames);
        uint64_t t = atomic_load_explicit(&io->taken, memory_order_relaxed);
        uint64_t ready = atomic_load_explicit(&io->written, memory_order_acquire) - t;
        uint64_t count = ready < frames ? ready : frames;
        if (count < frames && atomic_load_explicit(&io->cycles, memory_order_relaxed) > 2)
            atomic_fetch_add_explicit(&io->missed, frames - count, memory_order_relaxed);
        for (uint64_t i = 0; i < count; i++) {
            const float *from = io->ring + (t + i) % io->room * w_ch;
            if (w_ch == 2 && n == 1) at[0][i * stride[0]] = (from[0] + from[1]) * 0.5f;
            else for (int c = 0; c < n; c++) at[c][i * stride[c]] = from[c];
        }
        atomic_store_explicit(&io->taken, t + count, memory_order_release);
        atomic_store_explicit(&io->period, frames, memory_order_relaxed);
    }
    atomic_fetch_add_explicit(&io->cycles, 1, memory_order_relaxed);
    dispatch_semaphore_signal(io->wake);
    return noErr;
}

static OSStatus on_device_change(AudioObjectID object, UInt32 count, const AudioObjectPropertyAddress *addresses, void *client) {
    (void)object; (void)count; (void)addresses;
    RelayIo *io = client;
    atomic_store(&io->failed, 1);
    dispatch_semaphore_signal(io->wake);
    return noErr;
}

static const AudioObjectPropertyAddress WATCHED[] = {
    {kAudioDevicePropertyDeviceIsAlive, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain},
    {kAudioDevicePropertyNominalSampleRate, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain},
};

// A stream on `device`, recording when `input` is set, with a ring of `room` frames of `width`
// channels (2, or up to 16). 0 when Core Audio refuses; `status` says why.
uint64_t relay_io_open(uint32_t device, int32_t input, uint64_t room, uint32_t width, int32_t *status) {
    RelayIo *io = calloc(1, sizeof(RelayIo));
    if (!io) { *status = -1; return 0; }
    io->device = device;
    io->input = input;
    io->width = width < 1 ? 2 : width > MOST_WIDTH ? MOST_WIDTH : width;
    io->room = room ? room : 1;
    io->ring = calloc(io->room * io->width, sizeof(float));
    io->wake = dispatch_semaphore_create(0);
    *status = AudioDeviceCreateIOProcID(device, io_proc, io, &io->proc);
    if (*status != noErr || !io->ring) {
        free(io->ring);
        free(io);
        return 0;
    }
    for (size_t i = 0; i < sizeof WATCHED / sizeof WATCHED[0]; i++) AudioObjectAddPropertyListener(device, &WATCHED[i], on_device_change, io);
    return (uint64_t)io;
}

// Records `take` channels (1 or 2; with one, it is heard on both sides of a stereo ring) from the
// device's channel `first`, counting from 0, instead of the first ones. Before relay_io_start.
void relay_io_pick(uint64_t handle, uint32_t first, uint32_t take) {
    RelayIo *io = (RelayIo *)handle;
    io->first = first;
    io->take = take;
}

int32_t relay_io_start(uint64_t handle) { return AudioDeviceStart(((RelayIo *)handle)->device, ((RelayIo *)handle)->proc); }

void relay_io_stop(uint64_t handle) {
    RelayIo *io = (RelayIo *)handle;
    AudioDeviceStop(io->device, io->proc);
    dispatch_semaphore_signal(io->wake);
}

void relay_io_close(uint64_t handle) {
    RelayIo *io = (RelayIo *)handle;
    if (!io) return;
    for (size_t i = 0; i < sizeof WATCHED / sizeof WATCHED[0]; i++) AudioObjectRemovePropertyListener(io->device, &WATCHED[i], on_device_change, io);
    AudioDeviceStop(io->device, io->proc);
    AudioDeviceDestroyIOProcID(io->device, io->proc);
    free(io->ring);
    free(io);
}

// Waits up to `ms` for the next IO cycle. 0 when one came.
int32_t relay_io_wait(uint64_t handle, int32_t ms) {
    return (int32_t)dispatch_semaphore_wait(((RelayIo *)handle)->wake, dispatch_time(DISPATCH_TIME_NOW, (int64_t)ms * 1000000));
}

uint64_t relay_io_fill(uint64_t handle) {
    RelayIo *io = (RelayIo *)handle;
    return atomic_load_explicit(&io->written, memory_order_acquire) - atomic_load_explicit(&io->taken, memory_order_acquire);
}

uint64_t relay_io_room(uint64_t handle) { return ((RelayIo *)handle)->room; }
uint32_t relay_io_period(uint64_t handle) { return atomic_load_explicit(&((RelayIo *)handle)->period, memory_order_relaxed); }
uint64_t relay_io_cycles(uint64_t handle) { return atomic_load_explicit(&((RelayIo *)handle)->cycles, memory_order_relaxed); }
uint64_t relay_io_lost(uint64_t handle) { return atomic_load_explicit(&((RelayIo *)handle)->lost, memory_order_relaxed); }
uint64_t relay_io_missed(uint64_t handle) { return atomic_load_explicit(&((RelayIo *)handle)->missed, memory_order_relaxed); }
uint32_t relay_io_failed(uint64_t handle) { return atomic_load(&((RelayIo *)handle)->failed); }

// Takes up to `frames` recorded frames into `out`, `width` channels each; returns how many.
uint64_t relay_io_read(uint64_t handle, float *out, uint64_t frames) {
    RelayIo *io = (RelayIo *)handle;
    uint64_t t = atomic_load_explicit(&io->taken, memory_order_relaxed);
    uint64_t ready = atomic_load_explicit(&io->written, memory_order_acquire) - t;
    uint64_t count = ready < frames ? ready : frames;
    for (uint64_t i = 0; i < count; i++)
        memcpy(out + i * io->width, io->ring + (t + i) % io->room * io->width, io->width * sizeof(float));
    atomic_store_explicit(&io->taken, t + count, memory_order_release);
    return count;
}

// Queues up to `frames` frames from `in`, `width` channels each, to play; returns how many fit.
uint64_t relay_io_write(uint64_t handle, const float *in, uint64_t frames) {
    RelayIo *io = (RelayIo *)handle;
    uint64_t w = atomic_load_explicit(&io->written, memory_order_relaxed);
    uint64_t room = io->room - (w - atomic_load_explicit(&io->taken, memory_order_acquire));
    uint64_t count = frames < room ? frames : room;
    for (uint64_t i = 0; i < count; i++)
        memcpy(io->ring + (w + i) % io->room * io->width, in + i * io->width, io->width * sizeof(float));
    atomic_store_explicit(&io->written, w + count, memory_order_release);
    return count;
}

// Counts changes to the system's devices and defaults.
static _Atomic uint32_t device_changes;

static OSStatus on_system_change(AudioObjectID object, UInt32 count, const AudioObjectPropertyAddress *addresses, void *client) {
    (void)object; (void)count; (void)addresses; (void)client;
    atomic_fetch_add(&device_changes, 1);
    return noErr;
}

static const AudioObjectPropertyAddress SYSTEM_WATCHED[] = {
    {kAudioHardwarePropertyDevices, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain},
    {kAudioHardwarePropertyDefaultInputDevice, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain},
    {kAudioHardwarePropertyDefaultOutputDevice, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain},
};

// Starts counting (once per process) and returns the count so far.
uint32_t relay_device_changes(void) {
    static _Atomic int listening;
    if (!atomic_exchange(&listening, 1))
        for (size_t i = 0; i < sizeof SYSTEM_WATCHED / sizeof SYSTEM_WATCHED[0]; i++)
            AudioObjectAddPropertyListener(kAudioObjectSystemObject, &SYSTEM_WATCHED[i], on_system_change, NULL);
    return atomic_load(&device_changes);
}

// Wakes the thread waiting in relay_io_wait, as when stopping.
void relay_io_wake(uint64_t handle) { dispatch_semaphore_signal(((RelayIo *)handle)->wake); }

// Where the count of device changes is, for a reader that can't call relay_device_changes.
uint64_t relay_device_counter(void) {
    relay_device_changes();
    return (uint64_t)&device_changes;
}
