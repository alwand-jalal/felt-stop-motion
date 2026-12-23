"""Before and after, side by side, cut out at the same place.
python before_after.py <old folder> <new folder> <out.png> "Name:frame:x0,y0,x1,y1" ...      (box as parts of the picture, 0 to 1)"""
import sys, os
from PIL import Image, ImageDraw, ImageFont
A, B, out = sys.argv[1:4]
def font(s):
    for p in ('/System/Library/Fonts/Supplemental/Arial Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 'C:/Windows/Fonts/arialbd.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, s)
    return ImageFont.load_default()
rows = [(n, int(f), tuple(map(float, b.split(',')))) for n, f, b in (a.rsplit(':', 2) for a in sys.argv[4:])]
W, H, P, T = 640, 450, 14, 54; S = Image.new('RGB', (2 * (2 * W + P) + 3 * P + 20, -(-len(rows) // 2) * (H + T) + 20), (24, 24, 26)); d = ImageDraw.Draw(S)
for i, (t, f, b) in enumerate(rows):
    X = P + (i % 2) * (2 * W + P + P + 20); Y = 10 + i // 2 * (H + T); d.text((X, Y + 8), t, font=font(28), fill=(240, 236, 225))
    for j, (o, lab, c) in enumerate(((A, 'BEFORE', (214, 90, 70)), (B, 'NOW', (96, 176, 96)))):
        x = Image.open(f'{o}/f{f:04d}.png').convert('RGB'); w, h = x.size; bw, bh = (b[2] - b[0]) * w, (b[3] - b[1]) * h; cx, cy = (b[0] + b[2]) / 2 * w, (b[1] + b[3]) / 2 * h
        if bw / bh < W / H: bw = bh * W / H
        else: bh = bw * H / W
        x0 = min(max(0, cx - bw / 2), max(0, w - bw)); y0 = min(max(0, cy - bh / 2), max(0, h - bh))
        x = x.crop((int(x0), int(y0), int(x0 + bw), int(y0 + bh))).resize((W, H - 8), Image.LANCZOS); px = X + j * (W + P // 2)
        S.paste(x, (px, Y + T - 6)); d.rectangle((px, Y + T - 6, px + (150 if j == 0 else 100), Y + T + 32), fill=c); d.text((px + 10, Y + T - 2), lab, font=font(26), fill='white')
S.save(out); print(S.size)
