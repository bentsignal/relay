"""Artwork for the Bloodshot demo. All coordinates here are in the 960 × 540 layout."""
from functools import lru_cache
import math
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

from effects import make_audio
from railway import scenery

out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
site = Path(__file__).resolve().parents[2] / 'site/public'
S = 3
white, muted, border, dark = '#f6f6f7', '#b5bec9', '#535862', '#202329'
orange, blue, green = '#ff8756', '#65c8ff', '#70dfb0'
for weight in (500, 650):
    font = TTFont(site / 'geist.woff2')
    font.flavor = None
    instantiateVariableFont(font, {'wght': weight}, inplace=True)
    font.save(out / f'{weight}.ttf')


@lru_cache(None)
def face(size, bold):
    return ImageFont.truetype(out / ('650.ttf' if bold else '500.ttf'), round(size * S))


def label(x, y, body, size, ink=white, bold=False, anchor='lm'):
    d.text((x*S, y*S), body, font=face(size, bold), fill=ink, anchor=anchor)


def box(x, y, w, h, radius, fill, line=None):
    d.rounded_rectangle((x*S, y*S, (x+w)*S, (y+h)*S), radius*S, fill, outline=line, width=S)


def path(points, color, width=1):
    d.line([(round(x*S), round(y*S)) for x, y in points], fill=color, width=round(width*S), joint='curve')


def layer(w=960, h=540):
    global img, d
    img = Image.new('RGBA', (w*S, h*S))
    d = ImageDraw.Draw(img)


def save(name):
    img.resize((img.width*2//S, img.height*2//S), Image.Resampling.LANCZOS).save(out / f'{name}.png')


# Signal paths meet just before the mixed waveform.
layer()
for y, ink, word, desc in [(139, orange, 'Mic 1', 'Taps'), (327, blue, 'Mic 2', 'Typing')]:
    label(225, y-58, word, 22, ink, True)
    label(294, y-57, desc, 17, muted)
    path([(225, y), (404, y)], ink, 1.4)
    path([(404+137*u, y+(233-y)*u*u*(3-2*u)) for u in np.linspace(0, 1, 120)], ink, 2.5)
path([(541,233),(868,233)], green, 1.4)
box(534, 226, 14, 14, 7, green)
label(571, 170, 'Relay Mic', 28, white, True)
label(719, 171, 'Virtual mic', 18, muted)
save('routes')

# Enlarged device selections, so the viewer can read the names even on a phone.
for name, title, before, after in [('mic', 'OBS   /   Audio Input Capture', 'Mic 1', 'Relay Mic'),
                                    ('camera', 'OBS   /   Video Capture Device', 'Select device', 'Relay Camera')]:
    for state in range(3):
        layer(354, 132)
        box(1, 1, 352, 130, 13, dark, border)
        label(18, 25, title, 17, white, True)
        box(17, 45, 320, 42, 6, '#111419', '#777f89' if state == 1 else border)
        label(30, 65, after if state == 2 else before, 20)
        path([(308,63),(314,69),(320,63)], muted, 2)
        if state == 1:
            box(17, 83, 320, 42, 6, '#385d84')
            label(30, 103, after, 20)
        elif name == 'mic':
            box(18, 103, 318, 8, 2, '#101317')
        else:
            label(19, 108, 'MacBook display' if state == 2 else 'No video', 15, muted)
        save(f'{name}{state}')

layer(24, 30)
d.polygon([(2*S,2*S),(2*S,23*S),(8*S,18*S),(13*S,28*S),(18*S,25*S),(13*S,16*S),(21*S,16*S)],
          fill=white, outline='#101317', width=round(1.3*S))
save('cursor')
img.getchannel('A').convert('RGB').save(out / 'arrow-mask.png')
img.convert('RGB').save(out / 'arrow.png')
layer(318, 8)
for x in range(0, 318, 4):
    box(x, 0, 3.3, 8, .35, green if x < 257 else '#f8ca64' if x < 301 else '#fa645d')
save('meter')

layer()
for x, word in [(242, 'MacBook'), (718, 'Windows PC')]:
    label(x, 34, word, 23, white, True, 'mm')
save('machines')
layer()
for x in (65, 541):
    box(x-7, 356, 368, 72, 10, (12,16,22,223))
path([(428, 392), (526, 392)], green, 2)
path([(517,382),(527,392),(517,402)], green, 2)
save('linked')
for state in (0, 1, 3, 4):
    layer(354, 132)
    box(1, 1, 352, 130, 13, dark, border)
    box(19, 18, 8, 8, 4, green)
    label(36, 22, 'Relay   /   Windows PC', 17, white, True)
    box(16, 44, 151, 38, 7, '#343940', border)
    label(91, 62, 'Share sound' if state == 0 else 'Stop sound', 17, white, False, 'mm')
    box(178, 44, 158, 38, 7, '#343940', border)
    label(257, 62, 'Stop video' if state == 4 else 'Share video  ›', 17, white, False, 'mm')
    if state == 3:
        box(130, 81, 206, 42, 6, '#385d84')
        label(147, 101, 'Built-in Display', 18)
    else:
        label(18, 106, ['Connected', 'Sending sound', 'Sending sound', '', 'Sending sound and video'][state], 16, muted)
    save(f'peer{state}')

layer(16, 16)
box(0, 0, 16, 16, 0, 'black')
save('black')
for i, sentence in enumerate([
        'Relay mixes these two mics into one virtual microphone.',
        'I select Relay Mic in OBS to record both.',
        'I send all my Mac’s audio to my Windows PC.',
        'Relay can send the whole screen over the network too.',
        'In OBS on Windows, I select Relay Camera.',
        'Now OBS shows my Mac’s entire desktop.']):
    layer(960, 68)
    label(480, 33, sentence, 29, white, False, 'mm')
    save(f'line{i}')

# A Mac desktop and a Windows capture preview. Both display the same moving player.
layer(640, 400)
for y in range(400*S):
    u = y / (400*S)
    d.line((0, y, 640*S, y), tuple(round(a+(b-a)*u) for a,b in zip((40,93,165), (14,21,68))))
for k, color in enumerate(['#317eb5','#58a6cd','#3672b3','#263e8c','#142965']):
    points = [(x*S,(233+36*k+86*math.sin(x*.008+k*.53))*S) for x in range(641)]
    d.polygon(points+[(640*S,400*S),(0,400*S)], fill=color)
box(0,0,640,23,0,'#20283e')
label(12,11,'Player     File     Edit     View     Window',12,white,True)
label(620,11,'9:41',12,white,True,'rm')
box(176,351,288,45,11,'#7485ae')
for i, ink in enumerate(['#64b4fd','#272c40','#f8f9fb','#fd8060','#7db2fc','#68bb8d','#d8dde6']):
    x = 184+i*39
    box(x,357,33,33,7,ink)
    box(x+6,364,21,4,2,'#ffffff')
    box(x+6,372,13,4,2,'#f1f4ff')
save('desktop')
layer(640,372)
box(0,0,640,372,0,'#262a34')
box(0,0,640,26,0,'#181b23')
label(13,12,'OBS Studio',15,white,True)
box(108,32,424,265,0,'#0c0e14')
for x, w, title, text in [(7,120,'Scenes','Scene'), (133,209,'Sources','MacBook'), (348,155,'Audio Mixer','Desktop Audio'), (509,124,'Controls','Record')]:
    box(x,303,w,64,3,'#353b48')
    label(x+9,317,title,13,white,True)
    if x == 348:
        label(x+9,338,text,12)
    else:
        box(x+5,332,w-10,28,3,'#355d94' if x != 509 else '#4a5263')
        label(x+13,345,text,14)
save('obs')
layer(640, 400)
box(0,0,640,400,0,'#242834')
label(15,16,'Relay',18,white,True)
label(106,16,'Mixer       Computers       Settings',13,muted)
path([(0,34),(640,34)], border)
for i, title in enumerate(['Computer sound','MacBook','Headphones']):
    x = 10+210*i
    box(x,53,200,335,6,'#181b20','#363b43')
    label(x+14,73,title,18,white,True)
    box(x+26,103,15,219,3,'#080a0d')
    box(x+94,103,9,219,3,'#080a0d')
    box(x+94,151,9,171,3,orange)
    box(x+78,143,41,20,4,'#d0d4da')
    for j in range(9):
        path([(x+123,118+23*j),(x+133,118+23*j)], muted)
    label(x+99,354,'0.0 dB',15,muted,False,'mm')
save('mixer')
layer(500, 28)
box(0,0,500,28,0,'#21232e')
for i, color in enumerate(['#ff625e','#fbc552','#60cf73']):
    box(10+16*i,9,10,10,5,color)
label(250,13,'Railway.mov',14,white,True,'mm')
save('bar')
scenery(out)
make_audio(out)
