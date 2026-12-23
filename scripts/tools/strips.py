"""Cut-outs round one hand through a scene, from the drafts. First write the hand places with bones.py.
python strips.py <bones.json> <picture folder> <out.png> who:scene:hand:f1,f2,f3 ...     (hand = L or R; R=.15 half width of the cut-out; W=260 size)"""
import json, os, sys
from PIL import Image, ImageDraw
D = json.load(open(sys.argv[1])); src, out = sys.argv[2:4]; W = int(os.environ.get('W', 260)); R0 = float(os.environ.get('R', .15)); rows = []
for spec in sys.argv[4:]:
    who, s, sd, fr = spec.split(':'); row = []
    for f in map(int, fr.split(',')):
        v = next((x for k, x in D.items() if k.split()[0] == s and k.split()[1] == str(f) and k.split()[2].startswith(who) and k.split()[-1] == sd), None); p = f'{src}/f{f:04d}.png'
        if v is None or not os.path.exists(p): continue
        im = Image.open(p).convert('RGB'); w, h = im.size; x = (v['px'][0] * 1.2 + v['px'][2] * .8) / 2 * w; y = (v['px'][1] * 1.2 + v['px'][3] * .8) / 2 * h; R = R0 * w
        c = im.crop((int(x - R), int(y - R), int(x + R), int(y + R))).resize((W - 4, W - 4), Image.LANCZOS); ImageDraw.Draw(c).text((4, 3), f"{who} {s} f{f} {sd} wrist {v['wrist']} short {v['short']}", fill=(255, 255, 0)); row.append(c)
    rows.append(row)
S = Image.new('RGB', (max(1, max(map(len, rows))) * W, len(rows) * W), (20, 20, 20))
for j, row in enumerate(rows):
    for i, c in enumerate(row): S.paste(c, (i * W, j * W))
S.save(out); print(S.size)
