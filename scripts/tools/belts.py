# blender -b --factory-startup --python belts.py -- <scene letters> <out.json>
# numbers for the hanging belt ends in every picture: which part lies inside or under the trousers, and where it is on the screen
import sys, os, json, bpy, time, numpy as np
sys.path.insert(0, os.getcwd())
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import film2 as K, film as F, squirrel as S, handmade as H
from current import Q
S.fur = lambda ob, *a, **k: S.empty(ob.name + '_nofur', ob)
S.Loft.fuzz = S.Loft.fuzz_update = lambda *a, **k: None
H.install()
from bpy_extras.object_utils import world_to_camera_view as see
nrm = S.nrm
def tree(g, closed):
    nv, nu = g.shape[:2]; i = np.arange(nv * nu).reshape(nv, nu); j = np.roll(i, -1, 1) if closed else i[:, 1:]
    if not closed: i = i[:, :-1]
    f = np.stack([i[:-1], j[:-1], j[1:], i[1:]], -1).reshape(-1, 4)
    return BVHTree.FromPolygons([tuple(p) for p in g.reshape(-1, 3)], [tuple(x) for x in f])
args = sys.argv[sys.argv.index('--') + 1:]
step = int(args[2]) if len(args) > 2 else 2
out = {}
for nm in args[0]:
    t0 = time.time(); H.held.clear(), H.wool.clear(), H.lamps.clear(), H.people.clear(); F.reset(); f, _ = Q.SCENE[nm](); F.camera(**Q.CAMS[nm]); p0, p1 = Q.SPAN[nm]
    H.now['t0'] = p0 / 24; H.study(f, p0 / 24, p1 / 24)
    sc = bpy.context.scene; sc.render.resolution_x, sc.render.resolution_y = 1608, 1078
    for fr in range(p0, p1, 2):
        H.photograph(f, fr); bpy.context.scene.frame_set(fr + 1); bpy.context.view_layer.update()
        cam = sc.camera; C = np.array(cam.matrix_world.translation)
        for q in H.people.values():
            legs = [tree(q.leg[s].grid, True) for s in 'LR'] + [tree(q.pelvis.grid, True)]
            M = np.array(q.root.matrix_world); Mi = np.linalg.inv(M); c = Mi[:3, :3] @ C + Mi[:3, 3]
            tot = cov = hid = 0; deep = 0.; P = []
            for e, (lf, fringe) in enumerate(q.kends):
                g = lf.grid.reshape(-1, 3); P.append(g)
                n = -np.array(q.knot.matrix_local.to_3x3())[:, 1]; n = nrm(np.array([n[0], n[1], 0.]))
                for p in g[::2]:
                    tot += 1; pv = Vector(p)
                    if any(T.ray_cast(pv + Vector(n) * .001, Vector(n), .6)[0] is not None for T in legs): cov += 1
                    d = Vector(c - p); l = d.length
                    if any(T.ray_cast(pv + d / l * .002, d / l, l)[0] is not None for T in legs): hid += 1
                    for T in legs:
                        r = T.find_nearest(pv)
                        if r[0] is not None: deep = max(deep, float((r[0] - pv) @ r[1]) if (r[0] - pv).length < .12 else 0.)
                P.append(np.concatenate([x[0].lf.grid.reshape(-1, 3) for x in fringe]))
            P = np.concatenate(P + [np.array(q.knot.matrix_local.translation)[None]]); W = P @ M[:3, :3].T + M[:3, 3]
            s = np.array([see(sc, cam, Vector(w)) for w in W[::7]])
            out.setdefault(fr, []).append(dict(who=q.name, shot=nm, covered=round(cov / tot, 2), hidden=round(hid / tot, 2), deep=round(deep, 3), box=[round(float(x), 3) for x in (s[:, 0].min(), 1 - s[:, 1].max(), s[:, 0].max(), 1 - s[:, 1].min())], front=bool(s[:, 2].min() > 0)))
    print('BELT', nm, '%.0fs' % (time.time() - t0), flush=True)
json.dump(out, open(args[1], 'w'))
