# Makes the files Relay is built with from the Blender renders (README.md): `python icons.py`, with Pillow.
#   ../relay.png       the icon, 1024 px, with its shadow (macOS's icon is made from it, scripts/mac/build-app.sh)
#   ../relay.ico       Windows' icon: 16 to 256 px, the small sizes from the bolder render
#   relay-16.png, relay-32.png   the small sizes, for the Mac's iconset too
#   menubar.svg, menubar.png, menubar@2x.png   the macOS menu bar's template: black and clear
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

here = Path(__file__).resolve().parent
LANCZOS = Image.Resampling.LANCZOS


def cast(img):
    """The icon with a soft shadow under it."""
    side = img.width
    out = Image.new('RGBA', img.size)
    for strength, radius, drop in [(.18, .019, .021), (.24, .006, .008)]:
        s = Image.new('RGBA', img.size, (0, 0, 0, 0))
        s.putalpha(img.getchannel('A').filter(ImageFilter.GaussianBlur(radius * side)).point(lambda k: k * strength))
        out.alpha_composite(s, (0, round(side * drop)))
    out.alpha_composite(img)
    return out


def small(img, side):
    """`img` at `side` px, sharpened a little after shrinking."""
    return img.resize((side, side), LANCZOS).filter(ImageFilter.UnsharpMask(radius=0.6, percent=60, threshold=1))


icon = cast(Image.open(here / 'renders' / 'source1.png').convert('RGBA'))
tiny = cast(Image.open(here / 'renders' / 'tiny1.png').convert('RGBA'))
icon.save(here.parent / 'relay.png')
sizes = {16: small(tiny, 16), 20: small(tiny, 20), 24: small(tiny, 24), 32: icon.resize((32, 32), LANCZOS),
         40: small(tiny, 40), 48: small(tiny, 48)}
for side in (64, 128, 256):
    sizes[side] = icon.resize((side, side), LANCZOS)
sizes[16].save(here / 'relay-16.png')
sizes[32].save(here / 'relay-32.png')
order = sorted(sizes)
sizes[256].save(here.parent / 'relay.ico', format='ICO', sizes=[(s, s) for s in order],
                append_images=[sizes[s] for s in order if s != 256])

# The menu bar: the cable's switchback between two jacks, in an 18-point square: down from one,
# across and up, and down into the other, its corners rounded.
JACKS = [(4.6, 4.6), (13.4, 13.4)]
RING, RING_W, PLUG = 3.1, 1.4, 1.25
CABLE_W = 2.2
CORNERS = [(4.6, 7.9), (4.6, 12.0), (13.4, 6.0), (13.4, 10.1)]
ROUND = 2.2


def cable():
    """The cable as path commands: ('M', p), ('L', p), ('Q', control, p)."""
    out = [('M', CORNERS[0])]
    for i in range(1, len(CORNERS) - 1):
        (ax, ay), (bx, by), (cx, cy) = CORNERS[i - 1:i + 2]
        la, lc = math.dist((ax, ay), (bx, by)), math.dist((bx, by), (cx, cy))
        into = (bx - (bx - ax) * ROUND / la, by - (by - ay) * ROUND / la)
        out_of = (bx + (cx - bx) * ROUND / lc, by + (cy - by) * ROUND / lc)
        out += [('L', into), ('Q', (bx, by), out_of)]
    return out + [('L', CORNERS[-1])]


def points(cmds, steps=48):
    pts = []
    for c in cmds:
        if c[0] in 'ML':
            pts.append(c[1])
        else:
            (x0, y0), (cx, cy), (x1, y1) = pts[-1], c[1], c[2]
            pts += [((1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1, (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1)
                    for t in (k / steps for k in range(1, steps + 1))]
    return pts


def template(px):
    k = 16
    s = px * k / 18
    im = Image.new('L', (px * k, px * k), 0)
    d = ImageDraw.Draw(im)
    for x, y in JACKS:
        r = RING * s
        d.ellipse((x * s - r, y * s - r, x * s + r, y * s + r), outline=255, width=round(RING_W * s))
        r = PLUG * s
        d.ellipse((x * s - r, y * s - r, x * s + r, y * s + r), fill=255)
    line = points(cable())
    d.line([(x * s, y * s) for x, y in line], fill=255, width=round(CABLE_W * s), joint='curve')
    r = CABLE_W / 2 * s
    for x, y in (line[0], line[-1]):
        d.ellipse((x * s - r, y * s - r, x * s + r, y * s + r), fill=255)
    out = Image.new('RGBA', (px, px), (0, 0, 0, 0))
    out.putalpha(im.resize((px, px), LANCZOS))
    return out


template(18).save(here / 'menubar.png')
template(36).save(here / 'menubar@2x.png')
num = lambda p: f'{round(p[0], 2):g} {round(p[1], 2):g}'
path = ' '.join(f'{c[0]}{num(c[1])}' + (f' {num(c[2])}' if c[0] == 'Q' else '') for c in cable())
rings = ''.join(f'<circle cx="{x}" cy="{y}" r="{RING}" stroke-width="{RING_W}"/><circle cx="{x}" cy="{y}" r="{PLUG}" fill="#000" stroke="none"/>' for x, y in JACKS)
(here / 'menubar.svg').write_text(
    '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="#000">'
    f'{rings}<path d="{path}" stroke-width="{CABLE_W}" stroke-linecap="round" stroke-linejoin="round"/></svg>\n', newline='\n')
