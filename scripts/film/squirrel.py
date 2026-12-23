"""Needle-felted Peshmerga squirrel puppet, fully procedural (bpy + numpy).

Puppet space: faces -Y, up +Z, standing height about 2.0 units.
Rigid felt parts (head, hands, tail, shoes) carry real hair curves; clothes are
lofted cloth tubes that are re-shaped for every pose, like sewn doll clothes.
"""
import bpy, math
from types import SimpleNamespace
import numpy as np
from mathutils import Matrix, Vector, Euler

TAU = math.tau


# ---------------------------------------------------------------- helpers
def V(*a):
    return np.array(a, dtype=float)


def nrm(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def wob(p, seed, freq=1.0, octaves=3):
    """Smooth band-limited noise in about -1..1 for (N,k) points."""
    r = np.random.default_rng(seed)
    p = np.asarray(p, float)
    out = np.zeros(p.shape[0])
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        for _ in range(4):
            d = r.normal(size=p.shape[1])
            d = d / np.linalg.norm(d) * freq * (2 ** o) * r.uniform(.7, 1.3)
            out += amp * np.sin(p @ d + r.uniform(0, TAU))
        tot += amp * 2.0
        amp *= .5
    return out / tot


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def link(ob, parent=None):
    bpy.context.scene.collection.objects.link(ob)
    if parent is not None:
        ob.parent = parent
    return ob


def empty(name, parent=None):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = .1
    return link(e, parent)


# -------------------------------------------------------------- materials
def _mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    return m, nt, nt.nodes, nt.links, nt.nodes['Principled BSDF']


def mat_fur(name='sq_fur'):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, nt, n, l, b = _mat(name)
    a = n.new('ShaderNodeAttribute')
    a.attribute_name = 'fcol'
    l.new(a.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .62
    b.inputs['Specular IOR Level'].default_value = .30
    b.inputs['Sheen Weight'].default_value = .25
    b.inputs['Sheen Roughness'].default_value = .5
    return m


def mat_hair(name='sq_hair'):
    """Real hair shading: light runs along and through each hair."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n, l = nt.nodes, nt.links
    h = n.new('ShaderNodeBsdfHairPrincipled')
    h.parametrization = 'COLOR'
    a = n.new('ShaderNodeAttribute')
    a.attribute_name = 'fcol'
    g = n.new('ShaderNodeGamma')                 # the hair model darkens and saturates by multiple scattering
    g.inputs[1].default_value = 1.06
    l.new(a.outputs['Color'], g.inputs[0])
    l.new(g.outputs[0], h.inputs['Color'])
    for k, v in (('Roughness', .42), ('Radial Roughness', .62), ('Coat', .0), ('Random Roughness', .2)):
        if k in h.inputs:
            h.inputs[k].default_value = v
    l.new(h.outputs[0], n['Material Output'].inputs['Surface'])
    return m


def mat_ear(name='sq_ear'):
    """Thin papery wool: light comes through from behind."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, nt, n, l, b = _mat(name)
    a = n.new('ShaderNodeAttribute')
    a.attribute_name = 'fcol'
    l.new(a.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .9
    t = n.new('ShaderNodeBsdfTranslucent')
    l.new(a.outputs['Color'], t.inputs['Color'])
    mx = n.new('ShaderNodeMixShader')
    mx.inputs[0].default_value = .45
    l.new(b.outputs[0], mx.inputs[1])
    l.new(t.outputs[0], mx.inputs[2])
    l.new(mx.outputs[0], n['Material Output'].inputs['Surface'])
    return m


def mat_skin(name='sq_skin'):
    """Felt core under the fur: same colour attribute, darker."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, nt, n, l, b = _mat(name)
    a = n.new('ShaderNodeAttribute')
    a.attribute_name = 'fcol'
    h = n.new('ShaderNodeHueSaturation')
    h.inputs['Value'].default_value = .62
    l.new(a.outputs['Color'], h.inputs['Color'])
    l.new(h.outputs['Color'], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .97
    b.inputs['Specular IOR Level'].default_value = .08
    b.inputs['Sheen Weight'].default_value = .4
    t = n.new('ShaderNodeTexNoise')            # needle-pricked, matted surface
    t.inputs['Scale'].default_value = 95
    t.inputs['Detail'].default_value = 7
    t.inputs['Distortion'].default_value = 1.8
    co = n.new('ShaderNodeTexCoord')
    l.new(co.outputs['Object'], t.inputs['Vector'])
    bp = n.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = .8
    bp.inputs['Distance'].default_value = .006
    l.new(t.outputs[0], bp.inputs['Height'])
    l.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m


def mat_simple(name, col, rough=.5, metal=0., coat=0., bump=0., scale=60):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, nt, n, l, b = _mat(name)
    b.inputs['Base Color'].default_value = (*col, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = coat
    b.inputs['Coat Roughness'].default_value = .04
    if bump:
        t = n.new('ShaderNodeTexNoise')
        t.inputs['Scale'].default_value = scale
        t.inputs['Detail'].default_value = 6
        bp = n.new('ShaderNodeBump')
        bp.inputs['Strength'].default_value = bump
        bp.inputs['Distance'].default_value = .01
        l.new(t.outputs[0], bp.inputs['Height'])
        l.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m


def mat_cloth(name, col, col2=None, pattern='plain', thread=210., uvscale=(1, 1)):
    """Woven doll-clothes fabric. UVs are in puppet units, so thread size is real."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, nt, n, l, b = _mat(name)

    def math_(op, x, y=None, z=None):
        k = n.new('ShaderNodeMath')
        k.operation = op
        for i, s in enumerate((x, y, z)):
            if s is None:
                continue
            if isinstance(s, (int, float)):
                k.inputs[i].default_value = s
            else:
                l.new(s, k.inputs[i])
        return k.outputs[0]

    uv = n.new('ShaderNodeUVMap')
    sep = n.new('ShaderNodeSeparateXYZ')
    l.new(uv.outputs[0], sep.inputs[0])
    nz = n.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = 9
    nz.inputs['Detail'].default_value = 5
    l.new(uv.outputs[0], nz.inputs['Vector'])
    warp = math_('MULTIPLY', math_('SUBTRACT', nz.outputs[0], .5), .03)
    u = math_('ADD', math_('MULTIPLY', sep.outputs[0], uvscale[0]), warp)
    v = math_('ADD', math_('MULTIPLY', sep.outputs[1], uvscale[1]), warp)
    su = math_('SINE', math_('MULTIPLY', u, thread * math.pi))
    sv = math_('SINE', math_('MULTIPLY', v, thread * math.pi))
    weave = math_('MULTIPLY', su, sv)                       # over/under
    h = math_('ADD', math_('ABSOLUTE', su), math_('ABSOLUTE', sv))
    h = math_('ADD', h, math_('MULTIPLY', weave, .6))

    base = n.new('ShaderNodeRGB')
    base.outputs[0].default_value = (*col, 1)
    colour = base.outputs[0]

    if pattern != 'plain':
        second = n.new('ShaderNodeRGB')
        second.outputs[0].default_value = (*(col2 or (1, 1, 1)), 1)
        if pattern == 'jamana':            # black/white net-like headscarf weave
            f = 15.
            a_ = math_('ABSOLUTE', math_('SINE', math_('MULTIPLY', math_('ADD', u, v), f * math.pi)))
            c_ = math_('ABSOLUTE', math_('SINE', math_('MULTIPLY', math_('SUBTRACT', u, v), f * math.pi)))
            net = math_('LESS_THAN', math_('MINIMUM', a_, c_), .36)
            dot = math_('GREATER_THAN', math_('MULTIPLY', a_, c_), .84)
            fac = math_('MAXIMUM', net, dot)
        elif pattern == 'stripe':
            s_ = math_('SINE', math_('MULTIPLY', u, 26 * math.pi))
            t_ = math_('SINE', math_('MULTIPLY', u, 7 * math.pi))
            fac = math_('GREATER_THAN', math_('ADD', s_, math_('MULTIPLY', t_, .5)), .55)
        else:                              # 'flower': scattered printed dots
            vo = n.new('ShaderNodeTexVoronoi')
            vo.inputs['Scale'].default_value = 17
            l.new(uv.outputs[0], vo.inputs['Vector'])
            fac = math_('LESS_THAN', vo.outputs['Distance'], .27)
        k = n.new('ShaderNodeMix')
        k.data_type = 'RGBA'
        l.new(fac, k.inputs[0])
        l.new(colour, k.inputs[6])
        l.new(second.outputs[0], k.inputs[7])
        colour = k.outputs[2]

    # yarn-to-yarn variation, sun fade and dust
    fade = n.new('ShaderNodeHueSaturation')
    big = n.new('ShaderNodeTexNoise')
    big.inputs['Scale'].default_value = 3.5
    big.inputs['Detail'].default_value = 8
    l.new(uv.outputs[0], big.inputs['Vector'])
    val = math_('ADD', .62, math_('ADD', math_('MULTIPLY', big.outputs[0], .55), math_('MULTIPLY', h, .10)))
    l.new(val, fade.inputs['Value'])
    fade.inputs['Saturation'].default_value = .95
    l.new(colour, fade.inputs['Color'])
    l.new(fade.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .92
    b.inputs['Specular IOR Level'].default_value = .15
    b.inputs['Sheen Weight'].default_value = .35
    b.inputs['Sheen Roughness'].default_value = .45
    bp = n.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = .55
    bp.inputs['Distance'].default_value = .002
    l.new(h, bp.inputs['Height'])
    l.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m


# ------------------------------------------------------------- mesh tools
def blob(name, ells, voxel=.014, smooth_it=8, parent=None):
    """Union of ellipsoids [(centre, radii[, euler])] -> one smooth felt core."""
    vs, fs = [], []
    for e in ells:
        c, r = e[0], e[1]
        R = np.array(Euler(e[2]).to_matrix()) if len(e) > 2 else np.eye(3)
        nu, nv = 24, 14
        o = len(vs)
        for j in range(nv + 1):
            ph = math.pi * j / nv
            for i in range(nu):
                th = TAU * i / nu
                p = V(r[0] * math.sin(ph) * math.cos(th), r[1] * math.sin(ph) * math.sin(th), r[2] * math.cos(ph))
                vs.append(tuple(R @ p + V(*c)))
        for j in range(nv):
            for i in range(nu):
                k = (i + 1) % nu
                fs.append((o + j * nu + i, o + (j + 1) * nu + i, o + (j + 1) * nu + k, o + j * nu + k))
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    ob = link(bpy.data.objects.new(name, me))
    rm = ob.modifiers.new('r', 'REMESH')
    rm.mode = 'VOXEL'
    rm.voxel_size = voxel
    sm = ob.modifiers.new('s', 'SMOOTH')
    sm.factor = .5
    sm.iterations = smooth_it
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    ob.data = me2
    bpy.data.meshes.remove(me)
    me2.shade_smooth()
    ob.parent = parent
    return ob


def mesh_arrays(me):
    me.calc_loop_triangles()
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', co)
    tr = np.empty(len(me.loop_triangles) * 3, int)
    me.loop_triangles.foreach_get('vertices', tr)
    no = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('normal', no)
    return co.reshape(-1, 3), tr.reshape(-1, 3), no.reshape(-1, 3)


def paint(ob, colfn):
    co, _, _ = mesh_arrays(ob.data)
    c = np.ones((len(co), 4))
    c[:, :3] = colfn(co)
    at = ob.data.attributes.new('fcol', 'FLOAT_COLOR', 'POINT')
    at.data.foreach_set('color', c.ravel())
    ob.data.materials.append(mat_skin())


def fur(ob, count, length, colfn, seed=1, groom=None, lift=.55, mess=.45, radius=.0016, mask=None, npts=5, curl=.25, mix=0., raw=False, crimp=0., root=.50, tipc=1.22, clump=.0, var=.20, lock=26):
    """Scatter wool fibres over a mesh. length: float or fn(points); groom: fn(points)->dirs."""
    r = np.random.default_rng(seed)
    co, tr, no = mesh_arrays(ob.data)
    a, b, c = co[tr[:, 0]], co[tr[:, 1]], co[tr[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if mask is not None:
        area = area * np.clip(mask((a + b + c) / 3), 0, 1)
    t = r.choice(len(tr), count, p=area / area.sum())
    u, v = r.random(count), r.random(count)
    f = u + v > 1
    u[f], v[f] = 1 - u[f], 1 - v[f]
    p = a[t] + (b[t] - a[t]) * u[:, None] + (c[t] - a[t]) * v[:, None]
    n_ = nrm(no[tr[t, 0]])
    if callable(lift):
        lift = lift(p)[:, None]
        mess = mess * (.35 + .65 * np.clip(lift / .2, 0, 1))
    L = (length(p) if callable(length) else np.full(count, length)) * r.uniform(.55, 1.25, count)
    g = groom(p) if groom else np.tile(V(0, 1, -.3), (count, 1))
    g = nrm(g) if raw else nrm(g - (g * n_).sum(1)[:, None] * n_)
    # neighbouring fibres lean together, so the wool tufts instead of looking combed
    tuft = np.stack([wob(p, seed + k, 38, 2) for k in range(3)], 1)
    d0 = nrm(n_ * lift + g * (1 - abs(lift)) + tuft * mess + r.normal(size=(count, 3)) * mess * .45)
    bend = nrm(g * .8 + tuft * .9 + r.normal(size=(count, 3)) * .5)
    s = np.linspace(0, 1, npts)
    pts = np.empty((count, npts, 3))
    if crimp:                       # carded wool keeps the wave of the fleece
        e1 = nrm(np.cross(d0, r.normal(size=(count, 3))))
        e2 = np.cross(d0, e1)
        w0, w1 = 6. * wob(p, seed + 11, 22, 1) + r.normal(0, .5, count), r.uniform(1.0, 1.7, count) * TAU
    for i, q in enumerate(s):
        pts[:, i] = p - n_ * .004 + (d0 * q + bend * q * q * curl * 1.6) * L[:, None]
        if crimp:
            pts[:, i] += ((e1 * np.sin(w0 + w1 * q)[:, None] + e2 * np.cos(w0 + w1 * q)[:, None]) * (crimp * q ** .6 * L)[:, None])
    if clump:                       # locks: hair tips gather toward a few leaders
        lead = r.choice(count, max(8, count // lock), replace=False)
        from mathutils import kdtree
        kd = kdtree.KDTree(len(lead))
        for q, i in enumerate(lead):
            kd.insert(p[i], q)
        kd.balance()
        ko = np.array([kd.find(q)[1] for q in p])
        own = lead[ko]
        shade = r.normal(1, var * .8, (len(lead), 1))[ko]           # each little lock has its own tone
        w = (s ** 1.3)[None, :, None] * clump * r.uniform(.4, 1., (count, 1, 1))
        tgt = pts[own] - pts[own][:, :1] + p[own][:, None]
        near = (np.linalg.norm(p[own] - p, axis=1) < np.maximum(L, .01) * 1.1)[:, None, None]
        pts = pts + (tgt - pts) * w * near
    hc = bpy.data.hair_curves.new(ob.name + '_fur')
    hc.add_curves([npts] * count)
    hc.position_data.foreach_set('vector', pts.ravel().astype(np.float32))
    rad = hc.attributes.get('radius') or hc.attributes.new('radius', 'FLOAT', 'POINT')
    rr = np.tile(radius * (1 - .75 * s ** 1.5), (count, 1)) * r.uniform(.7, 1.3, (count, 1))
    rad.data.foreach_set('value', rr.ravel().astype(np.float32))
    col = np.ones((count, 4))
    cc = colfn(p + r.normal(size=(count, 3)) * mix) * np.clip(r.normal(1, var, (count, 1)), .35, 1.9) * (np.clip(shade, .5, 1.6) if clump else 1.) * r.normal(1, .06, (count, 3))
    pale = (r.random((count, 1)) < .08) * r.uniform(.12, .45, (count, 1))      # undyed strands in the roving
    col[:, :3] = np.clip(cc * (1 - pale) + V(.62, .42, .27) * pale, 0.004, 1)
    ca = hc.attributes.new('fcol', 'FLOAT_COLOR', 'POINT')
    along = (root + (tipc - root) * smooth(0, .85, s))[None, :, None]
    full = np.ones((count, npts, 4))
    full[..., :3] = np.clip(col[:, None, :3] * along, .002, 1)
    ca.data.foreach_set('color', full.ravel().astype(np.float32))
    hc.materials.append(mat_hair())
    ho = link(bpy.data.objects.new(ob.name + '_fur', hc), ob)
    return ho


class Loft:
    """Grid cloth surface nu (around) x nv (along); vertices re-set per frame."""

    def __init__(self, name, nu, nv, mat, parent, thick=.012, closed=True, skip=None, subd=1):
        self.nu, self.nv, self.closed = nu, nv, closed
        cols = nu if closed else nu + 1
        self.cols = cols
        self.skip, self.off = skip, thick * .8
        fs = []
        uvf = []
        for j in range(nv):
            for i in range(nu):
                if skip and skip(i / nu, (j + .5) / nv):
                    continue
                k = (i + 1) % nu if closed else i + 1
                fs.append((j * cols + i, j * cols + k, (j + 1) * cols + k, (j + 1) * cols + i))
                uvf += [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        me = bpy.data.meshes.new(name)
        me.from_pydata([(0, 0, 0)] * (cols * (nv + 1)), [], fs)
        self.uvidx = np.array(uvf, float)
        self.uv = me.uv_layers.new(name='UVMap').name
        me.materials.append(mat)
        me.shade_smooth()
        self.ob = link(bpy.data.objects.new(name, me), parent)
        if thick:
            so = self.ob.modifiers.new('t', 'SOLIDIFY')
            so.thickness = thick
            so.offset = 1
        self.fz = None
        self.mat = mat
        if subd:
            sd = self.ob.modifiers.new('s', 'SUBSURF')
            sd.levels = sd.render_levels = subd
        self._uvset = False

    def set(self, grid, around=None, along=None):
        """grid: (nv+1, cols, 3)"""
        me = self.ob.data
        self.grid = grid
        me.vertices.foreach_set('co', grid.reshape(-1, 3).astype(np.float32).ravel())
        if not self._uvset and around:
            uv = self.uvidx * V(around / self.nu, along / self.nv)
            me.uv_layers[self.uv].uv.foreach_set('vector', uv.astype(np.float32).ravel())
            self._uvset = True
        me.update()
        if self.fz:
            self.fuzz_update(grid)

    def fuzz(self, count, col, seed, length=.016):
        """Stray cotton fibres standing off the weave; they ride on the cloth."""
        r = np.random.default_rng(seed)
        i0 = r.integers(0, self.nu, count)
        j0 = r.integers(0, self.nv, count)
        if self.skip:
            ok = np.array([not self.skip(i / self.nu, (j + .5) / self.nv) for i, j in zip(i0, j0)])
            i0, j0 = i0[ok], j0[ok]
        n = len(i0)
        hc = bpy.data.hair_curves.new(self.ob.name + '_fz')
        hc.add_curves([4] * n)
        rad = hc.attributes.get('radius') or hc.attributes.new('radius', 'FLOAT', 'POINT')
        rad.data.foreach_set('value', np.tile(np.array([.00034, .00034, .0003, .00015], np.float32), n))
        c = np.ones((n, 4), np.float32)
        c[:, :3] = np.clip(np.array(col) * 1.2 * r.uniform(.7, 1.4, (n, 1)), 0, 1)
        hc.attributes.new('fcol', 'FLOAT_COLOR', 'CURVE').data.foreach_set('color', c.ravel())
        hc.materials.append(mat_fur())
        link(bpy.data.objects.new(self.ob.name + '_fz', hc), self.ob)
        self.fz = (hc, i0, j0, r.random((n, 2)), r.normal(size=(n, 3)), r.normal(size=(n, 3)), length * r.uniform(.4, 1.3, n))

    def fuzz_update(self, g):
        hc, i, j, uv, d1, d2, L = self.fz
        k = (i + 1) % self.cols if self.closed else i + 1
        a, b, c = g[j, i], g[j, k], g[j + 1, i]
        n = nrm(np.cross(b - a, c - a))
        p = a + (b - a) * uv[:, :1] + (c - a) * uv[:, 1:] + n * self.off
        d = nrm(n * .9 + d1 * .7)
        e = nrm(d1 + d2)
        P = np.stack([p + (d * q + e * q * q * .7) * L[:, None] for q in (0, .33, .66, 1.)], 1)
        hc.position_data.foreach_set('vector', P.astype(np.float32).ravel())
        hc.update_tag()


def bezier_path(pts, n, tension=.5):
    """Smooth path through joints: quadratic corner rounding, n samples uniform in arc."""
    pts = [np.asarray(p, float) for p in pts]
    P = [pts[0]]
    out = []
    for i in range(1, len(pts) - 1):
        a = pts[i] + (pts[i - 1] - pts[i]) * tension
        c = pts[i] + (pts[i + 1] - pts[i]) * tension
        out.append(np.linspace(P[-1], a, 12, endpoint=False))
        t = np.linspace(0, 1, 16, endpoint=False)[:, None]
        out.append((1 - t) ** 2 * a + 2 * t * (1 - t) * pts[i] + t * t * c)
        P.append(c)
    out.append(np.linspace(P[-1], pts[-1], 12))
    q = np.concatenate(out)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    w = np.linspace(0, s[-1], n)
    return np.stack([np.interp(w, s, q[:, k]) for k in range(3)], 1), s[-1]


def _sleeve_path(original, base, el, limb):
    """Fillet the two sleeve legs, leaving the sewn ends on their original rings."""
    path = original.copy()
    lo, hi = 9, 53
    # Carry the coat displacement through the joint without copying its sharp edges.
    distance = np.linalg.norm(base - el, axis=1)
    weights = np.exp(-((distance / .047) ** 2))
    joint = el + np.average(original - base, axis=0, weights=weights)
    a, b = path[lo], path[hi]
    scale = .4 + .6 * limb
    # For a very closed elbow, give the two legs enough lateral separation
    # for the turn before the cuff. Only the virtual corner moves.
    for attempt in range(6):
        u, v = nrm(joint - a), nrm(b - joint)
        left, right = np.linalg.norm(joint - a), np.linalg.norm(b - joint)
        c = np.clip(u @ v, -1., 1.)
        angle = math.acos(c)
        half = math.tan(angle * .5)
        room = min(left, right) / max(half, 1e-8)
        deficit = .091 * scale - room
        if deficit <= 0 or attempt == 5:
            break
        joint -= nrm(v - c * u) * deficit * 1.6
    radius = min((.094 + .024 * (1 + c)) * scale, room)
    inset = radius * half
    lead, arc = left - inset, radius * angle
    length = lead + arc + right - inset
    dist = np.linspace(0., length, hi - lo + 1)[:, None]
    theta = np.clip((dist - lead) / max(radius, 1e-8), 0., angle)
    inward = nrm(v - c * u)
    path[lo:hi+1] = (a + u * np.minimum(dist, lead)
                     + radius * (np.sin(theta) * u + (1 - np.cos(theta)) * inward)
                     + v * np.maximum(dist - lead - arc, 0.))
    # Ease the joins over a few rings. Keep the neighbours of the trim fixed too.
    for _ in range(12):
        path[9:54] += .24 * (path[8:53] + path[10:55] - 2 * path[9:54])
    # Restore even spacing after easing, without pulling either sewn end.
    span = path[11:55]
    lengths = np.r_[0., np.cumsum(np.linalg.norm(np.diff(span, axis=0), axis=1))]
    samples = np.linspace(0., lengths[-1], len(span))
    mid = np.interp(lo - 11 + (hi - lo) * (lead + .5 * arc) / length, np.arange(len(span)), lengths)
    span[1:-1] = np.stack([np.interp(samples[1:-1], lengths, col) for col in span.T], axis=1)
    return path, (11 + mid / samples[1]) / (len(path) - 1)


def _sleeve_frames(path, original, ref):
    """Fan the ring normals into both fixed seams over several intervals."""
    T = nrm(np.gradient(path, axis=0))
    _, x0, y0 = frames(original, ref)
    for i, j in ((7, 16), (48, 55)):
        t = np.linspace(0., 1., j-i+1)[:, None]
        T[i:j+1] = nrm(T[i] * (1-t) + T[j] * t)
    for _ in range(8):
        T[8:55] = nrm(.25 * T[7:54] + .5 * T[8:55] + .25 * T[9:56])
    X = x0.copy()
    for i in range(8, 56):
        X[i] = nrm(X[i-1] - T[i] * (X[i-1] @ T[i]))
    Y = np.cross(T, X)
    roll = math.atan2(x0[55] @ Y[55], x0[55] @ X[55])
    phase = roll * smooth(7, 55, np.arange(len(path)))[:, None]
    X = X * np.cos(phase) + Y * np.sin(phase)
    Y = np.cross(T, X)
    X[:8], Y[:8] = x0[:8], y0[:8]
    X[55:], Y[55:] = x0[55:], y0[55:]
    return X, Y


def frames(path, up):
    T = nrm(np.gradient(path, axis=0))
    X = np.empty_like(T)
    x = np.asarray(up, float)
    for i, t in enumerate(T):
        x = x - t * (x @ t)
        x = x / (np.linalg.norm(x) + 1e-9)
        X[i] = x
    return T, X, np.cross(T, X)


VP = [-1.0, -.72, .78, .066, .71, .91, .115, .46, 1.05, 1.0]          # a hand reaching across: elbow (forward, down), softness, gap to the coat, where the gap ends, straight cuff

WRIST = math.radians(42)          # a wrist does not bend further than this


def ik(a, b, l1, l2, pole):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    D = np.linalg.norm(d)
    m = (l1 + l2) * .995
    if D > m:
        b = a + d / D * m
        d, D = b - a, m
    x = (l1 * l1 - l2 * l2 + D * D) / (2 * D)
    h = math.sqrt(max(l1 * l1 - x * x, 1e-6))
    e = d / D
    p = np.asarray(pole, float)
    p = p - e * (p @ e)
    p = p / (np.linalg.norm(p) + 1e-9)
    return a + e * x + p * h, b


# ---------------------------------------------------------- wool colours
def _pal(top, side, dark, gold=(.43, .185, .050), light=(.80, .66, .50), pink=(.52, .235, .185)):
    return dict(top=top, side=side, dark=dark, gold=gold, light=light, pink=pink)


FUR = {
    'red': _pal((.25, .021, .008), (.38, .040, .010), (.065, .014, .008)),
    'deep': _pal((.135, .016, .009), (.215, .027, .011), (.042, .011, .008)),
    'ginger': _pal((.40, .086, .018), (.55, .150, .032), (.13, .036, .013)),
    'grey': _pal((.20, .165, .135), (.34, .29, .235), (.060, .045, .036), (.42, .32, .20), (.78, .72, .62)),
    'chip': _pal((.30, .155, .060), (.44, .27, .125), (.055, .026, .013), (.46, .24, .075), (.78, .68, .53)),
}
# body shapes. rx, ry: half width and depth of the body at PROF heights (hem .. neck)
PROF = [0, .12, .3, .55, .78, .92, 1.]
SHAPE = {
    'normal': dict(rx=[.215, .222, .226, .205, .172, .130, .098], ry=[.200, .206, .208, .186, .154, .120, .096], cheek=1.38, jowl=1.44, puff=1.6, calm=1.),
    'chip': dict(rx=[.215, .222, .226, .205, .172, .130, .098], ry=[.200, .206, .208, .186, .154, .120, .096]),
    'fat': dict(rx=[.315, .385, .425, .375, .262, .165, .118], ry=[.290, .375, .425, .350, .225, .150, .112], belly=.130, cheek=1.42, jowl=1.55,
                leg=.86, open_=.062, limb=1.26, arm=1.26, torso=.60, muzzle=.88, neck=-.02, stance=1.60),
    'skinny': dict(rx=[.158, .150, .146, .146, .140, .108, .080], ry=[.146, .138, .134, .134, .126, .100, .080], cheek=.80, jowl=.72, torso=.74,
                   leg=1.24, arm=1.14, limb=.84, muzzle=1.10, ear=1.16, neck=.055, width=.92),
    'small': dict(rx=[.190, .196, .198, .180, .156, .120, .094], ry=[.178, .184, .186, .166, .142, .112, .092], scale=.70, head=1.22, eye=1.20, ear=1.10,
                  muzzle=.86, torso=.52, turban=1.20, tail=1.1),
    'old': dict(rx=[.225, .240, .248, .214, .168, .126, .096], ry=[.215, .240, .254, .206, .156, .122, .096], belly=.045, cheek=.98, jowl=1.18, leg=.90, arm=1.10,
                hunch=.17, torso=.55, neck=-.02),
}
CREAM = (.66, .59, .46)


def mat_felt(name, col, stripe=None):
    """Hand-cut wool felt: matted fibres, mottled dye, soft sheen. Optional woven stripes along the limb."""
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m, nt, n, l, b = _mat(name)
    uv = n.new('ShaderNodeUVMap')

    def noise(scale, detail, dist=0., vec=None):
        t = n.new('ShaderNodeTexNoise')
        t.inputs['Scale'].default_value = scale
        t.inputs['Detail'].default_value = detail
        t.inputs['Roughness'].default_value = .7
        t.inputs['Distortion'].default_value = dist
        l.new(vec or uv.outputs[0], t.inputs['Vector'])
        return t.outputs[0]

    def mth(op, x, y):
        k = n.new('ShaderNodeMath')
        k.operation = op
        for i, s in enumerate((x, y)):
            if isinstance(s, (int, float)):
                k.inputs[i].default_value = s
            else:
                l.new(s, k.inputs[i])
        return k.outputs[0]
    matted, mott, fibre = noise(70, 8, 2.2), noise(9, 6), noise(240, 3, 3.)
    rgb = n.new('ShaderNodeRGB')
    rgb.outputs[0].default_value = (*col, 1)
    c = rgb.outputs[0]
    if stripe:
        sp = n.new('ShaderNodeSeparateXYZ')
        l.new(uv.outputs[0], sp.inputs[0])
        w = mth('MULTIPLY', mth('SUBTRACT', noise(30, 4), .5), .010)
        s = mth('SINE', mth('MULTIPLY', mth('ADD', sp.outputs[0], w), TAU / .046), 0)
        f = mth('MULTIPLY', mth('GREATER_THAN', s, .62), mth('ADD', .35, mth('MULTIPLY', matted, .9)))
        k = n.new('ShaderNodeMix')
        k.data_type = 'RGBA'
        l.new(f, k.inputs[0])
        l.new(c, k.inputs[6])
        k.inputs[7].default_value = (*stripe, 1)
        c = k.outputs[2]
    h = n.new('ShaderNodeHueSaturation')
    l.new(mth('ADD', mth('ADD', .38, mth('MULTIPLY', matted, .62)), mth('MULTIPLY', mott, .62)), h.inputs['Value'])
    l.new(c, h.inputs['Color'])
    l.new(h.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = .97
    b.inputs['Specular IOR Level'].default_value = .08
    b.inputs['Sheen Weight'].default_value = .5
    b.inputs['Sheen Roughness'].default_value = .6
    bp = n.new('ShaderNodeBump')
    bp.inputs['Strength'].default_value = .75
    bp.inputs['Distance'].default_value = .0045
    l.new(mth('ADD', matted, mth('MULTIPLY', fibre, .5)), bp.inputs['Height'])
    l.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m


class Cloth:
    """How far the clothes come out in front of a point: straight in from the front, whatever is met first."""

    def __init__(self, grids, pos, lat, n):
        from mathutils.bvhtree import BVHTree
        self.pos, self.lat, self.n, self.T = pos, lat, n, []
        for g in grids:
            nv, nu = g.shape[:2]
            i = np.arange(nv * nu).reshape(nv, nu)
            k = np.roll(i, -1, 1)
            self.T.append(BVHTree.FromPolygons(g.reshape(-1, 3).tolist(), np.stack([i[:-1], k[:-1], k[1:], i[1:]], -1).reshape(-1, 4).tolist()))

    def __call__(self, x, z):
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
        P = self.pos + x.reshape(-1, 1) * self.lat - z.reshape(-1, 1) * V(0, 0, 1) + .7 * self.n
        D, r = Vector(-self.n), np.full(len(P), -.3)
        for i, p in enumerate(P):
            p = Vector(p)
            for T in self.T:
                h = T.ray_cast(p, D, 1.)[3]
                if h is not None and .7 - h > r[i]:
                    r[i] = .7 - h
        return r.reshape(x.shape)


class Bed:
    """The shape felt takes when it is laid over the clothes: bridged, rounded, and hanging straight once it is past the bulge."""

    def __init__(self, cloth, ride, push):
        self.x, self.z = np.arange(-.17, .1701, .01), np.arange(-.02, .4201, .01)
        X, Z = np.meshgrid(self.x, self.z)
        F = cloth(X, Z - ride) - push
        d = np.abs(self.x[:, None] - self.x[None])
        F = np.max(F[:, None, :] - .8 * np.maximum(0, d - .012)[None], 2)                    # across: no deep fold, it spans the gap between the legs
        dz = self.z[None] - self.z[:, None]                                                 # below minus here
        F = np.max(F[None] - (2.6 * np.maximum(0, np.abs(dz) - .016) + 1e3 * (dz < -.016))[..., None], 1)
        F = np.maximum.accumulate(F, 0)
        k = np.ones(3) / 3
        F = np.apply_along_axis(lambda c: np.convolve(np.pad(c, 1, 'edge'), k, 'valid'), 0, F)
        self.F = np.apply_along_axis(lambda c: np.convolve(np.pad(c, 1, 'edge'), k, 'valid'), 1, F)

    def __call__(self, x, z):
        x, z = np.broadcast_arrays(x, z)
        i, k = np.clip((z - self.z[0]) / .01, 0, len(self.z) - 1.001), np.clip((x - self.x[0]) / .01, 0, len(self.x) - 1.001)
        a, b = i.astype(int), k.astype(int)
        u, v = i - a, k - b
        F = self.F
        return (F[a, b] * (1 - v) + F[a, b + 1] * v) * (1 - u) + (F[a + 1, b] * (1 - v) + F[a + 1, b + 1] * v) * u


class Cord:
    """Two-ply yarn laid along a path: piping, ties, or (dashed) hand stitches."""

    def __init__(self, name, n, mat, parent, r=.0085, dash=0):
        self.n, self.r = n, r
        sk = (lambda u, v: int(v * (n - 1)) % (2 * dash) >= dash) if dash else None
        self.lf = Loft(name, 8, n - 1, mat, parent, 0, skip=sk, subd=0)

    def set(self, path):
        path = np.asarray(path, float)
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
        w = np.linspace(0, s[-1], self.n)
        p = np.stack([np.interp(w, s, path[:, k]) for k in range(3)], 1)
        T, X, Y = frames(p, V(.31, .52, .79))
        a = np.arange(8) / 8 * TAU
        tw = w[:, None] / (self.r * 7) * TAU / 2
        r = self.r * (.80 + .30 * np.abs(np.cos(a[None] - tw)))
        self.lf.set(p[:, None] + (X[:, None] * np.cos(a)[None, :, None] + Y[:, None] * np.sin(a)[None, :, None]) * r[..., None],
                    self.r * 6, s[-1])


def wraps(name, mat, parent, count, R, z0, z1, tilt, seed, half=.034, thick=.022, sq=1.08, dR=.014, fz=0, fzc=(.5, .48, .43)):
    """Cloth strips wound round and round, each pass overlapping the last (turban and sash)."""
    r = np.random.default_rng(seed)
    out = []
    for k in range(count):
        nu, nv = 24, 120
        lf = Loft(f'{name}{k}', nu, nv, mat, parent, 0)
        q = k / max(count - 1, 1)
        tl, az = r.uniform(.4, 1.) * tilt * (1 if k % 2 else -1), r.uniform(0, TAU)
        ph = r.uniform(0, TAU, 5)
        a = np.arange(nv + 1) / nv * TAU
        b = np.arange(nu) / nu * TAU
        A, B = np.meshgrid(a, b, indexing='ij')
        rad = R(q) + dR * (k % 3 - 1) + .006 * np.sin(2 * A + ph[0]) + .004 * np.sin(5 * A + ph[1])
        zc = z0 + (z1 - z0) * q + tl * np.sin(A + az) + .006 * np.sin(3 * A + ph[2])
        w = half * (1 + .22 * np.sin(2 * A + ph[3]))
        t = thick * (1 + .20 * np.sin(3 * A + ph[4]))
        # pleats twist slowly along the strip, so it reads as gathered cloth and not as a hose
        f1 = 5 * B + 2.6 * np.sin(A + ph[1]) + A
        pl = 1 + .30 * (1 - 2 * np.abs(np.sin(f1 / 2)) ** .75) + .08 * np.sin(9 * B - 2 * A + ph[2])
        rr = rad + np.cos(B) * t * pl
        g = np.stack([np.cos(A) * rr, np.sin(A) * rr * sq, zc + np.sin(B) * w * (1 + .06 * np.sin(7 * A + ph[0]))], -1)
        lf.set(g, .26, R(q) * TAU)
        if fz:
            lf.fuzz(int(fz), fzc, seed + k, .010)
            lf.fuzz_update(g)
        out.append((lf, g))
    return out


class Squirrel:
    L_ARM, L_FORE, L_THIGH, L_SHIN = .36, .36, .36, .36

    def __init__(self, name, wool='red', coat=(.19, .16, .07), stripe=None, sash=('stripe', (.34, .045, .035), (.62, .50, .30)),
                 scarf=('jamana', (.56, .52, .44), (.030, .027, .025)), pipe=CREAM, trim=(.055, .034, .022), seed=1, detail=1.0, shape='normal', stache=None, brow=False, tilt=(.15, 0, 0)):
        self.name, self.seed, self.d = name, seed, detail
        B = dict(scale=1., head=1., eye=1., ear=1., cheek=1., jowl=1., puff=0., calm=0., muzzle=1., width=1., leg=1., arm=1., limb=1., torso=.62, neck=0., belly=0.,
                 hunch=0., open_=0., turban=1., tail=1., stance=1.)
        B.update(SHAPE[shape])
        self.B, self.wool, self.stache, self.brow, self.tilt = B, wool, stache, brow, tilt
        self.TL = B['torso'] + .04
        self.L_ARM, self.L_FORE = .33 * B['arm'], .33 * B['arm']
        self.L_THIGH, self.L_SHIN = .27 * B['leg'], .25 * B['leg']
        self.HIP = .16 + .415 * B['leg']
        self.w = min(1.6, detail ** -.5)        # fewer fibres on distant puppets, each a little thicker
        self.F = {k: V(*v) for k, v in FUR[wool].items()}
        self.root = empty(name)
        self.root.scale = [B['scale']] * 3
        self.m_coat = mat_felt(name + '_coat', coat, stripe)
        self.m_trou = mat_felt(name + '_trou', tuple(c * .88 for c in coat), stripe)
        self.m_shirt = mat_cloth(name + '_shirt', (.66, .60, .48), thread=170)
        self.m_sash = mat_cloth(name + '_sash', sash[1], sash[2], sash[0], thread=150)
        self.m_scarf = mat_cloth(name + '_scarf', scarf[1], scarf[2], scarf[0], thread=170)
        self.m_yarn = mat_felt(name + '_yarn', pipe)
        self.m_trim = mat_felt(name + '_trim', trim)
        self.trim = trim
        self.sz = (-.085, .055) if B['belly'] > .06 else (-.030, .120)                  # the sash sits under a big belly
        zm = (np.linspace(*self.sz, 5) + .06) / self.TL
        self.R0 = float(np.interp(zm, PROF, B['rx']).mean()) + .014
        self.R1 = float(np.interp(zm, PROF, B['ry']).mean()) + .014
        self.m_canvas = mat_cloth('sq_canvas', (.20, .17, .09), thread=110)
        self.m_leather = mat_simple('sq_leather', (.09, .040, .016), .55, bump=.5, scale=45)
        self.m_bead = mat_simple('sq_bead', (.62, .60, .56), .22, 1.)
        self._head()
        self._tail()
        import hands
        self.arm_path = {}
        self.hand = {sd: hands.Hand(self, sd) for sd in 'RL'}
        self.handR, self.handL = self.hand['R'].ob, self.hand['L'].ob
        self.shoeR, self.shoeL = self._paw('R'), self._paw('L')
        self._clothes(coat, sash)

    # --------------------------------------------------------------- felt
    def felt(self, ob, count, colfn, seed, length=.013, groom=None, halo=.06, mask=None, halo_len=1.9, mix=0., rad=.00075, lift=.20):
        """Needle-felted surface: a dense mat of short crossed fibres plus a thin halo of strays."""
        g = groom or (lambda p: np.stack([wob(p, seed, 9, 1), wob(p, seed + 1, 9, 1), wob(p, seed + 2, 9, 1)], 1))
        fur(ob, int(count * self.d), length, colfn, seed, g, lift=lift, mess=.95, radius=rad * self.w, mask=mask, npts=4, curl=1.1, mix=mix)
        hl = (lambda p: length(p) * halo_len) if callable(length) else length * halo_len
        ho = fur(ob, int(count * halo * self.d), hl, colfn, seed + 7, g, lift=.42, mess=1.0, radius=.00036, mask=mask,
                 npts=6, curl=1.3, mix=mix)
        return ho

    def coat(self, ob, count, colfn, seed, length, groom, lift=.16, mess=.34, rad=.00078, mask=None, clump=.35, guard=.10, mix=.006):
        """Animal coat: dense lying underfur, then longer guard hairs that catch the light."""
        ln = length if callable(length) else (lambda p: np.full(len(p), length))
        fur(ob, int(count * self.d), ln, colfn, seed, groom, lift=lift, mess=mess, radius=rad * self.w, mask=mask, npts=5, curl=.18, mix=mix,
            clump=clump, root=.34, tipc=1.22, var=.30, lock=18)
        return fur(ob, int(count * guard * self.d), lambda p: ln(p) * 1.75, colfn, seed + 7, groom, lift=(lambda p: lift(p) + .10) if callable(lift) else lift + .10,
                   mess=mess * 1.2, radius=rad * .62 * self.w, mask=mask, npts=6, curl=.25, mix=mix, root=.55, tipc=1.60, var=.30)

    # --------------------------------------------------------------- head
    def _headcol(self, p):
        F, B = self.F, self.B
        x, y, z = np.abs(p[:, 0]) / B['width'], p[:, 1], p[:, 2]
        n, m = wob(p, 7, 20, 3), wob(p, 8, 60, 2)
        k = np.clip(smooth(-.08, .13, z) + n * .22, 0, 1)[:, None]
        c = (F['side'] * (1 - k) + F['top'] * k) * (1 + m[:, None] * .14)

        def lay(c, col, w):
            w = np.clip(w, 0, 1)[:, None]
            return c * (1 - w) + col * w

        def spot(cx, cy, cz, r0, r1, sy=1.):
            d = np.sqrt((x - cx) ** 2 + ((y - cy) * sy) ** 2 + (z - cz) ** 2) + n * .010
            return smooth(r1, r0, d)
        ex, ey, ez = self.E
        My = self.My
        if self.wool == 'chip':
            # striped face: the bands run from the nose, over and under the eye, back to the ear
            arc = z - ez - .10 * np.clip(y - ey, -.3, .4) * np.where(y > ey, .55, .35) + n * .004
            face = smooth(.030, .055, x) * smooth(My + .07, My + .14, y) * smooth(.20, .10, y)

            def band(z0, h):
                return smooth(h, h * .55, np.abs(arc - z0)) * face
            c = lay(c, F['gold'] * 1.05, smooth(-.12, -.22, y) * .7)
            c = lay(c, F['light'], band(.048, .022))
            c = lay(c, F['dark'] * 1.1, band(.080, .015) * .9)
            c = lay(c, F['dark'] * 1.1, band(.002, .020) * .85)
            c = lay(c, F['light'], band(-.046, .024))
            c = lay(c, F['dark'] * 1.3, band(-.082, .014) * .8)
            c = lay(c, F['dark'], smooth(.020, .008, x + n * .004) * smooth(.06, .10, z) * .85)
            c = lay(c, F['light'] * .92, smooth(-.105, -.150, z + n * .02) * smooth(.06, -.06, y))
            c = lay(c, F['light'] * .85, spot(.030, My + .035, -.105, .030, .070))
            c = lay(c, F['pink'] * .8 + F['light'] * .2, spot(0, My, -.060, .016, .050))
            return np.clip(c, .003, 1)
        c = lay(c, F['dark'] * 1.7, spot(.04, .02, .20, .04, .20) * .45)                                  # darker crown
        c = lay(c, F['gold'] * 1.05, spot(.070, ey - .085, ez - .075, .030, .100) * .80)                   # golden cheek in front of the eye
        c = lay(c, F['gold'] * .9 + F['side'] * .3, spot(.0, My + .10, .0, .02, .09) * .55)               # sandy bridge of the nose
        c = lay(c, F['gold'] * .55 + F['light'] * .45, spot(ex + .005, ey, ez, .050, .078) * .55)         # pale skin round the eye
        if B['puff']:
            c = lay(c, F['gold'] * 1.15, spot(.100, -.150, -.078, .025, .095) * .62)
        c = lay(c, F['light'], spot(.030, My + .024, -.090, .034, .072))                                  # white whisker pads
        c = lay(c, F['light'], smooth(-.092, -.122, z + n * .014) * smooth(.02, -.09, y) * smooth(.120, .060, x + n * .02))    # white chin and throat
        c = lay(c, F['pink'], spot(0, My - .006, -.068, .006, .026) * .7)
        c = lay(c, F['dark'] * 1.6, smooth(.006, .002, x) * smooth(My + .04, My + .01, y) * smooth(-.082, -.090, z) * smooth(-.128, -.116, z) * .8)
        return np.clip(c, .003, 1)

    def _head(self):
        nm, F, B = self.name, self.F, self.B
        self.head = empty(nm + '_head', self.root)
        ck, jw, mz, W = B['cheek'], B['jowl'], B['muzzle'], B['width']
        My = self.My = -.200 - .072 * mz             # tip of the nose
        self.E = V(.108 * W + .012 * (ck - 1), -.146, .044)
        both = lambda c, r, e=(0, 0, 0): [((sg * c[0] * W, c[1], c[2]), (r[0] * W, r[1], r[2]), (e[0], e[1], e[2] * sg)) for sg in (1, -1)]
        q = lambda f: My + f * (-.10 - My)            # position along the muzzle: 0 nose .. 1 brow
        ells = [((0, .060, .040), (.148 * W, .205, .172)),
                ((0, -.080, .022), (.112 * W, .170, .118)),
                ((0, q(.75), -.024), (.082 * W, .110, .080)),
                ((0, q(.34), -.056), (.056 * W, .070, .054)),
                ((0, q(.62), -.112), (.058 * W, .085, .046)),
                ((0, .085, -.22), (.112 * W, .112, .18)),
                ((0, .120, -.085), (.112 * W, .120, .150))]
        ells += both((.027, q(.30), -.086), (.036, .046, .033)) + both((.017, q(.12), -.070), (.022, .026, .022))
        ells += both((.076 * ck, -.062, -.070), (.080 * ck, .140, .098 * (.6 + .4 * ck)), (0, 0, .34))
        ells += both((.052 * jw, .000, -.145), (.098 * jw, .125 * (.5 + .5 * jw), .092 * jw))
        cm = B['calm']                               # 1 = no frowning brow: the ridge sits higher and further back
        ells += both((.082, -.130 + .010 * cm, .040), (.046, .070, .062), (0, 0, .62))
        ells += both((.076, -.124 + .034 * cm, .090 + .016 * cm), (.044, .070 - .012 * cm, .024), (0, 0, .62))
        if B['puff']:                                # full cheek pouches beside the muzzle, as if stuffed with walnuts
            f = B['puff']
            ells += both((.070 + .022 * f, -.118 - .006 * f, -.082), (.050 + .024 * f, .066 + .020 * f, .052 + .022 * f), (0, 0, .30))
        core = blob(nm + '_skull', ells, voxel=.0100, smooth_it=12, parent=self.head)
        co, tr, no = mesh_arrays(core.data)              # seat the eye exactly in the skin
        k = np.argmin(np.linalg.norm((co - self.E) - ((co - self.E) @ V(1, 0, 0))[:, None] * V(1, 0, 0), axis=1) + 9 * (co[:, 0] < 0))
        self.E = V(co[k, 0] - .017 * B['eye'], self.E[1], self.E[2])
        paint(core, self._headcol)
        E, er = self.E, .0500 * B['eye']

        def face_lay(p):
            """Hair lies back from the nose, over the skull and down the cheeks, like a real squirrel."""
            w = np.stack([wob(p, 31 + q, 9, 1) for q in range(3)], 1)
            away = nrm(p - V(0, My - .05, -.055)) * V(1, 1, .8)
            back = np.stack([p[:, 0] * .9, np.full(len(p), .9), -.42 * smooth(.05, -.10, p[:, 2]) + .05], 1)
            k = smooth(My + .16, My + .03, p[:, 1])[:, None]
            return back * (1 - k) + away * k + .16 * w

        def mask(p):
            d = np.sqrt((np.abs(p[:, 0]) - E[0]) ** 2 + ((p[:, 1] - E[1]) * .92) ** 2 + ((p[:, 2] - E[2]) * 1.05) ** 2)
            # keep the hair clear of the inner upper corner, where it would read as a frown
            inn = B['calm'] * smooth(.0, -.03, np.abs(p[:, 0]) - E[0]) * smooth(.0, .02, p[:, 2] - E[2])
            return smooth(er * (1.06 + .16 * inn), er * (1.26 + .20 * inn), d) * smooth(-.40, -.30, p[:, 2])
        self.coat(core, 95000, self._headcol, self.seed, mask=mask, groom=face_lay, rad=.00115, clump=.62, guard=.16, mess=.30,
                  length=lambda p: .0150 + .022 * smooth(My + .04, .05, p[:, 1]) + .012 * smooth(-.04, -.15, p[:, 2]) * smooth(-.16, .0, p[:, 1]),
                  lift=lambda p: .09 + .12 * smooth(My + .05, -.02, p[:, 1]))
        # whiskers
        wr = np.random.default_rng(self.seed + 77)
        for sg in (1, -1):
            for q_ in range(7):
                a, b = wr.uniform(-.35, .45), wr.uniform(.13, .22)
                p0 = V(sg * wr.uniform(.040, .054), My + wr.uniform(.030, .050), -.086 + wr.uniform(-.016, .016))
                d = nrm(V(sg, .35 + wr.uniform(-.1, .2), a * .6))
                Cord(f'{nm}_wh{sg}{q_}', 10, mat_simple('sq_whisker', (.30, .24, .18), .4), self.head, .00085).set(
                    [p0 + d * b * t + V(0, .02, -.05) * t * t for t in np.linspace(0, 1, 6)])
        if self.stache is not None:
            self._moustache(V(*self.stache))
        if self.brow:
            for sg in (1, -1):
                br = blob(f'{nm}_brow{sg}', [((sg * .010 * i_, .010 * i_, -.0011 * i_ * i_), (.012, .012, .010)) for i_ in range(-3, 4)], .005, 3, self.head)
                br.location = (sg * (E[0] - .010), E[1] - .034, E[2] + .062)
                bc = lambda p: np.tile(F['light'] * .95, (len(p), 1))
                paint(br, bc)
                fur(br, 1500, .027, bc, self.seed + 210 + sg, lambda p, sg=sg: np.tile(V(sg * .9, -.5, .15), (len(p), 1)), lift=.45, mess=.5, radius=.0008, npts=6,
                    curl=.9, clump=.6, root=.7)
        eye = mat_simple('sq_eye', (.005, .0035, .0025), .03, coat=1.)
        self.lids = []
        for s in (1, -1):
            c = V(s * E[0], E[1], E[2])
            out = Vector((s * (.68 - .05 * B['calm']), -.73, .08 + .05 * B['calm'])).normalized()
            self.eyeyaw = math.degrees(math.atan2(abs(out.x), -out.y))
            q = out.to_track_quat('-Y', 'Z')
            bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=28, radius=er * .98)
            e = bpy.context.object
            e.name = f'{nm}_eye{s}'
            e.data.shade_smooth()
            e.data.materials.append(eye)
            e.parent = self.head
            e.location = c
            # raised tan felt eyelid, slightly almond, rolled by hand round the bead
            vs, fs = [], []
            nu, nv = 44, 12
            for i in range(nu):
                a = TAU * i / nu
                ca, sa = math.cos(a), math.sin(a)
                R = er * (.97 + .30 * abs(ca) ** 5)               # almond: drawn out to the corners
                for j in range(nv):
                    b = TAU * j / nv
                    t = .0088 * B['eye'] * (1 + .18 * math.sin(3 * a + s) + .30 * sa)
                    vs.append((ca * (R + t * math.cos(b)), -er * (.40 - .55 * abs(ca) ** 3) - t * 1.0 * math.sin(b), sa * (R + t * math.cos(b)) * .90))
            for i in range(nu):
                for j in range(nv):
                    k, h = (i + 1) % nu, (j + 1) % nv
                    fs.append((i * nv + j, k * nv + j, k * nv + h, i * nv + h))
            me = bpy.data.meshes.new(nm + '_ring')
            me.from_pydata(vs, [], fs)
            me.shade_smooth()
            ring = link(bpy.data.objects.new(f'{nm}_ring{s}', me), self.head)
            ring.location = c
            ring.rotation_mode = 'QUATERNION'
            ring.rotation_quaternion = q

            def rcol(p):
                n = wob(p, 12, 90, 2)[:, None]
                return F['gold'] * (1.05 + .3 * n) * .52 + F['light'] * .62
            paint(ring, rcol)
            self.felt(ring, 5000, rcol, self.seed + 60 + s, .0036, halo=.02)
            # sliding lid for blinks
            vs, fs = [], []
            nu, nv = 56, 26
            for j in range(nv + 1):
                th = math.pi / 2 * j / nv
                for i in range(nu):
                    a = TAU * i / nu
                    vs.append((er * 1.04 * math.sin(th) * math.cos(a), er * 1.04 * math.sin(th) * math.sin(a), er * 1.04 * math.cos(th)))
            for j in range(nv):
                for i in range(nu):
                    k = (i + 1) % nu
                    fs.append((j * nu + i, (j + 1) * nu + i, (j + 1) * nu + k, j * nu + k))
            me = bpy.data.meshes.new(nm + '_lid')
            me.from_pydata(vs, [], fs)
            me.shade_smooth()
            lid = link(bpy.data.objects.new(nm + '_lid', me), self.head)
            lid.location = c

            def lcol(p):
                """Tan felt lid with a stitched-looking dark lash line, a downward curve when the eye is shut."""
                q = nrm(p)
                ph = np.degrees(np.arccos(np.clip(q[:, 2], -1, 1)))
                az = np.abs(np.degrees(np.arctan2(q[:, 0], -q[:, 1])))
                ln = (smooth(7.5, 4.0, np.abs(ph - 47 + .0009 * az ** 2)) * smooth(128, 105, az))[:, None]
                base = (F['side'] * .55 + F['gold'] * .48) * (1 + .18 * wob(p, 21, 70, 2)[:, None])
                return base * (1 - ln) + F['dark'] * .45 * ln
            paint(lid, lcol)
            self.felt(lid, 5000, lcol, self.seed + 70 + s, .0038, halo=.02)
            self.lids.append((lid, s))
        # barely-there pink felt nose
        nose = blob(nm + '_nose', [((.007, 0, 0), (.010, .008, .007)), ((-.007, 0, 0), (.010, .008, .007)),
                                   ((0, 0, -.007), (.008, .008, .009))], .003, 3, self.head)
        tipv = co[(np.abs(co[:, 0]) < .012) & (np.abs(co[:, 2] + .064) < .010)]
        nose.location = (0, float(tipv[:, 1].min()) - .003, -.062)
        paint(nose, lambda p: np.tile(F['pink'] * .8, (len(p), 1)))
        # ears: tall felt leaves, thin pink inside, red rolled rim, long wispy tips
        self.ears = []
        for s in (1, -1):
            chip = self.wool == 'chip'
            H, nu, nv = (.125 if chip else .285) * B['ear'], 16, 24
            ew = (.066 if chip else .064) * (.5 + .5 * B['ear'])

            def half(t):
                return ew * (math.sin(math.pi * min(1., .10 + .90 * t ** .80)) ** (.5 if chip else .66)) * (1 - (.05 if chip else .30) * t) + .003
            vs, fs = [], []
            for j in range(nv + 1):
                t = j / nv
                for i in range(nu + 1):
                    a = i / nu * 2 - 1
                    vs.append((a * half(t), -.040 * a * a + .030 * math.sin(math.pi * t) + .012 * math.sin(9 * t + a * 3) * .3, t * H))
            for j in range(nv):
                for i in range(nu):
                    o = j * (nu + 1) + i
                    fs.append((o, o + 1, o + nu + 2, o + nu + 1))
            me = bpy.data.meshes.new(nm + '_ear')
            me.from_pydata(vs, [], fs)
            me.shade_smooth()
            ear = link(bpy.data.objects.new(nm + '_ear', me), self.head)
            ear.location = (s * (.136 if chip else .146) * W, .050, .125 if chip else .120)
            so = ear.modifiers.new('t', 'SOLIDIFY')
            so.thickness = .010
            so.offset = -1

            def earcol(p):
                t = np.clip(p[:, 2] / H, 0, 1)
                hw = np.array([half(q) for q in t])
                e_ = np.clip(smooth(.82, .98, np.abs(p[:, 0]) / hw) + smooth(.80, .95, t) + smooth(.10, .0, t), 0, 1)[:, None]
                st = wob(p * V(1, 1, .12), 15, 160, 2)[:, None]
                return (F['pink'] * .95 + F['light'] * .48) * 1.30 * (1 + .28 * st) * (1 - e_) + F['side'] * e_

            def back(p):
                return np.tile(F['side'], (len(p), 1)) * (1 + .2 * wob(p, 16, 40, 2)[:, None])

            def upw(p):
                return np.stack([.35 * wob(p, 17, 30, 1), .2 * wob(p, 18, 30, 1), np.ones(len(p))], 1)
            paint(ear, earcol)
            ear.data.materials[0] = mat_ear()
            fur(ear, int(2600 * self.d), .010, lambda p: earcol(p) * 1.5, self.seed + 3 + s, upw, lift=-.16, mess=.45, radius=.0006 * self.w, npts=4)
            o2 = fur(ear, int(9000 * self.d), .014, back, self.seed + 9 + s, upw, lift=.22, mess=.6, radius=.0007 * self.w, npts=4)
            o2.location.y = .010
            rim = Cord(f'{nm}_rim{s}', 70, mat_skin(), ear, .0066)
            ed = [(-half(t), -.040 + .030 * math.sin(math.pi * t), t * H) for t in np.linspace(0, 1, 30)]
            rim.set(ed + [(-x, y, z) for x, y, z in ed[::-1]])
            at = rim.lf.ob.data.attributes.new('fcol', 'FLOAT_COLOR', 'POINT')
            at.data.foreach_set('color', np.tile([*F['side'], 1.], len(rim.lf.ob.data.vertices)))
            rim.lf.ob.data.update()
            rc = lambda p: np.tile(F['side'] * .55 + F['top'] * .35, (len(p), 1))
            self.felt(rim.lf.ob, 7000, rc, self.seed + 90 + s, .006, halo=.05, groom=upw)
            # wispy tip: long combed roving that rises in separated locks
            tip = lambda p: smooth(H * .72, H * .95, p[:, 2])
            fur(ear, int((60 if chip else 1100) * self.d), .02 if chip else .088, rc, self.seed + 95 + s, lambda p: np.stack([p[:, 0] * 1.2 + .16 * wob(p, 19, 60, 1), .10 * wob(p, 20, 50, 1), np.ones(len(p))], 1),
                lift=.0, mess=.13, radius=.0008, mask=tip, npts=7, curl=.10, raw=True)
            self.ears.append((ear, s))
        self._turban()

    def _moustache(self, col):
        """A proud uncle's moustache: two combed locks that sweep out from the nose and curl up."""
        nm, My = self.name, self.My
        for sg in (1, -1):
            pth = [V(sg * (.006 + .138 * t), My - .008 + (.085 - .070 * max(0., self.B['cheek'] - 1.)) * t * t, -.090 - .034 * math.sin(t * 2.6) + .062 * t ** 3) for t in np.linspace(0, 1, 9)]
            b = blob(f'{nm}_mo{sg}', [(p, (.019 * (1 - .75 * i / 8) + .003,) * 3) for i, p in enumerate(pth)], .0045, 3, self.head)
            c = lambda p: np.tile(col, (len(p), 1)) * (1 + .25 * wob(p, 3, 80, 2)[:, None])
            paint(b, c)
            P = np.array(pth)
            T = nrm(np.gradient(P, axis=0))
            fur(b, int(6500 * self.d), .036, c, self.seed + 220 + sg, lambda p: T[np.argmin(((p[:, None] - P[None]) ** 2).sum(2), 1)], lift=.10, mess=.22,
                radius=.00085, npts=6, curl=.12, clump=.5, root=.6, tipc=1.25)

    def _turban(self):
        """Kurdish jamana: a cotton scarf wound round a small cap, with a tail and hanging tassels."""
        nm, r = self.name, np.random.default_rng(self.seed + 50)
        self.turban = empty(nm + '_turban', self.head)
        self.turban.location = (0, .012, .166)
        self.turban.rotation_euler = self.tilt
        k_ = self.B['turban']
        self.turban.scale = (.90 * k_, .92 * k_, .72 * k_)            # wide and low, like a real jamana
        cap = Loft(nm + '_cap', 48, 14, self.m_scarf, self.turban, .008)
        a = np.arange(48) / 48 * TAU
        g = np.empty((15, 48, 3))
        for j in range(15):
            t = j / 14 * math.pi / 2
            rr = .150 * math.cos(t) ** .8 + .002 + .006 * np.sin(6 * a + 3 * t) * math.cos(t)
            g[j] = np.stack([rr * np.cos(a), rr * 1.08 * np.sin(a), .05 + .155 * math.sin(t) + .010 * np.sin(3 * a + 2) * math.cos(t)], 1)
        cap.set(g, 1., .30)
        wraps(nm + '_wrap', self.m_scarf, self.turban, 9, lambda q: .166 - .045 * abs(q - .30) ** 1.4, -.012, .135, .030,
              self.seed + 50, half=.036, thick=.031, dR=.012, fz=1800 * self.d)
        self.scarf_tail = empty(nm + '_sct', self.turban)
        self.scarf_tail.location = (.120, .145, .02)
        lf = Loft(nm + '_tailcloth', 14, 26, self.m_scarf, self.scarf_tail, .004, closed=False)
        gg = np.empty((27, 15, 3))
        for j in range(27):
            t = j / 26
            x = np.arange(15) / 14 - .5
            gg[j] = np.stack([.05 + .050 * math.sin(t * 2.3) + .016 * np.sin(x * 14 + 1.5 + 2 * t), x * (.055 + .075 * t),
                              -t * .33 + .008 * np.sin(x * 5)], 1)
        lf.set(gg, .14, .33)
        # knotted cotton fringe
        for i in range(12):
            q = gg[-1, 0] + (gg[-1, -1] - gg[-1, 0]) * i / 11
            c = Cord(f'{nm}_fr{i}', 14, self.m_yarn, self.scarf_tail, .0032)
            c.set([q + V(r.uniform(-.004, .004) * m, r.uniform(-.005, .005) * m, -.012 * m) for m in range(6)])
        for i in range(9):          # short tassels along the brow side
            A = math.radians(-62 + 11 * i) if self.seed % 2 else math.radians(-118 - 11 * i)
            p = V(math.cos(A) * .192, math.sin(A) * .192 * 1.08, -.026)
            c = Cord(f'{nm}_ts{i}', 12, self.m_yarn, self.turban, .0030)
            c.set([p + V(0, 0, -.009 * m) + V(math.cos(A), math.sin(A), 0) * .002 * m + r.normal(0, .0012, 3) * m for m in range(5)])

    # --------------------------------------------------------------- tail
    def _tail(self):
        """A plume of curled wool roving: lumpy locks, not combed hair."""
        nm, F = self.name, self.F
        r = np.random.default_rng(self.seed + 33)
        self.tail = empty(nm + '_tail', self.root)
        ctrl = np.array([(0, 0, 0), (0, .17, -.04), (0, .36, .10), (0, .42, .42), (0, .34, .72), (0, .40, .98), (0, .60, 1.08)])
        t = np.linspace(0, len(ctrl) - 1.001, 34)
        i = t.astype(int)
        f = (t - i)[:, None]
        p0, p1, p2, p3 = ctrl[np.maximum(i - 1, 0)], ctrl[i], ctrl[i + 1], ctrl[np.minimum(i + 2, len(ctrl) - 1)]
        pts = .5 * (2 * p1 + (p2 - p0) * f + (2 * p0 - 5 * p1 + 4 * p2 - p3) * f * f + (-p0 + 3 * p1 - 3 * p2 + p3) * f ** 3)
        R = np.array([.040 + (.070 if self.wool == 'chip' else .128) * math.sin(math.pi * min(1, k / 33 * .86 + .06)) ** .7 for k in range(34)])
        ells = [(p, (a, a, a)) for p, a in zip(pts, R)]
        for _ in range(130):
            k = r.integers(4, 34)
            d = nrm(r.normal(size=3))
            s = r.uniform(.034, .070) * (.6 if self.wool == 'chip' else 1.)
            ells.append((pts[k] + d * R[k] * r.uniform(.86, 1.12), (s, s, s * r.uniform(1., 1.5)), (r.uniform(-.6, .6), r.uniform(-.6, .6), 0)))
        core = blob(nm + '_tailcore', ells, .013, 3, self.tail)

        def col(p):
            n, m = wob(p, 5, 16, 2)[:, None] * .5 + .5, wob(p, 6, 55, 2)[:, None]
            if self.wool == 'chip':
                st = smooth(.030, .050, np.abs(p[:, 0]) + .012 * m[:, 0])[:, None]
                return (F['dark'] * 1.4 * (1 - st) + (F['side'] * .8 + F['light'] * .2) * st) * (.95 + .25 * m)
            return (F['side'] * n + F['top'] * (1 - n)) * (1.02 + .28 * m)
        T = nrm(np.gradient(pts, axis=0))

        def groom(p):
            j = np.argmin(((p[:, None] - pts[None]) ** 2).sum(2), 1)
            return T[j] * .6 + .9 * np.stack([wob(p, 41 + q, 17, 1) for q in range(3)], 1)
        paint(core, col)
        fur(core, int(100000 * self.d), .040, col, self.seed + 30, groom, lift=.16, mess=.80, radius=.0010 * self.w, npts=9, curl=1.3, crimp=.15, clump=.45, root=.36, tipc=1.35)
        fur(core, int(20000 * self.d), .050, col, self.seed + 31, groom, lift=.30, mess=.75, radius=.00055, npts=9, curl=1.3, crimp=.14, clump=.55, root=.6, tipc=1.5)

    # ------------------------------------------------------- hands, paws
    def _hand(self, side):
        """Wire fingers wrapped in dark red yarn."""
        s = 1 if side == 'L' else -1
        nm, F = f'{self.name}_hand{side}', self.F
        h = empty(nm, self.root)
        ells = [((0, 0, -.045), (.040, .024, .048)), ((0, .0, .015), (.036, .033, .058))]
        ells += [((-s * .040, -.012, -.048), (.015, .018, .024))]
        core = blob(nm + '_c', ells, .006, 3, h)

        def col(p):
            k = smooth(.02, -.08, p[:, 2])[:, None]
            return (F['side'] * (1 - k) + (F['top'] * .55 + F['dark'] * .6) * k) * (1 + .2 * wob(p, 9, 70, 2)[:, None])
        paint(core, col)
        self.coat(core, 11000, col, self.seed + 40 + s, .016, lambda p: np.tile(V(0, .1, -1), (len(p), 1)), lift=.14)
        my = mat_felt(self.name + '_finger', tuple(F['top'] * .60 + F['dark'] * .55))
        paths = []
        for k in range(4):
            x = (k - 1.5) * .0255
            ln = .004 * (1.5 - abs(k - 1.5))
            paths.append([(x * .8, .0, -.070), (x, -.004, -.096 - ln), (x, -.016, -.121 - ln), (x, -.038, -.128 - ln), (x, -.056, -.114), (x, -.058, -.092)])
        paths.append([(-s * .034, -.004, -.040), (-s * .050, -.022, -.058), (-s * .047, -.044, -.072), (-s * .038, -.056, -.080)])
        for k, pt in enumerate(paths):
            sm, _ = bezier_path([V(*q) for q in pt], 40, .45)
            c = Cord(f'{nm}_f{k}', 40, my, h, .0100)
            c.set(sm)
            for e in (sm[0], sm[-1]):
                bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=9, radius=.0098)
                o = bpy.context.object
                o.data.shade_smooth()
                o.data.materials.append(my)
                o.parent = h
                o.location = e
            c.lf.fuzz(int(420 * self.d), tuple(F['top']), self.seed + 44 + k, .008)
            c.lf.fuzz_update(c.lf.grid)
        return h

    def _paw(self, side):
        """Long bare squirrel foot; origin at the ankle, sole at z=-.12."""
        nm, F = f'{self.name}_paw{side}', self.F
        h = empty(nm, self.root)
        ells = [((0, .010, .045), (.046, .052, .17)), ((0, .022, -.072), (.050, .070, .046)), ((0, -.090, -.088), (.052, .125, .031))]
        for k in range(4):
            x = (k - 1.5) * .027
            ells.append(((x, -.220 + .012 * abs(k - 1.5) ** 2, -.096), (.0135, .056, .018)))
        core = blob(nm + '_c', ells, .0085, 3, h)

        def col(p):
            k = smooth(-.10, -.22, p[:, 1])[:, None]
            return (F['side'] * (1 - k) + F['top'] * .8 * k) * (1 + .25 * wob(p, 9, 45, 2)[:, None])
        paint(core, col)
        self.coat(core, 26000, col, self.seed + 48, lambda p: .010 + .020 * smooth(-.08, .03, p[:, 2]),
                  lambda p: np.stack([0 * p[:, 0], -.25 - .9 * smooth(-.03, -.08, p[:, 2]), -1. + .9 * smooth(-.03, -.08, p[:, 2])], 1), lift=.16)
        claw = mat_simple('sq_claw', (.035, .024, .016), .35, coat=.4)
        for k in range(4):
            x = (k - 1.5) * .027
            y0 = -.268 + .012 * abs(k - 1.5) ** 2
            ln = Loft(f'{nm}_cl{k}', 8, 6, claw, h, 0, subd=0)
            g = np.empty((7, 8, 3))
            for j in range(7):
                t = j / 6
                a = np.arange(8) / 8 * TAU
                rr = .0055 * (1 - t) ** .7 + .0003
                g[j] = np.stack([x + rr * np.cos(a), np.full(8, y0 - .030 * t), -.094 - .016 * t * t + rr * np.sin(a)], 1)
            ln.set(g)
        return h

    # ------------------------------------------------------------ clothes
    def _open(self, q):
        """Half width of the jacket opening (part of a full turn) at height q; a big belly pushes it apart."""
        return float(.012 + .085 * smooth(.42, 1., q) + self.B['open_'] * (1 - .6 * smooth(.45, 1., q)))

    def _clothes(self, coat, sash):
        nm = self.name
        self.nT = 72

        # jacket: front centre is u=.75 (-Y); the opening widens toward the neck
        def openV(u, v):
            return abs((u - .75 + .5) % 1 - .5) < self._open(v)
        self.jacket = Loft(nm + '_jacket', self.nT, 34, self.m_coat, self.root, .016, skip=openV)
        self.shirt = Loft(nm + '_shirt', 64, 24, self.m_shirt, self.root, .005)
        self.pelvis = Loft(nm + '_pelvis', 48, 14, self.m_trou, self.root, .01)
        self.collar = [Loft(f'{nm}_lapel{s}', 6, 26, self.m_trim, self.root, .013, closed=False) for s in (0, 1)]
        self.slv = {s: Loft(f'{nm}_slv{s}', 40, 70, self.m_coat, self.root, .013) for s in 'LR'}
        for lf in self.slv.values():
            me = lf.ob.data
            me.materials.append(self.m_trim)
            me.polygons.foreach_set('material_index', (np.arange(len(me.polygons)) // lf.nu >= 57).astype(np.int32))
        self.cuff = {s: Loft(f'{nm}_cuff{s}', 30, 7, self.m_shirt, self.root, .006) for s in 'LR'}
        self.leg = {s: Loft(f'{nm}_leg{s}', 60, 72, self.m_trou, self.root, .012) for s in 'LR'}
        self.strap = Loft(nm + '_strap', 4, 120, self.m_leather, self.root, .010, closed=False)
        for lf, cnt in [(self.jacket, 9000), (self.pelvis, 1500)] + [(x, 6000) for x in self.slv.values()] + \
                [(x, 8000) for x in self.leg.values()] + [(x, 1500) for x in self.collar]:
            lf.fuzz(int(cnt * self.d), self.trim if lf in self.collar else coat, self.seed + 200, .011)
        # sash: strips wound over the coat, plus a knot with hanging fringed ends
        r = np.random.default_rng(self.seed + 21)
        self.sash = []
        for k in range(6):
            lf = Loft(f'{nm}_sash{k}', 24, 120, self.m_sash, self.root, 0)
            lf.fuzz(int(900 * self.d), sash[1], self.seed + 21 + k, .010)
            self.sash.append((lf, r.uniform(.4, 1.) * .012 * (1 if k % 2 else -1), r.uniform(0, TAU), r.uniform(0, TAU, 5)))
        self.waist = SimpleNamespace(grid=None, nu=120, nv=6, cols=120, off=0., closed=True, skip=None)
        self.belt = Loft(nm + '_belt', 4, 96, self.m_leather, self.root, .010, closed=False)      # carries the pouches
        knot = self.knot = empty(nm + '_knot', self.root)
        kb = Loft(nm + '_knb', 18, 16, self.m_sash, knot, 0)
        a, b = np.meshgrid(np.arange(17) / 16 * math.pi, np.arange(18) / 18 * TAU, indexing='ij')
        w = 1 + .16 * np.sin(4 * b + 3 * a)
        kb.set(np.stack([.040 * np.sin(a) * np.cos(b) * w, .030 * np.sin(a) * np.sin(b) * w, .042 * np.cos(a)], -1), .2, .12)
        r = np.random.default_rng(self.seed + 22)
        self.klink = Loft(f'{nm}_klink', 10, 14, self.m_sash, self.root, .006, closed=False)      # the cloth between the wound sash and the knot
        self.kends = []
        for e in range(2):
            lf = Loft(f'{nm}_kend{e}', 10, 18, self.m_sash, self.root, .004, closed=False)
            fr = [(Cord(f'{nm}_kf{e}{i}', 10, self.m_yarn, self.root, .0032), r.normal(0, .0025, 3)) for i in range(8)]
            self.kends.append((lf, fr))
        # cream yarn piping, hand stitches and bead buttons
        C = lambda n, k, rr=.0100, dash=0: Cord(f'{nm}_{n}', k, self.m_yarn, self.root, rr, dash)
        self.pipe_lapel = [C(f'pl{s}', 90) for s in (0, 1)]
        self.stitch_lapel = [C(f'sl{s}', 80, .0036, 2) for s in (0, 1)]
        self.pipe_slv = {s: [C(f'ps{s}{k}', 70) for k in range(3)] for s in 'LR'}
        self.stitch_slv = {s: C(f'ss{s}', 110, .0036, 2) for s in 'LR'}
        self.tie_leg = {s: C(f'tl{s}', 60, .0085) for s in 'LR'}
        self.stitch_leg = {s: C(f'st{s}', 130, .0036, 2) for s in 'LR'}
        self.pipe_neck = C('pn', 80, .0088)
        self.beads = []
        for k in range(8):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=.0130)
            o = bpy.context.object
            o.data.shade_smooth()
            o.data.materials.append(self.m_bead)
            o.parent = self.root
            self.beads.append(o)
        self.pouches = [(self._pouch(f'{nm}_pouch{k}'), (k - 1) * .068) for k in range(3)]
        self.pk = min(1., .30 + 1.06 * self.TL)                                         # the little one has little pouches
        self.zp = max(.235 * self.TL / .66, self.sz[1] + .040 + .0825 * self.pk)      # and they hang clear of the sash

    def _pouch(self, name):
        root = empty(name, self.root)

        def box(nm, c, s, mat, bev=.012):
            bpy.ops.mesh.primitive_cube_add(size=1)
            o = bpy.context.object
            o.name = nm
            o.scale = s
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            o.location = c
            b = o.modifiers.new('b', 'BEVEL')
            b.width = bev
            b.segments = 3
            o.data.shade_smooth()
            o.data.materials.append(mat)
            o.parent = root
            return o
        box(name + 'a', (0, -.026, 0), (.098, .052, .165), self.m_canvas)
        box(name + 'b', (0, -.032, .045), (.105, .058, .072), self.m_canvas)
        box(name + 'c', (0, -.063, .006), (.018, .007, .090), self.m_leather, .003)
        z, y = .012, -.0625
        for k, (p, q) in enumerate([((-.046, y, .076), (-.046, y, z)), ((-.046, y, z), (.046, y, z)), ((.046, y, z), (.046, y, .076))]):
            Cord(f'{name}s{k}', 26, self.m_yarn, root, .0030, 2).set([V(*p), (V(*p) + V(*q)) / 2, V(*q)])
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=.009, location=(0, -.068, -.028))
        o = bpy.context.object
        o.data.materials.append(self.m_bead)
        o.parent = root
        return root

    # --------------------------------------------------------------- pose
    def pose(self, loc=(0, 0, 0), yaw=0., hip=None, lean=0., side=0., twist=0.,
             head=(0, 0, 0), head_off=(0, 0, 0), hands=None, fingers=None, feet=None, knee_pole=None, elbow=None,
             blink=0., ears=(0, 0), tail=(0, 0), scarf=0., breath=0., boil=0, gun=None, gun_ob=None,
             grips=((0, 0, -.10), (.62, 0, -.03)), rifle=False):
        """Pose the puppet. Angles in radians. gun: 4x4 in puppet space; hands follow the gun grips."""
        self.root.location = loc
        self.root.rotation_euler = (0, 0, yaw)
        B, TL = self.B, self.TL
        hip = V(*(hip or (0, 0, self.HIP)))
        lean = lean + B['hunch'] + .05
        # spine: lean about X (forward = -Y), side about Y, twist about Z
        Rs = np.array(Euler((lean, side, 0)).to_matrix())
        Rc = Rs @ np.array(Euler((0, 0, twist)).to_matrix())
        neck = hip + Rs @ V(0, -.01, TL - .06)
        nv = self.jacket.nv
        t = np.linspace(0, 1, nv + 1)
        ang = np.arange(self.nT) / self.nT * TAU
        rx = np.interp(t, PROF, B['rx']) * (1 + breath * .02)
        ry = np.interp(t, PROF, B['ry']) * (1 + breath * .045)
        cy = lambda q: -B['belly'] * np.exp(-((np.asarray(q, float) - .30) / .26) ** 2)

        def torso(q, A, k=1., lift=0.):
            """Point(s) on the chest at height q (0 hem .. 1 neck) and angle A."""
            R = Rs @ np.array(Euler((0, 0, twist * q)).to_matrix())
            p = np.stack(np.broadcast_arrays(np.cos(A) * (np.interp(q, t, rx) * k + lift), np.sin(A) * (np.interp(q, t, ry) * k + lift) + cy(q),
                                             -.06 + TL * q), -1)
            return hip + p @ R.T
        def tor(q, A, lift=0., k=1.):
            """torso() for whole arrays of heights and angles."""
            q, A = np.broadcast_arrays(np.asarray(q, float), np.asarray(A, float))
            x, y = np.cos(A) * (np.interp(q, t, rx) * k + lift), np.sin(A) * (np.interp(q, t, ry) * k + lift) + cy(q)
            c, s_ = np.cos(twist * q), np.sin(twist * q)
            return hip + np.stack([x * c - y * s_, x * s_ + y * c, -.06 + TL * q], -1) @ Rs.T
        zr, at = np.repeat(-.06 + TL * t, self.nT), np.tile(ang, nv + 1)
        flat = np.stack([np.cos(at), np.sin(at), zr * 2.2], 1)
        # thick felt makes few, broad folds: drag lines from the armpits and a slump over the sash
        ph = zr * 19 + 2.6 * wob(flat, self.seed + 63, 1.5, 2) + 1.7 * np.abs(np.cos(at))
        w = wob(flat, self.seed + 60, 2.4, 2) * .008 + (1 - 2 * np.abs(np.sin(ph / 2)) ** .7) * .011 * smooth(-.4, .4, wob(flat, self.seed + 64, 1.7, 2))
        zs0, zs1 = self.sz
        w += .016 * np.exp(-((zr - zs1 - .055) / .040) ** 2)                              # blouses out above the sash ...
        tight = smooth(zs1 + .040, zs1 + .005, zr)                                       # ... and is held in by it
        zb = self.zp                                                                      # the leather belt presses a shallow groove
        w = w * (1 - .55 * np.exp(-((zr - zb) / .035) ** 2)) - .006 * np.exp(-((zr - zb) / .035) ** 2)
        W = (w * (1 - tight) - .010 * tight).reshape(nv + 1, self.nT)
        self.jacket.set(tor(t[:, None], ang[None], W), 1.35, .66)

        slope = np.gradient(ry, t) / TL

        def clear(p, w):
            """Middle line of a sleeve, kept its own thickness away from the coat. w: how much, along the arm."""
            x = (p - hip) @ Rs
            q = (x[:, 2] + .06) / TL
            q_ = np.clip(q, 0, 1)
            c, s_ = np.cos(twist * q_), np.sin(twist * q_)
            X, Y = x[:, 0] * c + x[:, 1] * s_, -x[:, 0] * s_ + x[:, 1] * c - cy(q)
            gap = (VP[3] + .30 * np.abs(cy(q))) * np.sqrt(1 + np.interp(q_, t, slope) ** 2)               # round bellies and shoulders slope: more room there
            e = np.sqrt((X / (np.interp(q_, t, rx) + gap)) ** 2 + (Y / (np.interp(q_, t, ry) + gap)) ** 2) + 1e-6
            k = 1 + (np.maximum(1 / e, 1) - 1) * w * smooth(1.16, .98, q)
            X, Y = X * k, Y * k + cy(q)
            return hip + np.stack([X * c - Y * s_, X * s_ + Y * c, x[:, 2]], 1) @ Rs.T

        def fold(q, A):
            """How far the coat's folds stand out at height q, angle A."""
            a_, q_ = (np.asarray(A, float) / TAU % 1) * self.nT, np.clip(q, 0, 1) * nv
            i, j = a_.astype(int) % self.nT, np.minimum(q_.astype(int), nv - 1)
            u, v = a_ - np.floor(a_), q_ - j
            k = (i + 1) % self.nT
            return (W[j, i] * (1 - u) + W[j, k] * u) * (1 - v) + (W[j + 1, i] * (1 - u) + W[j + 1, k] * u) * v

        def outside(q, A):
            """Lift that clears everything worn there: coat, open shirt front, lapels."""
            q, A = np.broadcast_arrays(np.asarray(q, float), np.asarray(A, float))
            u = np.abs((A / TAU + .25 + .5) % 1 - .5)
            hf = .012 + .085 * smooth(.42, 1., q) + B['open_'] * (1 - .6 * smooth(.45, 1., q))
            wd = .012 + .078 * np.sin(np.pi * np.minimum(1, .10 + (q - .40) / .60 * .72))
            l = np.where(u < hf - .006, -.010, fold(q, A) + .017)
            return np.where((q > .39) & (u > hf - .014) & (u < hf + wd + .010), np.maximum(l, .039), l)

        def band(lf, q, A, width, gap):
            """Leather lying on the clothes: spans hollows, never sinks into a fold. q, A: closed path."""
            n = len(A) - 1
            l = np.max([outside(q + d, A) for d in (-width / TL / 2, 0., width / TL / 2)], 0)[:n]
            l = np.max([np.roll(l, d) for d in range(-3, 4)], 0)
            k = np.exp(-(np.arange(-5, 6) / 2.6) ** 2)
            l = sum(np.roll(l, d) * k_ for d, k_ in zip(range(-5, 6), k / k.sum()))
            l = np.r_[l, l[:1]] + gap
            mid = tor(q, A, l)
            tan = nrm(np.roll(mid[:n], -1, 0) - np.roll(mid[:n], 1, 0))
            tan = np.r_[tan, tan[:1]]
            nout = nrm(tor(q, A, l + .02) - mid)
            up = nrm(np.cross(nout, tan))
            e = np.linspace(.5, -.5, 5)
            lf.set(mid[:, None] + up[:, None] * (e * width)[None, :, None] - nout[:, None] * (.004 * (2 * e) ** 2)[None, :, None], width, 1.7)
            return l
        # gathered cotton shirt
        a2 = np.arange(64) / 64 * TAU
        gs = np.stack([torso(q, a2, (.965 if B['open_'] else .93) if q < .95 else 1.0, .004 * np.sin(a2 * 17 + 2 * np.sin(q * 9)) + (.010 if q > 1.01 else 0))
                       for q in np.linspace(.02 if B['open_'] else .35, 1.07, 25)])
        self.shirt.set(gs, 1.3, .5)
        self.pipe_neck.set(torso(1.055, np.linspace(0, TAU, 60), 1.0, .020))
        # lapels follow the V opening, piped and stitched
        for s, lf in enumerate(self.collar):
            sg = 1 if s else -1
            gl = np.empty((27, 7, 3))
            for j in range(27):
                q = .40 + .60 * j / 26
                hf = self._open(q)
                wd = .012 + .078 * math.sin(math.pi * min(1, .10 + j / 26 * .72))
                A = (-.25 + sg * (hf - .008 + wd * np.arange(7) / 6)) * TAU
                gl[j] = torso(q, A, 1., .012 + .012 * np.sin(np.pi * np.arange(7) / 6))
            Nl = nrm(gl - (hip + Rs @ V(0, 0, .3)))
            qe = np.linspace((zs1 + .06) / TL, .395, 9)
            Ae = (-.25 + sg * np.array([self._open(q) + .003 for q in qe])) * TAU
            self.pipe_lapel[s].set(np.concatenate([tor(qe, Ae, fold(qe, Ae) + .020), (gl[0] + Nl[0] * .011)[1:6], gl[:, 6] + Nl[:, 6] * .011]))
            self.stitch_lapel[s].set(gl[2:, 4] + Nl[2:, 4] * .0145)
            lf.set(gl if sg > 0 else gl[:, ::-1], .1, .45)
        for k, o in enumerate(self.beads):       # two rows of bead buttons
            sg = 1 if k % 2 else -1
            q = .30 + .055 * (k // 2) if k < 4 else .66 + .10 * ((k - 4) // 2)
            A = (-.25 + sg * (self._open(q) + (.028 if k < 4 else .110) + .004 * (k // 2))) * TAU
            o.location = tor(q, A, float(fold(q, A)) + .024 if k < 4 else .046)
        # the sash: strips wound over whatever the coat does underneath
        a, b = np.arange(121) / 120 * TAU, np.arange(24) / 24 * TAU
        A_, B_ = np.meshgrid(a, b, indexing='ij')
        zb0 = zs0 - .030                                  # lower edge of the sash
        for k, (lf, tl, az, ph) in enumerate(self.sash):
            e = k / 5
            zc = zs0 + (zs1 - zs0) * e + tl * np.sin(a + az) + .005 * np.sin(3 * a + ph[2])
            hug = np.max([fold((zc + .06 + d) / TL, a) for d in (-.02, 0., .02)], 0)
            lift = hug + .034 + .008 * math.sin(math.pi * e) + .005 * (k % 3 - 1) + .004 * np.sin(2 * a + ph[0]) + .003 * np.sin(5 * a + ph[1])
            wd = .028 * (1 + .22 * np.sin(2 * A_ + ph[3]))
            th = .017 * (1 + .20 * np.sin(3 * A_ + ph[4]))
            f1 = 5 * B_ + 2.6 * np.sin(A_ + ph[1]) + A_          # pleats twist slowly along the strip: gathered cloth, not a hose
            pl = 1 + .30 * (1 - 2 * np.abs(np.sin(f1 / 2)) ** .75) + .08 * np.sin(9 * B_ - 2 * A_ + ph[2])
            z_ = zc[:, None] + np.sin(B_) * wd * (1 + .06 * np.sin(7 * A_ + ph[0]))
            lf.set(tor((z_ + .06) / TL, A_, lift[:, None] + np.cos(B_) * th * pl), .26, self.R0 * TAU)

        # the outside of the whole sash as one tube, for wool that has to lie on top of it (clearfur)
        zz = np.linspace(zs0 - .034, zs1 + .034, 7)
        hug = np.max([fold((zz[:, None] + .06 + d) / TL, a[None, :-1]) for d in (-.02, 0., .02)], 0)
        self.waist.grid = tor((zz[:, None] + .06) / TL, a[None, :-1], hug + .034 + .024)

        def cinch(g, Q):
            """Trouser cloth is gathered in under the sash and billows out below it."""
            p = (g - hip) @ Rs
            q_ = np.clip((p[..., 2] + .06) / TL, 0, 1)
            y0 = cy((p[..., 2] + .06) / TL)
            x, y = p[..., 0] / (np.interp(q_, t, rx) - .008), (p[..., 1] - y0) / (np.interp(q_, t, ry) - .008)
            e = np.sqrt(x * x + y * y) + 1e-6
            free = 1.
            if hip[2] > .85 * self.HIP:                                 # walking: at the side and behind, no cloth climbs over the sash
                free = 1 - smooth(-.55, -.20, y) * (1 - smooth(.0, .07, zb0 - p[..., 2]))
            lim = 1 + 1.5 * smooth(-.012, .20, zb0 - p[..., 2]) + 3 * smooth(.20, .52, Q) * free
            f = (e - .05 * np.logaddexp(0, (e - lim) / .05)) / e
            p = np.stack([p[..., 0] * f, y0 + (p[..., 1] - y0) * f, p[..., 2]], -1)
            return hip + p @ Rs.T
        # pelvis of the baggy trousers
        a3 = np.arange(48) / 48 * TAU
        gp = np.stack([hip + np.stack([np.cos(a3) * (self.R0 - .016) * math.cos((1 - q) * 1.45) ** .55 * 1.02,
                                       np.sin(a3) * (self.R1 - .016) * math.cos((1 - q) * 1.45) ** .55 + float(cy(.0)) * .7, np.full(48, -.24 + .26 * q)], 1)
                       for q in np.linspace(0, 1, 15)])
        gp += (wob(gp.reshape(-1, 3) - hip, self.seed + 70, 14, 2) * .010).reshape(15, 48, 1)
        self.pelvis.set(cinch(gp, np.zeros(gp.shape[:2])), 1.4, .4)            # the seat goes in under the sash too, however far the body leans
        # ---- head
        self.head.matrix_local = Matrix.Translation(V(*head_off)) @ self.headat(hip, lean, side, twist, head)
        for lid, s in self.lids:
            # open: tucked behind the felt ring; closed: swung down over the bead
            cm = self.B['calm']                       # calm: tucked right behind the ring, square to the eye
            op = -48 - 20 * cm
            yw = 60 + (self.eyeyaw - 60) * max(cm, blink)
            lid.rotation_euler = (math.radians(op + (74 - op) * blink), 0, s * math.radians(yw))
        for (ear, s), tw in zip(self.ears, ears):
            ear.rotation_euler = (-.06 + tw * .30, s * (.12 + tw * .08), s * (.10 + tw * .25))
        self.scarf_tail.rotation_euler = (scarf * .5, scarf * .25, 0)
        # ---- tail
        self.tail.matrix_local = Matrix.Translation(hip + V(0, .15, -.10)) \
            @ Euler((tail[0], tail[1] * .5, tail[1])).to_matrix().to_4x4() @ Matrix.Scale(B['tail'], 4)
        # ---- arms
        shx, shz = float(np.interp(.80, t, rx)) * .98, -.06 + .805 * TL
        sh = {'L': hip + Rc @ V(shx, .0, shz), 'R': hip + Rc @ V(-shx, .0, shz)}
        hm, round_ = {}, {}
        if gun is not None:
            G = Matrix(gun)
            if gun_ob is not None:
                gun_ob.parent = self.root
                gun_ob.matrix_parent_inverse = Matrix.Identity(4)
                gun_ob.matrix_local = G
            Gr = np.array(G.to_3x3().normalized())
            thick = float(np.linalg.norm(np.array(G.to_3x3())[:, 0]))
            for sd, gp_ in zip('RL', grips):
                if hands and sd in hands:
                    continue
                round_[sd] = .030 * thick
                if rifle and gp_[0] > .05:
                    gp_, round_[sd] = (gp_[0], gp_[1], .003), .037 * thick
                hm[sd] = self._grip(sd, np.array(G @ Vector(gp_)), Gr, sh[sd], rifle)
        for sd, h in (hands or {}).items():
            hm[sd] = Matrix(h)
        for sd, hob in (('L', self.handL), ('R', self.handR)):
            s = 1 if sd == 'L' else -1
            held = gun is not None and not (hands and sd in hands)
            rear = held and rifle and grips['RL'.index(sd)][0] < .05
            do = dict(shape='trigger' if rear else 'grip' if held else 'rest', r=round_.get(sd, .030)) | ((fingers or {}).get(sd) or {})
            if sd not in hm:
                hm[sd] = Matrix.Translation(sh[sd] + V(s * .10, -.05, -.62)) @ Euler((.1, 0, -s * 1.15)).to_matrix().to_4x4()
            self.hand[sd].set(**do)
            hm[sd] = Matrix(hm[sd]) @ Matrix.Translation(Vector(V(0, -.030, -.092) - self.hand[sd].contact(**do)))     # put the pads, or the pinch, where the scene says
            shape = do.get('other') if do.get('mix', 0) > .5 and do.get('other') else do.get('shape', 'rest')
            touch = np.array(hm[sd] @ Vector(self.hand[sd].contact(**do)))                # the pads stay exactly here while the wrist finds its place

            def reach(m):
                """Shoulder, elbow, wrist for a hand at m. The arm has one length and keeps it."""
                wrist = np.array(m.translation)
                across = float(smooth(.10, -.16, s * ((wrist - hip) @ Rc)[0]))
                pole = (elbow or {}).get(sd, V(s * .75, .45, -.75) * (1 - across) + V(s * VP[9], VP[0], VP[1]) * across)
                el, w2 = ik(sh[sd], wrist, self.L_ARM, self.L_FORE, Rc @ V(*pole))
                return el, w2, wrist, across

            def bent(m, sol=None):
                el, w2, _, _ = sol or reach(m)
                return float(np.arccos(np.clip(nrm(w2 - el) @ -nrm(np.array(m.to_3x3())[:, 2]), -1, 1)))

            def swing(m, axis, k):
                c = Vector(touch)
                return Matrix.Translation(c) @ Matrix.Rotation(k, 4, Vector(axis)) @ Matrix.Translation(-c) @ m
            if bent(hm[sd]) > WRIST:
                M3 = np.array(hm[sd].to_3x3().normalized())
                free = M3[:, 0] if shape in ('grip', 'trigger', 'hook') else M3[:, 1]     # round a bar the hand may turn round the bar; lying on something it may turn on the spot
                far = 1.75 if shape in ('grip', 'trigger', 'hook') else .70 if shape == 'paper' else 1.05
                K = np.linspace(-far, far, 43)
                C = np.array([max(0., bent(swing(hm[sd], free, k)) - WRIST) ** 2 + .012 * k * k for k in K])
                i = int(np.clip(np.argmin(C), 1, len(K) - 2))
                den = C[i - 1] - 2 * C[i] + C[i + 1]
                k = K[i] + (K[1] - K[0]) * float(np.clip(.5 * (C[i - 1] - C[i + 1]) / den if den > 1e-9 else 0., -.5, .5))
                hm[sd] = swing(hm[sd], free, k)
                if shape not in ('grip', 'trigger', 'hook'):
                    tip = 1.3 if shape in ('hang', 'spread') else .85 if shape in ('pinch', 'twirl', 'cup', 'point') else .12 if shape == 'paper' else .45     # a pinch may tilt a lot, a hand lying on the clothes only a little
                    for _ in range(4):
                        el, w2, _, _ = sol = reach(hm[sd])
                        over = bent(hm[sd], sol) - WRIST
                        if over < .01 or tip <= 0:
                            break
                        h_ = -nrm(np.array(hm[sd].to_3x3())[:, 2])
                        ax = np.cross(h_, nrm(w2 - el))
                        if np.linalg.norm(ax) < 1e-5:
                            break
                        k = min(over * .8, tip)
                        tip -= k
                        hm[sd] = swing(hm[sd], nrm(ax), k)
            el, w2, wrist, across = reach(hm[sd])
            self.bones = getattr(self, 'bones', {}); self.bones[sd] = (sh[sd], el, w2)
            self.short = getattr(self, 'short', {}); self.short[sd] = float(np.linalg.norm(w2 - wrist))        # how far the arm falls short of what it holds
            hob.matrix_local = mh = Matrix.Translation(w2 - wrist) @ hm[sd]           # reading matrix_local back would give the last pose
            self._sleeve(sd, sh[sd], el, w2, Rc, np.array(mh.to_3x3().normalized())[:, 2], clear, across)
        # ---- legs
        legs_ = {}
        for sd, sob in (('L', self.shoeL), ('R', self.shoeR)):
            s = 1 if sd == 'L' else -1
            f = (feet or {}).get(sd, (s * .135 * B['stance'], -.02, 0, 0, s * .24))
            ankle = V(f[0], f[1], f[2] + .12)
            hj = hip + V(s * .100 * B['stance'], float(cy(0)) * .5, -.06)
            kp = (knee_pole or {}).get(sd, V(s * .35, -1, .2))
            kn, an = ik(hj, ankle, self.L_THIGH, self.L_SHIN, kp)
            sob.matrix_local = ms = Matrix.Translation(an) @ Euler((f[3], 0, f[4])).to_matrix().to_4x4() @ Matrix.Scale(1.16, 4)
            legs_[sd] = (hj, kn, an, np.array(ms.to_3x3().normalized())[:, 2])
            self._trouser(sd, *legs_[sd][:3], cinch, legs_[sd][3])
        # ---- one closed strap over the right shoulder, and the belt with the pouches, both lying on the clothes
        qp = (self.zp + .06) / TL
        A = np.linspace(-math.pi, math.pi, 121)
        band(self.strap, qp + (.955 - qp) * (.5 - .5 * np.cos(A)), A, .046, .001)
        A = np.linspace(0, TAU, 97)
        l = band(self.belt, np.full(97, qp), A, .036, .010)
        for p, u in self.pouches:
            A = (-.25 + u * 1.3) * TAU
            pos = tor(qp, A, float(np.interp(A % TAU, np.linspace(0, TAU, 97), l)) + .006)
            nx = tor(qp, A, .3) - tor(qp, A, .2)
            press = 0.                                                                    # an arm that lies across a pouch presses it in: it never comes out through the sleeve
            for path in getattr(self, 'arm_path', {}).values():
                rel = np.asarray(path)[12:-2] - pos
                deep = rel @ nrm(nx)
                aside = np.linalg.norm(rel - deep[:, None] * nrm(nx), axis=1)
                press = max(press, float(np.max((.074 * self.pk - .040 - deep) * smooth(.135, .075, aside) * (deep > -.05))))
            pos = pos - nrm(nx) * min(press, .040)
            p.matrix_local = Matrix.Translation(pos) @ Matrix(Rs).to_4x4() \
                @ Euler((-.06, 0, math.atan2(*(nx @ Rs)[[1, 0]]) + math.pi / 2)).to_matrix().to_4x4() @ Matrix.Scale(self.pk, 4)
        # ---- the knot hangs straight down and rests on the trousers, not inside them
        sitting = hip[2] < .85 * self.HIP
        A = -math.pi / 2 + .06 if sitting else -1.09
        qk = ((zs0 + zs1) / 2 - .01 + .06) / TL
        pos = tor(qk, A, float(fold(qk, A)) + .062)
        n = tor(qk, A, .3) - tor(qk, A, .2)
        n = nrm(V(n[0], n[1], 0))
        lat = V(-n[1], n[0], 0)
        cloth = Cloth([self.leg['L'].grid, self.leg['R'].grid, self.pelvis.grid], pos, lat, n)
        # a lifted or bent thigh comes out in front of the knot: the knot rides up and lies on top of it
        kx, kz = np.meshgrid(np.linspace(-.036, .036, 7), np.linspace(-.036, .036, 7))
        over = float(np.max(cloth(kx, kz)))
        ride = .050 * float(smooth(-.02, .07, over))
        push = float(np.max(cloth(kx, kz - ride))) + .016
        push = .012 * float(np.logaddexp(0, push / .012)) if push > -.06 else 0.
        if not sitting and push > .004:                                        # walking: the knot stays at the belt and presses the soft cloth of the thigh in
            ride, push = .30 * ride, .30 * push
            at = pos + V(0, 0, ride) + push * n

            def dent(g, Q):
                g = cinch(g, Q)
                rel = g - at
                x_, z_, o_ = rel @ lat, -rel[..., 2], rel @ n
                room = np.sqrt(x_ ** 2 + np.where(z_ > 0, z_ * .62, z_) ** 2)
                top = -.018 + 1.15 * np.logaddexp(0, (room - .046) / .012) * .012
                ease = np.logaddexp(0, (o_ - top) / .008) * .008 * (o_ > -.10)
                return g - ease[..., None] * n
            for sd, a_ in legs_.items():
                self._trouser(sd, *a_[:3], dent, a_[3])
            cloth = Cloth([self.leg['L'].grid, self.leg['R'].grid, self.pelvis.grid], pos, lat, n)
        pos = pos + V(0, 0, ride) + push * n
        L_ = np.concatenate([self.leg[x].grid.reshape(-1, 3) for x in 'LR']) - pos
        L_ = L_[(np.abs(L_ @ V(-n[1], n[0], 0)) < .060) & (L_[:, 2] < -.035) & (L_[:, 2] > -.25)]
        turn = math.atan2(n[1], n[0]) + math.pi / 2
        self.knot.matrix_local = Matrix.Translation(pos) @ Euler((0, -.5 * side + (1.15 if sitting else 0), turn)).to_matrix().to_4x4() @ Matrix.Diagonal((.78, .95, .97, 1) if sitting else (1, 1, 1, 1))
        # the ends lie over the swell of the trousers and fall free below it
        dz = np.linspace(0, .42, 106)
        zo = np.linspace(0, .30, 25)
        out_ = L_ @ n
        far = np.array([np.max(out_[np.abs(-L_[:, 2] - z) < .022], initial=-.2) for z in zo]) + .020
        far = np.maximum.accumulate(np.maximum(far, -.012))                    # cloth does not swing back in under the bulge ...
        far = np.minimum(far, .16)
        far = np.convolve(np.pad(far, 4, 'edge'), np.ones(9) / 9, 'valid')
        far -= far[0] * np.exp(-zo / .02)
        far = np.interp(dz, zo, far)
        lap = float(smooth(.02, .10, push))                                    # sitting: each end lies over its own thigh, a little apart
        far = np.minimum(far, -.012)                                           # the real trousers behind each thread decide, not the fattest place near by
        bed = Bed(cloth, ride, push)
        # the knot is tied in the sash itself: a gathered bit of it comes out from the wraps, over the lap and into the knot
        j, x = np.linspace(0, 1, 15)[:, None], np.arange(11)[None] / 10 - .5
        zk = -.056 * (1 - j) ** 1.3
        Xk = x * (.105 - .050 * j) * (.55 + .45 * self.pk)
        straight = (-.020 - push) * (1 - j) + .004 * j + .010 * np.sin(math.pi * j)
        ok = np.maximum(straight, cloth(Xk, zk - ride) - push + .014 * smooth(.0, .02, push)) if push > .004 else straight
        for _ in range(3):
            ok[1:-1] = np.maximum(ok[1:-1], .25 * ok[:-2] + .5 * ok[1:-1] + .25 * ok[2:])
        ok = ok + .0045 * np.sin(x * 21 + 1.2 * j + self.seed) * min(1., push / .03)
        self.klink.set(pos + Xk[..., None] * lat + ok[..., None] * n - (zk + 0 * x)[..., None] * V(0, 0, 1), .13, .10)

        def way(e, J):
            """Sideways: apart quickly over the lap, then straight down by their own weight, never like a ruler."""
            f = .05 * (1 + J) + .062 * lap * (1 - (1 - J) ** 2.4)
            return (e - .5) * f + lap * .0095 * np.sin(4.1 * J + (.5 if e else 2.5) + self.seed) * np.minimum(1, 3 * J)
        for e, (lf, fringe) in enumerate(self.kends):
            j = np.linspace(0, 1, 19)[:, None]
            x = np.arange(11) / 10 - .5
            long = (.18 + .04 * e) * self.pk * (1 + (.15 - .08 * e) * lap)
            J = np.interp(dz, np.linspace(0, long, 9), np.linspace(0, 1, 9))[:, None] * np.ones(11)
            for _ in range(3):                                                 # every thread of the end has its own way over the leg
                Xz = way(e, J) + x * (.035 + .055 * J) - .5 * side * dz[:, None]
                low = bed(Xz, dz[:, None]) + .012 + .004 * e
                up = np.maximum(far[:, None], low)
                up = np.where(up - far[:, None] < 1e-4, far[:, None], up)
                arc = np.concatenate([np.zeros((1, 11)), np.cumsum(np.hypot(np.diff(up, axis=0), np.diff(dz)[:, None]), 0)])
                arc = .5 * arc + .5 * arc.mean(1, keepdims=True)
                J = np.clip(arc / long, 0, 1)
            d = j[:, 0] * long
            z = np.stack([np.interp(d, arc[:, c], dz) for c in range(11)], 1)
            o = np.stack([np.interp(d, arc[:, c], up[:, c]) for c in range(11)], 1)
            X = way(e, j) + x * (.035 + .055 * j) - .5 * side * z
            Y = o + .012 + .006 * e + (.007 + .006 * lap * j) * np.sin(x * (12 - 3 * lap) + e + (2 + 2.2 * lap) * j)
            Y = np.maximum(Y, cloth(X, z - ride) - push + .016 + .005 * e)     # and never inside it
            gg = pos + X[..., None] * lat + Y[..., None] * n - z[..., None] * V(0, 0, 1)
            lf.set(gg, .10, .22)
            dn = nrm(gg[-1].mean(0) - gg[-3].mean(0))
            for i, (c, jit) in enumerate(fringe):
                q = gg[-1, 0] + (gg[-1, -1] - gg[-1, 0]) * i / 7
                row = np.array([q + jit * m + (dn * .5 + V(0, 0, -.5)) * .010 * m for m in range(5)])
                rel = row - pos
                fx, fz, fo = rel @ lat, -rel[:, 2], rel @ n
                row += np.maximum(0, cloth(fx, fz - ride) - push + .010 - fo)[:, None] * n
                c.set(row)

    def headat(self, hip, lean, side, twist, head):
        """Head matrix in puppet space (lean with hunch and slouch already in it). It nods, tips and turns on the top of the
        neck, under the back of the skull: a bow carries the face forward and down instead of pushing the chin into the chest."""
        B = self.B
        Rs = np.array(Euler((lean, side, 0)).to_matrix())
        nk = np.asarray(hip, float) + Rs @ V(0, -.01, self.TL - .06) + Rs @ V(0, -.050, (.165 + B['neck']) * B['head'])
        R = Matrix(Rs) @ Euler((0, 0, twist * .8)).to_matrix() @ Euler((-lean * .75 + head[0], head[1], head[2]), 'XYZ').to_matrix()
        R0 = Matrix(Rs) @ Euler((-lean * .75, 0, 0)).to_matrix()
        P = Vector((0, .055, -.165)) * B['head']
        return Matrix.Translation(Vector(nk) + R0 @ P - R @ P) @ R.to_4x4() @ Matrix.Scale(B['head'], 4)

    def _grip(self, sd, c, G, sh, rifle=False):
        """Hand matrix whose curled fingers wrap a gun part at c. G columns: barrel, side, up."""
        bar, up = G[:, 0], G[:, 2]
        if sd == 'R' and not rifle:         # pistol grip: palm behind it, fingers forward
            axis = nrm(up * .95 + bar * .25)
            reach = nrm(bar - axis * (bar @ axis))
            reach = nrm(reach * .34 - np.cross(axis, reach) * .94)      # wrist on the body side, clear of the stock
            x = -axis
        else:                               # handguard: palm underneath, fingers curl up
            axis = bar
            reach = nrm(c - sh)
            reach = nrm(reach - axis * (reach @ axis) + up * .35)
            x = axis if sd == 'L' else -axis
        # hand local: X = finger row, -Z = toward fingertips, -Y = palm normal
        z = -reach
        M = np.stack([x, np.cross(z, x), z], 1)
        # the curl centre sits at (0,-.030,-.092) in hand space
        m = Matrix(M).to_4x4()
        m.translation = c - M @ (V(0, -.044, -.100) if sd == 'R' and not rifle else V(0, -.030, -.092))
        return m

    def _sleeve(self, sd, sh, el, wr, Rc, up, clear=None, across=0.):
        """up: the way the wrist points; the last of the sleeve bends with it, so the arm never comes out through the cloth."""
        nv, nu = 70, 40
        s = 1 if sd == 'L' else -1
        d = nrm(wr - el)
        e = -nrm(up * .74 - d * .26)
        base, _ = bezier_path([sh - Rc @ V(s * .06, 0, -.01), sh + (el - sh) * .12, el, wr - e * VP[6], wr - e * .012], nv + 1, .42)
        d = e
        q = np.linspace(0, 1, nv + 1)
        weight = smooth(.10, .36, q) * (1 - smooth(VP[4] + .27 * (1 - across), VP[5] + .14 * (1 - across), q))
        original = clear(base, weight) if clear else base
        path, mid = _sleeve_path(original, base, el, self.B['limb'])
        if clear:
            path = clear(path, weight)              # a round elbow cuts the corner: out of the coat again
            for _ in range(6):
                path[9:54] += .24 * (path[8:53] + path[10:55] - 2 * path[9:54])
            slip = path[-1] - base[-1]               # a hand on a round belly: the sleeve was pushed off the wrist and a dark hole opened beside the shirt cuff
            path -= smooth(.70, .97, q)[:, None] * slip * max(0., 1 - .008 / max(np.linalg.norm(slip), 1e-9))
            self.arm_path[sd] = path

        X, Y = _sleeve_frames(path, original, Rc @ V(0, -1, .1))
        a = np.arange(nu) / nu * TAU
        # the last stretch is a wide turned-back cuff
        rad = np.interp(q, [0, .1, .3, .55, .80, .825, .85, .955, 1], [.080, .092, .083, .074, .064, .061, .0675, .064, .0575]) * np.interp(q, [.5, .8], [.4 + .6 * self.B['limb'], .75 + .25 * self.B['limb']])
        rad = np.where(q > .8, np.minimum(rad, np.interp(q, [.8, .85, .955, 1], [1., .0690, .0650, .0580])), rad)          # and its end is no wider on a thick arm
        bend = 1 - max(0., float(nrm(el - sh) @ d))
        el_q = np.linalg.norm(el - sh) / (np.linalg.norm(el - sh) + np.linalg.norm(wr - el))
        near = np.exp(-((q - el_q) / .15) ** 2)
        cuffz = 1 - smooth(.785, .84, q)
        amp = (.007 + .022 * near * (0.35 + bend) + .006 * smooth(.25, 0, q)) * cuffz + .0015
        Q, A = np.meshgrid(q, a, indexing='ij')
        pts3 = np.stack([np.cos(A).ravel(), np.sin(A).ravel(), Q.ravel() * 5], 1)
        ph = Q * 25 + 3.0 * wob(pts3, self.seed + 100 + s, 1.3, 2).reshape(Q.shape) + 1.5 * np.sin(A + s)
        gate = .25 + .75 * smooth(-.35, .4, wob(pts3, self.seed + 105 + s, 1.7, 2).reshape(Q.shape))
        fold = (1 - 2 * np.abs(np.sin(ph / 2)) ** .65) * gate
        soft = wob(pts3, self.seed + 80 + s, 1.6, 2).reshape(Q.shape)
        r = rad[:, None] * (1 + soft * .08 * cuffz[:, None]) + amp[:, None] * fold
        D = X[:, None] * np.cos(A)[..., None] + Y[:, None] * np.sin(A)[..., None]
        # The outside is taut. Two shallow gathers sit either side of the inner crease.
        turn = nrm(nrm(wr - el) - nrm(el - sh))
        inside = np.maximum(0., D @ turn) ** 2
        t = (Q - mid) / .105
        gathers = np.exp(-t*t) * np.cos(5*t + .45 * np.sin(A + s))
        strength = smooth(.02, 1., 1 - nrm(el - sh) @ nrm(wr - el))
        taper = rad.copy()
        for _ in range(8):
            taper[1:-1] = .25 * taper[:-2] + .5 * taper[1:-1] + .25 * taper[2:]
        cloth = taper[:, None] * (1 - .085 * strength * inside * gathers + .035 * soft) + .0045 * fold * (.35 + .65 * inside)      # felt, not a tube: soft gathers, a little uneven
        blend = smooth(.10, .22, q) * (1 - smooth(.705, .785, q))
        r += blend[:, None] * (cloth - r)
        # Soften the last traces of the old end folds where they meet the taut cloth.
        for _ in range(4):
            r[10:55] = .25 * r[9:54] + .5 * r[10:55] + .25 * r[11:56]
        g = path[:, None] + D * r[..., None]
        self.slv[sd].set(g, .52, .72)
        lay = g + D * np.interp(q, [0, .72, .82], [.016, .016, .008])[:, None, None]             # piping lies on the cloth
        ring = lambda j: np.concatenate([lay[j], lay[j, :1]])
        for c, j in zip(self.pipe_slv[sd], (7, 59, 69)):        # armhole, top of cuff, edge of cuff
            c.set(ring(j))
        self.stitch_slv[sd].set(lay[9:55, 6] - D[9:55, 6] * .002)
        a2 = np.arange(30) / 30 * TAU
        gc = np.stack([wr + d * [-.050, -.0388, -.0276, -.0164, -.0052, .006, .003, -.009][j] + (X[-1] * np.cos(a2)[:, None] + Y[-1] * np.sin(a2)[:, None])
                       * ([.0575, .0575, .057, .056, .0535, .0490, .0405, .0290][j] + .0015 * np.sin(9 * a2 + 1))[:, None] for j in range(8)])          # its edge rolls in and closes round the wrist: no dark hole
        self.cuff[sd].set(gc, .36, .08)

    def _trouser(self, sd, hj, kn, an, cinch, up):
        """up: the way the shin leaves the foot; wide cloth hangs over the knee and comes down round the shin."""
        nv, nu = 72, 60
        s = 1 if sd == 'L' else -1
        tall = hj[2] - an[2]
        h1 = min(.17, .46 * max(tall, .15))
        low = an + up * h1 - hj
        mid = hj + low * float(np.clip((kn - hj) @ low / (low @ low), .35, .75))
        kc = kn + (mid - kn) * .55 * float(smooth(.20, .29, tall))
        path, L = bezier_path([hj + V(-s * .02, 0, .05), kc, an + up * h1, an + up * .082], nv + 1, .45)
        T, X, Y = frames(path, V(1, 0, 0))
        q = np.linspace(0, 1, nv + 1)
        a = np.arange(nu) / nu * TAU
        rad = np.interp(q, [0, .2, .45, .7, .84, .925, .955, 1], [.140, .172, .182, .168, .138, .092, .062, .066]) * self.B['limb']
        bag = min(1., (.50 * L / rad.max()) ** .8)                   # short legs cannot fill a very wide bag
        rad = rad * (1 + (bag - 1) * np.interp(q, [0, .25, .84, .955], [0, 1, 1, 0]))
        Q, A = np.meshgrid(q, a, indexing='ij')
        pts3 = np.stack([np.cos(A).ravel(), np.sin(A).ravel(), Q.ravel() * 4], 1)
        soft = wob(pts3, self.seed + 90 + s, 1.8, 2).reshape(Q.shape)
        # long gathered pleats falling from the sash and bunching into the ankle tie
        pa = A * 5 + 2.0 * np.sin(Q * 4 + self.seed) + 1.3 * soft + s
        lon = (1 - 2 * np.abs(np.sin(pa)) ** .7) * (.010 + .010 * smooth(.35, 0., Q) + .014 * smooth(.60, .90, Q))
        ph = Q * 20 + 2.8 * wob(pts3, self.seed + 110 + s, 1.3, 2).reshape(Q.shape) + 1.5 * np.sin(A + s)
        gate = .2 + .8 * smooth(-.3, .5, wob(pts3, self.seed + 115 + s, 1.6, 2).reshape(Q.shape))
        cro = (1 - 2 * np.abs(np.sin(ph / 2)) ** .65) * gate * (.004 + .015 * np.exp(-((Q - .5) / .14) ** 2) + .012 * np.exp(-((Q - .84) / .09) ** 2))
        fade = 1 - smooth(.91, .955, Q) * .85
        r = rad[:, None] * (1 + soft * .10 * fade) + (lon + cro) * fade
        D = X[:, None] * np.cos(A)[..., None] + Y[:, None] * np.sin(A)[..., None]
        g = path[:, None] + D * r[..., None]
        g[..., 2] -= .040 * np.exp(-((Q - .82) / .10) ** 2)          # cloth slumps over the tie
        g = cinch(g, Q)
        g[..., 2] = np.maximum(g[..., 2], .035)
        self.leg[sd].set(g, 1.0, .85)
        lay = g + D * .015
        self.tie_leg[sd].set(np.concatenate([lay[69], lay[69, :1]]))
        i = 0 if s > 0 else nu // 2                                  # outer side seam
        self.stitch_leg[sd].set(lay[5:64, i])


def gun_matrix(pos, aim=(1, 0, 0), up=(0, 0, 1), scale=.8):
    a = nrm(aim)
    u = np.asarray(up, float)
    u = nrm(u - a * (u @ a))
    m = Matrix(np.stack([a, np.cross(u, a), u], 1) * scale).to_4x4()
    m.translation = pos
    return m
