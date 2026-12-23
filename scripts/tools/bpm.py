# python bpm.py song.wav (22050 Hz, one channel, 16 bit)      first guess of the tempo
import numpy as np,wave,sys
w=wave.open(sys.argv[-1]);x=np.frombuffer(w.readframes(w.getnframes()),np.int16)/32768.
H=256;N=1024
f=np.lib.stride_tricks.sliding_window_view(x,N)[::H]*np.hanning(N)
S=np.log1p(50*np.abs(np.fft.rfft(f,axis=1)));o=np.maximum(np.diff(S,axis=0),0).sum(1);o-=np.convolve(o,np.ones(40)/40,'same')
fr=22050/H
ac=np.correlate(o,o,'full')[len(o)-1:]
c=[(ac[int(round(fr*60/b))],b) for b in np.arange(60,220,.5)]
print([ (round(b,1),round(a/ac[0],3)) for a,b in sorted(c,reverse=True)[:12]])
best=[]
for b in np.arange(80,130,.1):
  p=fr*60/b
  for ph in np.arange(0,p,1.):
    i=np.arange(ph,len(o)-1,p).astype(int);best.append((o[i].mean(),round(b,2),round(ph/fr,3)))
print(sorted(best,reverse=True)[:8])
r=np.sqrt(np.convolve(x**2,np.ones(2205)/2205,'same'))[::11025];print('rms/0.5s',[round(float(v),2) for v in r])
