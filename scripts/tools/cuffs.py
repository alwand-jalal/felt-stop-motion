# blender -b --factory-startup --python cuffs.py -- <scene letters>        BREAK=1 opens the sleeves on purpose: the check must then complain
# the dark hole at the hand: does the end of every sleeve sit round its shirt cuff? side = how far it slipped off the wrist, wide = how much wider than the shirt cuff
import sys, os, bpy, time, numpy as np
sys.path.insert(0, os.getcwd())
import film as F, film2 as K, handmade as H
from current import Q
H.install()
def grid(ob, inv, n):
    v = np.empty(len(ob.data.vertices) * 3); ob.data.vertices.foreach_get('co', v); m = inv @ np.array(ob.matrix_world)
    return (v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]).reshape(-1, n, 3)
for nm in sys.argv[sys.argv.index('--') + 1]:
    t0 = time.time(); H.people.clear(); F.reset(); f, _ = Q.SCENE[nm](); F.camera(**Q.CAMS[nm]); p0, p1 = Q.SPAN[nm]
    H.now['t0'] = p0 / 24; H.study(f, p0 / 24, p1 / 24); H.wool.clear(); bad = {}; seen = 0
    for fr in range(p0, p1, 4):
        H.photograph(f, fr); bpy.context.view_layer.update()
        for q in H.people.values():
            inv = np.linalg.inv(np.array(q.root.matrix_world))
            for sd in q.bones:
                g, c = grid(q.slv[sd].ob, inv, 40)[-1], grid(q.cuff[sd].ob, inv, 30)
                if os.environ.get('BREAK'): g = g + .04 * (g[0] - g.mean(0)) / np.linalg.norm(g[0] - g.mean(0))
                ax = c[0].mean(0) - c[4].mean(0); ax /= np.linalg.norm(ax); off = g.mean(0) - q.bones[sd][2]; seen += 1
                side = np.linalg.norm(off - off @ ax * ax); wide = np.linalg.norm(g - g.mean(0), axis=1).mean() - np.linalg.norm(c[0] - c[0].mean(0), axis=1).mean()
                if side > .015 or wide > .006: bad.setdefault((q.name, sd), []).append((round(side, 3), round(wide, 3), fr))
    print(f'CUFFS {nm} {time.time() - t0:.0f}s {seen} sleeve ends looked at,', 'clean' if not bad else '')
    for (n, sd), v in bad.items(): print(f'    {nm} {n} {sd} open in {len(v)} pictures, worst: slipped {max(v)[0]}, wider {max(v)[1]}, picture {max(v)[2]}')
