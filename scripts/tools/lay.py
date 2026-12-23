# python lay.py out.png columns width files...      pictures side by side, with the film's own colour curve on full renders
import sys, bisect
from PIL import Image, ImageDraw
# lay.py out.png columns width files...   (with the film's own colour curve)
out,c,w=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); fs=sys.argv[4:]; h=int(w*1078/1608)
xs=[0,.10,.18,.28,.55,.75,1]; ys=[0,.095,.232,.325,.625,.79,1]
def g(x):
    k=min(5,max(0,bisect.bisect(xs,x)-1)); return ys[k]+(ys[k+1]-ys[k])*(x-xs[k])/(xs[k+1]-xs[k])
lut=[int(255*g(i/255)) for i in range(256)]*3
im=Image.new('RGB',(c*w,-(-len(fs)//c)*h))
for i,f in enumerate(fs):
    a=Image.open(f).convert('RGB')
    if 'preview' not in f: a=a.point(lut)
    a=a.resize((w,h)); ImageDraw.Draw(a).text((8,6),f[-8:-4],fill=(255,255,0)); im.paste(a,(i%c*w,i//c*h))
im.save(out)
