"""Joins the pictures (each one held for two frames), adds a drum on the song's real beats, then measures the finished file.

<python with numpy> join.py <picture folder> <out.mp4> [silent]
silent: no sound track at all, for posting with the original song through the app's own "use audio".
Cuts and length come from the plan_*.json files make.py leaves beside the pictures.
"""
import json, os, re, subprocess, sys, tempfile, wave
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
src, out = sys.argv[1], sys.argv[2]
HEARD = json.load(open(HERE + '/beats.json'))['heard']
silent = 'silent' in sys.argv[3:]
plans = sorted(json.load(open(f'{src}/{f}')) for f in os.listdir(src) if f.startswith('plan_'))
plan = [x for p in plans for x in p]
F0, NF = plan[0], plan[-1] + 2 - plan[0]
HEARD = [b - F0 / 24 for b in HEARD if b >= F0 / 24]                       # a test that starts later in the song
plan = [x - F0 for x in plan]
CUTF = [p[0] - F0 for p in plans[1:]]
SR = 48000
dur = NF / 24


def drum():
    """Davul: a deep stroke on each beat, a light switch tap on the half beat."""
    x = np.zeros(int(dur * SR) + SR)
    r = np.random.default_rng(1)
    t = np.arange(int(.5 * SR)) / SR
    dum = (np.sin(2 * np.pi * (62 * t + 5.5 * (1 - np.exp(-t * 38)))) * np.exp(-t * 9) + .55 * np.sin(2 * np.pi * 124 * t) * np.exp(-t * 16)
           + .5 * r.normal(0, 1, len(t)) * np.exp(-t * 160))
    tek = np.convolve(r.normal(0, 1, len(t)), [1, -.92], 'same') * np.exp(-t * 95)
    beats = [b for b in HEARD if b < dur]
    for i, b in enumerate(beats):
        k = int(b * SR)
        x[k:k + len(t)] += dum * .80
        h = (b + (HEARD[i + 1] if i + 1 < len(HEARD) else b + .67)) / 2
        if h < dur:
            k = int(h * SR)
            x[k:k + len(t)] += tek * .16
    x = np.tanh(x[:int(dur * SR)] * .9)
    f = int(.03 * SR)
    x[-f:] *= np.linspace(1, 0, f)
    return x * .8


GRADE = ("curves=all='0/0 .10/.095 .18/.232 .28/.325 .55/.625 .75/.79 1/1',vignette=PI/14")      # measured against the reel: same mid grey, same smoky backdrop
with tempfile.TemporaryDirectory() as d:
    last = None
    for k in range(NF):
        if k in plan:
            last = os.path.abspath(f'{src}/f{k + F0:04d}.png')
            assert os.path.exists(last), 'missing picture %d' % (k + F0)
        os.symlink(last, f'{d}/f{k:05d}.png')
    w = wave.open(d + '/a.wav', 'wb')
    w.setparams((1, 2, SR, 0, 'NONE', ''))
    w.writeframes((drum() * 32000).astype('<i2').tobytes())
    w.close()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '24', '-i', d + '/f%05d.png', *([] if silent else ['-i', d + '/a.wav']), '-vf',
                    ('' if 'preview' in src else GRADE + ',') + 'scale=1608:1078:flags=lanczos,setsar=1,format=yuv420p', '-c:v', 'libx264', '-crf', '15', '-preset', 'slow',
                    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', *([] if silent else ['-c:a', 'aac', '-b:a', '192k']), '-movflags', '+faststart', out], check=True)

# ---- measure the finished file itself: when does the picture jump, when does the drum sound?
v = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', out, '-vf', 'scale=268:180,format=gray', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout, 'u1').reshape(-1, 180, 268).astype(float)
a = None if silent else np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', out, '-ac', '1', '-ar', '48000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout, '<f4')
m = np.r_[0, np.abs(np.diff(v, axis=0)).mean((1, 2))]
e = None if silent else np.convolve(np.abs(np.diff(a, prepend=0)), np.ones(96) / 96, 'same')
print('frames %d (%.2f s), %d pictures' % (len(v), len(v) / 24, len(plan)))
for b in HEARD:                                           # is the drum in the finished file where the song's beat is?
    if b < dur - .1 and not silent:
        w = slice(max(0, int((b - .06) * SR)), int((b + .08) * SR))
        ds = (w.start + np.argmax(e[w] > .35 * e[w].max())) / SR
        assert abs(ds - b) < .012, 'drum is off at %.3f' % b
print('no sound track' if silent else 'drum: every stroke within 12 ms of the song')
# smoothness: movement per twelfth of a second, away from the cut
p = m[1:-1:2] + m[2::2][:len(m[1:-1:2])]
ok = [i for i in range(len(p)) if not any(c - 2 <= 2 * i + 1 <= c for c in CUTF)]
q = p[ok]
print('smoothness: biggest step %.1f x average, frozen %.0f%% of the time, unevenness %.2f' % (q.max() / q.mean(), 100 * (q < .12 * q.mean()).mean(), np.abs(np.diff(q)).mean() / q.mean()))
print('steps:', ' '.join('%.0f' % (10 * z) for z in p))
