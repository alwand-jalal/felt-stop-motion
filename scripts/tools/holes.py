# blender -b --factory-startup --python holes.py -- <scene letters> <every n pictures | f1,f2>
# look through the camera at every wound belt: any bit of cloth with belt right above and right below it is a hole
import sys, os, json, bpy, time, numpy as np
sys.path.insert(0, os.getcwd())
from mathutils import Vector
import film2 as K, film as F, squirrel as S, handmade as H
from current import Q
S.fur = lambda ob, *a, **k: S.empty(ob.name + '_nofur', ob)
S.Loft.fuzz = S.Loft.fuzz_update = lambda *a, **k: None
H.install()
args = sys.argv[sys.argv.index('--') + 1:]
st = int(args[1]) if args[1].isdigit() else 0; only = [int(x) for x in args[1].split(',')] if not st else None
for nm in args[0]:
    t0 = time.time(); H.held.clear(), H.wool.clear(), H.lamps.clear(), H.people.clear(); F.reset(); f, _ = Q.SCENE[nm](); F.camera(**Q.CAMS[nm]); p0, p1 = Q.SPAN[nm]
    H.now['t0'] = p0 / 24; H.study(f, p0 / 24, p1 / 24); sc = bpy.context.scene; R = {}
    for o in bpy.data.objects:
        for m in o.modifiers:
            if m.type == 'SUBSURF': m.levels = min(m.render_levels, 1)
    for i, fr in enumerate(range(p0, p1, 2)):
        if (st and i % st) or (only and fr not in only): H.photograph(f, fr, dry=True); continue
        H.photograph(f, fr); sc.frame_set(fr + 1); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); cam = sc.camera
        fc = [cam.matrix_world @ v for v in cam.data.view_frame(scene=sc)]; o = cam.matrix_world.translation.copy(); tr, br, bl, tl = [np.array(v) for v in fc]; W, H_ = 1206, 808
        from bpy_extras.object_utils import world_to_camera_view as see
        for q in H.people.values():
            M = np.array(q.root.matrix_world); g = np.concatenate([lf.grid[::8, ::6].reshape(-1, 3) for lf, *_ in q.sash]) @ M[:3, :3].T + M[:3, 3]
            s = np.array([see(sc, cam, Vector(p)) for p in g]); x0, x1 = np.clip([s[:, 0].min(), s[:, 0].max()], 0, 1) * W; y0, y1 = np.clip([1 - s[:, 1].max(), 1 - s[:, 1].min()], 0, 1) * H_
            if x1 - x0 < 6 or y1 - y0 < 6 or s[:, 2].min() < 0: continue
            sx, sy = max(2., (x1 - x0) / 110), max(1.5, (y1 - y0) / 60); xs, ys = np.arange(x0, x1, sx), np.arange(y0 - 4, y1 + 4, sy); n = 0; who = {}; at = []
            for x in xs:
                col = []
                for y in ys:
                    p = tl + (tr - tl) * x / W + (bl - tl) * y / H_; ok, loc, _, _, ob, _ = sc.ray_cast(dg, o, (Vector(p) - o).normalized()); col.append((ob.name if ok else '', (loc - o).length if ok else 99))
                k = [q.name + '_sash' in c[0] for c in col]
                for j in range(1, len(col) - 1):
                    if k[j] or not col[j][0].startswith(q.name + '_') or any(t in col[j][0] for t in ('hand', 'slv', 'cuff', 'ps', 'ss', 'gun', 'kf', 'pouch', 'belt', 'strap', 'tail', '_kn', '_klink')): continue
                    a = [m for m in range(max(0, j - 7), j) if k[m]]; b = [m for m in range(j + 1, min(len(col), j + 8)) if k[m]]
                    if a and b and b[0] - a[-1] <= 9: n += 1; w = col[j][0].split('.')[0]; who[w] = who.get(w, 0) + 1; at.append((x / W, ys[j] / H_))
            if n: R.setdefault(q.name, []).append((fr, round(n * sx * sy), who, [round(float(v), 3) for v in np.median(np.array(at), 0)]))
    for w, r in R.items():
        r.sort(key=lambda a: -a[1]); print('HOLE', nm, w, len(r), 'pictures; biggest', *r[:3], flush=True)
    print('TIME', nm, '%.0fs' % (time.time() - t0), flush=True)
