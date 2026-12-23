"""python3 belts_sum.py "work/belts*.json" work/belts_all.json     covered = part of the belt ends with trouser cloth in front of it. Should be 0.00."""
import json,sys,glob,collections
d={}
for f in glob.glob(sys.argv[1]): 
    for k,v in json.load(open(f)).items(): d[int(k)]=v
rows=collections.OrderedDict()
for k in sorted(d):
    for x in d[k]:
        b=x['box']; on=x['front'] and b[2]>0 and b[0]<1 and b[3]>0 and b[1]<1
        rows.setdefault((x['shot'],x['who']),[]).append((k,x['covered'],x['hidden'],x['deep'],on))
print('shot who     pics  on-screen  covered avg/max  hidden(from camera) avg/max   deepest cm   worst pic')
for (s,w),r in rows.items():
    o=[a for a in r if a[4]]
    m=max(r,key=lambda a:a[1])
    print(f"{s} {w:8s} {len(r):4d} {len(o):4d}    {sum(a[1] for a in r)/len(r):.2f}/{m[1]:.2f}   {sum(a[2] for a in r)/len(r):.2f}/{max(a[2] for a in r):.2f}   {max(a[3] for a in r):.3f}   {m[0]}")
json.dump({str(k):v for k,v in d.items()},open(sys.argv[2],'w'))
