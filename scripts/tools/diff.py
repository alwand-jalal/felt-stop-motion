"""Where do two sets of pictures differ? Pink marks every place that changed in a scene, blurred against grain.
Use it after a repair: only the repaired thing should be pink.      python diff.py <old folder> <new folder> <out.png>"""
import sys, json, glob, os
from PIL import Image, ImageChops, ImageFilter
from concurrent.futures import ProcessPoolExecutor
def go(a):
    old, new, fr = a; acc = None; last = None
    for f in fr:
        p, q = f'{old}/f{f:04d}.png', f'{new}/f{f:04d}.png'
        if not (os.path.exists(p) and os.path.exists(q)): continue
        x, y = [Image.open(d).convert('RGB').filter(ImageFilter.BoxBlur(3)).resize((302, 202), 2) for d in (p, q)]
        d = ImageChops.difference(x, y).convert('L').point(lambda v: 255 if v > 9 else 0); acc = d if acc is None else ImageChops.lighter(acc, d); last = q
    if acc is None: return None
    im = Image.open(last).convert('RGB').resize((604, 404)); im.paste(Image.new('RGB', im.size, (255, 40, 200)), (0, 0), acc.resize(im.size).point(lambda v: 150 if v else 0)); return im
if __name__ == '__main__':
    old, new, out = sys.argv[1:4]
    with ProcessPoolExecutor(6) as e: R = [x for x in e.map(go, [(old, new, json.load(open(p))) for p in sorted(glob.glob(f'{new}/plan_*.json'))]) if x]
    M = Image.new('RGB', (1812, -(-len(R) // 3) * 404))
    for i, x in enumerate(R): M.paste(x, ((i % 3) * 604, (i // 3) * 404))
    M.save(out); print(len(R), 'scenes')
