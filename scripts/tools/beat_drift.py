# python beat_drift.py <song.f32> <bpm> <first beat s> <length s>: does the song drift from an even count? One line per quarter of the song.
import sys, numpy as np
BPM, T0, LEN = map(float, sys.argv[2:5])
x=np.fromfile(sys.argv[1],'<f4'); sr=22050; hop=110; n=1024
f=np.lib.stride_tricks.sliding_window_view(x,n)[::hop]*np.hanning(n)
S=np.log1p(50*np.abs(np.fft.rfft(f,axis=1))); o=np.maximum(np.diff(S,axis=0),0).sum(1)
t=(np.arange(len(o))+1)*hop/sr+n/2/sr
o=o-np.convolve(o,np.ones(100)/100,'same'); o=np.maximum(o,0)
def score(bpm,ph,a,b):
    g=np.arange(ph,t[-1],60/bpm); g=g[(g>=a)&(g<b)]
    return np.mean([o[(t>q-.02)&(t<q+.02)].max(initial=0) for q in g])
best=max(((score(b,p,0,LEN),b,p) for b in np.arange(BPM-5,BPM+5,.1) for p in np.arange(0,60/b,.01)))
print('best fit whole song: %.1f bpm, first beat %.2f s'%best[1:])
T=60/BPM
for a,b in [(LEN*i/4,LEN*(i+1)/4) for i in range(4)]:
    d=np.arange(-T/2,T/2,.005); s=[score(BPM,T0+(q%T),a,b) for q in d]; k=int(np.argmax(s))
    print('%5.1f-%5.1f s: strongest offset from the film beat %+.0f ms (score %.0f, median %.0f, on the film beat %.0f)'%(a,b,d[k]*1000,s[k],np.median(s),score(BPM,T0,a,b)))
