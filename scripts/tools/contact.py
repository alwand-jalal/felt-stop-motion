"""Every picture of a film on contact sheets, 20 to a sheet, so a person can look through all of them.
python contact.py <picture folder> <out folder> [every]      (reads plan_*.json that make.py leaves beside the pictures)"""
import sys, os, json, glob
from PIL import Image, ImageDraw
src, out = sys.argv[1:3]; ev = int(sys.argv[3]) if len(sys.argv) > 3 else 1; os.makedirs(out, exist_ok=True)
fr = sorted((f, os.path.basename(p)[5:-5]) for p in glob.glob(f'{src}/plan_*.json') for f in json.load(open(p)))[::ev]
fr = [(f, k) for f, k in fr if os.path.exists(f'{src}/f{f:04d}.png')]
W, H, C, R = 480, 322, 4, 5; n = 0
for s in range(0, len(fr), C * R):
    S = Image.new('RGB', (C * W, R * H))
    for i, (f, k) in enumerate(fr[s:s + C * R]):
        x = Image.open(f'{src}/f{f:04d}.png').convert('RGB').resize((W, H), 3); ImageDraw.Draw(x).text((6, 4), f'{k} {f}', fill=(255, 255, 0)); S.paste(x, ((i % C) * W, (i // C) * H))
    S.save(f'{out}/sheet_{n:02d}.png'); n += 1
print(n, 'sheets,', len(fr), 'pictures')
