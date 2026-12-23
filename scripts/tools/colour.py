"""Compare brightness and colour of the reference film with ours, in numbers. Grade until both rows agree.
<python with numpy> colour.py <reference.mp4> t1,t2,... <ours.mp4 or a picture folder> t1,t2,... (times, or picture numbers for a folder)"""
import subprocess, sys, os, numpy as np
def fr(src, t):
    a = ['ffmpeg', '-v', 'error'] + (['-i', '%s/f%04d.png' % (src, int(t))] if os.path.isdir(src) else ['-ss', str(t), '-i', src]) + ['-frames:v', '1', '-vf', 'scale=402:270', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    return np.frombuffer(subprocess.run(a, capture_output=True).stdout, np.uint8).reshape(270, 402, 3) / 255.
for src, ts in zip(sys.argv[1::2], sys.argv[2::2]):
    x = np.stack([fr(src, t) for t in ts.split(',')]); lum = x @ [.2126, .7152, .0722]
    print('%-24s mean %s  light p5 %.2f p50 %.2f p95 %.2f p99 %.2f  backdrop %s' % (os.path.basename(src)[:24], np.round(x.mean((0, 1, 2)), 2), *np.percentile(lum, [5, 50, 95, 99]), np.round(np.median(x[:, :60], (0, 1, 2)), 2)))
