"""Smoothness of single shots, straight from the pictures.   <blender python> smooth.py <folder> <scene letters | all>
Movement per twelfth of a second. A jerk is one step far bigger than BOTH its neighbours."""
import sys, json, subprocess, os
import numpy as np
src, shots = sys.argv[1], sys.argv[2]
if shots == 'all':
    shots = sorted(f[5:-5] for f in os.listdir(src) if f.startswith('plan_'))
for s in shots:
    plan = json.load(open(f'{src}/plan_{s}.json'))
    lst = ''.join(f"file '{os.path.abspath(src)}/f{k:04d}.png'\n" for k in plan)
    open(f'{src}/_l_{s}.txt', 'w').write(lst)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', f'{src}/_l_{s}.txt', '-vf', 'scale=268:180,format=gray', '-fps_mode', 'passthrough', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, 'u1').reshape(-1, 180, 268).astype(float)
    os.remove(f'{src}/_l_{s}.txt')
    assert len(v) == len(plan), (len(v), len(plan))
    a, b = plan[0], plan[-1] + 2
    pic = {k: i for i, k in enumerate(plan)}
    idx = []
    for k in range(a, b):
        idx.append(pic.get(k, idx[-1] if idx else 0))
    w = v[idx]
    m = np.abs(np.diff(w, axis=0)).mean((1, 2))
    p = m[0::2][:len(m) // 2] + m[1::2][:len(m) // 2]
    jerk = [(2 * i + a + 1, p[i] / max(p[i - 1], p[i + 1], .15 * p.mean())) for i in range(1, len(p) - 1)]
    j = sorted(jerk, key=lambda x: -x[1])[:2]
    print('%s  biggest %.1fx average  still %.0f%%  sharpest single steps: %s   | %s' % (s, p.max() / p.mean(), 100 * (p < .12 * p.mean()).mean(), ', '.join('f%d %.1fx' % x for x in j), ' '.join('%.0f' % (10 * z / p.mean()) for z in p)))
