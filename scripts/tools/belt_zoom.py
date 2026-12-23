# python belt_zoom.py work/belts_all.json <picture folder> out.png <size> <columns> <grow> scene:puppet:frame ...
import json,sys
from PIL import Image,ImageDraw
# zoom.py numbers.json folder out.png size cols grow  shot:who:frame ...
d=json.load(open(sys.argv[1])); src,out=sys.argv[2:4]; S,C=int(sys.argv[4]),int(sys.argv[5]); g=float(sys.argv[6]); A=sys.argv[7:]
M=Image.new('RGB',(C*S,-(-len(A)//C)*S))
for i,a in enumerate(A):
    s,w,k=a.split(':'); x=next(x for x in d[str(int(k))] if x['who']==w); b=x['box']; im=Image.open(f'{src}/f{int(k):04d}.png').convert('RGB'); W,H=im.size
    cx,cy=(b[0]+b[2])/2*W,(b[1]+b[3])/2*H-.35*g*(b[3]-b[1])*H*0; h=max((b[2]-b[0])*W,(b[3]-b[1])*H)*g
    c=im.crop((int(cx-h),int(cy-h),int(cx+h),int(cy+h))).resize((S,S),3); ImageDraw.Draw(c).text((6,4),a,fill=(255,255,0)); M.paste(c,((i%C)*S,(i//C)*S))
M.save(out); print(M.size)
