"""Two mic checks and the sound of a passing train. The meters read these same samples."""
import wave

import numpy as np
from PIL import Image, ImageDraw

RATE = 48000
DESK, SHARE, VIDEO, CAMERA, FADE, END = 11.5, 13.65, 18.8, 23.1, 28.7, 30.8
rng = np.random.default_rng(72)


def track():
    return np.zeros(round(END * RATE))


def noise(n, low, high):
    # Soft edges to keep the attacks of the switches short.
    x = rng.normal(size=n)
    f = np.fft.rfftfreq(n, 1 / RATE)
    band = (1 - np.exp(-(f / low) ** 2)) * np.exp(-(f / high) ** 2)
    x = np.fft.irfft(np.fft.rfft(x) * band, n)
    return x / x.std()


def hit(dst, when, kind, gain):
    # Damped body vibrations, plus the initial impact.
    modes, lo, hi, decay, air = {
        'tap': ([(138, .072, 1), (271, .046, .6), (512, .04, .31), (1242, .025, .2)], 190, 3200, .014, .45),
        'key': ([(498, .027, .4), (787, .017, .6), (1820, .012, .4)], 640, 6300, .009, 1.3),
        'click': ([(846, .012, .6), (2450, .008, .6), (3280, .006, .65)], 950, 8200, .006, 1.1),
        'rail': ([(92, .12, .6), (325, .06, .26), (1870, .066, .1)], 90, 2500, .042, .72),
    }[kind]
    t = np.arange(round(.55 * RATE)) / RATE
    x = air * noise(len(t), lo, hi) * np.exp(-t / decay)
    pitch = rng.uniform(.92, 1.06)
    for freq, fall, weight in modes:
        x += weight * np.sin(2 * np.pi * freq * t * pitch) * np.exp(-t / fall)
    x *= np.minimum(1, t / .0008) * np.minimum(1, (.55 - t) / .04)
    i = round(when * RATE)
    tail = dst[i:i + len(x)]
    tail += x[:len(tail)] * (gain / abs(x).max())


def room(x):
    y = x.copy()
    for ms, weight in [(13, .13), (21, -.09), (36, .066), (48, .045), (63, -.03), (81, .02)]:
        y[ms * 48:] += x[:-ms * 48] * weight
    return y


def envelope(x):
    # Peak in each video frame, with a short meter release.
    v = abs(x).reshape(-1, RATE // 60).max(axis=1)
    for i in range(1, len(v)):
        v[i] = max(v[i], v[i - 1] * .86)
    return np.clip((20 * np.log10(np.maximum(v, 1e-6)) + 52) / 52, 0, 1)


def strip(path, x, color, width, sources=None, train=False):
    # A scrolling history. The leading edge lines up with the sound heard now.
    image = Image.new('RGBA', (width, 168))
    d = ImageDraw.Draw(image)
    groups = np.array_split(x, width // 8)
    if sources:
        one, two = (np.array_split(s, len(groups)) for s in sources)
    for i, samples in enumerate(groups):
        peak = np.max(abs(samples))
        if train:
            h = min(66, round(380 * peak ** 1.4))
        else:
            h = min(76, round(113 * peak ** .58))
        if sources:
            a, b = np.max(abs(one[i])), np.max(abs(two[i]))
            color = '#ff8756' if a > b * 2 else '#65c8ff' if b > a * 2 else '#70dfb0'
        if h >= 2:
            d.rounded_rectangle((8 * i, 84 - h, 8 * i + 4, 84 + h), radius=2, fill=color)
    image.save(path)


def make_audio(out):
    a, b, clicks, rails = track(), track(), track(), track()
    for at, amp in [(.31, .54), (.62, .45), (3.32, .45), (3.71, .55), (4.32, .4),
                    (7.45, .53), (7.75, .39), (9.62, .52), (10.03, .44)]:
        hit(a, at, 'tap', amp)
    for start, count in [(1.64, 6), (2.55, 4), (4.03, 7), (7.12, 9), (8.65, 6), (9.77, 7)]:
        for _ in range(count):
            hit(b, start, 'key', rng.uniform(.25, .41))
            hit(b, start + rng.uniform(.047, .083), 'key', .125)
            start += rng.uniform(.084, .16)
    a, b = room(a), room(b)
    for at in (5.82, 6.68, SHARE, 19.57, 20.65, 21.97, CAMERA, 25.13, 26.32):
        hit(clicks, at, 'click', .215)
        hit(clicks, at + .077, 'click', .12)
    # Wheelsets, low rolling noise and air. The laptop speaker gives way to full stereo.
    for i in range(27):
        for dt in [0, .095, .43, .525]:
            hit(rails, DESK + i * .731 + dt + rng.uniform(-.004, .004), 'rail', rng.uniform(.11, .22))
    t = np.arange(len(rails)) / RATE
    smooth = lambda u: .5 - .5 * np.cos(np.pi * np.clip(u, 0, 1))
    run = smooth((t - DESK) / .65)
    near = smooth((t - SHARE) / .17)
    bed = .049 * noise(len(t), 48, 195) + .019 * noise(len(t), 275, 1240)
    swish = .6 + .4 * np.sin(2 * np.pi * (t - DESK) / .731 + .3)
    wheels = (rails + bed + .012 * swish * noise(len(t), 1800, 7200)) * run
    wheels *= (.83 + .14 * np.sin(t * 1.2) + .06 * np.cos(2.7 * t)) * (.63 + .37 * swish)
    # The train recedes as attention moves to the desktop.
    wheels *= 1 - .38 * smooth((t - VIDEO) / 4)
    mix = a + b
    stereo = []
    for side in (-1, 1):
        air = .009 * noise(len(t), 240, 4800) * run
        sound = (wheels + air) * ((.25 - side * .1) * (1 - near) + near)
        stereo.append(mix + sound + clicks)
    pcm = 1.32 * np.stack(stereo, axis=1) * (1 - smooth((t - FADE) / 2))[:, None]
    assert abs(pcm).max() < .99
    with wave.open(str(out / 'effects.wav'), 'wb') as wav:
        wav.setparams((2, 2, RATE, 0, 'NONE', ''))
        wav.writeframes((pcm * 32767).round().astype('<i2').tobytes())
    split = round(DESK * RATE)
    for name, samples, ink in [('one', a, '#ff8756'), ('two', b, '#65c8ff'), ('mix', mix, '#71e4ac')]:
        strip(out / f'{name}.png', samples[:split], ink, 3312, (a[:split], b[:split]) if name == 'mix' else None)
    strip(out / 'system.png', wheels[split:], '#70dfb0', 5558, train=True)
    (out / 'levels.bin').write_bytes(np.round(np.concatenate([envelope(mix), envelope(wheels)]) * 255).astype('uint8').tobytes())
