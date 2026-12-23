# blender -b --factory-startup --python bones.py -- <scene letters> <puppets, or , for all> <out.json>      then: python3 bones_sum.py out.json
# every picture: how long each arm is drawn compared with the puppet's real arm, how far the wrist is bent, and where the hand is in the picture
import sys, os, bpy, json, time, numpy as np
sys.path.insert(0, os.getcwd())
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view as wc
import film as F, film2 as K, handmade as H
from current import Q
H.install(); a = sys.argv[sys.argv.index('--') + 1:]; who = [w for w in a[1].split(',') if w] or ['']; out = {}            # a comma alone = everybody
for nm in a[0]:
    H.people.clear(); F.reset(); f, _ = Q.SCENE[nm](); F.camera(**Q.CAMS[nm]); p0, p1 = Q.SPAN[nm]
    H.now['t0'] = p0 / 24; H.study(f, p0 / 24, p1 / 24); H.wool.clear()
    bpy.context.scene.render.resolution_x, bpy.context.scene.render.resolution_y = 1608, 1078
    for fr in range(p0, p1, 2):
        H.photograph(f, fr); bpy.context.scene.frame_set(fr); bpy.context.view_layer.update()
        for q in H.people.values():
            if q.name not in who and not any(q.name.startswith(w) for w in who): continue
            for sd in 'LR':
                sh, el, wr = q.bones[sd]; up, fo = np.linalg.norm(el - sh), np.linalg.norm(wr - el)
                M = np.array(q.hand[sd].ob.matrix_world); R = np.array(q.root.matrix_world); d = R[:3, :3] @ (wr - el); d /= np.linalg.norm(d); hz = -M[:3, 2] / np.linalg.norm(M[:3, 2])
                P = [wc(bpy.context.scene, bpy.context.scene.camera, Vector(M[:3, 3] + M[:3, :3] @ np.array(p))) for p in ((0, 0, 0), (0, -.03, -.14))]
                o_ = q.bones['R' if sd == 'L' else 'L'][0]; m_ = (sh + o_) / 2; h_ = np.linalg.norm(sh - o_) / 2; ax_ = (sh - o_) / (2 * h_)
                out[f'{nm} {fr} {q.name} {sd}'] = dict(ex=round(float((el - m_) @ ax_ / h_), 2), hx=round(float((wr - m_) @ ax_ / h_), 2),short=round(q.short[sd], 3), up=round(up / q.L_ARM, 2), fore=round(fo / q.L_FORE, 2), arm=round((up + fo) / (q.L_ARM + q.L_FORE), 2), wrist=round(float(np.degrees(np.arccos(np.clip(d @ hz, -1, 1))))), px=[round(P[0].x, 3), round(1 - P[0].y, 3), round(P[1].x, 3), round(1 - P[1].y, 3)], size=round(float(np.linalg.norm(M[:3, 0])), 2))
json.dump(out, open(a[2], 'w')); print('BONES', a[0], len(out))
