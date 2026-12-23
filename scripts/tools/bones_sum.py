"""Sums up bones.json. SHORT: the hand is asked to be further away than the arm is long (move the prop, never the arm).
WRIST: bent more than 50 degrees. jump: the wrist turns more than 25 degrees between two pictures. arm must read 1.00 everywhere."""
import json,sys
G={}
for f in sys.argv[1:]:
    for k,v in json.load(open(f)).items():
        s,fr,*q,sd=k.split(); G.setdefault((q[0][:7],s,sd),[]).append((int(fr),v))
for k,v in sorted(G.items()):
    m=lambda n:(min(x[1][n] for x in v),max(x[1][n] for x in v))
    sh=max(v,key=lambda x:x[1]['short']); wr=max(v,key=lambda x:x[1]['wrist']); a=[x[1]['wrist'] for x in v]; jump=max([abs(p-q) for p,q in zip(a,a[1:])] or [0])
    flag=('  SHORT %.3f f%d'%(sh[1]['short'],sh[0]) if sh[1]['short']>.012 else '')+('  WRIST %d f%d'%(wr[1]['wrist'],wr[0]) if wr[1]['wrist']>50 else '')+('  jump %d'%jump if jump>25 else '')
    if flag or m('arm')[1]>1.01: print(*k,'arm %.2f-%.2f'%m('arm'),flag)
print(len(G),'hands looked at')
