# The pictures and the font the film reads: Relay's own mixer, cut from the site's screenshot, and the screens
# of the Mac and the PC, drawn as web pages. `main.blood` lays the moving parts over them: meters, the clock,
# the launch.
#
#   python tools/film/assets.py OUT
import base64
import glob
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

here = pathlib.Path(__file__).resolve().parent
site = here.parent.parent / 'site'
out = pathlib.Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)


def save(image, name):
    image.save(out / name, optimize=False, compress_level=2)


# --- The font
font = TTFont(site / 'public' / 'geist.woff2')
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
font.save(out / 'geist-medium.ttf')

save(Image.new('RGBA', (16, 16), (0, 0, 0, 255)), 'black.png')
# Darker towards the bottom, where the captions are.
shade = Image.new('RGBA', (16, 540))
for y in range(540):
    u = max(0, (y - 360) / 180)
    ImageDraw.Draw(shade).line((0, y, 16, y), fill=(4, 5, 7, round(190 * u * u * (3 - 2 * u))))
save(shade, 'shade.png')
icon = Image.open(site / 'public' / 'icon.png').convert('RGBA')

# --- The mixer: two microphones and the Relay Mic, each strip made shorter in its middle, its meters dark.
shot = Image.open(site / 'art' / 'screenshot.png').convert('RGB')
TOP, CUT_FROM, CUT_TO, LEFT = 281, 900, 1420, {'mic': 33, 'chat': 1109, 'relay': 2337}
WIDE, BOTTOM = 312, 1968
segoe = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 30)
small = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 25)


def strip(which, name=None, device=None):
    x = LEFT[which]
    im = shot.crop((x, TOP, x + WIDE, BOTTOM))
    d = ImageDraw.Draw(im)
    # Meters and gain reduction: back to the empty wells.
    px = im.load()
    low = 1823 if which == 'relay' else 1511
    for i in range(94, 140):
        well = i - 98 in range(12) or i - 114 in range(12)
        for y in range(472 - TOP, low - TOP + 3):
            px[i, y] = (4, 5, 6) if well and y < low - TOP + 1 and y > 473 - TOP else px[70, y]
    if name:
        for y in range(300 - TOP, 350 - TOP):
            d.line((16, y, 290, y), fill=px[8, y])
        d.text((18, 325 - TOP), name, font=segoe, fill=(236, 238, 241), anchor='lm')
        for y in range(366 - TOP, 396 - TOP):
            d.line((24, y, 246, y), fill=px[20, 381 - TOP])
        d.text((33, 381 - TOP), device, font=small, fill=(220, 223, 227), anchor='lm')
        # Only the Relay Mic is on under "Send to".
        other = shot.crop((LEFT['chat'], 1838, LEFT['chat'] + WIDE, 1900))
        im.paste(other, (0, 1838 - TOP))
    whole = Image.new('RGB', (WIDE, BOTTOM - TOP - (CUT_TO - CUT_FROM)))
    whole.paste(im.crop((0, 0, WIDE, CUT_FROM - TOP)), (0, 0))
    whole.paste(im.crop((0, CUT_TO - TOP, WIDE, BOTTOM - TOP)), (0, CUT_FROM - TOP))
    return whole


strips = [strip('mic', 'Mic 1', 'Shure MV7'), strip('mic', 'Mic 2', 'USB microphone'), strip('relay')]
tall = strips[0].height
console = Image.new('RGB', (1160, tall + 150), (19, 21, 24))
logo = icon.resize((84, 84), Image.Resampling.LANCZOS)
console.paste(logo, (38, 30), logo)
bold = ImageFont.truetype(str(out / 'geist-medium.ttf'), 54)
ImageDraw.Draw(console).text((140, 72), 'Relay', font=bold, fill=(240, 241, 243), anchor='lm')
spots = [40, 382, 808]
for im, x in zip(strips, spots):
    mask = Image.new('L', im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, WIDE - 1, tall - 1), 16, fill=255)
    console.paste(im, (x, 130), mask)
# An arrow from the microphones to what they become.
ImageDraw.Draw(console).line((722, 590, 778, 590), fill=(150, 156, 164), width=7)
ImageDraw.Draw(console).line((756, 566, 780, 590, 756, 614), fill=(150, 156, 164), width=7, joint='curve')
save(console, 'console.png')
print('console', console.size, 'strips at', spots, 'meters from', 474 - TOP + 130, 'to',
      1511 - TOP + 130 - (CUT_TO - CUT_FROM), 1823 - TOP + 130 - (CUT_TO - CUT_FROM))

# --- The screens, as pages
LOGO = f'data:image/png;base64,{base64.b64encode((site / "public" / "icon.png").read_bytes()).decode()}'
OBS = """<!doctype html><meta charset="utf-8"><style>
* { box-sizing: border-box; margin: 0 } html { background: #1d1f26 }
body { width: 1280px; height: 720px; position: relative; overflow: hidden; background: #1d1f26; color: #e6e7ea; font: 12px 'Segoe UI' }
body > *, .dock > *, .bar > * { position: absolute } .bar { left: 0; width: 1280px }
.title { top: 0; height: 24px; background: #15171d; line-height: 24px } .menu { top: 24px; height: 22px; line-height: 21px }
.view { left: 0; top: 46px; width: 1280px; height: 428px; background: #13141a } .canvas { left: 280px; top: 57px; width: 720px; height: 405px; background: #000 }
.dock { top: 478px; height: 170px; background: #272a33; border-radius: 5px; overflow: hidden }
.dock h2 { left: 0; top: 0; width: 100%%; height: 24px; line-height: 23px; padding-left: 9px; font: 600 12px/23px 'Segoe UI'; background: #30333e }
.row { left: 5px; right: 5px; height: 24px; line-height: 23px; padding-left: 9px; border-radius: 4px } .on { background: #284cb8 }
.foot { left: 0; right: 0; bottom: 0; height: 24px; background: #2c2f39; color: #a9adb8; line-height: 22px; padding-left: 9px; letter-spacing: 9px; font-size: 14px }
.btn { left: 7px; right: 7px; height: 24px; line-height: 23px; text-align: center; background: #3c404d; border-radius: 4px } .stop { background: #284cb8 }
.meter { left: 12px; width: 396px; height: 5px; background: linear-gradient(90deg, #1b4a22 0 66.7%%, #57521c 66.7%% 85%%, #5a2022 85%%) }
.scale { left: 12px; width: 396px; display: flex; justify-content: space-between; font-size: 8.5px; color: #8d919c }
.status { top: 650px; height: 22px; line-height: 21px; background: #1d1f26; color: #c9ccd4; font-size: 11.5px }
.task { top: 672px; height: 48px; background: #1b2029; border-top: 1px solid #2c323d }
.task img, .task svg { top: 9px; width: 29px; height: 29px }
</style><div class="bar title"><span style="left:10px">OBS 32.0.2 - Profile: Untitled - Scenes: Untitled</span>
<svg style="right:14px;top:7px" width="110" height="10" stroke="#c9ccd4" fill="none"><path d="M0 5h10M46 .5h9v9h-9zM98 .5l9 9M107 .5l-9 9"/></svg></div>
<div class="bar menu"><span style="left:10px;word-spacing:13px">File Edit View Docks Profile Scene&nbsp;Collection Tools Help</span></div>
<div class="view"></div><div class="canvas">%(canvas)s</div>
<div class="dock" style="left:6px;width:200px"><h2>Scenes</h2><div class="row on" style="top:29px">%(scene)s</div><div class="foot">+−⌃⌄</div></div>
<div class="dock" style="left:210px;width:222px"><h2>Sources</h2>%(sources)s<div class="foot">+−⚙</div></div>
<div class="dock" style="left:436px;width:420px"><h2>Audio Mixer</h2>
<div style="left:12px;top:33px;font-size:15px">%(source)s</div><div style="right:12px;top:35px;font-size:12.5px;color:#b9bdc8">0.0 dB</div>
<div class="meter" style="top:60px"></div><div class="meter" style="top:68px"></div>
<div class="scale" style="top:75px"><i>-60</i><i>-55</i><i>-50</i><i>-45</i><i>-40</i><i>-35</i><i>-30</i><i>-25</i><i>-20</i><i>-15</i><i>-10</i><i>-5</i><i>0</i></div>
<div style="left:40px;top:107px;width:368px;height:4px;border-radius:2px;background:#284cb8"></div>
<div style="left:396px;top:101px;width:9px;height:16px;border-radius:3px;background:#f2f3f5"></div>
<svg style="left:12px;top:100px" width="18" height="18" fill="none" stroke="#e6e7ea" stroke-width="1.6"><path d="M2 7h3l4-4v12l-4-4H2zM12 6q2.5 3 0 6M14.5 3.5q4.5 5.500 0 11" /></svg>
<div class="foot">⚙</div></div>
<div class="dock" style="left:860px;width:180px"><h2>Scene Transitions</h2><div class="btn" style="top:31px;text-align:left;padding-left:9px">Fade</div>
<div style="left:9px;top:66px">Duration</div><div class="btn" style="top:61px;left:66px">300 ms</div></div>
<div class="dock" style="left:1044px;width:230px"><h2>Controls</h2><div class="btn" style="top:29px">Start Streaming</div><div class="btn stop" style="top:56px">Stop Recording</div>
<div class="btn" style="top:83px">Start Virtual Camera</div><div class="btn" style="top:110px">Settings</div><div class="btn" style="top:137px">Exit</div></div>
<div class="bar status"><span style="left:958px">CPU: 1.2%%</span><span style="left:1030px">60.00 / 60.00 FPS</span></div>
<div class="bar task"><svg style="left:511px" viewBox="0 0 29 29" fill="#4cb4f0"><path d="M3 3h11v11H3zM15.500 3h11v11h-11zM3 15.500h11v11H3zM15.500 15.500h11v11h-11z"/></svg>
<svg style="left:557px" viewBox="0 0 29 29" fill="none" stroke="#dfe3ea" stroke-width="2.6"><circle cx="12.500" cy="12.500" r="7.500"/><path d="M18 18l7 7"/></svg>
<svg style="left:603px" viewBox="0 0 29 29"><path d="M2 6h9l3 3h13v16H2z" fill="#e9b949"/><path d="M2 11h25v14H2z" fill="#f8d775"/></svg>
<svg style="left:649px" viewBox="0 0 29 29"><circle cx="14.500" cy="14.500" r="13" fill="#23252c" stroke="#e8e9ec" stroke-width="1.500"/><g fill="#e8e9ec"><circle cx="14.500" cy="9" r="4"/><circle cx="9.700" cy="17.300" r="4"/><circle cx="19.300" cy="17.300" r="4"/></g></svg>
<img style="left:695px" src="%(logo)s"><div style="left:657px;top:41px;width:14px;height:3px;border-radius:2px;background:#4cb4f0"></div></div>"""
MAC = """<!doctype html><meta charset="utf-8"><style>
* { box-sizing: border-box; margin: 0 } body { width: 1440px; height: 900px; position: relative; overflow: hidden; font: 500 14px Inter, 'Segoe UI'; color: #fff;
background: radial-gradient(900px 620px at 84%% 108%%, #f0a07c 0, #e07a6c55 46%%, #0000 72%%), radial-gradient(1000px 700px at 10%% 100%%, #5a6fd8 0, #4657b455 50%%, #0000 76%%), radial-gradient(900px 500px at 50%% -8%%, #27508f 0, #0000 80%%), #1b2450 }
body > * { position: absolute } .top { left: 0; top: 0; width: 1440px; height: 27px; line-height: 26px; background: #0e142a80 } .top * { position: absolute; top: 0 }
.win { left: 150px; top: 46px; width: 1140px; height: 671px; border-radius: 12px; background: #2a2b2e; overflow: hidden; box-shadow: 0 24px 60px #0009, 0 0 0 1px #0008 }
.win i { position: absolute; top: 9px; width: 13px; height: 13px; border-radius: 9px } .win b { position: absolute; left: 0; width: 100%%; top: 6px; text-align: center; font-weight: 600; color: #d8d9dc }
.win div { position: absolute; left: 0; top: 30px; width: 1140px; height: 641px; background: #000 }
.dock { left: 460px; top: 806px; width: 520px; height: 80px; border-radius: 24px; background: #ffffff38; box-shadow: inset 0 0 0 1px #ffffff40; display: flex; gap: 12px; padding: 10px 14px }
.dock > * { width: 60px; height: 60px; border-radius: 14px; flex: none }
</style><div class="top"><b style="left:50px;font-weight:700">Player</b><span style="left:112px;word-spacing:14px">File Edit View Window Help</span><span style="right:18px">Wed 1 Apr&nbsp; 6:35 PM</span>
<svg style="right:170px;top:6px" width="70" height="14" fill="none" stroke="#fff" stroke-width="1.600"><path d="M2 5q8-7 16 0M5 8.500q5-4 10 0"/><circle cx="10" cy="12" r="1" fill="#fff"/><rect x="36" y="2" width="24" height="11" rx="3"/><rect x="38.500" y="4.500" width="16" height="6" rx="1" fill="#fff" stroke="none"/></svg></div>
<div class="win"><i style="left:12px;background:#ff5f57"></i><i style="left:33px;background:#febc2e"></i><i style="left:54px;background:#28c840"></i><b>artemis-launch.mp4</b><div></div></div>
<div class="dock"><p style="background:linear-gradient(#66b7ff,#1d6df0)"></p><p style="background:linear-gradient(#fdfdfd,#cfd6df)"></p><p style="background:linear-gradient(#7df08a,#19b53a)"></p><p style="background:linear-gradient(#ffd35c,#ff8a1f)"></p>
<p style="background:linear-gradient(#3a3d45,#15171b)"></p><p style="background:linear-gradient(#ff7d9d,#e8304f)"></p><img src="%(logo)s" style="border-radius:0"></div>"""


def sources(*names):
    return ''.join(f'<div class="row{" on" if i == 0 else ""}" style="top:{29 + 26 * i}px">{n}</div>' for i, n in enumerate(names))


desk = here / 'media' / 'desk.jpg'
PAGES = {
    'obs-mic': (1280, 720, 3, OBS % dict(scene='Podcast', sources=sources('Camera'), source='Relay Mic', logo=LOGO, canvas=(
        f'<img style="width:720px;height:405px" src="{desk.as_uri()}">' if desk.exists() else ''))),
    'obs-mac': (1280, 720, 3, OBS % dict(scene='Mac', sources=sources('Mac screen'), source='Mac sound', logo=LOGO, canvas='')),
    'mac': (1440, 900, 2, MAC % dict(logo=LOGO)),
}
browser = os.environ.get('BROWSER') or next(
    path for path in (shutil.which('chrome'), shutil.which('msedge'), shutil.which('chromium'),
                      'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
                      'C:/Program Files/Google/Chrome/Application/chrome.exe',
                      '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome') if path and os.path.exists(path))


def photograph(name):
    w, h, k, html = PAGES[name]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        page, png = pathlib.Path(folder, 'page.html'), pathlib.Path(folder, 'page.png')
        page.write_text(html, encoding='utf-8')
        # The window is taller than the page it shows.
        subprocess.run([browser, '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--user-data-dir={folder}/profile',
                        f'--force-device-scale-factor={k}', f'--window-size={w},{h + 120}', '--virtual-time-budget=3000',
                        f'--screenshot={png}', page.as_uri()], check=True, capture_output=True, timeout=60)
        save(Image.open(png).convert('RGB').crop((0, 0, w * k, h * k)), f'{name}.png')


# --- The launch: 30 pictures a second, 45 on each sheet.
def launch():
    for old in glob.glob(str(out / 'launch*.png')):
        os.remove(old)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(here / 'media' / 'launch.mp4'), '-vf', 'fps=30,scale=800:450:flags=lanczos,tile=5x9',
                    '-compression_level', '2', '-pix_fmt', 'rgb24', str(out / 'launch%02d.png')], check=True)


# The time of the recording, one row for each second.
clock = Image.new('RGB', (480, 66 * 40), (29, 31, 38))
digits = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf', 36)
for i in range(40):
    ImageDraw.Draw(clock).ellipse((8, 66 * i + 22, 30, 66 * i + 44), fill=(235, 64, 64))
    ImageDraw.Draw(clock).text((46, 66 * i + 33), f'REC: 00:{12 + i // 60:02}:{i % 60:02}', font=digits, fill=(226, 228, 233), anchor='lm')
save(clock, 'clock.png')

with ThreadPoolExecutor(4) as pool:
    jobs = [pool.submit(photograph, name) for name in PAGES] + [pool.submit(launch)]
    for job in jobs:
        job.result()
