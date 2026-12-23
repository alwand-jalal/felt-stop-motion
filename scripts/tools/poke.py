# blender -b --factory-startup --python poke.py -- <scene letters> [every n frames]
# what sits inside a sleeve that should not (pouches, buckles, buttons)?
import sys, os, bpy, numpy as np
sys.path.insert(0, os.getcwd())
import film as F, film2 as K, handmade as H
from current import Q
H.install(); a = sys.argv[sys.argv.index('--') + 1:]; step = int(a[1]) if len(a) > 1 else 6
for nm in a[0]:
    H.people.clear(); F.reset(); f, _ = Q.SCENE[nm](); F.camera(**Q.CAMS[nm]); p0, p1 = Q.SPAN[nm]
    H.now['t0'] = p0 / 24; H.study(f, p0 / 24, p1 / 24); H.wool.clear(); bad = {}
    for fr in range(p0 + 2, p1, step):
        H.photograph(f, fr); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
        for q in H.people.values():
            inv = np.array(q.root.matrix_world.inverted())
            for ob in bpy.data.objects:
                if ob.type != 'MESH' or ob.hide_render or not any(w in ob.name.lower() for w in ('pouch', 'cart', 'flap', 'butt', 'buck', 'stud', 'poc', 'clasp', 'knot', 'tass', 'strap', 'belt', 'pch')): continue
                p = ob
                while p and p is not q.root: p = p.parent
                if p is None: continue
                me = ob.evaluated_get(dg).data; V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3)[::3]
                M = inv @ np.array(ob.matrix_world); V = V @ M[:3, :3].T + M[:3, 3]
                for sd in 'LR':
                    P = getattr(q, 'arm_path', {}).get(sd)
                    if P is None: continue
                    P = np.asarray(P)[14:-3]; d = np.linalg.norm(V[:, None] - P[None], axis=2).min(1)
                    n = int((d < .062).sum())
                    if n > 2: bad.setdefault((q.name, sd, ob.name), []).append((fr, n, round(float(d.min()), 3)))
    print('POKE', nm, 'clean' if not bad else '')
    for k, v in bad.items(): print('POKE   ', nm, *k, f'{len(v)} pictures {v[0][0]}-{v[-1][0]} deepest {min(x[2] for x in v)}')
