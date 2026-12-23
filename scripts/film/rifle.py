"""The reel's long rifle, rebuilt as a hand-painted miniature: walnut stock, drybrushed barrel, three bands, a hammer that moves.

Gun space: +X = muzzle, +Z = up, the lock is on the -Y side. Right hand at x=0, left hand at x=.52. Length 1.62.
"""
import bpy, math
import numpy as np
from mathutils import Matrix, Euler
import squirrel as S

TAU = math.tau
LEN0, LEN1 = -.50, 1.12


def m_wood():
    if 'rf_wood' in bpy.data.materials:
        return bpy.data.materials['rf_wood']
    m, nt, n, l, b = S._mat('rf_wood')
    co = n.new('ShaderNodeTexCoord')
    mp = n.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.6, 16, 16)
    l.new(co.outputs['Object'], mp.inputs[0])
    w = n.new('ShaderNodeTexNoise')
    w.inputs['Scale'].default_value, w.inputs['Detail'].default_value, w.inputs['Distortion'].default_value = 3.2, 9, 1.1
    l.new(mp.outputs[0], w.inputs['Vector'])
    r = n.new('ShaderNodeValToRGB')
    e = r.color_ramp.elements
    e[0].position, e[0].color = .36, (.016, .006, .004, 1)
    e[1].position, e[1].color = .66, (.120, .040, .020, 1)
    k = e.new(.50)
    k.color = (.058, .019, .010, 1)
    l.new(w.outputs[0], r.inputs[0])
    l.new(r.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .46
    b.inputs['Coat Weight'].default_value = .18
    b.inputs['Coat Roughness'].default_value = .35
    bp = n.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value = .45, .003
    l.new(w.outputs[0], bp.inputs['Height'])
    l.new(bp.outputs[0], b.inputs['Normal'])
    return m


def m_metal(name='rf_metal', dark=(.035, .034, .036), lite=(.56, .55, .54), stretch=(2.2, 30, 30), bias=.0):
    """Black paint drybrushed with silver: the brush only catches the top and the edges."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, nt, n, l, b = S._mat(name)
    co = n.new('ShaderNodeTexCoord')
    mp = n.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = stretch
    l.new(co.outputs['Object'], mp.inputs[0])
    w = n.new('ShaderNodeTexNoise')
    w.inputs['Scale'].default_value, w.inputs['Detail'].default_value = 4., 10
    w.inputs['Roughness'].default_value = .72
    l.new(mp.outputs[0], w.inputs['Vector'])
    g = n.new('ShaderNodeNewGeometry')
    sp = n.new('ShaderNodeSeparateXYZ')
    l.new(co.outputs['Normal'], sp.inputs[0])

    def mth(op, x, y):
        k = n.new('ShaderNodeMath')
        k.operation = op
        for i, s in enumerate((x, y)):
            if isinstance(s, (int, float)):
                k.inputs[i].default_value = s
            else:
                l.new(s, k.inputs[i])
        return k.outputs[0]
    edge = mth('MULTIPLY', mth('SUBTRACT', g.outputs['Pointiness'], .5), 5.)
    f = mth('ADD', mth('ADD', mth('MULTIPLY', sp.outputs[2], .22), w.outputs[0]), mth('ADD', edge, bias))
    r = n.new('ShaderNodeValToRGB')
    e = r.color_ramp.elements
    e[0].position, e[0].color = .50, (*dark, 1)
    e[1].position, e[1].color = .74, (*lite, 1)
    l.new(f, r.inputs[0])
    l.new(r.outputs[0], b.inputs['Base Color'])
    b.inputs['Metallic'].default_value = .55
    b.inputs['Roughness'].default_value = .44
    bp = n.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value, bp.inputs['Distance'].default_value = .4, .002
    l.new(w.outputs[0], bp.inputs['Height'])
    l.new(bp.outputs[0], b.inputs['Normal'])
    return m


def sweep(name, secs, mat, parent, nu=28, pw=.75, cap=True, sub=1):
    """Loft of rounded-box sections (x, zc, half height, half width[, yc]) along X, smoothly interpolated."""
    q = np.array([s if len(s) == 5 else (*s, 0.) for s in secs], float)
    x = np.unique(np.concatenate([np.linspace(a, b, 5) for a, b in zip(q[:-1, 0], q[1:, 0])]))
    v = np.stack([np.interp(x, q[:, 0], q[:, k]) for k in range(1, 5)], 1)
    for _ in range(2):
        v[1:-1] = v[1:-1] * .5 + (v[:-2] + v[2:]) * .25
    a = np.arange(nu) / nu * TAU
    c, s_ = np.cos(a), np.sin(a)
    cy, cz = np.sign(c) * np.abs(c) ** pw, np.sign(s_) * np.abs(s_) ** pw
    g = np.stack([np.stack([np.full(nu, X), r[3] + r[2] * cy, r[0] + r[1] * cz], 1) for X, r in zip(x, v)])
    if cap:
        g = np.concatenate([g[:1].mean(1, keepdims=True).repeat(nu, 1), g, g[-1:].mean(1, keepdims=True).repeat(nu, 1)])
    lf = S.Loft(name, nu, len(g) - 1, mat, parent, 0, subd=sub)
    lf.set(g[:, ::-1], .2, 1.)
    return lf.ob


def curve(cord, *pts, n=40):
    cord.set(S.bezier_path([S.V(*p) for p in pts], n, .5)[0])
    return cord


def build_rifle(name='rifle', sling=(.40, .055, .045), sling2=(.62, .56, .44)):
    root = S.empty(name)
    wood, met = m_wood(), m_metal(bias=.075)
    dark, silver = m_metal('rf_lock', (.040, .040, .042), (.62, .61, .60), (16, 16, 16), .06), m_metal('rf_band', (.10, .10, .10), (.74, .73, .71), (20, 20, 20), .16)
    # full-length stock
    sweep(name + '_stock', [(-.500, -.064, .061, .021), (-.485, -.064, .065, .024), (-.40, -.052, .056, .024), (-.28, -.032, .041, .022), (-.17, -.016, .030, .021),
                            (-.08, -.007, .026, .020), (-.01, -.007, .028, .022), (.03, -.008, .036, .026), (.17, -.008, .036, .026), (.23, -.008, .031, .023),
                            (.55, -.006, .027, .020), (.93, -.004, .023, .018), (.975, -.003, .021, .017), (.990, -.002, .014, .012)], wood, root)
    sweep(name + '_butt', [(-.512, -.064, .060, .019), (-.507, -.064, .067, .025), (-.497, -.064, .066, .0245)], silver, root)
    # barrel lies in the top of the stock and runs past it
    a = np.arange(24) / 24 * TAU
    xs = [.075, .080, .20, .60, 1.085, 1.090, 1.115, 1.120, 1.120, 1.02]
    rs = [.004, .0225, .0215, .0190, .0170, .0190, .0190, .0175, .0095, .0090]
    g = np.stack([np.stack([np.full(24, x), r * np.cos(a), .026 + r * np.sin(a)], 1) for x, r in zip(xs, rs)])
    b = S.Loft(name + '_barrel', 24, len(xs) - 1, met, root, 0, subd=0)
    b.set(g[:, ::-1], .15, 1.)
    S.sweep_dark = S.mat_simple('rf_bore', (.004, .004, .004), .9)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=.0092, depth=.004, location=(1.105, 0, .026), rotation=(0, math.pi / 2, 0))
    o = bpy.context.object
    o.data.materials.append(S.sweep_dark)
    o.parent = root
    # bands, ramrod, front sight
    for i, x in enumerate((.385, .655, .930)):
        w = .014 if i < 2 else .020
        sweep(f'{name}_band{i}', [(x - w, .008, .0425 - .003 * i, .0255 - .002 * i), (x - w * .8, .008, .0445 - .003 * i, .0275 - .002 * i),
                                  (x + w * .8, .008, .0445 - .003 * i, .0275 - .002 * i), (x + w, .008, .0425 - .003 * i, .0255 - .002 * i)], silver, root, pw=.9)
    curve(S.Cord(name + '_rod', 30, met, root, .0062), (.93, 0, -.016), (1.0, 0, -.012), (1.085, 0, -.008))
    sweep(name + '_sight', [(1.055, .048, .009, .003), (1.075, .050, .010, .003)], silver, root, nu=10)
    # lock: plate, pan, frizzen, hammer with its flint
    sweep(name + '_plate', [(-.050, -.004, .008, .003, -.026), (-.02, -.004, .019, .004, -.026), (.05, -.002, .024, .004, -.027), (.13, .000, .023, .004, -.027), (.165, .001, .012, .003, -.026)],
          dark, root, pw=.8)
    sweep(name + '_pan', [(.075, .022, .008, .012, -.034), (.090, .021, .011, .015, -.036), (.120, .021, .011, .015, -.036), (.133, .022, .007, .011, -.034)], silver, root)
    fr = S.Cord(name + '_friz', 26, dark, root, .0070)
    curve(fr, (.135, -.034, .026), (.126, -.034, .034), (.116, -.035, .048), (.119, -.035, .062))
    curve(S.Cord(name + '_spring', 24, dark, root, .0055), (.085, -.034, -.010), (.12, -.034, -.014), (.150, -.034, -.004), (.142, -.034, .012))
    hammer = S.empty(name + '_hammer', root)
    hammer.location = (.030, -.034, .002)
    hammer.scale = (.80, .90, .80)
    curve(S.Cord(name + '_ham', 40, dark, hammer, .0082), (0, 0, -.004), (-.012, -.002, .022), (-.018, -.004, .044), (-.004, -.005, .062), (.016, -.005, .068), (.030, -.005, .064))
    curve(S.Cord(name + '_spur', 16, dark, hammer, .0052), (-.004, -.005, .062), (-.016, -.005, .076), (-.030, -.005, .080))
    flint = S.blob(name + '_flint', [((.036, -.005, .064), (.010, .008, .005)), ((.026, -.005, .064), (.009, .010, .009))], .003, 1, hammer)
    flint.data.materials.append(S.mat_simple('rf_flint', (.11, .10, .095), .5, bump=.6, scale=90))
    for x, z, r in ((.030, .002, .010), (.108, -.006, .0055), (-.022, -.003, .005)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=r, location=(x, -.032 if r < .009 else -.042, z))
        o = bpy.context.object
        o.scale.y = .5
        o.data.shade_smooth()
        o.data.materials.append(silver)
        o.parent = root
    # trigger and guard
    curve(S.Cord(name + '_guard', 50, dark, root, .0062), (-.085, 0, -.028), (-.045, 0, -.050), (-.010, 0, -.078), (.035, 0, -.082), (.068, 0, -.066), (.085, 0, -.044), (.120, 0, -.042))
    curve(S.Cord(name + '_trig', 16, silver, root, .0046), (.022, 0, -.040), (.020, 0, -.054), (.030, 0, -.070))
    # woven cotton sling, sagging, with a yarn tassel
    if sling:
        m = S.mat_cloth(name + '_sling', sling, sling2, 'stripe', thread=170)
        lf = S.Loft(name + '_sl', 6, 50, m, root, .004, closed=False)
        t = np.linspace(0, 1, 51)
        c = np.stack([.655 + (-.30 - .655) * t, .010 * np.sin(5 * t), -.034 - .040 * t - .115 * np.sin(math.pi * t) ** .9], 1)
        w = np.linspace(-.5, .5, 7) * .030
        g = np.stack([c + S.V(0, 1, 0) * q for q in w], 1)
        lf.set(g, .05, 1.)
        for i, ly in enumerate((-.006, 0, .006)):
            curve(S.Cord(f'{name}_ts{i}', 14, S.mat_felt('rf_red', (.42, .035, .025)), root, .0042), (.655, ly, -.036), (.657, ly * 2, -.062), (.652 + .004 * i, ly * 3, -.094))
    root['hammer'] = hammer.name
    return root


def cock(root, k):
    """k=0 hammer down on the pan, 1 pulled back."""
    bpy.data.objects[root['hammer']].rotation_euler = (0, -math.radians(-22 + 62 * k), 0)
