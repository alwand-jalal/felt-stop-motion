"""Puts the approval renders (models.py) on labelled sheets.   python sheets.py [cast faces turn compare regular]   (Pillow)"""
import sys
from PIL import Image, ImageDraw, ImageFont
P = 'ref/'                                   # stills of the reference film; keep them private, they are somebody else's work
F = lambda s, b=0: ImageFont.truetype('/System/Library/Fonts/Supplemental/' + ('Georgia Bold.ttf' if b else 'Georgia.ttf'), s)
BG, INK, DIM = (22, 23, 24), (236, 228, 212), (168, 160, 146)


def fit(path, w, h, box=None):
    im = Image.open(path).convert('RGB')
    if box:
        im = im.crop(box)
    k = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def label(d, x, y, a, b='', s=34):
    d.text((x, y), a, font=F(s, 1), fill=INK, anchor='ma')
    if b:
        d.text((x, y + s * 1.35), b, font=F(round(s * .7)), fill=DIM, anchor='ma')


def cast():
    im = Image.open('models/cast.png').convert('RGB')
    s = Image.new('RGB', (im.width, im.height + 110), BG)
    s.paste(im, (0, 0))
    d = ImageDraw.Draw(s)
    names = [('1  Grandfather', 'old, grey'), ('2  The regular one', 'like the reel'), ('3  The fat one', 'moustache'), ('4  The little one', 'big turban'), ('5  The skinny one', 'tall'), ('6  The chipmunk', 'the reel has them too')]
    for (a, b), x in zip(names, XS):
        label(d, x * im.width, im.height + 18, a, b, 30)
    s.save('models/1 the squirrels.png')


XS = [.122, .278, .455, .615, .742, .882]


def faces():
    W = 700
    s = Image.new('RGB', (W * 3 + 40, (W + 90) * 2 + 10), BG)
    d = ImageDraw.Draw(s)
    for i, (n, t) in enumerate([('normal', '2  The regular one'), ('fat', '3  The fat one'), ('small', '4  The little one'), ('skinny', '5  The skinny one'), ('old', '1  Grandfather'), ('chip', '6  The chipmunk')]):
        x, y = 10 + (i % 3) * (W + 10), 10 + (i // 3) * (W + 90)
        s.paste(fit(f'models/face_{n}.png', W, W), (x, y))
        label(d, x + W / 2, y + W + 18, t)
    s.save('models/2 the faces.png')


def compare():
    W = 900
    s = Image.new('RGB', (W * 2 + 30, W + 80 + 420 + 80), BG)
    d = ImageDraw.Draw(s)
    s.paste(fit('models/face_normal.png', W, W, (60, 60, 760, 760)), (10, 10))
    s.paste(fit(P + 'drum2.png', W, W, (230, 120, 930, 820)), (W + 20, 10))
    label(d, 10 + W / 2, W + 24, 'Ours')
    label(d, W + 20 + W / 2, W + 24, "The reel's")
    y = W + 90
    r = Image.open('models/rifle.png')
    s.paste(fit('models/rifle.png', W, 400), (10, y))
    s.paste(fit(P + 'wall.png', W, 400), (W + 20, y))
    label(d, 10 + W / 2, y + 412, 'Our rifle')
    label(d, W + 20 + W / 2, y + 412, "The reel's rifles")
    s.save('models/3 beside the reel.png')


def turn():
    s = Image.new('RGB', (800 * 3 + 40, 1020), BG)
    for i, v in enumerate(('front', 'side', 'back')):
        s.paste(fit(f'models/turn_{v}.png', 800, 1000), (10 + i * 810, 10))
    s.save('models/4 all round.png')


for f in (cast, faces, compare, turn):
    if len(sys.argv) < 2 or f.__name__ in sys.argv[1:]:
        f()
if 'regular' in sys.argv[1:]:
    W = 640
    s = Image.new('RGB', (W * 4 + 50, W + 90), BG)
    d = ImageDraw.Draw(s)
    for i, (f, t) in enumerate([('before_normal', 'Before'), ('reg_q', 'New'), ('reg_front', 'New, from the front'), ('reg_side', 'New, from the side')]):
        x = 10 + i * (W + 10)
        s.paste(fit(f'models/{f}.png', W, W, (60, 60, 760, 760) if i < 1 else (100, 60, 800, 760)), (x, 10))
        label(d, x + W / 2, W + 26, t)
    s.save('models/5 the regular one, fatter cheeks.png')
