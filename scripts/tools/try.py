"""Several versions of ONE pose with full fur, cut out round the part in question, so the best one can be chosen by eye.
blender -b --factory-startup --python try.py -- <scene> <frame> <x0,x1,y0,y1> <out folder>        (box 0 to 1, y from the bottom)
variants.py says how many (N = 4). The scene reads VAR (0, 1, 2, ...) and changes its numbers with it, e.g.
    bend = [(.6, -.7, .4), (.5, -.8, .3), (.4, -.9, .2), (.3, -.9, .1)][globals().get('VAR', 0)]"""
import sys, os, bpy, time
sys.path.insert(0, os.getcwd())
import film as F, film2 as K, handmade as H
from current import Q
a = sys.argv[sys.argv.index('--') + 1:]
nm, fr, box, out = a[0], int(a[1]), [float(v) for v in a[2].split(',')], a[3]
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'variants.py')).read()
H.install(); os.makedirs(out, exist_ok=True)
F.reset(); sc = F.sc
Q.VAR = 0; exec(src)
f, _ = Q.SCENE[nm](); F.camera(**Q.CAMS[nm])
p0, p1 = Q.SPAN[nm]; H.now['t0'] = p0 / 24; H.study(f, p0 / 24, p1 / 24)
r = sc.render; r.resolution_x, r.resolution_y, r.resolution_percentage = 1608, 1078, int(os.environ.get('PC', 55))
r.use_border = r.use_crop_to_border = True
r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = box
sc.cycles.samples = 14; sc.cycles.adaptive_threshold = .04
for v in range(N):
    Q.VAR = v; H.held.clear()
    H.photograph(f, fr); sc.frame_set(fr + 1)
    r.filepath = f'{out}/v{v}00.png'; t = time.time(); bpy.ops.render.render(write_still=True); print('VAR', v, round(time.time() - t, 1), flush=True)
