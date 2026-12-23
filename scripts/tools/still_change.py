# python still_change.py <folder> f1 f2 f3 ...      how much two neighbouring pictures differ (99% over about 60 with a mean under 1 = the fur flickers)
import subprocess,sys,os,numpy as np
fs=[int(x) for x in sys.argv[2:]]; d=sys.argv[1]
def im(k): return np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i','%s/f%04d.png'%(d,k),'-vf','scale=804:-2,format=rgb24','-f','rawvideo','-'],capture_output=True).stdout,'u1').reshape(-1,804,3).astype(float)
v={k:im(k) for k in fs if os.path.exists('%s/f%04d.png'%(d,k))}
ks=sorted(v)
for a,b in zip(ks,ks[1:]):
    x=v[b]-v[a]; g=np.abs(x).mean(2); print(a,b,'mean change %.2f  brightness %+.2f  half %.2f  99%% %.0f'%(g.mean(),x.mean(),np.median(g),np.percentile(g,99)))
