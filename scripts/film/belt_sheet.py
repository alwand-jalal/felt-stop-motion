"""Hairless quick look at the clothes: blender -b --factory-startup --python belt_sheet.py -- <out.png prefix> [names]"""
import bpy, sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film2 as K, film as F, squirrel as S
import shots2 as Q
from mathutils import Vector
S.fur = lambda ob, *a, **k: S.empty(ob.name + '_nofur', ob)
S.Loft.fuzz = S.Loft.fuzz_update = lambda *a, **k: None
a = sys.argv[sys.argv.index('--') + 1:]
names = a[1].split(',') if len(a) > 1 else ['fat', 'normal', 'small', 'skinny', 'old', 'chip']
F.reset()
sc = F.sc
COL = (('skin', (.75, .16, .05)), ('ear', (.8, .4, .35)), ('eye', (.01,) * 3), ('scarf', (.8, .78, .7)), ('_coat', (.36, .42, .22)), ('_trou', (.24, .30, .15)), ('sash', (.75, .12, .08)), ('shirt', (.85, .82, .75)),
       ('leather', (.22, .09, .03)), ('canvas', (.62, .52, .30)), ('yarn', (.95, .92, .82)), ('trim', (.20, .13, .09)), ('bead', (.7, .7, .75)))
sc.render.engine = 'BLENDER_WORKBENCH'
sh = sc.display.shading
sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = 'STUDIO', 'MATERIAL', True, True
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type, cam.data.ortho_scale = 'ORTHO', 1.55
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 420, 420, 100
qs = {}
for n in names:
    q = K.puppet(n, .3)
    q.gun.location = (0, 0, -9)
    qs[n] = q
for m in bpy.data.materials:
    for tag, c in COL:
        if tag in m.name.lower():
            m.diffuse_color = (*c, 1)
for n, q in qs.items():
    for o in qs.values():
        o.root.location = (50, 0, 0)
    up = {s: Q.hand((g * .62, -.10, q.HIP + .55), (g, 0, 0), (0, 0, 1)) for s, g in (('L', 1), ('R', -1))}      # arms out of the way
    st = Q.sit(q)
    w, _ = Q.step(q, .30, .34, .09)
    for k, (yaw, kw) in enumerate(((0, {}), (1.1, {}), (-1.3, {}), (2.6, {}), (0, st), (.9, st), (1.1, w))):
        q.pose(yaw=yaw, hands=up, breath=.5, lean=.05 if k > 3 else 0., **kw)
        s, h = q.B['scale'], (.60 if k in (4, 5) else q.HIP + .16) * q.B['scale']
        cam.data.ortho_scale = 1.45 * s
        cam.location, cam.rotation_euler = (0, -6, h + .3), (math.pi / 2 - .05, 0, 0)
        sc.render.filepath = f'{a[0]}_{n}_{k}.png'
        bpy.ops.render.render(write_still=True)
print('DONE')
