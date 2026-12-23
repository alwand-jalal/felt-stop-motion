"""Which way should this elbow point? Tries 10 directions for one arm and prints what each does. Measure, do not guess.
blender -b --factory-startup --python elbow_try.py -- <scene>:<frame>:<puppet>:<L|R> ...        e.g.  A:24:normal:R
Direction: (outward, back, up). Outward is always plus here; in the scene write elbow={'L': V(+x,y,z)} or elbow={'R': V(-x,y,z)}.
open  angle in the elbow (75 to 160 is good)     wrist  bend (under 30 good, over 42 wrong)     side  1 under its own shoulder, under .6 in front of the chest
cam   how much the arm points at the camera (over .85 looks cut off)     fwd  elbow in front of the shoulder (over .3 is a chicken wing)     short  reach that is missing"""
import sys, os, bpy, numpy as np
sys.path.insert(0, os.getcwd())
import squirrel as S, film as F, film2 as K, handmade as H
from current import Q
H.install()
C = [None, (.75, .45, -.75), (1., .15, -.5), (.7, .1, -1.6), (.35, -.30, -1.6), (1., -.3, -.9), (1., -1., -.8), (.65, 1., .10), (1.4, .3, -.6), (.3, .8, -1.), (.55, .15, -1.)]
now, plain = {}, H.pose0
def pose0(q, **k):
    if now.get('c') and q.name == now['who']:
        c = now['c']; k['elbow'] = dict(k.get('elbow') or {}) | {now['sd']: S.V(c[0] * (1 if now['sd'] == 'L' else -1), c[1], c[2])}
    return plain(q, **k)
H.pose0 = pose0
u = lambda v: v / np.linalg.norm(v)
for item in sys.argv[sys.argv.index('--') + 1:]:
    nm, fr, who, sd = item.split(':'); fr = int(fr); H.people.clear(); F.reset(); f, _ = Q.SCENE[nm](); F.camera(**Q.CAMS[nm]); p0, p1 = Q.SPAN[nm]
    H.now['t0'] = p0 / 24; H.study(f, p0 / 24, p1 / 24)
    print(f'ELBOW {item}   (outward, back, up)     open  wrist   side    cam    fwd  short')
    for c in C:
        now.update(c=c, who=who, sd=sd); H.held.clear(); H.wool.clear(); H.photograph(f, fr); bpy.context.view_layer.update()
        q = H.people[who]; sh, el, wr = q.bones[sd]; o_ = q.bones['R' if sd == 'L' else 'L'][0]; ax = u(sh - o_); half = np.linalg.norm(sh - o_) / 2
        R = np.array(q.root.matrix_world); M = np.array(q.hand[sd].ob.matrix_world); cam = np.array(bpy.context.scene.camera.matrix_world)[:3, 3]
        w = lambda p: R[:3, :3] @ p + R[:3, 3]
        op = np.degrees(np.arccos(np.clip(u(sh - el) @ u(wr - el), -1, 1))); bend = np.degrees(np.arccos(np.clip(u(R[:3, :3] @ (wr - el)) @ -u(M[:3, 2]), -1, 1)))
        look = max(abs(u(w(a) - w(b)) @ u(cam - w(b))) for a, b in ((sh, el), (el, wr)))
        print('ELBOW  %-28s %5.0f  %5.0f  %5.2f  %5.2f  %5.2f  %5.3f' % (c or 'as the scene has it', op, bend, (el - (sh + o_) / 2) @ ax / half, look, -(el - sh)[1] / q.L_ARM, q.short[sd]))
