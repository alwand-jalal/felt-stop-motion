import sys, os
from PIL import Image, ImageDraw
# look.py folder W H cols  f:x0,y0,x1,y1 ...
d=sys.argv[1]; W,H,C=map(int,sys.argv[2:5]); I=[]
for a in sys.argv[5:]:
    f,b=a.split(':'); b=list(map(float,b.split(','))); x=Image.open(f'{d}/f{int(f):04d}.png').convert('RGB'); w,h=x.size
    x=x.crop((int(b[0]*w),int(b[1]*h),int(b[2]*w),int(b[3]*h))); k=min(W/x.width,H/x.height); x=x.resize((int(x.width*k),int(x.height*k)),3); ImageDraw.Draw(x).text((6,4),f,fill=(255,255,0)); I.append(x)
S=Image.new('RGB',(C*W,-(-len(I)//C)*H))
for i,x in enumerate(I): S.paste(x,((i%C)*W,(i//C)*H))
S.save(os.environ.get('OUT','work/look.png')); print(S.size)
