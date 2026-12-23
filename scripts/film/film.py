"""Peshmerga squirrels: 14 locked-camera stop-motion shots on the reel's cut points.

blender -b --factory-startup --python film.py -- <shot letters> [still|draft|final] [outdir] [pose]
Poses run at 12 per second ("on twos"); each PNG is one pose, held for 2 frames of the 24 fps film.
"""
import bpy, sys, os, time, math
# Cycles otherwise reserves 5 GB of path states and pushes a 16 GB Mac into swap (4x slower)
os.environ.setdefault('CYCLES_CONCURRENT_STATES_FACTOR', '0.14')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from mathutils import Matrix, Vector, Euler
import squirrel as S
from squirrel import V, nrm, wob, smooth, gun_matrix
import neon_assets as N

TAU = math.tau
CUTS = dict(A=(0, 32), B=(32, 49), C=(49, 70), D=(70, 101), E=(101, 134), F=(134, 158), G=(158, 183), H=(183, 189),
            I=(189, 225), J=(225, 236), K=(236, 250), L=(250, 266), M=(266, 285), N=(285, 321))
sc = bpy.context.scene


def beat(T):
    """Beat count at pose T (89.6 bpm, first beat at 0.07 s)."""
    return (T / 12 - .07) * 89.6 / 60


def key(t, *ks):
    """Smooth-eased keyframes: key(t, (t0, v0), (t1, v1), ...); values may be tuples."""
    if t <= ks[0][0]:
        return ks[0][1]
    for (a, x), (b, y) in zip(ks, ks[1:]):
        if t <= b:
            k = (t - a) / (b - a)
            k = k * k * k * (k * (6 * k - 15) + 10)
            if isinstance(x, tuple):
                return tuple(p + (q - p) * k for p, q in zip(x, y))
            return x + (y - x) * k
    return ks[-1][1]


def blink(t, *at):
    return max([0.] + [{-1: .45, 0: 1., 1: 1., 2: .4}.get(int(round(t - a)), 0.) for a in at])


# ------------------------------------------------------------------ scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    global sc
    sc = bpy.context.scene
    p = bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type = 'METAL'
    p.get_devices()
    for d in p.devices:
        d.use = d.type == 'METAL'
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'GPU'
    sc.cycles.use_denoising = True
    sc.cycles.denoising_use_gpu = True
    sc.cycles.denoising_prefilter = 'ACCURATE'
    sc.cycles.max_bounces = 5
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 2
    sc.cycles.transmission_bounces = 2
    sc.cycles.transparent_max_bounces = 12
    sc.cycles.volume_bounces = 0
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    sc.render.use_persistent_data = os.environ.get('PERSIST', '0') == '1'      # keeping it slows every later pose on 16 GB
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
    sc.view_settings.exposure = .38
    w = bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (.36, .43, .53, 1)
    bg.inputs[1].default_value = .22


def area(loc, tgt, size, power, col):
    l = bpy.data.lights.new('a', 'AREA')
    l.size = size
    l.energy = power
    l.color = col
    o = bpy.data.objects.new('a', l)
    sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o


def lights(k=1., side=-1):
    """Tabletop lighting: a warm softbox near the puppets, cool fill, separate cool light on the backdrop."""
    area((side * 2.9, -3.0, 3.7), (0, 0, 1.0), 1.5, 285 * k, (1, .84, .66))
    area((-side * 4.0, -2.0, 2.4), (0, 0, 1.1), 2.8, 60 * k, (.70, .82, 1))
    area((-side * 1.8, 3.6, 3.6), (0, 0, 1.3), 1.4, 120 * k, (.88, .94, 1))
    area((0, 4.5, 8.5), (0, 10, 2.5), 6, 1100 * k, (.72, .82, 1))


def camera(loc, tgt, lens, focus, fstop=.30):
    c = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    sc.collection.objects.link(c)
    sc.camera = c
    c.location = loc
    c.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    c.data.lens = lens
    c.data.dof.use_dof = True
    c.data.dof.focus_distance = (Vector(focus) - Vector(loc)).length
    c.data.dof.aperture_fstop = fstop * 2.15
    c.data.clip_end = 100
    return c


# -------------------------------------------------------------- limestone
def mat_rock():
    if 'rockm' in bpy.data.materials:
        return bpy.data.materials['rockm']
    m, nt, n, l, b = S._mat('rockm')
    tc = n.new('ShaderNodeTexCoord')
    oi = n.new('ShaderNodeObjectInfo')

    def noise(scale, detail=8, rough=.65):
        t = n.new('ShaderNodeTexNoise')
        t.noise_dimensions = '4D'
        t.inputs['Scale'].default_value = scale
        t.inputs['Detail'].default_value = detail
        t.inputs['Roughness'].default_value = rough
        k = n.new('ShaderNodeMath')
        k.operation = 'MULTIPLY'
        k.inputs[1].default_value = 40
        l.new(oi.outputs['Random'], k.inputs[0])
        l.new(k.outputs[0], t.inputs['W'])
        l.new(tc.outputs['Object'], t.inputs['Vector'])
        return t.outputs[0]

    def ramp(src, *stops):
        r = n.new('ShaderNodeValToRGB')
        e = r.color_ramp.elements
        while len(e) < len(stops):
            e.new(.5)
        for q, (p, c) in zip(e, stops):
            q.position = p
            q.color = (*c, 1)
        l.new(src, r.inputs[0])
        return r.outputs[0]

    def mix(f, a, b_):
        k = n.new('ShaderNodeMix')
        k.data_type = 'RGBA'
        l.new(f, k.inputs[0])
        l.new(a, k.inputs[6])
        k.inputs[7].default_value = (*b_, 1)
        return k.outputs[2]
    big, fine, spots = noise(2.2), noise(14, 10, .75), noise(5.5, 4, .5)
    c = ramp(big, (.30, (.085, .075, .062)), (.5, (.21, .19, .16)), (.72, (.36, .33, .28)))
    c = mix(ramp(fine, (.40, (.55,) * 3), (.62, (0,) * 3)), c, (.055, .048, .040))
    c = mix(ramp(spots, (.60, (0,) * 3), (.66, (.75,) * 3)), c, (.17, .16, .055))      # lichen
    # moss settles on upward faces
    ge = n.new('ShaderNodeNewGeometry')
    sx = n.new('ShaderNodeSeparateXYZ')
    l.new(ge.outputs['Normal'], sx.inputs[0])
    ad = n.new('ShaderNodeMath')
    ad.operation = 'MULTIPLY'
    l.new(sx.outputs[2], ad.inputs[0])
    l.new(spots, ad.inputs[1])
    c = mix(ramp(ad.outputs[0], (.46, (0,) * 3), (.56, (.8,) * 3)), c, (.055, .065, .016))
    l.new(c, b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .93
    b.inputs['Specular IOR Level'].default_value = .2
    bp = n.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = .8
    bp.inputs['Distance'].default_value = .03
    mx = n.new('ShaderNodeMath')
    mx.operation = 'ADD'
    l.new(big, mx.inputs[0])
    l.new(fine, mx.inputs[1])
    l.new(mx.outputs[0], bp.inputs['Height'])
    l.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m


def rock_mesh(seed, sub=5):
    """Broken limestone: soft-clipped convex block with chipped, eroded faces."""
    nm = f'rock{seed}_{sub}'
    if nm in bpy.data.meshes:
        return bpy.data.meshes[nm]
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=1)
    o = bpy.context.object
    me = o.data
    me.name = nm
    r = np.random.default_rng(seed)
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', co)
    d = nrm(co.reshape(-1, 3))
    nn = nrm(r.normal(size=(13, 3)))
    dd = r.uniform(.72, 1.0, 13)
    q = dd / np.maximum(d @ nn.T, .05)
    rad = -np.log(np.exp(-14 * q).sum(1) + math.exp(-14 * 1.12)) / 14        # soft minimum
    rad = rad * (1 + .05 * wob(d, seed + 1, 3, 3) + .030 * wob(d, seed + 2, 11, 3) - .035 * smooth(.35, .8, wob(d, seed + 3, 6, 2)))
    me.vertices.foreach_set('co', (d * rad[:, None]).ravel())
    me.shade_smooth()
    me.materials.append(mat_rock())
    bpy.data.objects.remove(o)
    return me


def rock(loc, scale, rot=(0, 0, 0), seed=0, sub=5):
    o = bpy.data.objects.new('rock', rock_mesh(seed % 9, sub))
    sc.collection.objects.link(o)
    o.location, o.rotation_euler = loc, rot
    o.scale = scale if isinstance(scale, tuple) else (scale,) * 3
    return o


def wall(length=6.6, height=.92, y=0., seed=4):
    """Dry-stone sangar: irregular courses, two stones deep, uneven top."""
    r = np.random.default_rng(seed)
    z = 0.
    while z < height - .06:
        h = r.uniform(.17, .25)
        for depth in (0, 1):
            x = -length / 2 + r.uniform(-.15, .1)
            while x < length / 2:
                w = r.uniform(.24, .46)
                if z + h < height * r.uniform(.93, 1.25):
                    rock((x + w / 2, y + depth * .30 + r.uniform(-.045, .045), z + h * .47 + r.uniform(-.015, .015)),
                         (w * .60, .215, h * .62), (r.uniform(-.14, .14), r.uniform(-.12, .12), r.uniform(-.2, .2)),
                         int(r.integers(0, 9)))
                x += w * .93
        z += h * .92


# ------------------------------------------------------------------ set
MOSS = np.array([(.050, .062, .012), (.085, .092, .018), (.120, .105, .030), (.030, .042, .010), (.16, .12, .05)])


def mountains(variant=0, moss=230000, grass=5200, region=(-6.5, 6.5, -4.6, 4.8)):
    N.build_mountain_set('SET', variant)
    ground = None
    for o in list(bpy.data.objects):
        k = o.name
        if k.startswith(('SET_boulder', 'SET_moss', 'SET_cave', 'SET_grass')):
            bpy.data.objects.remove(o)
        elif k.startswith('SET_ground'):
            ground = o
    x0, x1, y0, y1 = region

    def mask(p):
        edge = (p[:, 0] > x0) & (p[:, 0] < x1) & (p[:, 1] > y0) & (p[:, 1] < y1)
        return edge * (.30 + smooth(-.55, .15, wob(p[:, :2], 77, 1.6, 3)))

    def col(p):
        k = (wob(p[:, :2], 78, 1.2, 3) * .5 + .5) * 3.2 + wob(p[:, :2], 79, 9, 2) * .9
        k = np.clip(k, 0, 3.99)
        i = k.astype(int)
        f = (k - i)[:, None]
        return MOSS[i] * (1 - f) + MOSS[i + 1] * f
    # sheet moss, like a railway-model tabletop
    S.fur(ground, moss, lambda p: .045 + .050 * smooth(-.2, .7, wob(p[:, :2], 80, 2.6, 2)), col, 5,
          lambda p: np.stack([wob(p, 81, 5, 1), wob(p, 82, 5, 1), 0 * p[:, 0]], 1), lift=.62, mess=.95, radius=.0052,
          mask=mask, npts=4, curl=.8)
    # dry mountain grass
    S.fur(ground, grass, lambda p: .10 + .16 * smooth(0, .8, wob(p[:, :2], 83, 1.7, 2)),
          lambda p: np.tile(V(.30, .22, .10), (len(p), 1)), 6, lambda p: np.tile(V(1, .2, 0), (len(p), 1)), lift=.85, mess=.35,
          radius=.0038, mask=lambda p: mask(p) * smooth(.0, .5, wob(p[:, :2], 84, 2.2, 2)), npts=5, curl=.5)
    return ground


def scree(seed, spots):
    r = np.random.default_rng(seed)
    for (x, y, s) in spots:
        rock((x, y, s * .30), (s * r.uniform(.85, 1.2), s * r.uniform(.8, 1.1), s * r.uniform(.55, .8)),
             (r.uniform(-.2, .2), r.uniform(-.2, .2), r.uniform(0, 6)), int(r.integers(0, 9)))
        for _ in range(3):
            a, q = r.uniform(0, 6.28), s * r.uniform(.12, .24)
            rock((x + math.cos(a) * s * 1.25, y + math.sin(a) * s * 1.1, q * .3), q, (r.uniform(0, 6),) * 3, int(r.integers(0, 9)), 4)


# ----------------------------------------------------------------- cast
JAM = ('jamana', (.56, .52, .44), (.030, .027, .025))
RED = ('jamana', (.62, .58, .52), (.33, .025, .02))
DRK = ('stripe', (.035, .034, .036), (.42, .39, .34))


def cast(who, detail=1.):
    d = dict(
        azad=dict(wool='red', coat=(.17, .155, .050), scarf=JAM, seed=1),
        karwan=dict(wool='deep', coat=(.23, .120, .050), stripe=(.47, .33, .18), scarf=RED, seed=2,
                    sash=('flower', (.045, .08, .17), (.62, .50, .30))),
        mam=dict(wool='red', coat=(.050, .070, .100), stripe=(.22, .25, .27), scarf=DRK, seed=3, trim=(.16, .025, .022),
                 sash=('flower', (.24, .035, .035), (.66, .52, .26))),
        hiwa=dict(wool='ginger', coat=(.40, .285, .135), scarf=JAM, seed=4, trim=(.15, .055, .025),
                  sash=('stripe', (.05, .13, .08), (.60, .50, .30))),
        rebin=dict(wool='deep', coat=(.055, .105, .050), scarf=RED, seed=5, trim=(.018, .026, .018),
                   sash=('stripe', (.42, .23, .05), (.12, .03, .03))))[who]
    return S.Squirrel(who, detail=detail, **d)


def ak(name):
    g = N.build_ak47(name)
    for m in bpy.data.materials:      # blued steel is far darker than bare steel, and field wood is dull
        if m.name.startswith(name) and not m.get('aged'):
            m['aged'] = 1
            nt = m.node_tree
            b = next((x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED'), None)
            if not b or not b.inputs['Base Color'].links:
                continue
            steel = 'steel' in m.name.lower() or 'metal' in m.name.lower()
            src = b.inputs['Base Color'].links[0].from_socket
            h = nt.nodes.new('ShaderNodeHueSaturation')
            h.inputs['Value'].default_value = .30 if steel else .62
            nt.links.new(src, h.inputs['Color'])
            nt.links.new(h.outputs[0], b.inputs['Base Color'])
    return g


PORT = ((-.16, -.36, 1.00), (.86, -.18, .40))


def port(dz=0., tilt=0.):
    p, a = PORT
    return gun_matrix((p[0], p[1], p[2] + dz), (a[0], a[1], a[2] + tilt), scale=.8)


def life(T, seed=0, tail=.10):
    """Small shared secondary motion so nothing on screen is ever dead."""
    b = beat(T) * math.pi / 2
    return dict(breath=math.sin(b + seed), tail=(.05 * math.sin(b + seed), tail * math.sin(b + seed * 1.7)),
                scarf=.22 * math.sin(b + seed) + .10 * math.sin(b * 2.2 + seed * 2), boil=T)


def walk(ph, stride=.36, lift=.13, base=.70):
    """Marching gait. ph counts full cycles; returns pose keys and ground speed per cycle."""
    ft = {}
    for sd, o in (('L', 0.), ('R', .5)):
        s = 1 if sd == 'L' else -1
        p = (ph + o) % 1
        if p < .56:
            y, z, pit = -stride / 2 + stride * p / .56, 0., 0.
        else:
            q = (p - .56) / .44
            e = q * q * (3 - 2 * q)
            y, z = stride / 2 - stride * e, lift * math.sin(math.pi * q) ** 1.1
            pit = .55 * math.sin(math.pi * min(1, q * 1.25)) * (1 - q)
        ft[sd] = (s * .15, y, z, pit, s * .10)
    sw = math.sin(TAU * ph)
    return dict(feet=ft, hip=(sw * .022, 0, base - .020 * math.cos(TAU * 2 * ph)), side=sw * .035,
                twist=.07 * math.cos(TAU * ph)), stride / .56


SIT = dict(hip=(0, 0, .44), feet={'L': (.24, -.50, 0, 0, .22), 'R': (-.24, -.50, 0, 0, -.22)},
           knee_pole={'L': V(.35, -.3, 1), 'R': V(-.35, -.3, 1)})


def blend(a, b, k, bulge=(0, 0, 0)):
    """Rigid blend between two hand matrices, optionally arcing through `bulge`."""
    qa, qb = a.to_quaternion(), b.to_quaternion()
    if qa.dot(qb) < 0:
        qb.negate()
    m = qa.slerp(qb, k).to_matrix().to_4x4()
    m.translation = a.translation.lerp(b.translation, k) + Vector(bulge) * math.sin(math.pi * k)
    return m


def hold(R, M, c, side, row):
    """Hand gripping an edge at local point c of matrix M; fingers reach along `side`, finger row along `row`."""
    z = -nrm(np.array(R @ Vector(side)))
    x = np.array(R @ Vector(row))
    x = nrm(x - z * (x @ z))
    Mh = np.stack([x, np.cross(z, x), z], 1)
    m = Matrix(Mh).to_4x4()
    m.translation = np.array(M @ Vector(c)) - Mh @ V(0, -.030, -.092)
    return m


# ---------------------------------------------------------------- shots
def shot_wall():
    """The stone wall set shared by A, B and F."""
    mountains(0)
    wall(7.2, .92, 0., 4)
    scree(3, [(-3.1, -1.5, .34), (2.9, -1.9, .28), (1.0, -1.5, .16)])
    lights(1.)


def A():
    shot_wall()
    guns = []
    r = np.random.default_rng(8)
    for k, x in enumerate([-2.25, -1.62, -1.02, -.42, 1.15, 1.72, 2.25]):
        guns.append((ak(f'akA{k}'), x + r.uniform(-.06, .06), r.uniform(-.05, .05), r.uniform(0, 3.5)))
    camera((-.35, -6.6, 1.55), (-.05, .4, 1.12), 50, (-.2, -.1, 1.0), .34)

    def f(i, T):
        for g, x, j, d in guns:
            z = key(i, (0 + d * .5, .10), (9 + d, .98))                     # barrels rise behind the stones
            a = key(i, (13 + d, 0.), (25 + d, 1.18), (28 + d, 1.10), (31 + d, 1.13)) + j   # and settle on the wall
            a += .025 * math.sin(i * .55 + d)
            k = float(smooth(0, 1, a))
            aim = V(math.sin(a), -.10 - .25 * k, math.cos(a))
            g.matrix_world = gun_matrix((x, .62 - .06 * k, z + .10 * k - .25), aim, (-math.cos(a) * .3, 1, .2), .8)
    return f


def trio(action):
    shot_wall()
    who = [cast(k, .65) for k in ('mam', 'azad', 'hiwa')]
    gg = [ak(f'akB{k}') for k in range(3)]
    xs = [-1.22, .02, 1.20]
    camera((-.15, -5.2, 1.72), (.02, .3, 1.33), 58, (0, .35, 1.45), .30)

    def f(i, T):
        b = beat(T)
        for k, (q, g, x) in enumerate(zip(who, gg, xs)):
            if action == 'B':
                duck = 0.
                look = [key(i, (0, .32), (6, .32), (12, -.12)), key(i, (2, -.18), (9, .28)), key(i, (5, .30), (13, .0))][k]
                bl = blink(i, [9, 4, 14][k])
            else:
                duck = [key(i, (3, 0.), (7, -.42), (11, -.42), (16, 0.)), 0., 0.][k]
                look = [key(i, (12, .1), (19, .42)), key(i, (2, .30), (8, -.40), (14, -.40), (20, .1)), key(i, (4, 0.), (11, .45), (18, .15))][k]
                bl = blink(i, [18, 5, 12][k])
            d = -duck / .42                                                     # ducking: pull the rifle back off the wall
            aim = (.93, -.36 + .40 * d, .06 + .03 * math.sin(b * math.pi / 2 + k))
            G_ = gun_matrix((-.36, -.46 + .12 * d, 1.12), aim, scale=.8)
            q.pose(loc=(x, 1.00, -.02 + duck + .010 * math.sin(b * math.pi + k)), lean=.14, twist=.30, gun=G_, gun_ob=g,
                   head=(.02 + .05 * math.sin(b * math.pi + k), 0, look), blink=bl,
                   ears=(.5 * math.sin(i * .5 + k) ** 5, .5 * math.sin(i * .43 + 2 * k) ** 5), **life(T, k, .12))
    return f


def B():
    return trio('B')


def F():
    return trio('F')


def flag_on(flag, loc, rot, T):
    flag.location = loc
    flag.rotation_euler = rot
    N.flag_wave(flag, (T / 16.07) % 1)


def C():
    """Column crossing the ridge with the flag."""
    mountains(0)
    scree(12, [(-3.0, -1.6, .42), (2.7, -1.75, .30), (-1.9, 2.1, .55), (3.3, 1.9, .7), (.6, 2.6, .4)])
    lights(1.05)
    who = [cast(k, .5) for k in ('azad', 'mam', 'hiwa', 'karwan')]
    gg = [ak(f'akC{k}') for k in range(4)]
    flag = N.build_flag('flag')
    camera((.3, -8.2, 1.75), (.0, 0, 1.18), 48, (.0, -.2, 1.2), .36)

    def f(i, T):
        for k, (q, g) in enumerate(zip(who, gg)):
            ph = beat(T + .5) / 2 + k * .5
            w, sp = walk(ph)
            go = (i - 10) / 16.07 * sp                                          # travel along the heading, not along X
            x = 1.75 - k * 1.32 + go * math.sin(math.radians(68))
            y = [-.25, .35, -.30, .30][k] - go * math.cos(math.radians(68))
            lf = life(T, k)
            lf['tail'] = (.10 + .05 * math.sin(TAU * ph), .10 * math.sin(TAU * ph))
            q.pose(loc=(x, y, 0), yaw=math.radians(68), gun=port(.01 * math.cos(TAU * 2 * ph)), gun_ob=g, lean=.07,
                   head=(0, 0, [-.25, -.05, -.35, -.1][k]), blink=blink(i, 5 + 4 * k), **w, **lf)
            if k == 1:
                flag_on(flag, (x - .36, y + .44, .42 + .02 * math.cos(TAU * 2 * ph)), (-.05, -.12 + .03 * math.sin(TAU * ph), 0), T)
    return f


def D():
    """Two marching toward us, in step with the drum."""
    mountains(0)
    scree(21, [(-2.5, -.4, .40), (2.6, .9, .55), (-2.0, 2.6, .6)])
    lights(1.05)
    who = [cast('azad', .85), cast('karwan', .8), cast('rebin', .4)]
    gg = [ak(f'akD{k}') for k in range(3)]
    flag = N.build_flag('flag')
    camera((.15, -5.1, 1.62), (.08, 0, 1.14), 52, (.45, -.55, 1.5), .26)

    def f(i, T):
        for k, (q, g) in enumerate(zip(who, gg)):
            ph = beat(T + .5) / 2 + (.5 if k == 2 else 0)
            w, sp = walk(ph, .30, .17)
            lf = life(T, k)
            lf['tail'] = (.05, .42 * (-1 if k == 0 else 1) + .10 * math.sin(TAU * ph))
            look = [key(i, (6, .05), (14, .38), (22, .38), (29, 0.)), key(i, (3, .1), (10, -.25), (20, -.1)), 0.][k]
            yw, go = [-.10, .16, -.1][k], (i - 15) / 16.07 * sp                 # the body advances exactly as fast as the planted foot goes back
            x0, y0 = [(.38, -.10), (-.94, .75), (1.72, 2.1)][k]
            q.pose(loc=(x0 + math.sin(yw) * go, y0 - math.cos(yw) * go, 0), yaw=yw,
                   gun=port(.018 * math.cos(TAU * 2 * ph), .03 * math.sin(TAU * ph)), gun_ob=g, lean=.03,
                   head=(.04 * math.cos(TAU * 2 * ph), .05 * math.sin(TAU * ph), look),
                   blink=blink(i, [11, 17, 5][k], [26, 28, 20][k]), **w, **lf)
        sc.camera.data.dof.focus_distance = (Vector((.38 - .1 * go, -.15 - go, 1.5)) - sc.camera.location).length      # hold focus on the leader
        flag_on(flag, (2.12 - .1 * go, 2.35 - go, -.30), (0, .10 + .02 * math.sin(beat(T) * math.pi), 0), T)
    return f


def E():
    """Portrait."""
    mountains(0)
    scree(31, [(-2.6, 1.6, .5), (2.7, 2.2, .6)])
    lights(1.1)
    q, g = cast('azad', 1.25), ak('akE')
    camera((.10, -4.7, 1.62), (.02, 0, 1.40), 72, (0, -.42, 1.60), .22)

    def f(i, T):
        b = beat(T)
        yaw = key(i, (0, .30), (9, -.28), (17, -.28), (26, .10))
        gm = port(key(i, (0, 0.), (9, .02), (18, .02), (26, .0)) + .012 * math.sin(b * math.pi), key(i, (18, 0.), (26, .10)))
        lf = life(T, 0)
        lf['tail'] = (.05, .50 + .07 * math.sin(b * math.pi / 2))
        q.pose(yaw=yaw * .35, twist=yaw * .35, gun=gm, gun_ob=g, side=.03 * math.sin(b * math.pi / 2),
               hip=(0, 0, .70 + .006 * math.cos(b * math.pi)),
               head=(key(i, (18, .04), (26, -.10)) + .03 * math.cos(b * math.pi), .05 * math.sin(b * math.pi / 2), yaw * .85),
               blink=blink(i, 5, 15, 28), ears=(key(i, (10, 0.), (12, .9), (14, 0.)), key(i, (20, 0.), (22, .8), (25, 0.))), **lf)
    return f


def G():
    """Rest at the fire, rifles across the knees."""
    mountains(1)
    scree(41, [(-2.6, 1.9, .75), (2.4, 2.1, .65), (-3.3, -.2, .5), (3.2, -.4, .45), (0, 3.0, .6)])
    area((-2.6, -3.0, 3.6), (0, 0, .8), 1.6, 105, (1, .86, .70))
    area((3.6, -2, 2.6), (0, 0, 1), 2.8, 34, (.62, .77, 1))
    area((1.5, 3.6, 3.4), (0, 0, 1.2), 1.4, 95, (.80, .90, 1))
    area((0, 4.5, 8.5), (0, 10, 2.5), 6, 620, (.62, .76, 1))
    fire = N.build_campfire('fire')
    fire.location = (0, -.42, .02)
    glow = bpy.data.lights.new('glow', 'POINT')
    glow.color = (1, .42, .12)
    glow.shadow_soft_size = .12
    go = bpy.data.objects.new('glow', glow)
    sc.collection.objects.link(go)
    go.location = (0, -.42, .34)
    who = [cast(k, .6) for k in ('mam', 'hiwa', 'karwan')]
    gg = [ak(f'akG{k}') for k in range(3)]
    spots = [((-1.18, .02, 0), .62), ((.02, .92, 0), .0), ((1.20, .02, 0), -.62)]
    for (p, y) in spots:
        rock((p[0], p[1] + .10, .14), (.40, .36, .30), (0, 0, y), 3 + int(p[0] > 0))
    camera((.05, -5.6, 1.75), (0, .1, .86), 52, (0, -.1, 1.1), .32)

    def f(i, T):
        glow.energy = 26 + 5 * math.sin(T * 1.1) + 4 * math.sin(T * 1.9 + 1)
        N.fire_flicker(fire, (T / 12) % 1)
        b = beat(T)
        for k, (q, g) in enumerate(zip(who, gg)):
            p, y = spots[k]
            gm = gun_matrix((-.24, -.40, .79 + .008 * math.sin(b * math.pi + k)), (.97, -.12, .16), scale=.8)
            look = [key(i, (3, -.1), (10, .35), (20, .1)), key(i, (0, -.35), (8, -.35), (15, .35)), key(i, (6, -.35), (13, .15), (22, -.2))][k]
            lf = life(T, k)
            lf['tail'] = (.0, [.35, .5, -.35][k] + .08 * math.sin(b * math.pi / 2 + k))
            q.pose(loc=p, yaw=y, gun=gm, gun_ob=g, lean=.10 + .02 * math.sin(b * math.pi / 2 + k),
                   head=(.10 + .07 * math.cos(b * math.pi + k * .4), .04 * math.sin(b * math.pi / 2 + k), look),
                   blink=blink(i, [7, 16, 12][k]), **SIT, **lf)
    return f


def magazine(phase):
    """Close work on the rifle: seating the magazine. Shared by H and I."""
    mountains(1, moss=120000)
    scree(51, [(-2.6, 1.9, .75), (2.4, 2.1, .65)])
    lights(1.1, 1)
    q, g = cast('karwan', 1.25), ak('akH')
    mag = next(o for o in bpy.data.objects if o.name.startswith('akH_mag'))
    bpy.context.view_layer.update()
    mb = mag.matrix_local.copy()
    ginv = g.matrix_world.inverted()
    c0 = sum((ginv @ mag.matrix_world @ Vector(c) for c in mag.bound_box), Vector()) / 8
    if phase == 'H':
        camera((.35, -3.6, 1.15), (.02, -.3, .90), 80, (.05, -.45, .95), .20)
    else:
        camera((.10, -4.7, 1.50), (.02, -.2, 1.33), 62, (.05, -.45, 1.2), .22)

    def f(i, T):
        if phase == 'H':
            off = key(i, (0, (.08, -.03, -.32)), (5, (.05, -.03, -.24)))
            free = rk = lift = 0.
        else:
            off = key(i, (0, (.05, -.03, -.24)), (6, (.01, 0., -.10)), (9, (0., 0., -.07)), (12, (0., 0., 0.)))
            free = key(i, (16, 0.), (25, 1.))
            rk = key(i, (9, 0.), (12, .035), (15, 0.))
            lift = key(i, (22, 0.), (32, 1.))
        gm = gun_matrix((-.24 + .08 * lift, -.42 + .05 * lift, .98 + .03 * lift + rk), (.97, -.10, .10 + .28 * lift), scale=.8)
        sh = V(.215, 0, .70 + .475)
        Gn = np.array(gm.to_3x3().normalized())
        cm = np.array(gm @ (c0 + Vector(off) + Vector((.02, 0, -.06))))
        down = nrm(-Gn[:, 2] + Gn[:, 0] * .25)
        Mm = q._grip('L', cm, np.stack([-down, Gn[:, 1], Gn[:, 0]], 1), sh)
        Mg = q._grip('L', np.array(gm @ Vector((.62, 0, -.03))), Gn, sh)
        mag.matrix_local = Matrix.Translation(off) @ mb
        close = phase == 'I'
        q.pose(gun=gm, gun_ob=g, hands={'L': blend(Mm, Mg, free, (.03, -.13, -.05))}, twist=.05,
               head=(key(i, (20, .34), (30, .02)) if close else .36, .03, key(i, (20, .12), (31, -.15)) if close else .12),
               blink=blink(i, 14, 27) if close else 0, **life(T, 1))
    return f


def H():
    return magazine('H')


def I():
    return magazine('I')


def J():
    """Boots-on-the-ridge insert: klash shoes and sharwal stepping through the moss."""
    mountains(0, moss=260000)
    scree(61, [(-1.4, .9, .30), (1.9, 1.1, .4)])
    lights(1.05)
    who = [cast('azad', .9), cast('hiwa', .6)]
    gg = [ak(f'akJ{k}') for k in range(2)]
    camera((.1, -3.5, .55), (.0, 0, .46), 58, (.0, -.2, .3), .22)

    def f(i, T):
        for k, (q, g) in enumerate(zip(who, gg)):
            w, sp = walk(beat(T + .5) / 2 + k * .5, .42, .17)
            go = (i - 4) / 16.07 * sp
            q.pose(loc=(-.10 - k * 1.25 + go * math.sin(math.radians(80)), k * .45 - go * math.cos(math.radians(80)), 0), yaw=math.radians(80), gun=port(), gun_ob=g,
                   lean=.06, **w, **life(T, k))
    return f


def K():
    """On watch: from behind, looking over the mist to the ridges."""
    mountains(0)
    scree(71, [(-1.9, .7, .6), (2.0, 1.0, .5)])
    lights(1.0)
    q, g = cast('rebin', 1.1), ak('akK')
    camera((.35, -4.9, 1.75), (.35, 1.5, 1.36), 48, (.45, 0, 1.5), .30)

    def f(i, T):
        b = beat(T)
        lf = life(T, 2)
        lf['tail'] = (-.05, .10 + .10 * math.sin(b * math.pi / 2))
        q.pose(loc=(.42, .1, 0), yaw=math.radians(122), gun=gun_matrix((-.17, -.36, 1.02), (.62, -.62, .42), scale=.8), gun_ob=g,
               head=(.02 + .03 * math.sin(b * math.pi), 0, key(i, (1, -.55), (11, .50))), ears=(key(i, (4, 0.), (6, .8), (8, 0.)), 0), **lf)
    return f


def L():
    """The flag on the high ridge."""
    mountains(0)
    scree(81, [(.75, .5, .55), (-2.3, .8, .5), (1.5, .2, .35)])
    lights(1.08)
    q, g = cast('hiwa'), ak('akL')
    flag = N.build_flag('flag')
    camera((-.1, -5.2, .95), (.25, 0, 1.45), 50, (-.55, -.2, 1.55), .30)

    def f(i, T):
        b = beat(T)
        lf = life(T, 3)
        lf['tail'] = (0, -.5 + .08 * math.sin(b * math.pi / 2))
        q.pose(loc=(-.58, 0, 0), yaw=.16, gun=port(.01 * math.sin(b * math.pi)), gun_ob=g,
               head=(key(i, (2, .02), (11, -.14)), -.04, key(i, (2, -.1), (11, .55))), blink=blink(i, 5), **lf)
        flag_on(flag, (.42, .30, -.04), (0, .03 * math.sin(b * math.pi / 2), 0), T)
    return f


def M():
    """Rifles raised on the beat, pointing at the sky."""
    mountains(0)
    scree(91, [(-2.7, .6, .5), (2.8, .8, .55)])
    lights(1.08)
    who = [cast(k, .6) for k in ('karwan', 'azad', 'rebin')]
    gg = [ak(f'akM{k}') for k in range(3)]
    camera((0, -6.3, 1.45), (0, 0, 1.42), 52, (0, -.3, 1.5), .32)

    def f(i, T):
        b = beat(T)
        for k, (q, g) in enumerate(zip(who, gg)):
            up = key(i, (k * .7, 0.), (5 + k * .7, 1.))
            pump = (.5 + .5 * math.cos(b * TAU)) * up
            pos = V(-.16, -.36, 1.0) * (1 - up) + V(-.52, -.24, 1.56 + .13 * pump) * up + V(-.17, -.32, 0) * math.sin(math.pi * up)     # swings out, clear of the face
            aim = V(.86, -.18, .40) * (1 - up) + V(.42, -.06, .90) * up
            gm = gun_matrix(pos, aim, (-.3 * up, .2 * up, 1), .8)
            hands = None
            if i > k * .7:
                Mg = q._grip('L', np.array(port() @ Vector((.62, 0, -.03))), np.array(port().to_3x3().normalized()), V(.215, 0, 1.175))
                rest = q._grip('L', np.array((.235, -.30, .90)), np.array(((.12, .7, -.7), (0, -.7, -.7), (.99, 0, 0))), V(.215, 0, 1.175))      # holds the belt
                hands = {'L': blend(Mg, rest, key(i, (k * .7, 0.), (8 + k * .7, 1.)))}
            lf = life(T, k)
            lf['tail'] = (0, [.45, .5, -.45][k] + .12 * math.sin(b * math.pi))
            q.pose(loc=[(-1.28, .15, 0), (0, -.25, 0), (1.28, .15, 0)][k], yaw=[.18, 0, -.18][k], gun=gm, gun_ob=g, hands=hands,
                   hip=(0, 0, .69 + .025 * pump), side=.05 * math.sin(b * math.pi + k),
                   head=(-.16 * up + .06 * pump, .06 * math.sin(b * math.pi), [.15, 0, -.15][k]),
                   elbow={'R': V(-.9, .2, -.1)}, blink=blink(i, [8, 13, 10][k]), **lf)
    return f


def commanders():
    """Two commanders: the map and the binoculars; the last look across the valley."""
    mountains(0)
    scree(101, [(-2.5, 1.0, .55), (2.6, 1.1, .6)])
    lights(1.08)
    a, c = cast('mam', .8), cast('azad', .8)
    ga, gc = ak('akN0'), ak('akN1')
    for x in (-.80, .82):
        rock((x, .16, .14), (.44, .38, .32), (0, 0, x), 3 if x < 0 else 5)
    bino, mp = N.build_binoculars('bino'), N.build_map('map')
    for ob, q in ((bino, a), (mp, c)):
        ob.parent = q.root
        ob.matrix_parent_inverse = Matrix.Identity(4)
    camera((0, -5.0, 1.42), (0, 0, 1.08), 54, (0, -.35, 1.25), .27)
    lap = [gun_matrix((-.26, -.34, .655), (.985, -.10, .02), (0, 1, .15), .8) for _ in (0, 1)]     # lying flat across the knees

    def f(i, T):
        b = beat(T)
        up = key(i, (9, 0.), (19, 1.))
        # left: binoculars rise to the eyes
        yaw_h = key(i, (0, .25), (7, .05), (24, .05), (33, -.16))
        R = Euler((key(i, (9, .75), (19, .04)), 0, yaw_h * up)).to_matrix()
        Mb = R.to_4x4()
        Mb.translation = key(i, (9, (.02, -.56, 1.03)), (19, (.0, -.49, 1.325)))
        lf = life(T, 0)
        lf['tail'] = (0, .45 + .07 * math.sin(b * math.pi / 2))
        a.pose(loc=(-.80, 0, 0), yaw=.10, gun=lap[0], gun_ob=ga, lean=.05,
               hands={sd: hold(R, Mb, (s * .16, 0, -.02), (-s, 0, 0), (0, -s, 0)) for sd, s in (('L', 1), ('R', -1))},
               elbow={'L': V(.9, .1, -.7), 'R': V(-.9, .1, -.7)},
               head=(key(i, (9, .16), (19, .03)) + .02 * math.sin(b * math.pi), 0, yaw_h), blink=blink(i, 5), **SIT, **lf)
        bino.matrix_local = Mb
        # right: studies the map, then looks where the other is looking
        Rm = Euler((-.60 + .05 * math.sin(b * math.pi / 2), 0, key(i, (0, .15), (8, 0.)))).to_matrix()
        Mm = Rm.to_4x4()
        Mm.translation = (0, -.57, .805 + .012 * math.sin(b * math.pi))
        lf = life(T, 2)
        lf['tail'] = (0, -.45 + .07 * math.sin(b * math.pi / 2 + 1))
        c.pose(loc=(.82, 0, 0), yaw=-.12, gun=lap[1], gun_ob=gc, lean=.05,
               hands={sd: hold(Rm, Mm, (s * .40, 0, 0), (-s * .6, -1, .1), (0, 0, -1)) for sd, s in (('L', 1), ('R', -1))},
               head=(key(i, (14, .24), (22, .02)) + .02 * math.sin(b * math.pi + 1), 0,
                     key(i, (0, -.2), (8, .15), (15, .15), (23, -.55), (30, -.55), (35, -.2))), blink=blink(i, 12, 26), **SIT, **lf)
        mp.matrix_local = Mm
    return f


def twin():
    """Give unmodified geometry a second, microscopic user far under the set. Cycles then keeps its ray-tracing
    structure from pose to pose, instead of rebuilding moss and fur that never change shape."""
    for o in list(bpy.data.objects):
        if o.type in ('CURVES', 'MESH') and not o.modifiers and o.data.users == 1 and (o.type == 'CURVES' or len(o.data.vertices) > 200):
            t = bpy.data.objects.new(o.name + '_twin', o.data)
            sc.collection.objects.link(t)
            t.location, t.scale = (0, 0, -60), (.001,) * 3


SHOTS = dict(A=A, B=B, C=C, D=D, E=E, F=F, G=G, H=H, I=I, J=J, K=K, L=L, M=M, N=commanders)

if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    names, mode = args[0], (args[1] if len(args) > 1 else 'still')
    out = args[2] if len(args) > 2 else os.path.join(HERE, mode + 's')
    os.makedirs(out, exist_ok=True)
    if mode == 'preview':          # hairless, unlit pass for judging the movement only
        S.fur = lambda ob, *a, **k: S.empty(ob.name + '_nofur', ob)
        S.Loft.fuzz = S.Loft.fuzz_update = lambda *a, **k: None
    for nm in names:
        t0 = time.time()
        reset()
        f = SHOTS[nm]()
        if mode == 'preview':
            sc.render.engine = 'BLENDER_WORKBENCH'
            sh = sc.display.shading
            sh.light, sh.color_type, sh.show_shadows, sh.show_cavity = 'STUDIO', 'MATERIAL', True, True
            for m in bpy.data.materials:
                k = m.name.lower()
                for tag, c in (('skin', (.75, .16, .05)), ('finger', (.45, .08, .04)), ('eye', (.01,) * 3), ('wood', (.25, .12, .05)), ('steel', (.25, .26, .28)),
                               ('rock', (.35, .33, .3)), ('ground', (.25, .28, .12)), ('scarf', (.8, .78, .7)), ('yarn', (.85, .8, .65)), ('trim', (.15, .1, .07)),
                               ('coat', (.42, .40, .18)), ('trou', (.38, .36, .16)), ('sash', (.6, .15, .12)), ('shirt', (.8, .76, .66)), ('sky', (.5, .6, .75))):
                    if tag in k:
                        m.diffuse_color = (*c, 1)
        p0, p1 = CUTS[nm]
        n = p1 - p0
        scale, spp = dict(still=(.5, 20), draft=(.25, 8), preview=(.4, 1), final=(float(os.environ.get('SC', .75)), int(os.environ.get('SPP', 18))))[mode]
        sc.cycles.adaptive_threshold = .03
        sc.render.resolution_x, sc.render.resolution_y = 1608, 1078
        sc.render.resolution_percentage = int(scale * 100)
        sc.cycles.samples = spp
        sc.render.image_settings.file_format = 'PNG'
        poses = (range(*map(int, args[3].split('-'))) if len(args) > 3 else range(n)) if mode != 'still' else ([int(args[3])] if len(args) > 3 else [int(n * .7)])
        print('SHOT', nm, 'built in %.1fs' % (time.time() - t0), flush=True)
        if mode in ('final', 'still') and os.environ.get('TWIN', '0') == '1':
            twin()
        for i in poses:
            path = os.path.join(out, f'{nm}_{i:02d}.png' if mode == 'still' else f'p{p0 + i:04d}.png')
            if mode != 'still' and os.path.exists(path):
                continue
            t1 = time.time()
            f(i, p0 + i)
            sc.frame_set(i + 1)
            sc.cycles.seed = 7          # locked camera: a fixed seed keeps the set perfectly still
            tmp = path[:-4] + '_part.png'          # never leave a half-written pose behind
            sc.render.filepath = tmp
            bpy.ops.render.render(write_still=True)
            os.replace(tmp, path)
            print('POSE', nm, i, '%.1fs' % (time.time() - t1), flush=True)
