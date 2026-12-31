"""Makes the site's pictures from a screenshot of the app and the icon: the screenshot the site shows,
the favicons, the picture that is shared (og.jpg, also the README's header) and the README's button.

    python site/art/make.py [SCREENSHOT.png]

A screenshot given is kept as site/art/screenshot.png first. Needs Pillow and fontTools with brotli,
Blender (BLENDER, or blender on PATH) and Chrome or Edge (BROWSER, or where they install).
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

ART = Path(__file__).resolve().parent
SITE = ART.parent
PUBLIC = SITE / 'public'
BUILD = ART / 'build'
ROOT = SITE.parent

GROUND = (17, 20, 22)
ORANGE = '#ef663d'


def main():
    BUILD.mkdir(exist_ok=True)
    if len(sys.argv) > 1 and Path(sys.argv[1]).resolve() != (ART / 'screenshot.png'):
        trimmed(Image.open(sys.argv[1]).convert('RGB')).save(ART / 'screenshot.png')
    shot = Image.open(ART / 'screenshot.png').convert('RGB')
    shot.save(PUBLIC / 'screenshot.png', optimize=True)
    print(f'screenshot {shot.width}x{shot.height}')
    icons()
    rounded(shot, 10).save(BUILD / 'rounded.png')
    run([blender(), '-b', '--factory-startup', '-P', ART / 'scene.py', '--', BUILD / 'rounded.png', BUILD / 'shot3d.png'])
    for name, query in (('og', ''), ('og-orange', '?orange')):
        photograph((ART / 'og.html').as_uri() + query, BUILD / f'{name}@2x.png', 1200, 630, 2)
        Image.open(BUILD / f'{name}@2x.png').convert('RGB').resize((1200, 630), Image.LANCZOS).save(
            BUILD / f'{name}.jpg', quality=90, optimize=True, progressive=True)
    shutil.copy(BUILD / 'og.jpg', PUBLIC / 'og.jpg')
    button('Download', ROOT / 'assets' / 'download.svg')
    print('made', PUBLIC / 'og.jpg', 'and', BUILD / 'og-orange.jpg')


def icons():
    big = Image.open(ART / 'icon.png').convert('RGBA')
    sizes = {16: Image.open(ART / 'icon-16.png').convert('RGBA'), 32: Image.open(ART / 'icon-32.png').convert('RGBA')}
    sizes[48] = big.resize((48, 48), Image.LANCZOS)
    sizes[48].save(PUBLIC / 'favicon.ico', sizes=[(16, 16), (32, 32), (48, 48)], append_images=[sizes[16], sizes[32]])
    big.resize((192, 192), Image.LANCZOS).save(PUBLIC / 'icon.png', optimize=True)
    # iOS rounds the corners itself: the panel alone, filling the square, on the panel's own colour.
    panel = big.crop(big.getchannel('A').getbbox())
    side = max(panel.size)
    touch = Image.new('RGBA', (side, side), (24, 28, 31, 255))
    touch.alpha_composite(panel, ((side - panel.width) // 2, (side - panel.height) // 2))
    touch.convert('RGB').resize((180, 180), Image.LANCZOS).save(PUBLIC / 'apple-touch-icon.png', optimize=True)


def trimmed(image):
    """Without the invisible resize border that tools/screenshot.ps1 catches on the left, right and
    bottom: a few even lines that aren't the colour of the window's own top."""
    w, h = image.size
    at = image.load()
    window = at[w // 2, 2]

    def border(lines):
        first = None
        for count, line in enumerate(lines):
            mean = [sum(c[i] for c in line) / len(line) for i in range(3)]
            even = max(abs(c[i] - mean[i]) for c in line for i in range(3)) < 8
            first = first or mean
            if not even or max(abs(mean[i] - first[i]) for i in range(3)) > 3:
                break
        else:
            return 0
        looks_like_window = max(abs(first[i] - window[i]) for i in range(3)) <= 3
        return count if 4 <= count <= 16 and not looks_like_window else 0

    column = lambda x: [at[x, y] for y in range(h // 4, h - 16)]
    row = lambda y: [at[x, y] for x in range(16, w - 16)]
    left = border(column(x) for x in range(w))
    right = border(column(x) for x in reversed(range(w)))
    bottom = border(row(y) for y in reversed(range(h)))
    return image.crop((left, 0, w - right, h - bottom))


def rounded(image, radius):
    scale = 4
    mask = Image.new('L', (image.width * scale, image.height * scale), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), radius=radius * scale, fill=255)
    out = image.convert('RGBA')
    out.putalpha(mask.resize(image.size, Image.LANCZOS))
    # A faint light edge, as a window has, so a dark window stands off a dark ground.
    rim = Image.new('RGBA', mask.size, (0, 0, 0, 0))
    ImageDraw.Draw(rim).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), radius=radius * scale,
                                          outline=(255, 255, 255, 40), width=scale)
    out.alpha_composite(rim.resize(image.size, Image.LANCZOS))
    return out


def button(text, out):
    """A button as an SVG with its words as outlines, as GitHub shows an SVG without its fonts."""
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont

    font = TTFont(PUBLIC / 'geist.woff2')
    if 'fvar' in font:
        from fontTools.varLib.instancer import instantiateVariableFont
        font = instantiateVariableFont(font, {'wght': 600})
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    units, size, height, pad = font['head'].unitsPerEm, 21, 54, 30
    scale = size / units
    advance = sum(glyphs[cmap[ord(c)]].width for c in text) * scale
    width = round(advance + 2 * pad)
    cap = font['OS/2'].sCapHeight * scale
    pen = SVGPathPen(glyphs)
    x = pad
    for c in text:
        glyph = glyphs[cmap[ord(c)]]
        glyph.draw(TransformPen(pen, (scale, 0, 0, -scale, x, (height + cap) / 2)))
        x += glyph.width * scale
    out.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="{text}">\n'
        f'  <rect width="{width}" height="{height}" rx="10" fill="{ORANGE}"/>\n'
        f'  <path fill="#15100e" d="{pen.getCommands()}"/>\n</svg>\n')


def photograph(url, out, width, height, scale):
    with tempfile.TemporaryDirectory() as profile:
        run([browser(), '--headless=new', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files',
             f'--user-data-dir={profile}', f'--force-device-scale-factor={scale}', f'--window-size={width},{height}',
             '--virtual-time-budget=5000', f'--screenshot={out}', url])


def blender():
    found = os.environ.get('BLENDER') or shutil.which('blender')
    if not found:
        sys.exit('Blender not found: set BLENDER to blender.exe')
    return found


def browser():
    found = os.environ.get('BROWSER') or next((p for p in (
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
        r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    ) if Path(p).exists()), None) or shutil.which('chrome') or shutil.which('chromium')
    if not found:
        sys.exit('Chrome or Edge not found: set BROWSER')
    return found


def run(command):
    done = subprocess.run([str(c) for c in command], capture_output=True, text=True)
    if done.returncode != 0:
        sys.exit(f'{command[0]} failed:\n{done.stdout[-2000:]}\n{done.stderr[-2000:]}')


if __name__ == '__main__':
    main()
