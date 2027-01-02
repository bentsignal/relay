# The pictures and fonts the film reads, made from the site's own: the mixer with every meter lit and one
# fader taken off (the film moves them), a landscape for the other computer's screen, a timeline for the
# laptop's, Geist as TrueType, and the first and last words, which are the website's page with other words.
#
#   python tools/film/assets.py OUT
import math
import os
import pathlib
import random
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

here = os.path.dirname(os.path.abspath(__file__))
site = os.path.join(here, '..', '..', 'site')
out = sys.argv[1]
os.makedirs(out, exist_ok=True)


def save(image, name):
    image.save(os.path.join(out, name), optimize=False, compress_level=3)


# --- The font
font = TTFont(os.path.join(site, 'public', 'geist.woff2'))
font.flavor = None
font = instantiateVariableFont(font, {'wght': 500})
for record in font['name'].names:
    if record.nameID in (1, 4, 16):
        record.string = 'Geist Film Medium'
    elif record.nameID in (2, 17):
        record.string = 'Regular'
    elif record.nameID == 6:
        record.string = 'GeistFilm-Medium'
font['OS/2'].usWeightClass = 400
font.save(os.path.join(out, 'geist-medium.ttf'))

# --- The first and the last words
public = pathlib.Path(site).resolve() / 'public'
style = (public / 'style.css').read_text(encoding='utf-8').replace("url('/", f"url('{public.as_uri()}/")
PAGE = """<!doctype html><meta charset="utf-8"><style>%s
:root, main { background: none }
main::before { content: none }
main { --u: 1.5px; height: 810px; min-height: 0 }
p { font-size: 37px }
%s</style><main><section>%s</section></main>"""
ICON = f'<img class="icon" src="{(public / "icon.png").as_uri()}">'
TITLE = (f'<div class="brand">{ICON}<h1>Relay</h1></div><p>An audio mixer<br>for Windows and Mac</p>', '')
END = ('<div class="brand"><h1>Relay</h1></div><p>Free and open source</p>'
       '<p>Download it at <b>relay.bentsignal.com</b></p>',
       'section { margin-left: 730px } .brand { margin-left: -6px } p { margin: 15px 0 0 }'
       'b { font-weight: 700; color: #f9784c }')
browser = os.environ.get('BROWSER') or next(
    path for path in (shutil.which('chrome'), shutil.which('msedge'), shutil.which('chromium'),
                      'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
                      'C:/Program Files/Google/Chrome/Application/chrome.exe',
                      '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome') if path and os.path.exists(path))
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    for name, (words, more) in (('title', TITLE), ('end', END)):
        page = pathlib.Path(folder, f'{name}.html')
        page.write_text(PAGE % (style, more, words), encoding='utf-8')
        shot = pathlib.Path(folder, f'{name}.png')
        subprocess.run([browser, '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--user-data-dir={folder}/profile',
                        '--default-background-color=00000000', '--force-device-scale-factor=2', '--window-size=1440,810',
                        '--virtual-time-budget=3000', f'--screenshot={shot}', page.as_uri()],
                       check=True, capture_output=True, timeout=60)
        save(Image.open(shot).convert('RGBA').resize((1920, 1080), Image.Resampling.LANCZOS), f'{name}.png')

save(Image.new('RGBA', (16, 16), (0, 0, 0, 255)), 'black.png')

# --- The mixer
mixer = Image.open(os.path.join(site, 'art', 'screenshot.png')).convert('RGB')
px = mixer.load()
TOP, IN_END, OUT_END = 474, 1511, 1823
WELL = (4, 5, 6)


def is_well(c):
    return max(c) < 9


# Meters are wells 12 wide, in pairs 16 apart; the row is above every fader's cap but below no meter's top.
runs, start = [], None
for x in range(mixer.width):
    well = all(is_well(px[x, y]) for y in (500, 510)) and not is_well(px[x, TOP - 14])
    if well and start is None:
        start = x
    if not well and start is not None:
        runs.append((start, x - start))
        start = None
bars = [a for a in runs if a[1] == 12]
pairs = [(a[0], b[0]) for a, b in zip(bars, bars[1:]) if b[0] - a[0] == 16]
print('meters', pairs)
GREEN, YELLOW = (98, 222, 148), (246, 212, 92)
for left, right in pairs:
    output = left > 1900
    end, yellow = (OUT_END, 744) if output else (IN_END, 681)
    if left > 3000:  # The muted one stays dark.
        continue
    for x0 in (left, right):
        for y in range(TOP, end + 1):
            lit = (y - 591) % 6 < 4
            colour = (YELLOW if y < yellow else GREEN) if lit else WELL
            for x in range(x0, x0 + 12):
                px[x, y] = colour

# The Music strip's fader: its cap to a picture of its own, the orange under it all the way up.
cx = 958
ys = [y for y in range(880, 1010) if px[cx - 20, y] != px[cx - 20, 870] and sum(px[cx - 20, y]) > 300]
xs = [x for x in range(915, 1002) if sum(px[x, (ys[0] + ys[-1]) // 2 - 8]) > 300]
cap = (xs[0], ys[0], xs[-1] + 1, ys[-1] + 1)
print('cap', cap)
save(mixer.crop(cap), 'cap.png')
track_top = next(y for y in range(450, 520) if is_well(px[cx, y]))
track_end = next(y for y in range(1400, 1600) if sum(px[cx, y]) < 150 and not is_well(px[cx, y]))
print('track', track_top, track_end)
for y in range(track_top + 2, cap[3] + 12):
    for x in range(906, 1016):
        px[x, y] = px[x, 1200] if 950 <= x <= 967 else px[905, y]
label = (880, 1535, 1040, 1582)
for y in range(label[1], label[3]):
    for x in range(label[0], label[2]):
        px[x, y] = px[870, y]
save(mixer, 'mixer.png')
plate = mixer.crop(label)
ui_font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 27)
sheet = Image.new('RGB', (plate.width, plate.height * 21))
for i in range(21):
    db = -14 + i * 0.5
    cell = plate.copy()
    ImageDraw.Draw(cell).text((cx - label[0], 23), f'{db:.1f} dB', font=ui_font, fill=(157, 163, 171), anchor='mm')
    sheet.paste(cell, (0, plate.height * i))
save(sheet, 'labels.png')

# --- The other computer's picture: a dusk landscape that scrolls, far and near.
random.seed(4)


def ridge(width, parts, base):
    """A ridge line that repeats every `width`."""
    return [base + sum(a * math.sin(2 * math.pi * k * x / width + p) for k, a, p in parts) for x in range(width)]


def parts(low, high, size):
    return [(k, size / (k / low) ** 1.1 * random.uniform(0.6, 1), random.uniform(0, 6.28)) for k in range(low, high)]


W, H = 4096, 800
sky = Image.new('RGB', (W, H))
d = ImageDraw.Draw(sky)
for y in range(H):
    t = min(1, y / 560)
    a, b = (36, 40, 74), (244, 148, 98)
    d.line((0, y, W, y), fill=tuple(round(p + (q - p) * t ** 1.5) for p, q in zip(a, b)))
for low, high, size, base, colour in ((3, 40, 46, 430, (176, 98, 98)), (4, 60, 52, 520, (112, 66, 86)),
                                      (6, 80, 40, 620, (60, 44, 70))):
    line = ridge(W, parts(low, high, size), base)
    for x, y in enumerate(line):
        d.line((x, int(y), x, H), fill=colour)
save(sky, 'far.png')

near = Image.new('L', (W, H), 0)
d = ImageDraw.Draw(near)
ground = ridge(W, parts(3, 20, 16), 700)
for x, y in enumerate(ground):
    d.line((x, int(y), x, H), fill=255)
x = 40
while x < W - 40:
    y, h = ground[x] + 6, random.randint(110, 260)
    for tier in range(4):
        top, half = y - h + tier * h * 0.2, h * (0.1 + 0.055 * tier)
        d.polygon([(x, top), (x - half, top + h * 0.34), (x + half, top + h * 0.34)], fill=255)
    d.rectangle((x - 4, y - h * 0.15, x + 4, y), fill=255)
    x += random.randint(70, 330)
save(near.convert('RGB'), 'near.png')

# --- The laptop's: an audio timeline.
W, H = 1600, 1000
desk = Image.new('RGB', (W, H), (24, 26, 30))
d = ImageDraw.Draw(desk)
d.rectangle((0, 0, W, 66), fill=(38, 41, 47))
for i in range(3):
    d.ellipse((26 + i * 34, 24, 44 + i * 34, 42), fill=(84, 89, 97))
for i, (colour, seed) in enumerate((((242, 106, 60), 1), ((76, 201, 127), 2), ((120, 170, 236), 3), ((226, 200, 75), 5))):
    top = 92 + i * 224
    d.rectangle((0, top, W, top + 204), fill=(32, 35, 40))
    d.rectangle((0, top, 210, top + 204), fill=(44, 48, 54))
    d.rounded_rectangle((28, top + 34, 150, top + 50), 8, fill=colour)
    d.rounded_rectangle((28, top + 80, 182, top + 90), 5, fill=(84, 89, 97))
    d.rounded_rectangle((28, top + 110, 130, top + 120), 5, fill=(84, 89, 97))
    random.seed(seed)
    x = 230 + random.randint(0, 120)
    while x < W - 60:
        end = min(W - 20, x + random.randint(260, 620))
        d.rounded_rectangle((x, top + 10, end, top + 194), 10, fill=tuple(c // 3 for c in colour))
        for wx in range(x + 8, end - 8, 5):
            e = abs(math.sin(wx * 0.021 * seed) * math.sin(wx * 0.0083 + seed)) * random.uniform(0.5, 1) * 82 + 3
            d.rectangle((wx, top + 102 - e, wx + 2, top + 102 + e), fill=colour)
        x = end + random.randint(10, 120)
save(desk, 'timeline.png')
