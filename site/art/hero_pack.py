"""Makes the site's hero (public/hero-*, meters-*.webp and hero.json) and the page's
grain from the screenshot, through Blender (hero.py).

    python site/art/hero_pack.py [SCALE SAMPLES | keep]

With `keep`, packs what was rendered last. Needs what make.py needs, and NumPy.

The meters move on the site: beside the picture there is a strip of every meter fully dark, dim (the
peak that was held) and lit, seen from the same camera, and meters.js shows as much of each as it likes.
"""
import json
import sys

import numpy as np
from PIL import Image, ImageDraw

from make import ART, BUILD, PUBLIC, blender, run

# The meters in the screenshot: left edges, the top, the bottom, and where yellow turns to green.
INPUTS, OUTPUTS = (131, 543, 875, 1207, 1563), (2023, 2435, 2767)
METERS = [(x + side, 474, 1512, 682) for x in INPUTS for side in (0, 16)] + \
         [(x + side, 474, 1824, 746) for x in OUTPUTS for side in (0, 16)]
WIDE = 12


def screens():
    shot = Image.open(ART / 'screenshot.png').convert('RGB')
    shot.save(BUILD / 'screen-shot.png')
    looks = {
        'off': None,
        'dim': (((150, 132, 48), None), ((48, 133, 83), None)),
        'lit': (((226, 200, 75), (235, 218, 160)), ((76, 201, 127), (160, 219, 179))),
    }
    for name, look in looks.items():
        image = shot.copy()
        draw = ImageDraw.Draw(image)
        for x, top, bottom, turn in METERS:
            draw.rectangle((x, top + 2, x + WIDE - 1, bottom - 1), fill=(4, 5, 6))
            for y in range(top + 2, bottom, 6) if look else ():
                colour, middle = look[y >= turn]
                draw.rectangle((x, y, x + WIDE - 1, y + 3), fill=colour)
                if middle:
                    draw.rectangle((x + 2, y, x + 4, y + 3), fill=middle)
        image.save(BUILD / f'screen-{name}.png')


def grain():
    noise = np.random.default_rng(7).normal(0, 1, (192, 192))
    noise = (noise + 0.5 * (np.roll(noise, 1, 1) + np.roll(noise, -1, 1))) / 1.4
    tile = (np.round((128 + noise * 46) / 24) * 24).clip(0, 255).astype(np.uint8)
    Image.fromarray(tile).quantize(12).save(PUBLIC / 'grain.png', optimize=True)


def light(path):
    image = np.asarray(Image.open(path).convert('RGBA'), dtype=np.float32) / 255
    rgb = image[..., :3]
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4), image[..., 3:]


def picture(rgb, alpha):
    rgb = np.clip(rgb, 0, 1)
    rgb = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - 0.055)
    return Image.fromarray((np.concatenate([rgb, alpha], axis=2) * 255 + 0.5).astype(np.uint8), 'RGBA')


def projection(size, corners):
    """The screenshot's pixels to the picture's (0 to 1 each way), as eight numbers."""
    w, h = size
    rows, right = [], []
    for (x, y), (u, v) in zip(((0, 0), (w, 0), (w, h), (0, h)), corners):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        right += [u, v]
    return np.linalg.solve(np.array(rows, float), np.array(right, float))


def project(p, x, y):
    d = p[6] * x + p[7] * y + 1
    return (p[0] * x + p[1] * y + p[2]) / d, (p[3] * x + p[4] * y + p[5]) / d


def main():
    keep = sys.argv[1:] == ['keep']
    scale, samples = sys.argv[1:3] if len(sys.argv) > 2 else ('2', '384')
    BUILD.mkdir(exist_ok=True)
    screens()
    grain()
    numbers = {}
    for variant in ('wide', 'tall'):
        if not keep:
            run([blender(), '-b', '--factory-startup', '-P', ART / 'hero.py', '--', BUILD, variant,
                 scale if variant == 'wide' else float(scale) * 1.25, samples])
        panel, alpha = light(BUILD / f'hero-{variant}-panel.png')
        full = {k: picture(panel + light(BUILD / f'hero-{variant}-{k}.png')[0], alpha) for k in ('shot', 'off', 'dim', 'lit')}
        full['shot'].save(BUILD / f'hero-{variant}.png')
        told = json.loads((BUILD / f'hero-{variant}.json').read_text())
        p = projection((3440, 2000), told['corners'])
        w, h = full['shot'].size

        strips, atlas = [], []
        for left in INPUTS + OUTPUTS:
            _, top, bottom, _ = next(m for m in METERS if m[0] == left)
            corners = [project(p, x, y) for x in (left - 6, left + 46) for y in (top - 6, bottom + 6)]
            x0, x1 = int(min(c[0] for c in corners) * w), int(max(c[0] for c in corners) * w) + 1
            y0, y1 = int(min(c[1] for c in corners) * h), int(max(c[1] for c in corners) * h) + 1
            strips.append((x0, y0, x1 - x0, y1 - y0, left, top, bottom))
            atlas.append([full[k].crop((x0, y0, x1, y1)) for k in ('off', 'dim', 'lit')])
        sheet = Image.new('RGB', (sum(3 * (s[2] + 2) for s in strips), max(s[3] for s in strips)), (5, 6, 7))
        at, placed = 0, []
        for (x, y, sw, sh, *ends), looks in zip(strips, atlas):
            placed.append([round(x / w, 6), round(y / h, 6), round(sw / w, 6), round(sh / h, 6), at, sw, sh, *ends])
            for look in looks:
                sheet.paste(look.convert('RGB'), (at, 0))
                at += sw + 2
        sheet.save(PUBLIC / f'meters-{variant}.webp', quality=80, method=4)
        numbers[variant] = {'p': [float(f'{v:.7g}') for v in p], 'strips': placed}

        widths = (4320, 2880, 2160) if variant == 'wide' else (1950, 1170)
        for width in widths:
            if width > w and width != widths[0]:
                continue
            size = (min(width, w), round(min(width, w) * h / w))
            image = full['shot'] if size[0] == w else full['shot'].convert('RGBa').resize(size, Image.LANCZOS).convert('RGBA')
            image.save(PUBLIC / f'hero-{variant}-{width}.avif', quality=78, speed=4)
            if width == widths[1]:
                image.save(PUBLIC / f'hero-{variant}.webp', quality=84, method=4)
    (PUBLIC / 'hero.json').write_text(json.dumps(numbers, separators=(',', ':')))
    print('made the hero in', PUBLIC)


if __name__ == '__main__':
    main()
