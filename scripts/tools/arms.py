"""Strict arm check. blender -b -t 2 --factory-startup --python arms.py -- SCENES step out.json   (run inside the folder with the film's .py files)
open  = angle in the elbow (180 straight; under 70 is a sharp fold)      wrist = bend of the hand against the forearm (over 40 is too much)
side  = elbow left/right: 1 under its own shoulder, 0 middle of the chest (under .6 is wrong)
cam   = how much the upper arm or the forearm points at the camera (over .85 it looks cut off)"""
import sys, os, json, bpy, numpy as np
sys.path.insert(0, os.getcwd())
import film as F, film2 as K, handmade as H
from current import Q
a = sys.argv[sys.argv.index('--') + 1:]
H.install(); out = {}; un = lambda v: v / (np.linalg.norm(v) + 1e-9)
for nm in a[0]:
    H.people.clear(); F.reset(); f, _ = Q.SCENE[nm](); F.camera(**Q.CAMS[nm]); p0, p1 = Q.SPAN[nm]
    H.now['t0'] = p0 / 24; H.study(f, p0 / 24, p1 / 24); H.wool.clear()
    for fr in range(p0, p1, 2 * int(a[1])):
        H.photograph(f, fr); bpy.context.view_layer.update(); cam = bpy.context.scene.camera
        for q in H.people.values():
            W = np.array(q.root.matrix_world)
            C = np.linalg.inv(W) @ np.append(np.array(cam.matrix_world.translation), 1)
            for sd, od in ('LR', 'RL'):
                sh, el, wr = (np.array(v, float) for v in q.bones[sd]); o = np.array(q.bones[od][0], float)
                M = np.array(q.hand[sd].ob.matrix_world); d = un(W[:3, :3] @ (wr - el)); hz = -un(M[:3, 2])
                ax = un(sh - o); h = np.linalg.norm(sh - o) / 2; v = un(C[:3] - el)
                # is the elbow in the picture?
                from bpy_extras.object_utils import world_to_camera_view as wc
                from mathutils import Vector
                p = wc(bpy.context.scene, cam, Vector((W @ np.append(el, 1))[:3]))
                r = dict(open=round(float(np.degrees(np.arccos(np.clip(un(sh - el) @ un(wr - el), -1, 1))))), wrist=round(float(np.degrees(np.arccos(np.clip(d @ hz, -1, 1))))),
                         side=round(float((el - (sh + o) / 2) @ ax / h), 2), cam=round(float(max(un(el - sh) @ v, un(wr - el) @ v, un(el - wr) @ v)), 2), seen=bool(-.02 < p.x < 1.02 and -.02 < p.y < 1.02))
                out.setdefault(f'{nm} {q.name} {sd}', []).append((fr, r))
json.dump(out, open(a[2], 'w'))
