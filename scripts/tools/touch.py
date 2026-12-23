# blender -b --factory-startup --python touch.py -- <scene letters>        BREAK=1 puts old mistakes back on purpose: the check must then complain, or it is blind
# every picture of the film, numbers only: rifle through head / coat / trousers, sleeve inside the coat, hand inside coat or head
import sys, os, bpy, time, numpy as np
sys.path.insert(0, os.getcwd())
from mathutils import Vector
from mathutils.bvhtree import BVHTree
import film as F, film2 as K, handmade as H
from current import Q
H.install()
W = lambda o: np.array(o.matrix_world)
def tree(o):
    me = o.data; n = len(me.vertices); v = np.empty(n * 3, 'f'); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
    M = W(o); v = v @ M[:3, :3].T + M[:3, 3]
    return BVHTree.FromPolygons([tuple(p) for p in v], [tuple(p.vertices) for p in me.polygons])
def hits(T, pts):
    n = 0; L = 0.
    for a, b in zip(pts[:-1], pts[1:]):
        a, b = Vector(a), Vector(b); d = b - a; l = d.length
        if l < 1e-6: continue
        h = T.ray_cast(a, d / l, l)
        if h[0] is not None: n += 1
    return n
def sunk(T, p, r):
    c = T.find_nearest(Vector(p))
    return 0. if c[0] is None else r + float((c[0] - Vector(p)) @ c[1])          # how deep the skin of a tube of radius r is in the cloth
def inside(T, p):
    c = T.find_nearest(Vector(p))
    return 0. if c[0] is None else max(0., float((c[0] - Vector(p)) @ c[1]))
for nm in sys.argv[sys.argv.index('--') + 1]:
    t0 = time.time(); H.people.clear(); seen = 0; F.reset(); f, _ = Q.SCENE[nm](); F.camera(**Q.CAMS[nm]); p0, p1 = Q.SPAN[nm]
    H.now['t0'] = p0 / 24; H.study(f, p0 / 24, p1 / 24); bad = {}; H.wool.clear()
    HEAD = '_skull'
    for fr in range(p0, p1, 4):
        if os.environ.get('BREAK'): K.S.VP[0], K.S.VP[1], K.S.VP[3], K.S.VP[9] = -1., 1., -.3, .5          # elbows forward and in, sleeves not kept out of the coat
        H.photograph(f, fr)
        if os.environ.get('BREAK'):
            bpy.context.view_layer.update()
            for q in H.people.values(): q.gun.matrix_local = __import__('mathutils').Matrix.Translation(-q.gun.matrix_local.translation * .9 + __import__('mathutils').Vector((0, 0, .9 * q.gun.matrix_local.translation.z))) @ q.gun.matrix_local
        bpy.context.view_layer.update()
        for q in H.people.values():
            if len(q.arm_path) < 2: continue
            seen += 1
            coat, legs = tree(q.jacket.ob), [tree(q.leg[s].ob) for s in 'LR']
            hd = tree(bpy.data.objects[q.name + HEAD])
            def note(k, v):
                b = bad.setdefault((q.name, k), []); b.append((fr, v))
            R = W(q.root)
            if q.gun.location.z > -5:
                G = W(q.gun); line = lambda a, b, z: np.array([[x, 0, z] for x in np.linspace(a, b, 40)]) @ G[:3, :3].T + G[:3, 3]
                l1, l2 = line(-.50, 0, -.05), line(0, 1.12, .02)
                g = np.concatenate([l1, l2])
                for k, T in (('rifle/head', hd), ('rifle/coat', coat), ('rifle/leg', legs[0]), ('rifle/leg', legs[1])):
                    if T is not None and hits(T, g): note(k, 1)
            for sd in 'LR':
                if q.short.get(sd, 0) > .012: note('hand ' + sd + ' falls short', round(q.short[sd], 3))
                p = q.arm_path[sd] @ R[:3, :3].T + R[:3, 3]; n = len(p)
                rr = .066 * q.B['scale']; D = [sunk(coat, x, rr) / rr for x in p[int(.40 * n):int(.97 * n):3]]; d = max(D)
                if d > .55: note('arm ' + sd + ' in coat', (round(d, 2), 'at %.2f' % (.40 + .57 * int(np.argmax(D)) / len(D)), 'wrist %.2f' % D[-1]))
                h = W(q.hand[sd].ob); k = np.array([[0, 0, -.03], [0, -.02, -.07]]) @ h[:3, :3].T + h[:3, 3]
                for key, T in (('coat', coat), ('head', hd)):
                    if T is None: continue
                    d = max(inside(T, x) for x in k)
                    if d > .02: note('hand ' + sd + ' in ' + key, round(d, 3))
    print('TOUCH', nm, '%.0fs' % (time.time() - t0), '%d puppets looked at,' % seen, 'clean' if not bad else '', flush=True)
    for (who, k), v in sorted(bad.items()):
        print('   ', nm, who, k, 'in %d of %d pictures, frames %d-%d, worst %s' % (len(v), len(range(p0, p1, 4)), v[0][0], v[-1][0], max(x[1] for x in v)), flush=True)
