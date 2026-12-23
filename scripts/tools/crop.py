# python crop.py out.png columns width x0,y0,x1,y1 files...      the same cut-out from many pictures (box 0 to 1)
import sys
from PIL import Image, ImageDraw
out, cols, w = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); box = [float(x) for x in sys.argv[4].split(',')]
ims = []
for f in sys.argv[5:]:
    im = Image.open(f).convert('RGB'); W, H = im.size
    im = im.crop((int(box[0]*W), int(box[1]*H), int(box[2]*W), int(box[3]*H))); im = im.resize((w, int(im.height*w/im.width)), Image.LANCZOS)
    ImageDraw.Draw(im).text((6, 4), f[-8:-4], fill=(255, 255, 0)); ims.append(im)
h = ims[0].height; rows = -(-len(ims)//cols); S = Image.new('RGB', (cols*w, rows*h))
for i, im in enumerate(ims): S.paste(im, (i % cols*w, i//cols*h))
S.save(out)
