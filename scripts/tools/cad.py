# python cad.py <name> <fps, e.g. 24 or 30000/1001> <film.mp4>      new pictures a second, holds, light flicker, unevenness: run it on the reference and on ours
import subprocess,sys,json,os,numpy as np
W,H=402,270
def video(p):
    b=subprocess.run(['ffmpeg','-v','error','-i',p,'-vf',f'scale={W}:{H}:flags=area,format=gray','-f','rawvideo','-'],capture_output=True).stdout
    if not b: sys.exit(f'cannot read a film at {p}')
    return np.frombuffer(b,np.uint8).reshape(-1,H,W).astype(np.float32)
def report(name,v,fps):
    d=np.abs(np.diff(v,axis=0)).mean((1,2)); cut=d>14
    blk=np.abs(np.diff(v,axis=0)).reshape(len(d),H//10,10,W//6,6)[:, :, :, :, :].mean((2,4)) if W%6==0 else None
    new=d>.45
    idx=[0]+[i+1 for i in range(len(d)) if new[i]]
    holds=np.diff(idx); hh=np.bincount(np.clip(holds,0,8),minlength=9)
    print(f'\n{name}: {len(v)} frames at {fps:.2f}, {len(idx)} different pictures = {len(idx)/len(v)*fps:.1f} a second')
    print('  frames each picture stays (1,2,3..8+):',hh[1:].tolist())
    k=v[idx]; n=len(k); m=k.mean((1,2))
    dd=np.abs(np.diff(k,axis=0)); g=dd.mean((1,2)); c=g>14
    ok=np.array([not c[i] and not c[i+1] for i in range(n-2)])
    fl=np.abs(m[2:]-2*m[1:-1]+m[:-2])[ok]/2
    print('  light flicker, brightness wobble picture to picture: median %.2f  90%% %.2f of 255'%(np.median(fl),np.percentile(fl,90)))
    j=np.abs(k[2:]-2*k[1:-1]+k[:-2]); a=np.abs(k[2:]-k[:-2])
    r=(j.mean((1,2))/(a.mean((1,2))+.3))[ok]
    print('  wobble against real movement: median %.2f  (steady glide is about 1, shaky hand-moved is higher)'%np.median(r))
    q=np.percentile(dd.reshape(n-1,-1),[25,50],axis=1)
    good=~c; print('  change in the stillest quarter / half of the picture: %.2f / %.2f'%(np.median(q[0][good]),np.median(q[1][good])))
    s=g[:-1][ok]; t=g[1:][ok]; print('  step unevenness, neighbour steps differ by: %.0f%%'%(100*np.median(np.abs(s-t)/np.maximum(s,t))))
    return idx
if __name__=='__main__':
    a=sys.argv; f=a[2].split('/'); report(a[1],video(a[3]),float(f[0])/float(f[-1]))
