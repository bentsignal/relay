"""Parallax layers for the little movie on the Mac."""
from math import pi, sin
from random import Random

from PIL import Image, ImageDraw


def scenery(out):
    rng = Random(541)
    w, h = 4096, 720
    far = Image.new('RGB', (w, h))
    d = ImageDraw.Draw(far)
    for y in range(h):
        t = min(y / 410, 1)
        d.line((0, y, w, y), tuple(round(a + t*(b-a)) for a, b in zip((61,58,118), (255,176,109))))
    d.ellipse((947, 138, 1127, 318), '#ffecb7')
    for i in range(47):
        x, y = rng.randrange(w), rng.randrange(90, 280)
        d.ellipse((x, y, x+rng.randrange(42, 240), y+rng.randrange(3, 11)), '#ffb391')
    for base, color in [(319,'#c66e72'),(377,'#8c516f'),(458,'#493c61')]:
        parts = [(k, rng.random()*2*pi, 135/k) for k in range(3,80)]
        for x in range(w):
            y = base+sum(size*sin(2*pi*k*x/w + phase) for k, phase, size in parts)
            d.line((x, int(y), x, h), color)
    d.rectangle((0,493,w,h), '#5b4a72')
    for i in range(700):
        x, y = rng.randrange(w), rng.randrange(493,h)
        d.line((x,y,x+rng.randint(15,151),y), '#997079', 2)
    far.save(out / 'far.png')

    train = Image.new('RGBA', (1280,h))
    d = ImageDraw.Draw(train)
    for x in range(-162, 1000, 282):
        d.rounded_rectangle((x,344,x+276,438),12,'#fcdfb9')
        d.rectangle((x,413,x+275,440),'#db472f')
        for j in range(7):
            a = x+11+37*j
            d.rounded_rectangle((a,361,a+30,401),5,'#352d4c')
        for j in [27,213]:
            d.rounded_rectangle((x+j,437,x+j+42,453),6,'#221f38')
    d.polygon([(980,344),(1052,344),(1123,402),(1123,434),(980,435)], '#fcdfb9')
    d.polygon([(1039,353),(1063,353),(1110,392),(1039,392)], '#352d4c')
    d.rectangle((981,413,1123,440),'#db472f')
    d.ellipse((1102,402,1124,419),'#fff2bf')
    d.rectangle((0,451,1280,468),'#201c35')
    train.getchannel('A').convert('RGB').save(out / 'train-mask.png')
    train.convert('RGB').save(out / 'train.png')

    near = Image.new('L', (w,h))
    d = ImageDraw.Draw(near)
    for x in range(0,w,256):
        d.rectangle((x,461,x+34,666),255)
        d.polygon([(x-56,463),(x+90,463),(x+13,521)],255)
    for i in range(185):
        x, y = rng.randrange(w), rng.randrange(510,675)
        if i % 11 == 0:
            y -= 210
        for k in range(4):
            top = y + k*(h-y)*.17
            a = (h-y)*(.11+.045*k)
            d.polygon([(x,top),(x-a,top+.51*(h-y)),(x+a,top+.51*(h-y))],255)
    near.convert('RGB').save(out / 'near.png')
