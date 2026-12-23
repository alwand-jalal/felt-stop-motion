# python belt_crops.py work/belts_all.json <picture folder> <out folder> <every> <size> <columns>      close-ups of every belt in the film
import json,sys,os
from PIL import Image,ImageDraw
from concurrent.futures import ThreadPoolExecutor
# crops.py numbers.json pictures_folder out_folder every size cols
d=json.load(open(sys.argv[1])); src,out=sys.argv[2:4]; ev,S,C=map(int,sys.argv[4:7]); os.makedirs(out,exist_ok=True)
G={}
for k in sorted(d,key=int):
    for x in d[k]:
        b=x['box']
        if not(x['front'] and b[2]>.01 and b[0]<.99 and b[3]>.02 and b[1]<.97): continue
        G.setdefault((x['shot'],x['who']),[]).append((int(k),x))
def sheet(it):
    (s,w),r=it; r=r[::ev]; r=[a for a in r if os.path.exists(f'{src}/f{a[0]:04d}.png')]
    if not r: return
    M=Image.new('RGB',(C*S,-(-len(r)//C)*S))
    for i,(k,x) in enumerate(r):
        im=Image.open(f'{src}/f{k:04d}.png').convert('RGB'); W,H=im.size; b=x['box']; cx,cy=(b[0]+b[2])/2*W,(b[1]+b[3])/2*H
        h=max((b[2]-b[0])*W,(b[3]-b[1])*H)*1.15; c=im.crop((int(cx-h),int(cy-h),int(cx+h),int(cy+h))).resize((S,S),3)
        ImageDraw.Draw(c).text((6,4),f'{k:04d} {s} {w}',fill=(255,255,0)); M.paste(c,((i%C)*S,(i//C)*S))
    M.save(f'{out}/{s}_{w}.png')
with ThreadPoolExecutor(6) as e: list(e.map(sheet,G.items()))
print(len(G),'sheets')
