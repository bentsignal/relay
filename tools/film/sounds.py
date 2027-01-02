# The film's sound, and how loud each part of it is from moment to moment: every waveform and meter in the
# picture is drawn from these same samples.
#
#   python tools/film/sounds.py OUT
#
# The recordings are in media/: a narrator (freesound.org/s/384982) and an acoustic guitar
# (freesound.org/s/338082), both CC0, and NASA's live broadcast of the launch of Artemis II, public domain.
import os
import subprocess
import sys
import wave

import numpy as np

RATE = 48000
# The same times as in main.blood: the cut to the Mac, the fade and the end.
CUT, FADE, BLACK, END = 13.2, 28.6, 30.6, 30.7
# The waveforms have 30 bars a second, and reach this long before the start and past the end.
BARS, AROUND = 30, 6.0
media = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'media')


def load(name):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(media, name), '-vn', '-ac', '2', '-ar', str(RATE),
                          '-f', 'f32le', '-'], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)


def placed(x, start):
    """The whole film's length and `AROUND` on both sides, silent but for `x`."""
    out = np.zeros((round((END + 2 * AROUND) * RATE), 2))
    at = round((start + AROUND) * RATE)
    out[at:at + len(x)] = x[:len(out) - at]
    return out


def band(x, low, high, steep=4):
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    gain = 1 / np.sqrt(1 + (low / np.maximum(f, 1e-3)) ** (2 * steep)) / np.sqrt(1 + (f / high) ** (2 * steep))
    return np.fft.irfft(np.fft.rfft(x, axis=0) * gain[:, None], len(x), axis=0)


def level(x, db):
    """`x` with its louder moments (the 95th percentile of 50 ms) at `db`."""
    n = len(x) // 2400
    rms = np.sqrt((x[:n * 2400] ** 2).reshape(n, -1).mean(axis=1))
    return x * 10 ** (db / 20) / np.percentile(rms[rms > rms.max() * 0.03], 95)


def ease(t, a, b):
    u = np.clip((t - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def squeeze(x, ceiling):
    """Holds peaks under `ceiling` by turning down around them, 5 ms ahead."""
    need = np.minimum(1, ceiling / np.maximum(np.abs(x).max(axis=1), 1e-9))
    n = RATE // 200
    need = np.pad(need, (n, n), mode='edge')
    low = np.lib.stride_tricks.sliding_window_view(need, 2 * n + 1).min(axis=1)
    w = np.hanning(2 * n + 1)
    return x * np.minimum(low, np.convolve(np.pad(low, (n, n), mode='edge'), w / w.sum(), 'valid'))[:, None]


voice = placed(level(band(load('voice.opus')[:round(12.95 * RATE)], 70, 16000), -19), -0.42)
guitar = placed(level(load('guitar.opus'), -23), 1.62)
# The narrator's breath before the first word is left out.
voice *= ease(np.arange(len(voice)) / RATE - AROUND, 0.40, 0.48)[:, None]
mac = placed(level(band(load('launch.mp4'), 32, 15000), -18), CUT)
t = np.arange(len(voice)) / RATE - AROUND

# The Mac's sound is small and on the left while the film is at the Mac, and full once it is at the PC.
small = band(mac, 320, 6500, 2) * 0.75
there = ease(t, CUT + 2.6, CUT + 4.6)[:, None]
pan = np.stack([np.full(len(t), 1.0), 0.62 + 0.38 * there[:, 0]], axis=1)
heard = (small * (1 - there) + mac * there) * pan
mix = (voice + guitar) * (1 - ease(t, CUT - 0.12, CUT))[:, None] + heard * ease(t, CUT - 0.01, CUT + 0.05)[:, None]
mix = squeeze(mix * 1.5, 10 ** (-1.5 / 20))[round(AROUND * RATE):round((AROUND + END) * RATE)]
mix *= (1 - ease(np.arange(len(mix)) / RATE, FADE, BLACK))[:, None]

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
with wave.open(os.path.join(out, 'relay.wav'), 'wb') as f:
    f.setnchannels(2)
    f.setsampwidth(2)
    f.setframerate(RATE)
    f.writeframes((np.clip(mix, -1, 1) * 32767).astype('<i2').tobytes())


def bars(x):
    v = np.abs(x).max(axis=1)
    n = RATE // BARS
    v = v[:len(v) // n * n].reshape(-1, n).max(axis=1)
    return np.clip(v / np.percentile(v[v > v.max() * 0.03], 97), 0, 1) ** 0.85


def meter(x, fall):
    # Peaks, 60 a second, which drop slowly, as Relay's and OBS's meters do; 0 is -54 dB.
    v = np.abs(x).max(axis=1)[round(AROUND * RATE):round((AROUND + END) * RATE)]
    v = v.reshape(-1, RATE // 60).max(axis=1)
    db = np.clip((20 * np.log10(np.maximum(v, 1e-6)) + 54) / 54, 0, 1)
    for i in range(1, len(db)):
        db[i] = max(db[i], db[i - 1] - fall)
    return db


low = np.abs(band(mac, 20, 140, 2)).max(axis=1)[round(AROUND * RATE):round((AROUND + END) * RATE)]
low = low.reshape(-1, RATE // 60).max(axis=1)
parts = [bars(voice), bars(guitar), bars(mac), meter(voice, 0.018), meter(guitar, 0.018), meter(voice + guitar, 0.018),
         meter(mac, 0.018), np.clip(low / low.max(), 0, 1)]
with open(os.path.join(out, 'levels.bin'), 'wb') as f:
    for part in parts:
        f.write((part * 255 + 0.5).astype(np.uint8).tobytes())
print('levels', [len(p) for p in parts], 'peak', round(np.abs(mix).max(), 2))
