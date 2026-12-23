"""Numbered, named main pictures for the person's approval, eight to a sheet.
python numbered.py <picture folder> <out prefix> 8="Popping up behind the wall" 40="On the wall" ..."""
import sys, os
from PIL import Image, ImageDraw, ImageFont
src, pre, items = sys.argv[1], sys.argv[2], [a.split('=', 1) for a in sys.argv[3:]]
def font(s):
    for p in ('/System/Library/Fonts/Helvetica.ttc', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 'C:/Windows/Fonts/arial.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, s)
    return ImageFont.load_default()
f = font(26); W, H, G, T = 804, 539, 12, 44; n = 0
for part in range(0, len(items), 8):
    it = items[part:part + 8]; rows = (len(it) + 1) // 2
    out = Image.new('RGB', (2 * W + 3 * G, rows * (H + T + G) + G), (24, 26, 30)); d = ImageDraw.Draw(out)
    for i, (fr, txt) in enumerate(it):
        fr = int(fr); n += 1; x, y = G + (i % 2) * (W + G), G + (i // 2) * (H + T + G); p = f'{src}/f{fr:04d}.png'
        if os.path.exists(p): out.paste(Image.open(p).convert('RGB').resize((W, H), Image.LANCZOS), (x, y + T))
        else: print('MISSING', p)
        d.text((x + 4, y + 8), f'{n}.  {txt}   ({fr / 24:.2f} s)', font=f, fill=(235, 235, 235))
    out.save(f'{pre}_{part // 8 + 1}.png'); print(out.size)
