"""Film 2: the approved cast, smooth stop-motion, every move landing on a real beat of the song.

blender -b --factory-startup --python film2.py -- <shots> <preview|still|test|final> [first-last | f1,f2,...]   (24 fps frame numbers)

All movement is a smooth function of time in seconds. It is photographed on twos (12 poses a second, like the reel);
fast moves get the frame in between as well, the way feature stop-motion studios do it.
"""
import bpy, sys, os, time, math, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import handmade as H
import film as F
import squirrel as S
import rifle as R
import numpy as np
from mathutils import Matrix, Vector, Euler
from film import V, smooth, wob

HERE = F.HERE
TAU = math.tau
HEARD = json.load(open(os.path.join(HERE, 'beats.json')))['heard']          # when each beat is really heard in the song (seconds)
CUT = {k: v[0] / 12 for k, v in F.CUTS.items()}
_src = open(os.path.join(HERE, 'models.py')).read()
_ns = {'math': math}
exec(_src[_src.index('CAST = {'):_src.index('\ndef shoot')], _ns)
CAST = _ns['CAST']


# ------------------------------------------------------------------ movement

def take(pos, fingers, palm):
    """A hand by what it does: where it touches, where the fingers point, where the palm looks. The thumb follows by itself, left or right."""
    f, p = nrm_(fingers), np.array(palm, float)
    return F.hold(Matrix.Identity(3), Matrix.Identity(4), tuple(pos), tuple(f), tuple(np.cross(p - f * (p @ f), f)))


def nrm_(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


def front(q, x, z):
    """A place on the front of the clothes, and the way it faces (after q was posed once, standing or sitting)."""
    P = np.concatenate([g.reshape(-1, 3) for g in (q.jacket.grid, q.shirt.grid, q.waist.grid)])

    def y(x, z):
        k = (np.hypot(P[:, 0] - x, P[:, 2] - z) < .045) & (P[:, 1] < 0)
        return float(np.sort(P[k, 1])[:4].mean()) if k.any() else -.2
    e = .05
    n = nrm_((y(x + e, z) - y(x - e, z), -2 * e, y(x, z + e) - y(x, z - e)))
    return np.array([x, y(x, z), z]) + n * .012, n


def on_front(q, x, z, fingers):
    """Open hand lying on the clothes."""
    p, n = front(q, x, z)
    f = np.array(fingers, float)
    return take(p, f - n * (f @ n), -n)


def hang(q, fwd=.06, out=.0, s=1):
    """The free arm (s=1 left, -1 right) hangs from the shoulder, soft at the elbow, palm to the leg. Like the puppets of the reel: rifle in one hand."""
    if not hasattr(q, 'sh0'):
        H.pose0(q)
        q.sh0 = np.array(q.bones['L'][0])
    k = q.B['arm']
    R_ = Euler((-fwd, 0, 0)).to_matrix()
    m = np.array((s, 1, 1))
    return take(m * np.array(Vector(q.sh0) + R_ @ Vector((.12 + out, -.10, -.60 * k))), m * np.array(R_ @ Vector((-.08, -.30, -1))), m * np.array(R_ @ Vector((-1, 0, .05))))


def fist(gm, at_=-.150):
    """The right hand round an upright rifle: palm on the outside, fingers round the front, thumb up behind the wood."""
    bar = np.array(gm.to_3x3().normalized())[:, 0]
    return F.hold(Matrix.Identity(3), Matrix.Identity(4), tuple(gm @ Vector((at_, 0, -.012))), (.42, -.90, .02), tuple(-bar))


FIST = dict(shape='grip', r=.034)
ONE = ((-.115, 0, -.012), (.26, 0, -.012))                                  # one fist on the wood below the lock


def laps(q, at_=.66, inn=0., **pose):
    """Open hands lying on the thighs of somebody who sits. inn: further to the inside of the leg."""
    H.pose0(q, **pose)
    out = {}
    for sd, s in (('L', 1), ('R', -1)):
        g = q.leg[sd].grid
        j = int(at_ * (len(g) - 1))
        c = g[j].mean(0)
        i = int(np.argmax((g[j] - c) @ nrm_((s * (.12 - inn), -.35, 1))))
        n = nrm_(g[j, i] - c)
        f = nrm_(g[j + 8].mean(0) - g[j - 8].mean(0)) + V(-s * .30, 0, 0)
        out[sd] = take(g[j, i] + n * .016, f - n * (f @ n), -n)
    return out


def at(t, *ks):
    """Smooth curve through (time, value, speed) keys: no corners, so nothing jerks."""
    if t <= ks[0][0]:
        return ks[0][1]
    for (a, x, u), (b, y, v) in zip(ks, ks[1:]):
        if t <= b:
            h = b - a
            s = (t - a) / h
            s2, s3 = s * s, s * s * s
            return (2 * s3 - 3 * s2 + 1) * x + (s3 - 2 * s2 + s) * h * u + (3 * s2 - 2 * s3) * y + (s3 - s2) * h * v
    return ks[-1][1]


def rise(t, h, d=.50):
    """0 to 1: gathers speed, arrives exactly at h and stays there."""
    return at(t, (h - d, 0, 0), (h, 1., .9 / d), (h + .10, 1.012, 0), (h + .40, 1., 0))


def turn(t, h, a, b, d=.40):
    return a + (b - a) * at(t, (h - d, 0, 0), (h, 1., .5 / d), (h + .12, 1.008, 0), (h + .34, 1., 0))


def ease(a, b, t):
    k = min(1., max(0., (t - a) / (b - a)))
    return k * k * k * (k * (6 * k - 15) + 10)


def groove(t, frm=0., skew=.88):
    """A pulse that peaks on each beat. Kept very small everywhere: the user does not want bouncing."""
    b = [HEARD[0] - .67] + HEARD
    k = max(0, int(np.searchsorted(b, t, 'right')) - 1)
    if k + 1 >= len(b):
        return 0.
    p = (t - b[k]) / (b[k + 1] - b[k])
    return ((1 + math.cos(TAU * p ** skew)) / 2) ** 1.25 * ease(frm, frm + .35, t)


def shut(t, *when):
    """Eyelids: quick down, a moment closed, slower up."""
    return max([0.] + [at(t, (w - .10, 0, 0), (w, 1, 0), (w + .05, 1, 0), (w + .22, 0, 0)) for w in when])


def follow(z, t):
    """Ears, tail and headscarf trail behind whatever the body just did."""
    sp = lambda lag: (z(t - lag) - z(t - lag - .08)) / .08
    a, b, c = sp(.03), sp(.10), sp(.15)
    lim = lambda x, m: m * math.tanh(x / m)
    return dict(ears=(lim(-.42 * a, .75),) * 2, tail=(lim(-.10 * c, .16), .50 + lim(-.22 * b, .42)), scarf=lim(.45 * b, .8))


# ------------------------------------------------------------------ people
def puppet(who, detail=.8):
    q = S.Squirrel(who, detail=detail, **CAST[who])
    q.gun = R.build_rifle('rf_' + who)
    q.belly0 = q.B['belly']
    R.cock(q.gun, .15)
    return q


def shoulder(q, x=-.30, z=.40, tilt=.10, size=1., back=.08):
    """Rifle upright beside the face."""
    y = -(np.interp(.55, S.PROF, q.B['ry']) + q.belly0 * .7 + .10)
    return S.gun_matrix((x, y, q.HIP + z * q.TL), (-tilt, back, 1), (-.7, -1, 0), scale=size)


# ------------------------------------------------------------------ the set: burlap, moss, wool mist, painted hills
def roll(name, x0, x1, y, z, r, seed, mat, twine, ties=4, sag=.86, tip=0.):
    """A stuffed burlap bolster tied round with twine."""
    rg = np.random.default_rng(seed)
    nu, nv = 84, 34 * (ties + 1)
    u = np.linspace(0, 1, nv + 1)
    cut = np.r_[0, (np.arange(1, ties + 1) + rg.uniform(-.24, .24, ties)) / (ties + 1), 1]
    pin = np.min(np.abs(u[:, None] - cut[None, 1:-1]), 1) if ties else np.ones(nv + 1)
    w = x1 - x0
    body = 1 - .15 * np.exp(-(pin * w / .026) ** 2) - .10 * np.exp(-(pin * w / .12) ** 2)
    end = np.sqrt(np.clip(1 - np.clip((np.abs(u - .5) * w - (w / 2 - .11)) / .11, 0, 1) ** 2, .0, 1))
    a = np.arange(nu) / nu * TAU
    X = x0 + w * u
    P = np.stack(np.broadcast_arrays(X[:, None], np.cos(a)[None], np.sin(a)[None]), -1)
    q = np.stack([X[:, None] * np.ones(nu), np.cos(a) * np.ones((nv + 1, 1)) * .4, np.sin(a) * np.ones((nv + 1, 1)) * .4], -1).reshape(-1, 3)
    lump = (1 + .085 * wob(q, seed, 3.4, 3) + .040 * (1 - 2 * np.abs(wob(q * V(1.6, .8, .8), seed + 1, 5.5, 2)))).reshape(nv + 1, nu)
    crease = 1 - .085 * np.exp(-(pin * w / .13) ** 2)[:, None] * np.abs(np.sin(a * 5.5 + seed + 2.2 * np.sin(a * 2 + seed))) [None] ** 1.6
    rr = (r * body * np.maximum(end, .04))[:, None] * lump * crease
    zc = z + tip * (u - .5)[:, None] + .012 * wob(np.stack([X, 0 * X, 0 * X], 1), seed + 5, 2, 1)[:, None]
    g = np.stack([P[..., 0], y + P[..., 1] * rr * 1.06, zc + P[..., 2] * rr * np.where(P[..., 2] < 0, sag, 1.)], -1)
    lf = S.Loft(name, nu, nv, mat, None, 0, subd=1)
    lf.fuzz(1500, (.40, .27, .13), seed, .020)
    lf.set(g[:, ::-1], TAU * r, w)
    for k, c in enumerate(cut[1:-1]):
        j = int(round(c * nv))
        p = g[j]
        m = p.mean(0)
        p = m + (p - m) * 1.035
        S.Cord(f'{name}_t{k}', 90, twine, None, .0105).set(np.concatenate([p, p[:1]]))


def sack_wall():
    bur = S.mat_cloth('burlap', (.300, .204, .106), thread=92)
    for x in bur.node_tree.nodes:                 # coarse jute: you can count the threads
        if x.type == 'BUMP':
            x.inputs['Strength'].default_value, x.inputs['Distance'].default_value = 1., .0060
    tw = S.mat_felt('twine', (.115, .045, .022))
    for i, (x0, x1, y, z, r, t, tip) in enumerate([
            (-3.3, -1.05, .02, .235, .275, 4, .0), (-1.10, 1.02, .05, .230, .270, 4, .02), (1.0, 3.4, .0, .240, .280, 5, -.01),
            (-3.1, -1.72, .13, .690, .255, 3, .02), (-1.70, -.02, .11, .680, .245, 3, -.02), (.0, .86, .13, .640, .215, 2, -.02), (.84, 2.9, .10, .690, .250, 4, .02),
            (-3.0, -.95, -.52, .150, .215, 4, .0), (1.05, 2.75, -.50, .150, .205, 3, .0)]):
        roll(f'roll{i}', x0, x1, y, z, r, 40 + 7 * i, bur, tw, t, tip=tip)


def tint(mat, value, sat=1., hue=None):
    """Darken a painted material without touching how it is built."""
    nt = mat.node_tree
    b = next((x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED'), None)
    if not b:
        return
    for nm in ('Base Color', 'Emission Color'):
        s = b.inputs[nm]
        h = nt.nodes.new('ShaderNodeHueSaturation')
        h.inputs['Value'].default_value, h.inputs['Saturation'].default_value = value, sat
        if s.links:
            nt.links.new(s.links[0].from_socket, h.inputs['Color'])
        else:
            h.inputs['Color'].default_value = s.default_value
        nt.links.new(h.outputs[0], s)


def stage(moss=1.):
    """The reel's look: dark smoky canvas, one warm lamp from the left, very little fill."""
    old = S.fur
    if moss != 1.:                                 # shorter moss, for shots where the feet matter
        S.fur = lambda ob, n, ln, *a, **q: old(ob, n, (lambda p: ln(p) * moss) if callable(ln) else ln * moss, *a, **q)
    F.mountains(0)
    S.fur = old
    for m in bpy.data.materials:
        if m.name.startswith('SET') and 'backdrop' in m.name:
            tint(m, .40, .42)
        elif m.name.startswith('SET') and 'ridge' in m.name:
            tint(m, .34, .45)
        elif m.name.startswith('SET') and 'mist' in m.name:
            tint(m, .30, .5)
    w = F.sc.world.node_tree.nodes['Background']
    w.inputs[0].default_value, w.inputs[1].default_value = (.40, .42, .46, 1), .13
    F.sc.view_settings.exposure = .30
    F.area((-3.1, -3.3, 3.3), (0, .2, 1.0), 1.3, 330, (1, .74, .47))          # the warm lamp
    F.area((3.6, -2.6, 2.2), (0, .3, 1.1), 2.6, 38, (1, .88, .74))            # a sheet of card giving a little back
    F.area((2.2, 3.4, 3.4), (0, .8, 1.3), 1.4, 70, (1, .90, .78))             # soft edge light on the fur
    F.area((0, 5.0, 7.5), (0, 11, 2.5), 6, 300, (.86, .90, 1))                # the backdrop


XS = dict(skinny=-1.36, fat=-.42, small=.36, normal=1.24)
GRAB, LIFT = HEARD[4], HEARD[5]
HOP = (HEARD[3] + HEARD[4]) / 2


def wall_scene():
    """0:00 heads come up over the sacks, one per beat; the fourth is too short, so the fat one picks him up."""
    stage()
    sack_wall()
    cast = {k: puppet(k) for k in ('skinny', 'fat', 'normal', 'small')}
    up = dict(skinny=HEARD[0], fat=HEARD[1], normal=HEARD[2], small=HEARD[3])

    def lift(t):
        return at(t, (LIFT - .48, 0, 0), (LIFT, 1., 1.8), (LIFT + .11, 1.02, 0), (LIFT + .45, 1., 0))

    def dip(t):
        return at(t, (GRAB - .46, 0, 0), (GRAB, 1., 1.0), (GRAB + .12, 1.015, 0), (LIFT - .30, 1.02, 0), (LIFT, .06, -1.6), (LIFT + .20, 0, 0))

    def height(n):
        def z(t):
            u = rise(t, up[n])
            g = groove(t, up[n] + .22)
            if n == 'small':
                hop = .27 * math.sin(math.pi * min(1, max(0, (t - HOP + .20) / .40))) ** 2
                sway = 1 - .5 * ease(LIFT - .3, LIFT, t)
                return -1.0 * (1 - u) - .24 + hop + .71 * lift(t) - .005 * g * sway + .035 * dip(t) * (1 - ease(LIFT - .3, LIFT, t))
            return -1.02 * (1 - u) + .15 * (n == 'fat') - dict(skinny=.005, fat=.006, normal=.005)[n] * g - (.14 * dip(t) if n == 'fat' else 0.)
        return z
    Z = {n: height(n) for n in cast}
    fq = cast['fat']
    H.pose0(fq)
    heart = on_front(fq, .125, fq.HIP + .47 * fq.TL, (-1, 0, .22))                               # hand on his heart

    def f(t):
        for n, q in cast.items():
            z = Z[n]
            g = groove(t, up[n] + .22)
            late = groove(t - .07, up[n] + .22)
            ph = dict(skinny=0., fat=1.3, small=2.1, normal=3.2)[n]
            live = .010 * math.sin(1.7 * t + ph)                                                 # nobody is ever quite still
            loc = Vector((XS[n], .92, z(t)))
            fol = follow(z, t)
            if n == 'small':
                u = lift(t)
                on = ease(LIFT - .1, LIFT + .1, t)
                swing = .08 * math.sin(TAU * (t - LIFT) / 1.34) * math.exp(-max(0, t - LIFT) / 1.5) * on
                v = (z(t - .05) - z(t - .13)) / .08
                hands = {sd: Matrix.Translation((sg * (.27 + .02 * v), -.16 - .02 * v, q.HIP + .55 * q.TL - .20 - .045 * v)) @ Euler((.32 + .1 * v, sg * .30, swing - sg * .95)).to_matrix().to_4x4()
                         for sd, sg in (('L', 1), ('R', -1))}
                down_ = ease(LIFT - .16, LIFT + .10, t)                                          # once he stands, his arms hang like everybody's
                hands = {sd: F.blend(hands[sd], hang(q, s=sg), down_) for sd, sg in (('L', 1), ('R', -1))}
                q.gun.location = (0, 0, -9)
                nod = .02 - .10 * u + .022 * g + live + .15 * math.sin(math.pi * ease(up[n] - .50, up[n] + .20, t))   # chin down on the way up
                look = turn(t, HOP - .1, 0., -.10) + turn(t, HEARD[6], 0., -.38) + turn(t, HEARD[7], 0., .36)
                q.pose(loc=tuple(loc), hands=hands, fingers={sd: dict(shape='hang', other='spread', mix=ease(LIFT - .34, LIFT - .18, t) * (1 - ease(LIFT + .06, LIFT + .40, t))) for sd in 'LR'}, side=swing, head=(nod, swing * .7, look), blink=shut(t, LIFT + .20, HEARD[7] + .30), breath=math.sin(2.1 * t), **fol)
                continue
            home = dict(skinny=.10, fat=.04, normal=-.12)[n]
            at_him = dict(skinny=.52, fat=.54, normal=-.58)[n]
            look = turn(t, HOP + dict(fat=-.19, skinny=.03, normal=.20)[n], home, at_him)         # one after the other, not like machines
            arc = .10 * math.sin(math.pi * ease(HOP - .40, HOP + .1, t))                         # heads dip a little as they turn
            nod = .05 + .030 * g + arc + .15 * ease(HOP - .3, HOP + .05, t) + live
            side, hands, fing = .02 * math.sin(1.3 * t + ph), {}, {}
            tilt = .10 + .008 * late
            blinks = dict(skinny=(HOP + .34, LIFT + 1.0), fat=(HOP - .36, LIFT + .40), normal=(HOP - .02, LIFT + .62))[n]
            if n == 'fat':
                d = dip(t)
                side += .19 * d
                nod += .10 * d
                look += turn(t, HEARD[6], 0., -.60)                                              # then a proud look at us
                nod -= .15 * ease(HEARD[6] - .35, HEARD[6], t)
                q.B['belly'] = q.belly0 * (1 + .03 * (late - .5) * ease(up[n], up[n] + .4, t))   # the belly bounces a moment later
                s = cast['small']
                k = q.B['scale']
                col = Vector((XS['small'] - .11, .98, Z['small'](t) + s.B['scale'] * (s.HIP + s.TL - .07)))
                got = ease(GRAB - .44, GRAB, t)
                hands = {'L': F.blend(heart, take((col - loc) / k, (1, -.25, -.35), (-.3, -.1, -1)), got, (.30, -.14, -.44))}
                free = ease(LIFT - .03, LIFT + .27, t)                                           # he lets go of him and the arm drops to his side
                hands['L'] = F.blend(hands['L'], hang(q), free, (.02, .10, 0))
                fing = {'L': dict(shape='flat', other='pinch', mix=got * (1 - free))}      # down behind the sacks, up at the collar
            gm = shoulder(q, dict(skinny=-.27, fat=-.46, normal=-.31)[n], z=dict(skinny=.46, fat=.40, normal=.50)[n], tilt=tilt)
            q.pose(loc=tuple(loc), gun=gm, gun_ob=q.gun, rifle=True, grips=ONE, hands={'L': hang(q), **hands, 'R': fist(gm)}, elbow={'L': V(1., .5, -.7)} if n == 'fat' else {}, fingers={'L': dict(shape='rest', other='flat', mix=.35), **fing, 'R': FIST}, side=side,
                   head=(nod, .03 * math.sin(1.1 * t + ph), look + live), blink=shut(t, *blinks), breath=math.sin(2.1 * t + ph), lean=.02 + .006 * g, **fol)

    def speed(t):
        """Fastest thing on screen, in puppet heights a second."""
        return max(abs(z(t + .02) - z(t - .02)) / .04 for z in Z.values())
    return f, speed


CAMS = dict(A=dict(loc=(-.10, -6.3, 1.62), tgt=(-.05, .4, 1.29), lens=66, focus=(0, .50, 1.2), fstop=.34),
            B=dict(loc=(.02, -4.9, 1.62), tgt=(.02, .5, 1.25), lens=71, focus=(0, .48, 1.3), fstop=.36))
SCENE = dict(A=wall_scene, B=wall_scene)
SPAN = dict(A=(0, 64), B=(64, 98))
TEST = dict(A=(0, 64), B=(64, 128))         # the moving test lets the second shot run on for two more beats


def shots_on(speed, f0, f1, fast=.80):
    """Which frames get their own photograph: every second one, plus the ones between during quick moves."""
    return [f for f in range(f0, f1) if f % 2 == 0 or f == f0 or speed(f / 24) > fast]
