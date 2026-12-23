# blender -b --factory-startup --python jump.py -- <scene letters>      knot step over .03 or ends over .06 is a visible jump
# how far the knot and the belt ends move between two pictures, next to how far the trousers in front of the knot move
import sys, os, bpy, numpy as np
sys.path.insert(0, os.getcwd())
import film2 as K, film as F, squirrel as S, handmade as H
from current import Q
S.fur = lambda ob, *a, **k: S.empty(ob.name + '_nofur', ob)
S.Loft.fuzz = S.Loft.fuzz_update = lambda *a, **k: None
H.install()
for nm in sys.argv[sys.argv.index('--') + 1]:
    H.held.clear(), H.wool.clear(), H.lamps.clear(), H.people.clear(); F.reset(); f, _ = Q.SCENE[nm](); p0, p1 = Q.SPAN[nm]; H.now['t0'] = p0 / 24; H.study(f, p0 / 24, p1 / 24); old = {}; R = {}
    for fr in range(p0, p1, 2):
        H.photograph(f, fr); bpy.context.view_layer.update()
        for q in H.people.values():
            sa = np.concatenate([lf.grid[:, ::6].reshape(-1, 3) for lf, *_ in q.sash]); kn = np.array(q.knot.matrix_local.translation); gap = np.min(np.linalg.norm(sa - kn, axis=1)); T = np.concatenate([lf.grid.reshape(-1, 3) for lf, _ in q.kends]); G = np.concatenate([q.leg[s].grid.reshape(-1, 3) for s in 'LR']); sm = sa.mean(0)
            cur = (kn - sm, T - sm, G - sm)
            if q.name in old:
                a = old[q.name]; near = np.linalg.norm(G - T.mean(0), axis=1) < .16
                R.setdefault(q.name, []).append((fr, np.linalg.norm(cur[0] - a[0]), np.linalg.norm(cur[1] - a[1], axis=1).max(), np.linalg.norm(cur[2] - a[2], axis=1)[near].max(initial=0), gap))
            old[q.name] = cur
    for w, r in R.items():
        r = np.array(r); i = np.argsort(-r[:, 2])[:2]
        print('JUMP', nm, w.ljust(7), 'knot step avg %.3f max %.3f | ends avg %.3f max %.3f (pictures %s) | trousers there max %.3f | knot to belt %.3f-%.3f' % (r[:, 1].mean(), r[:, 1].max(), r[:, 2].mean(), r[:, 2].max(), ','.join('%d' % x for x in r[i, 0]), r[:, 3].max(), r[:, 4].min(), r[:, 4].max()), flush=True)
