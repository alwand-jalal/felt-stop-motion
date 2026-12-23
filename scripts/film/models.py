"""Model sheets of the cast, for approval before anything goes into the film."""
import bpy, sys, os, time, math
os.environ.setdefault('CYCLES_CONCURRENT_STATES_FACTOR', '0.08')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from mathutils import Vector, Matrix, Euler
import squirrel as S
import numpy as np

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
p = bpy.context.preferences.addons['cycles'].preferences
p.compute_device_type = 'METAL'
p.get_devices()
for d in p.devices:
    d.use = d.type == 'METAL'
sc.render.engine = 'CYCLES'
sc.cycles.device = 'GPU'
sc.cycles.samples = 48
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 1200, 805
sc.view_settings.view_transform = 'AgX'
w = bpy.data.worlds.new('w')
sc.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (.32, .38, .46, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = .35


def area(loc, tgt, size, power, col):
    l = bpy.data.lights.new('a', 'AREA')
    l.size = size
    l.energy = power
    l.color = col
    o = bpy.data.objects.new('a', l)
    sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()


area((-2.6, -3.2, 3.6), (0, 0, 1.2), 1.6, 235, (1, .80, .58))
area((3.5, -1.5, 2.2), (0, 0, 1.2), 2.5, 34, (.80, .86, 1))
area((1.5, 3.5, 3.2), (0, 0, 1.3), 1.5, 48, (1, .90, .78))
bpy.ops.mesh.primitive_plane_add(size=30)
bpy.context.object.data.materials.append(S.mat_simple('gr', (.10, .10, .05), .95, bump=1, scale=8))
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 9, 5), rotation=(math.pi / 2, 0, 0))
bpy.context.object.data.materials.append(S.mat_simple('bk', (.20, .215, .235), 1))


CAST = {
    'normal': dict(wool='red', shape='normal', coat=(.19, .16, .07), seed=1),
    'fat': dict(wool='ginger', shape='fat', coat=(.075, .095, .13), stripe=(.20, .22, .25), seed=2, stache=(.030, .017, .011),
                sash=('stripe', (.50, .43, .30), (.24, .035, .025)), scarf=('stripe', (.54, .50, .42), (.035, .032, .03))),
    'skinny': dict(wool='deep', shape='skinny', coat=(.045, .105, .062), seed=3, scarf=('jamana', (.56, .50, .44), (.34, .030, .022)),
                   sash=('stripe', (.36, .13, .02), (.10, .05, .03))),
    'small': dict(wool='red', shape='small', coat=(.27, .155, .075), stripe=(.48, .36, .22), seed=4, tilt=(.24, .16, 0),
                  sash=('flower', (.030, .055, .13), (.50, .40, .22))),
    'old': dict(wool='grey', shape='old', coat=(.23, .175, .105), seed=5, stache=(.66, .61, .53), brow=True,
                sash=('stripe', (.10, .12, .055), (.36, .33, .18))),
    'chip': dict(wool='chip', shape='chip', coat=(.13, .060, .036), stripe=(.26, .16, .10), seed=6,
                 sash=('stripe', (.05, .10, .13), (.50, .45, .33)), scarf=('jamana', (.56, .52, .44), (.030, .027, .025))),
}


def shoot(name, loc, tgt, lens, fstop=.5, res=(1200, 805), spp=48):
    cam.location = loc
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = (Vector(tgt) - Vector(loc)).length - .22
    cam.data.dof.aperture_fstop = fstop
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.cycles.samples = int(spp * float(os.environ.get('SPPX', 1)))
    sc.cycles.use_denoising = os.environ.get('DN', '1') == '1'
    sc.cycles.denoising_prefilter = 'ACCURATE'
    sc.cycles.use_adaptive_sampling = False
    sc.render.filepath = os.path.join(HERE, 'models', name + '.png')
    t = time.time()
    bpy.ops.render.render(write_still=True)
    print('RENDER', name, round(time.time() - t, 1), flush=True)


cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
sc.collection.objects.link(cam)
sc.camera = cam
os.makedirs(os.path.join(HERE, 'models'), exist_ok=True)
args = sys.argv[sys.argv.index('--') + 1:]
if args[0] == 'one':                       # one puppet: models.py -- one <who> <views...>
    t = time.time()
    q = S.Squirrel(args[1], **CAST[args[1]])
    k = q.B['scale']
    q.pose(head=(.10, 0, .0), hands={sd: Matrix.Translation((sg * .20, -.30, .62 + .30 * q.TL)) @ Euler((1.15, 0, -sg * .5)).to_matrix().to_4x4() for sd, sg in (('L', 1), ('R', -1))})
    print('BUILD', round(time.time() - t, 1))
    top = (q.HIP + q.TL + .10) * k
    for v in args[2:]:
        yaw = dict(front=.0, quarter=.75, side=1.45, back=2.7, face=.0, face34=.72, facing=1.45)[v]
        q.root.rotation_euler = (0, 0, yaw)
        if v.startswith('fac'):
            shoot(f'{args[1]}_{v}', (0, -4.0, top + .12), (0, -.05, top + .02), 105 / k ** .5, .45)
        else:
            shoot(f'{args[1]}_{v}', (0, -5.6, top * .62), (0, 0, top * .60), 62, 1.2)


def port(q, h=.52, gap=.085, x=-.15, aim=(.82, -.10, .50), size=1.):
    """Rifle held across the chest at height h of the body."""
    B = q.B
    y = -(np.interp(h, S.PROF, B['ry']) + B['belly'] * math.exp(-((h - .30) / .26) ** 2) + gap)
    return S.gun_matrix((x, y, q.HIP - .06 + h * q.TL), aim, scale=size)


def characters(names, gun=None):
    """Each one holds the rifle the way that suits him."""
    import rifle as R
    out = []
    for nme in names:
        q = S.Squirrel(nme, **CAST[nme])
        rf = R.build_rifle('rf_' + nme)
        R.cock(rf, .15)
        kw = dict(gun_ob=rf, rifle=True, grips=((0, 0, -.012), (.40, 0, -.012)), tail=(0, .5))
        up = lambda x, y, k, a=(0, 0, 1): dict(gun=S.gun_matrix((x, y, .505 * k), a, (-.6, -1, 0), scale=k))       # butt on the ground
        if nme == 'fat':
            kw.update(gun=port(q, .60, .10, -.20, (.96, -.02, .20)), grips=((0, 0, -.012), (.42, 0, -.012)), head=(.02, .04, -.34), lean=-.12)
        elif nme == 'small':
            kw.update(up(-.27, -.36, 1.43, (-.06, .03, 1)), grips=((.10, 0, -.012), (.27, 0, -.012)), head=(-.24, -.05, -.62), lean=-.03)
        elif nme == 'old':
            kw.update(up(-.25, -.50, 1.0, (-.05, .10, 1)), grips=((.26, 0, -.012), (.42, 0, -.012)), head=(.04, 0, .50), lean=.10)
        elif nme == 'skinny':
            kw.update(gun=port(q, .42, .11, -.17, (.62, -.12, .78)), head=(.12, 0, .52))
        elif nme == 'chip':
            kw.update(gun=port(q, .60, .12, -.17, (.90, -.36, .10)), head=(.06, .04, .62), twist=.10)
        else:
            kw.update(gun=port(q), head=(.06, 0, -.52))
        out.append((q, kw))
    return out


if args[0] == 'cast':                      # everybody in one row
    names = args[2:] or ['old', 'normal', 'fat', 'small', 'skinny', 'chip']
    x, xs, qs = 0., [], characters(names)
    for i, (q, kw) in enumerate(qs):
        w = max(q.B['rx']) * q.B['scale'] + .26
        x += w if i else 0
        xs.append(x)
        q.pose(loc=(x, 0, 0), yaw=[.25, .25, .06, -.15, -.22, -.30][i % 6], **kw)
        x += w
    mid = (xs[0] + xs[-1]) / 2
    for o in list(sc.collection.objects):
        if o.type == 'LIGHT':
            o.location.x += mid
            o.data.energy *= 2.3
            o.data.size *= 1.6
    if args[1] == 'draft':
        shoot('cast', (mid, -10.6, 1.12), (mid, 0, .90), 58, 1.4, (1800, 760), 20)
    else:
        shoot('cast', (mid, -10.6, 1.12), (mid, 0, .90), 58, 1.8, (2200, 900), 48)

if args[0] == 'rifle':
    import rifle as R
    rf = R.build_rifle('rf')
    R.cock(rf, .6)
    rf.location = (-.31, 0, 1.0)
    shoot('rifle', (0, -3.4, 1.06), (0, 0, .985), 68, 2.2, (1800, 560), 64)
    shoot('rifle_lock', (.02, -1.5, 1.10), (-.16, 0, 1.0), 85, 1.5, (1200, 700), 64)

if args[0] == 'faces':                     # portraits, one after another
    for nme in args[1:]:
        q, kw = characters([nme])[0]
        kw['head'] = (.08, 0, 0)
        yaw = -.62 if nme in ('small', 'old') else .62
        q.pose(yaw=yaw, **kw)
        bpy.context.view_layer.update()
        c = q.head.matrix_world @ Vector((0, -.10, .03))
        k = q.B['scale'] * q.B['head']
        shoot(f'face_{nme}' + os.environ.get('TAG', ''), (c.x * .3, -4.2, c.z + .16), (c.x, c.y, c.z + .045 * k), 122 / k ** .9, .55, (900, 900), 64)
        for o in [q.root] + list(q.root.children_recursive):
            bpy.data.objects.remove(o)
if args[0] == 'turn':
    q, kw = characters(['normal'])[0]
    for v, yaw in (('front', 0.), ('side', 1.5), ('back', 2.75)):
        kw['head'] = (.06, 0, 0)
        q.pose(yaw=yaw, **kw)
        shoot('turn_' + v, (0, -6.0, 1.12), (0, 0, .92), 74, 1.4, (800, 1000), 48)

if args[0] == 'cheeks':                    # try cheek sizes on the regular one
    for i, v in enumerate(args[1:]):
        ck, jw, pf = map(float, v.split(','))
        S.SHAPE['normal'].update(cheek=ck, jowl=jw, puff=pf)
        q, kw = characters(['normal'])[0]
        for tag, yaw in (('q', .62), ('f', .0)):
            kw['head'] = (.08, 0, 0)
            q.pose(yaw=yaw, **kw)
            bpy.context.view_layer.update()
            c = q.head.matrix_world @ Vector((0, -.10, .03))
            shoot(f'ck_{i}{tag}', (c.x * .3, -4.2, c.z + .16), (c.x, c.y, c.z + .045), 122, .8, (640, 640), 40)
        for o in [q.root] + list(q.root.children_recursive):
            bpy.data.objects.remove(o)

if args[0] == 'regular':
    q, kw = characters(['normal'])[0]
    kw['head'] = (.08, 0, 0)
    for v, yaw in (('q', .62), ('front', 0.), ('side', 1.45)):
        q.pose(yaw=yaw, **kw)
        bpy.context.view_layer.update()
        c = q.head.matrix_world @ Vector((0, -.06, .03))
        shoot('reg_' + v, (c.x * .3, -4.2, c.z + .16), (c.x, c.y, c.z + .045), 116, .8, (900, 900), 56)
