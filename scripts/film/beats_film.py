"""Does each action really land on its beat? Reads the poses themselves, not the pictures (no rendering).

blender -b --factory-startup --python beats_film.py
Tracks a point on whatever acts and finds the moment it stops hardest near the beat it belongs to.
"""
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, film as F, film2 as K, shots2 as Q, squirrel as S          # for a new film: import myshots as Q and write your own JOBS
S.fur = lambda ob, *a, **k: S.empty(ob.name + '_nofur', ob)
S.Loft.fuzz = S.Loft.fuzz_update = lambda *a, **k: None
for c in ('Loft', 'Cord'):                                    # cloth is not needed to know where a body is
    pass
H = K.HEARD
P = lambda n: (lambda: np.array(bpy.data.objects[n].matrix_world.translation))
def ypr(n, k):                                                # turning, in radians
    return lambda: np.array([bpy.data.objects[n].matrix_world.to_euler()[k], 0, 0])
def tip(n, v):
    from mathutils import Vector
    return lambda: np.array(bpy.data.objects[n].matrix_world @ Vector(v))
JOBS = dict(
    C=[('a foot comes down', 'normal_pawR', 7), ('a foot comes down', 'normal_pawL', 8)],
    D=[('hops on the sack', 'small', 9), ('turns round', tip('rf_small', (1.1, 0, 0)), 10), ('turban is pushed up', 'skinny_turban', 12)],
    E=[('left tip twirled', tip('fat_mo1', (.14, -.2, -.04)), 13), ('right tip twirled', tip('fat_mo-1', (-.14, -.2, -.04)), 14), ('walnut lands', 'nut', 15)],
    F=[('heads turn', ypr('small_head', 2), 18)],
    G=[('sugar one', 'Cube', 20), ('sugar two', 'Cube.001', 21), ('sugar three', 'Cube.002', 22)],
    I=[('rod down', 'rodE', 23), ('rod jams', 'rodE', 24), ('rifle turned over', tip('rf_normal', (-.5, 0, 0)), 25), ('looks up', ypr('normal_head', 0), 27)],
    J=[('big foot', 'fat_pawL', 28), ('big foot', 'fat_pawR', 29)],
    K=[('head snaps up', ypr('old_head', 0), 30)],
    L=[('they look at the flag', ypr('normal_head', 2), 32)],
    M=[('rifles up', 'rf_normal', 34), ('the little one flies', 'small', 35)],
    N=[('hand on the map', 'old_handL', 37), ('map is right way up', tip('map', (.4, 0, 0)), 38), ('they look at us', ypr('old_head', 2), 39)])
HOW = {('C', 7): 'ground', ('C', 8): 'ground', ('E', 15): 'ground', ('G', 20): 'ground', ('G', 21): 'ground', ('G', 22): 'ground',
       ('I', 25): 'arrive', ('I', 27): 'arrive', ('N', 37): 'arrive', ('N', 39): 'arrive', ('D', 12): 'arrive'}
only = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else ''.join(JOBS)
for nm in only:
    F.reset()
    f, _ = Q.SCENE[nm]()
    if nm == 'G':
        print('cubes', [o.name for o in bpy.data.objects if 'ube' in o.name], flush=True)
    for what, get, i in JOBS[nm]:
        get = P(get) if isinstance(get, str) else get
        b, dt = H[i], .010
        T = np.arange(b - .15, b + .15, dt)
        X = []
        for t in T:
            f(t)
            bpy.context.view_layer.update()
            X.append(get())
        X = np.array(X)
        assert np.isfinite(X).all(), 'broken position in %s' % nm
        how = HOW.get((nm, i), 'stop')
        if how == 'ground':                                   # first moment it is down (height, not sideways travel)
            z = X[:, 2]
            k = int(np.argmax(z <= z.min() + .03 * (z.max() - z.min())))
        elif how == 'arrive':                                 # eased moves: 95% of the way to where it is on the beat
            j = int(np.argmin(np.abs(T - b)))
            d = np.linalg.norm(X - X[j], axis=1)
            k = int(np.argmax(d[:j + 1] <= .05 * d[:j + 1].max()))
        else:
            v = np.linalg.norm(np.diff(X, axis=0), axis=1) / dt
            k = int(np.argmin(np.diff(v))) + 1                # hardest stop
        print('LAND %s  beat %d  %-24s %+4.0f ms' % (nm, i, what, 1000 * (T[k] - b)), flush=True)
