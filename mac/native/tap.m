// Recording what a Mac plays, as Windows' loopback and process loopback do: a Core Audio process
// tap (macOS 14.2) of everything one device plays, or of some processes, inside a private
// aggregate device of its own that `relay_io_open` records like any other. macOS asks once whether
// Relay may record the computer's sound (NSAudioCaptureUsageDescription); until it may, the tap
// hears silence.
#import <CoreAudio/CoreAudio.h>
#import <CoreAudio/AudioHardwareTapping.h>
#import <CoreAudio/CATapDescription.h>
#import <Foundation/Foundation.h>
#include <dlfcn.h>
#include <stdint.h>
#include <stdlib.h>

static AudioObjectID process_object(pid_t pid) {
    AudioObjectPropertyAddress a = {kAudioHardwarePropertyTranslatePIDToProcessObject, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain};
    AudioObjectID id = kAudioObjectUnknown;
    UInt32 size = sizeof id;
    if (AudioObjectGetPropertyData(kAudioObjectSystemObject, &a, sizeof pid, &pid, &size, &id) != noErr) return kAudioObjectUnknown;
    return id;
}

// A tap of what the output device `uid` plays, or with `uid` empty, of the `n` processes in
// `pids`, mixed to stereo. Its aggregate device goes to `*aggregate`. The tap's ID, or 0 with
// `*status` saying why.
uint32_t relay_tap_open(const char *uid, const int32_t *pids, int32_t n, uint32_t *aggregate, int32_t *status) {
    @autoreleasepool {
        *aggregate = 0;
        *status = 0;
        CATapDescription *tap;
        if (uid[0]) {
            tap = [[CATapDescription alloc] initExcludingProcesses:@[] andDeviceUID:@(uid) withStream:0];
        } else {
            NSMutableArray<NSNumber *> *objects = [NSMutableArray array];
            for (int32_t i = 0; i < n; i++) {
                AudioObjectID o = process_object(pids[i]);
                if (o != kAudioObjectUnknown) [objects addObject:@(o)];
            }
            if (objects.count == 0) { *status = 'who?'; return 0; }
            tap = [[CATapDescription alloc] initStereoMixdownOfProcesses:objects];
        }
        tap.name = @"Relay";
        tap.privateTap = YES;
        tap.muteBehavior = CATapUnmuted;
        AudioObjectID tap_id = kAudioObjectUnknown;
        OSStatus s = AudioHardwareCreateProcessTap(tap, &tap_id);
        if (s != noErr || tap_id == kAudioObjectUnknown) { *status = s ? s : -1; return 0; }
        NSDictionary *desc = @{
            @kAudioAggregateDeviceNameKey: @"Relay tap",
            @kAudioAggregateDeviceUIDKey: [NSString stringWithFormat:@"relay.tap.%@", NSUUID.UUID.UUIDString],
            @kAudioAggregateDeviceIsPrivateKey: @YES,
            @kAudioAggregateDeviceIsStackedKey: @NO,
            @kAudioAggregateDeviceTapAutoStartKey: @YES,
            @kAudioAggregateDeviceTapListKey: @[@{@kAudioSubTapUIDKey: tap.UUID.UUIDString, @kAudioSubTapDriftCompensationKey: @YES}],
        };
        AudioObjectID agg = kAudioObjectUnknown;
        s = AudioHardwareCreateAggregateDevice((__bridge CFDictionaryRef)desc, &agg);
        if (s != noErr || agg == kAudioObjectUnknown) {
            AudioHardwareDestroyProcessTap(tap_id);
            *status = s ? s : -1;
            return 0;
        }
        *aggregate = agg;
        return tap_id;
    }
}

void relay_tap_close(uint32_t tap, uint32_t aggregate) {
    if (aggregate) AudioHardwareDestroyAggregateDevice(aggregate);
    if (tap) AudioHardwareDestroyProcessTap(tap);
}

// The processes Core Audio knows, or with `playing` set only those playing now, into `out`, at most
// `most`. How many.
int32_t relay_audio_pids(int32_t *out, int32_t most, int32_t playing) {
    AudioObjectPropertyAddress a = {kAudioHardwarePropertyProcessObjectList, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain};
    UInt32 size = 0;
    if (AudioObjectGetPropertyDataSize(kAudioObjectSystemObject, &a, 0, NULL, &size) != noErr || size == 0) return 0;
    AudioObjectID *ids = malloc(size);
    if (!ids) return 0;
    int32_t n = 0;
    if (AudioObjectGetPropertyData(kAudioObjectSystemObject, &a, 0, NULL, &size, ids) == noErr) {
        for (UInt32 i = 0; i < size / sizeof(AudioObjectID) && n < most; i++) {
            AudioObjectPropertyAddress running = {kAudioProcessPropertyIsRunningOutput, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain};
            AudioObjectPropertyAddress pid_a = {kAudioProcessPropertyPID, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain};
            UInt32 on = 0, s1 = sizeof on;
            pid_t pid = 0;
            UInt32 s2 = sizeof pid;
            if (playing && (AudioObjectGetPropertyData(ids[i], &running, 0, NULL, &s1, &on) != noErr || !on)) continue;
            if (AudioObjectGetPropertyData(ids[i], &pid_a, 0, NULL, &s2, &pid) != noErr || pid <= 0) continue;
            out[n++] = pid;
        }
    }
    free(ids);
    return n;
}

// Whether Relay may record the computer's sound. macOS offers no public way to ask before Core
// Audio blocks on the question, so this uses TCC's own functions, as Apple's tap samples do.
static void *tcc(void) {
    static void *h;
    if (!h) h = dlopen("/System/Library/PrivateFrameworks/TCC.framework/Versions/A/TCC", RTLD_NOW);
    return h;
}

// 0 allowed, 1 refused, 2 not asked yet, -1 can't tell.
int32_t relay_capture_access(void) {
    int (*preflight)(CFStringRef, CFDictionaryRef) = tcc() ? dlsym(tcc(), "TCCAccessPreflight") : NULL;
    if (!preflight) return -1;
    int r = preflight(CFSTR("kTCCServiceAudioCapture"), NULL);
    return r == 0 ? 0 : r == 1 ? 1 : 2;
}

// Asks, without waiting for the answer.
void relay_capture_request(void) {
    void (*request)(CFStringRef, CFDictionaryRef, void (^)(BOOL)) = tcc() ? dlsym(tcc(), "TCCAccessRequest") : NULL;
    if (request) request(CFSTR("kTCCServiceAudioCapture"), NULL, ^(BOOL granted) { (void)granted; });
}
