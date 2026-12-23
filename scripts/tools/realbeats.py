import numpy as np, sys, json
# python realbeats.py <song.f32> <length in s> <out beats.json> [bpm guess]     make the .f32 with: ffmpeg -i song.m4a -ac 1 -ar 22050 -f f32le song.f32
src, LEN, out_, guess = sys.argv[1], float(sys.argv[2]), sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 89.6
x=np.fromfile(src,'<f4'); sr=22050; hop=55; n=512
f=np.lib.stride_tricks.sliding_window_view(x,n)[::hop]*np.hanning(n); S=np.log1p(80*np.abs(np.fft.rfft(f,axis=1)))
o=np.maximum(S[2:]-S[:-2],0); fr=np.fft.rfftfreq(n,1/sr)
t=(np.arange(len(o))+1)*hop/sr+n/2/sr
def env(b):
    e=o[:,b].sum(1); k=np.hanning(9); e=np.convolve(e,k/k.sum(),'same'); return np.maximum(e-np.convolve(e,np.ones(200)/200,'same'),0)
E={'all':env(fr>0),'high':env(fr>2000),'low':env(fr<250)}
# fit tempo and phase precisely
best=max(((np.mean([E['all'][np.argmin(abs(t-q)):][:1].sum() for q in np.arange(p,LEN-.25,60/b)]),b,p) for b in np.arange(guess-1,guess+1.01,.1) for p in np.arange(0,60/guess,.01)))
print('fit: %.1f bpm, first beat %.2f s'%best[1:])
T=60/best[1]; out=[]
print('beat  grid   heard   diff(ms) strength  half-beat strength')
for k,g in enumerate(np.arange(best[2],LEN-.15,T)):
    w=abs(t-g)<.09; i=np.where(w)[0]; e=E['all'][i]; j=i[np.argmax(e)]
    h=abs(t-(g+T/2))<.05; hs=E['all'][h].max() if h.any() else 0
    out.append(float(t[j])); print('%2d  %6.3f  %6.3f  %+4.0f   %5.0f   %5.0f'%(k,g,t[j],1000*(t[j]-g),e.max(),hs))
d=np.array(out)-np.arange(len(out))*T-best[2]
print('median offset %.0f ms, 80%% within %.0f ms'%(1000*np.median(d),1000*np.percentile(abs(d-np.median(d)),80)))
json.dump(dict(bpm=float(best[1]),t0=float(best[2]),heard=out),open(out_,'w'))
