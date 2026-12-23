"""Does a pole, rod or staff really run through the fists? Prints how far each fist's grip centre is from the middle of the bar.
blender -b --factory-startup --python pole_gap.py -- <scene> <puppet> <bar object name ending, e.g. _pole> <grip radius> f1,f2,...
Good: a gap under .003. A bar must be placed FROM the finished hand matrices, not beside them (see references/hands.md)."""
import sys, os, bpy, numpy as np
sys.path.insert(0, os.getcwd())
import film as F, film2 as K, handmade as H
from current import Q
from mathutils import Vector
nm, who, bar, r, frs = sys.argv[sys.argv.index('--') + 1:][:5]; r = float(r)
H.install(); F.reset(); f, _ = Q.SCENE[nm](); F.camera(**Q.CAMS[nm]); p0, p1 = Q.SPAN[nm]; H.now['t0'] = p0 / 24; H.study(f, p0 / 24, p1 / 24); H.wool.clear()
for fr in map(int, frs.split(',')):
    H.photograph(f, fr); bpy.context.view_layer.update(); q = next(x for x in H.people.values() if x.name.startswith(who))
    p = next(o for o in bpy.data.objects if o.name.endswith(bar)); M = np.array(p.matrix_world); ax = M[:3, 2] / np.linalg.norm(M[:3, 2]); o = M[:3, 3]
    for sd in 'RL':
        h = q.hand[sd]; c = np.array(h.ob.matrix_world @ Vector(h.contact(shape='grip', r=r))); d = c - o
        print('POLE', fr, sd, 'gap %.4f' % np.linalg.norm(d - ax * (d @ ax)), 'height %.2f' % (d @ ax), 'arm short by', round(q.short[sd], 3))
