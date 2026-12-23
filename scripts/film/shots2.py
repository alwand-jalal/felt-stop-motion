"""Film 2, all fourteen shots. Every action lands on a beat really heard in the song (HEARD); bodies hardly bob.

A shot is a function returning (pose(t), windows): t is film time in seconds, windows are the quick moves that get
a photograph on every frame instead of every second one.
"""
import film2 as K
from film2 import *
from squirrel import nrm
import handmade as H
import flag2

I3, I4 = Matrix.Identity(3), Matrix.Identity(4)
SMALL_UP = .47                                       # how high the little one is once he has been lifted


def hand(pos, fingers, row):
    return F.hold(I3, I4, tuple(pos), fingers, row)


def headmat(q, hip=None, lean=0., side=0., twist=0., head=(0, 0, 0), **_):
    """Where the head will be for a pose, so a hand can reach it."""
    k = H.finish(q.name, dict(head=head, side=side, twist=twist))
    return q.headat(hip or (0, 0, q.HIP), lean + q.B['hunch'] + .05, k['side'], k['twist'], k['head'])


def world(q, loc, yaw=0.):
    return Matrix.Translation(loc) @ Euler((0, 0, yaw)).to_matrix().to_4x4() @ Matrix.Scale(q.B['scale'], 4)


def bp(t):
    """Beat count, continuous: a whole number exactly on each heard beat."""
    h = [HEARD[0] - .67] + HEARD + [HEARD[-1] + .67]
    return float(np.interp(t, h, np.arange(-1, len(h) - 1)))


def alive(t, ph=0.):
    """Breathing and tiny shifts of weight; no bobbing."""
    return dict(breath=math.sin(2.1 * t + ph), tail=(.02 * math.sin(1.1 * t + ph), .48 + .05 * math.sin(1.5 * t + ph)), scarf=.10 * math.sin(1.3 * t + ph))


def sway(t, ph=0., a=.007):
    return a * math.sin(1.7 * t + ph)


def jig(t, h, a, w=17., d=5.):
    """A small damped shiver starting at time h."""
    return a * math.sin(w * (t - h)) * math.exp(-d * (t - h)) if t > h else 0.


def step(q, ph, stride, lift):
    """March: a foot comes down each time ph passes a half, so ph = beats / 2 puts every footfall on a beat."""
    k, st, ft = q.B['leg'], q.B['stance'], {}
    for sd, o in (('L', 0.), ('R', .5)):
        s = 1 if sd == 'L' else -1
        p = (ph + o) % 1
        if p < .56:
            y, z, pit = -stride / 2 + stride * p / .56, 0., 0.
        else:
            e = (p - .56) / .44
            y, z = stride / 2 - stride * e * e * (3 - 2 * e), lift * math.sin(math.pi * e) ** 1.1
            pit = .5 * math.sin(math.pi * min(1, e * 1.25)) * (1 - e)
        ft[sd] = (s * .135 * st, y - .02, z, pit, s * .12)
    sw = math.sin(TAU * ph)
    return dict(feet=ft, hip=(sw * .016, 0, q.HIP - .022 - .007 * math.cos(2 * TAU * ph)), side=sw * .025, twist=.06 * math.cos(TAU * ph)), stride / .56


# How each one walks. per: beats for a left and a right step; st: part of the cycle a foot is on the ground; lift: how high it swings;
# heel, toe: how far the toes come up before landing and how far the heel peels off (radians); wide: feet apart; out: toes turned out;
# sway, roll: weight shifting over the standing foot; turn: shoulders against the hips; lean: forward; rise: up and down (kept tiny); low: knees bent
GAIT = dict(
    normal=dict(per=2, st=.60, lift=.050, heel=.34, toe=.80, wide=1.00, out=.14, sway=.020, roll=.030, turn=.100, lean=.030, rise=.008, low=.020, tail=.10, nod=.026, late=.12),       # easy, rolls through the foot
    skinny=dict(per=2, st=.54, lift=.195, heel=.10, toe=.45, wide=.72, out=.04, sway=.008, roll=.010, turn=.045, lean=-.045, rise=.010, low=.004, tail=.05, nod=.012, late=.06),      # parade ground: knees up, back like a plank
    fat=dict(per=2, st=.66, lift=.036, heel=.12, toe=.34, wide=1.16, out=.52, sway=.050, roll=.095, turn=.130, lean=-.055, rise=.006, low=.026, tail=.17, nod=.024, late=.19),        # waddles, the weight goes right over each foot
    small=dict(per=1, st=.50, lift=.090, heel=.18, toe=.70, wide=.80, out=-.06, sway=.012, roll=.022, turn=.150, lean=.130, rise=.009, low=.026, tail=.13, nod=.030, late=.15))       # head down and hurrying, two steps for their one


def gait(q, b, travel, foot=0.):
    """One character's walk at beat count b, going `travel` along the ground each beat. Every footfall is on a beat (the little one's on halves too).
    The standing foot never slides: it lands on the heel, rolls flat, peels off from the toes."""
    k = GAIT[q.name]
    ph = b / k['per'] + foot
    st, S_ = k['st'], travel * k['per'] * k['st'] / q.B['scale']
    ft = {}
    for sd, o in (('L', 0.), ('R', .5)):
        s = 1 if sd == 'L' else -1
        p = (ph + o) % 1
        if p < st:
            u = p / st
            y, up = -S_ / 2 + S_ * u, 0.
            a = -k['heel'] * (1 - float(smooth(0, .20, u))) + k['toe'] * float(smooth(.58, 1.04, u)) ** 1.2
        else:
            e = (p - st) / (1 - st)
            m = S_ / st * (1 - st)                                       # leaves and meets the ground at the speed of the ground
            y = at(e, (0, S_ / 2, m), (1, -S_ / 2, m))
            up = k['lift'] * math.sin(math.pi * e ** .82) ** 1.3
            a = k['toe'] * float(smooth(.58, 1.04, 1.)) ** 1.2 * (1 - float(smooth(0, .50, e))) - k['heel'] * float(smooth(.50, .96, e))
        # keep the lowest point of the tilted sole on the ground, and pivot on the ball while the heel comes up
        sole = [(.070, -.139), (-.197, -.139), (-.290, -.128)]
        z = up - .139 - min(y_ * math.sin(a) + z_ * math.cos(a) for y_, z_ in sole)
        if a > 0:
            y -= .139 * math.sin(a) + .197 * (1 - math.cos(a))
        ft[sd] = (s * .135 * q.B['stance'] * k['wide'], y - .02, z, a, s * k['out'])
    c = lambda x, n=1: math.cos(TAU * n * (ph - x))
    side, tw = k['roll'] * c(.27), k['turn'] * c(.02)
    w = dict(feet=ft, hip=(k['sway'] * c(.27), 0, q.HIP - k['low'] + k['rise'] * c(.31, 2)), side=side, twist=tw, lean=k['lean'])
    # the head stays level and looks where it was looking; the tail swings against the hips, a little late
    more = dict(head=(k['nod'] * c(k['late'], 2) - .6 * k['lean'], -.75 * side, -.8 * tw), tail=(.05 + .03 * c(.20, 2), .10 - k['tail'] * c(.42)), scarf=.9 * k['turn'] * c(.17) + .10 * c(.22, 2),
                ears=(.10 * c(.18, 2), .10 * c(.22, 2)))
    return w, more


def carry(q, gm, w):
    """What is carried goes a little with the shoulders."""
    h = Vector(w['hip'])
    m = Matrix.Translation(h + Vector((0, 0, .3))) @ Euler((0, .8 * w['side'], .55 * w['twist'])).to_matrix().to_4x4() @ Matrix.Translation(-Vector((0, 0, q.HIP + .3)))
    return m @ gm


def swing(q, b, w, foot=0.):
    """The free left arm swings against the left leg while the other hand carries the rifle."""
    if not hasattr(q, 'sh0'):
        H.pose0(q)
        q.sh0 = np.array(q.bones['L'][0])
    amp, k = dict(normal=.30, skinny=.20, small=.38, fat=.2)[q.name], q.B['arm']          # everybody swings in their own way
    a = -amp * math.cos(TAU * (b / GAIT[q.name]['per'] + foot - .04)) + .06          # forward is plus
    R = Euler((-a, 0, 0)).to_matrix()
    bend = .06 + .10 * max(0., a / amp)
    p = Vector(q.sh0) + R @ Vector((.13, -.07 - bend * .5, (-.60 + bend * .22) * k))
    return carry(q, take(np.array(p), np.array(R @ Vector((-.06, -.25 - bend, -1))), np.array(R @ Vector((-1, 0, .05)))), w)


LOW = dict(grips=((-.32, 0, -.012), (-.11, 0, -.012)), elbow={'L': V(.7, .1, -1.6)})          # both fists on the wood below the lock: arms hang, face stays free


def plus(a, b):
    return tuple(x + y for x, y in zip(a, b))


def sit(q):
    k = q.B['leg']
    w = .15 * q.B['stance'] ** .6
    return dict(hip=(0, 0, .40), feet={'L': (w, -.37 * k, 0, 0, .22), 'R': (-w, -.37 * k, 0, 0, -.22)}, knee_pole={'L': V(.35, -.3, 1), 'R': V(-.35, -.3, 1)})


def burlap():
    bur = S.mat_cloth('burlap', (.300, .204, .106), thread=92)
    for x in bur.node_tree.nodes:
        if x.type == 'BUMP':
            x.inputs['Strength'].default_value, x.inputs['Distance'].default_value = 1., .0060
    return bur, S.mat_felt('twine', (.115, .045, .022))


def sacks(*rows):
    b, tw = burlap()
    for i, (x0, x1, y, z, r, t) in enumerate(rows):
        roll(f'sk{i}', x0, x1, y, z, r, 90 + 11 * i, b, tw, t)


def stones(seed, spots):
    F.scree(seed, spots)
    m = bpy.data.materials.get('rockm')
    if m and not m.get('dim'):
        m['dim'] = 1
        tint(m, .50, .85)


def stump(name, r, h):
    """A sawn piece of oak: furrowed bark, pale rings on top."""
    nu, a = 72, np.arange(72) / 72 * TAU
    side = np.linspace(0, h, 25)
    rows = [(z, r * (1.16 - .16 * smooth(0, .5 * h, z))) for z in side] + [(h + .004, r * k) for k in np.linspace(.97, .02, 22)]
    z, R = np.array(rows).T
    p = np.stack([np.cos(a)[None] * 2.2 + 0 * z[:, None], np.sin(a)[None] * 2.2 + 0 * z[:, None], np.repeat(z[:, None] * 3, nu, 1)], -1)
    n = wob(p.reshape(-1, 3), 77, 2.6, 3).reshape(len(z), nu)
    bark = np.abs(np.sin(a * 11 + 2.2 * n))
    out = (np.arange(len(z)) < 25)[:, None]
    lump = 1 + .05 * wob(np.stack([np.cos(a), np.sin(a), 0 * a], 1), 5, 1.3, 2)[None]
    rr = R[:, None] * lump + np.where(out, .013 * bark - .006, 0)
    g = np.stack([rr * np.cos(a), rr * np.sin(a), np.repeat(z[:, None], nu, 1) + np.where(out, 0, .002 * n)], -1)
    lf = S.Loft(name + '_m', nu, len(z) - 1, S.mat_skin(), S.empty(name), 0, subd=0)
    lf.set(g)
    ring = .5 + .5 * np.sin(R[:, None] / r * 34 + 1.6 * n)
    c = np.where(out[..., None], np.array([.050, .034, .022]) + np.array([.075, .052, .034]) * (bark * (.7 + .5 * n))[..., None],
                 np.array([.36, .235, .125]) - np.array([.13, .10, .06]) * ring[..., None])
    q = np.ones((*c.shape[:2], 4), 'f')
    q[..., :3] = np.clip(c, .01, 1)
    lf.ob.data.attributes.new('fcol', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', q.ravel())
    return bpy.data.objects[name]


def walnut(name, r=.050):
    """A real walnut: two halves, a seam, deep crooked grooves."""
    nu, nv = 60, 40
    th, ph = np.arange(nu) / nu * TAU, np.linspace(.001, math.pi - .001, nv + 1)
    n = np.stack([np.sin(ph)[:, None] * np.cos(th), np.sin(ph)[:, None] * np.sin(th), np.cos(ph)[:, None] * np.ones(nu)], -1)
    p = n.reshape(-1, 3)
    g = np.minimum(np.abs(wob(p, 5, 3.4, 2)), np.abs(wob(p, 9, 6.0, 1)) * 1.3).reshape(nv + 1, nu)
    seam = np.exp(-(n[..., 0] / .10) ** 2)
    rr = r * (1 - .20 * np.exp(-(g / .11) ** 2) * (1 - seam) + .06 * seam - .05 * np.exp(-(n[..., 0] / .025) ** 2))
    lf = S.Loft(name, nu, nv, S.mat_simple('walnut', (.150, .072, .030), .66, bump=.9, scale=45), None, 0, subd=1)
    lf.set((n * V(.92, .92, 1.12)) @ np.eye(3) * rr[..., None], 1., 1.)
    return lf.ob


def nudge(q, sg, a):
    """Turn one half of a moustache about its root under the nose."""
    o = bpy.data.objects[f'{q.name}_mo{sg}']
    p = Matrix.Translation((sg * .02, q.My - .008, -.09))
    o.matrix_local = p @ Euler((0, -sg * a, 0)).to_matrix().to_4x4() @ p.inverted()


def flag_at(flag, m, t, turns=1.34):
    for o in flag.children_recursive:
        for mt in (o.data.materials if o.type == 'MESH' and o.name.endswith('cloth') else ()):
            if not mt.get('dim'):
                mt['dim'] = 1
                tint(mt, .72, .90)
    flag.matrix_world = m
    flag2.flag_wave(flag, (t / turns) % 1)


# ------------------------------------------------------------------ C the column
march = dict(grips=((-.22, 0, -.012), (-.08, 0, -.012)), elbow={'L': V(1., -.15, -.95), 'R': V(-.32, .25, -1.)})


def C():
    """0:04 marching with the flag, a foot down on every beat."""
    stage()
    stones(12, [(-3.0, 1.6, .42), (2.9, 1.3, .36), (3.4, -1.6, .20)])
    who = [('normal', 1.90, -.30), ('fat', .28, .30), ('skinny', -1.02, -.30), ('small', -2.02, .10)]
    qs = [(puppet(n, .6), x, y) for n, x, y in who]
    flag = flag2.build_flag('flag')
    yaw = math.radians(62)
    t0 = 4.9

    def f(t):
        b = bp(t)
        for k, (q, x0, y0) in enumerate(qs):
            n, s = q.name, q.B['scale']
            G = .5 * .34 / .56
            w, mo = gait(q, b, G, .5 * (k % 2) + .5 * (n == 'skinny'))
            go = G * (b - bp(t0))
            loc = Vector((x0 + math.sin(yaw) * go, y0 - math.cos(yaw) * go, .035))
            since = (b % 1) * .67
            jel = math.exp(-5 * since) * math.sin(15 * since)
            lf = alive(t, k)
            lf.update(tail=mo['tail'], scarf=mo['scarf'], ears=mo['ears'])
            if n == 'fat':
                q.B['belly'] = q.belly0 * (1 + .16 * jel)
                q.gun.location = (0, 0, -9)
                stand = Euler((-.03, -.06 + .01 * math.sin(math.pi * b), math.pi - .10))
                up_ = Euler((0, 0, -yaw)).to_matrix() @ (stand.to_matrix() @ Vector((0, 0, 1)))
                pole = S.gun_matrix((-.02, -.695, .76), tuple(up_), (-.35, -1, 0), scale=1)
                q.pose(loc=tuple(loc), yaw=yaw, gun=pole, hands={'L': hand(pole @ Vector((.25, 0, 0)), (-.72, -.70, -.06), up_)}, grips=((.00, 0, 0), (.25, 0, 0)), rifle=True, fingers={sd: dict(shape='grip', r=.036) for sd in 'LR'}, elbow={'R': V(-.78, -.36, -1.3), 'L': V(1., .2, -.58)}, head=plus((-.16 * ease(4.65, 5.0, t) * (1 - ease(5.30, 5.62, t)), 0, -.30 + sway(t)), mo['head']), blink=shut(t, 5.15), **w, **lf)
                R_ = q.root.matrix_basis                                                       # the pole stands in both fists, wherever the hands set them down
                g_ = [R_ @ (h.ob.matrix_basis @ Vector(h.contact(shape='grip', r=.028))) for h in (q.hand['R'], q.hand['L'])]
                ax = stand.to_matrix() @ Vector((0, 0, 1))
                pos = (g_[0] + g_[1] - .25 * ax) / 2
                flag_at(flag, Matrix.Translation(pos - .58 * ax) @ stand.to_matrix().to_4x4(), t)
            else:
                gm = shoulder(q, dict(normal=-.29, skinny=-.32, small=-.41)[n], z=.42 if n != 'small' else .54, tilt=.16 if n != 'small' else .12, size=1. if n != 'small' else 1.30, back=.19 if n != 'small' else .13)
                q.pose(loc=tuple(loc), yaw=yaw, gun=carry(q, gm, w), gun_ob=q.gun, rifle=True,
                       grips=ONE, hands={'L': swing(q, b, w, .5 * (k % 2) + .5 * (n == 'skinny'))}, fingers={'L': dict(shape='rest', other='flat', mix=.35)},
                       head=plus((dict(normal=.02, skinny=-.05, small=-.06)[n], 0, dict(normal=-.42, skinny=-.34, small=-.50)[n] + sway(t, k)), mo['head']), blink=shut(t, dict(normal=4.55, skinny=5.45, small=4.95)[n]), **w, **lf)
    return f, [(0, 99)]


# ------------------------------------------------------------------ D the turban
def D():
    """0:06 the little one climbs a sack to be as tall as the others, turns round, and his rifle knocks the turban down."""
    stage()
    sacks((-1.12, -.16, -.22, .19, .215, 2))
    stones(21, [(-2.7, 1.2, .40), (2.6, 1.6, .5)])
    sm, sk, no = puppet('small', 1.), puppet('skinny', 1.), puppet('normal', .6)
    b1, b2, b3, b4 = HEARD[9:13]
    top = .395
    P0 = Vector((-.53, -.22, 0))
    SK = Vector((.10, .10, 0))

    def f(t):
        # the little one hops up, turns, looks back
        up = rise(t, b1, .42)
        yaw = turn(t, b2, .10, -1.50, .40) + turn(t, b3, 0., 2.00, .46)
        loc = P0 + Vector((0, 0, top * up + .10 * math.sin(math.pi * ease(b1 - .40, b1, t)) - .012 * math.exp(-((t - b1 - .05) / .05) ** 2)))
        loc.x -= .13 * ease(b3 - .42, b3 + .05, t)                          # and steps back out of the elbow's way
        gm = S.gun_matrix((-.33, -.32, sm.HIP + .55 * sm.TL), (-.02, .60, .78), (-.6, -1, .6), scale=1.43)          # over the shoulder, beside the head
        look = turn(t, b2 - .15, .05, -.30, .34) + turn(t, b3 - .13, 0., .46, .36)          # the head goes first, the body follows
        round_ = ease(b2 - .40, b2, t) * (1 - ease(b3 - .42, b3 + .05, t))
        sm.pose(loc=tuple(loc), yaw=yaw, gun=gm, gun_ob=sm.gun, rifle=True, grips=ONE, hands={'L': hang(sm)}, fingers={'L': dict(shape='rest', other='flat', mix=.35)},
                head=(.02 - .34 * ease(b3 - .40, b3, t) + sway(t), .10 * ease(b3 - .2, b3 + .1, t), look), blink=shut(t, b1 + .24, b3 + .20, b3 + .46), lean=.02,
                feet={'L': (.135, -.02, .14 * math.sin(math.pi * ease(b1 - .40, b1, t)) , 0, .2), 'R': (-.135, -.02, .08 * math.sin(math.pi * ease(b1 - .34, b1, t)), 0, -.2)}, **dict(alive(t, 2.), tail=(.04, .48 + 1.75 * round_)))      # tail kept off the tall one's sleeve
        # the tall one: bonk, darkness, and the turban goes back up
        hit = ease(b2 - .03, b2 + .15, t)
        fix = ease(b4 - .30, b4, t)
        dn = hit * (1 - fix)
        kw = dict(side=.085 * dn - .02, lean=.02 + .03 * dn, head=(.05 + .17 * dn + jig(t, b2, .06) - .13 * ease(b4 - .40, b4 - .04, t) * (1 - ease(b4 + .10, b4 + .50, t)), .15 * dn + jig(t, b2, .06), .05 - .20 * ease(b1 - .3, b1, t) * (1 - hit) + sway(t, 1) - .45 * ease(b4 + .02, b4 + .26, t)))
        sk.turban.location = (.004 * dn, .012 - .040 * dn, .166 - .112 * dn)
        sk.turban.rotation_euler = (sk.tilt[0] + .30 * dn, .16 * dn, .05 * dn)
        z0 = .72 + .12 * dn
        sk.turban.scale = (.90 + .16 * dn, .92 + .16 * dn, z0)
        H = headmat(sk, **kw)
        reach = ease(b3 - .02, b4 - .30, t) * (1 - ease(b4 + .12, b4 + .55, t))
        brim = H @ Vector((-.150, -.115 - .02 * dn, .150 - .115 * dn))
        rest = hang(sk, s=-1)
        touch = take(brim, (.35, .70, .62), (.86, -.14, -.36))
        mid = take((0, 0, 0), (-.20, -.62, .76), (.90, .30, .35))                                # on the way up the fingers lead, beside the shoulder
        rh = F.blend(rest, mid, 2 * reach) if reach < .5 else F.blend(mid, touch, 2 * reach - 1)
        rh.translation = F.blend(rest, touch, reach, (-.17, -.20, .0)).translation
        gun = shoulder(sk, .31, z=.44, tilt=.10)
        gun = S.gun_matrix(tuple(gun.translation), (-.01, .06, 1), (.7, -1, 0), scale=1.)
        sk.pose(loc=tuple(SK), gun=gun, gun_ob=sk.gun, rifle=True, grips=((.26, 0, -.012), (-.13, 0, -.012)), hands={'R': rh}, fingers={'R': dict(shape='rest', other='pinch', mix=.2 + .5 * reach)},
                elbow={'R': V(-.75, .5 - .6 * reach, -1.)}, blink=shut(t, b1 + .05) if t < b2 else 0., **kw, **alive(t, 0.))
        # and the one behind pretends he saw nothing
        no.pose(loc=(1.12, .85, 0), yaw=-.12, gun=shoulder(no, -.29), gun_ob=no.gun, rifle=True, grips=ONE, hands={'L': hang(no)}, fingers={'L': dict(shape='rest', other='flat', mix=.35)},
                head=(.03 + sway(t, 3), 0, turn(t, b2 + .22, .06, -.52) + turn(t, b4, 0., .60)), blink=shut(t, b1 - .1, b3 + .1), **alive(t, 3.))
    return f, [(b1 - .45, b1 + .10), (b2 - .36, b2 + .22), (b3 - .36, b3 + .05), (b4 - .36, b4 + .22)]


# ------------------------------------------------------------------ E the moustache
def E():
    """0:08 a proud portrait. Left tip, right tip, and a walnut on the head: he does not blink."""
    stage()
    stones(31, [(-2.6, 2.0, .5), (2.7, 2.4, .6)])
    q, nut = puppet('fat', 1.3), walnut('nut', .052)
    b1, b2, b3, b4 = HEARD[13:17]
    q.gun.location = (0, 0, -9)
    H.pose0(q, lean=-.04)
    belly = {sd: on_front(q, sg * .44, q.HIP + .12, (-sg * .80, 0, -.40)) for sd, sg in (('L', 1), ('R', -1))}         # both hands on the sash

    def f(t):
        twl = [ease(h - .50, h - .16, t) * (1 - ease(h + .20, h + .60, t)) for h in (b1, b2)]
        after = ease(b3 + .24, b3 + .50, t) * (1 - ease(b4 - .24, b4 + .02, t))                      # the eye follows the walnut, just for a moment
        kw = dict(side=.070 * (twl[0] - twl[1]), lean=-.04,
                  head=(-.02 - .05 * ease(b2 + .1, b2 + .4, t) + .15 * at(t, (b3 - .005, 0, 0), (b3 + .07, 1, 0), (b3 + .16, .85, 0), (b3 + .40, 0, 0)) + .05 * after + sway(t, 0, .005), .05 * (twl[0] - twl[1]) + jig(t, b3, .03),
                        turn(t, b1, .22, -.10) + turn(t, b2, 0., .20) + turn(t, b4, 0., -.10) + .30 * after))
        kw["head_off"] = (0, -.025 * sum(twl), 0)
        H = Matrix.Translation(kw["head_off"]) @ headmat(q, **kw)
        hs, fing = {}, {}
        for sd, sg, h in (('L', 1, b1), ('R', -1, b2)):
            on = ease(h - .46, h - .12, t) * (1 - ease(h + .16, h + .58, t))
            tw = at(t, (h - .13, 0, 0), (h, 1., 2.), (h + .12, 1.05, 0), (h + .4, .82, 0))                 # the tip goes up exactly on the beat, and stays up
            nudge(q, sg, .26 * tw)
            r = Vector((sg * .124, .050, .046))
            c, s_ = math.cos(.26 * tw), math.sin(.26 * tw)
            tip = Vector((sg * (.02 + .124 * c - .046 * s_ * 1.0), q.My - .008 + .050, -.09 + .046 * c + .124 * s_))
            touch = take(H @ (tip + Vector((sg * .006, -.012, .0))), (-sg * .5, .33, .84), (-sg * .05, .95, -.10))              # back of the hand to us, below the eye
            rest = belly[sd]
            fing[sd] = dict(shape='rest', other='twirl', mix=on)
            mid = take((0, 0, 0), (-sg * .12, -.96, .36), (-sg, .15, -.3))
            hs[sd] = F.blend(rest, mid, 2 * on) if on < .5 else F.blend(mid, touch, 2 * on - 1)
            hs[sd].translation = F.blend(rest, touch, on, (sg * .18, -.18, .0)).translation
        q.pose(hands=hs, fingers=fing, elbow={'L': V(.75, .1, -.55 - .70 * twl[0]), 'R': V(-.75, .1, -.55 - .70 * twl[1])}, blink=0., ears=(.0, .9 * at(t, (b4 - .10, 0, 0), (b4, 1, 0), (b4 + .12, .1, 0), (b4 + .2, .7, 0), (b4 + .34, 0, 0))), **kw, **alive(t, 1.))
        crown = world(q, (0, 0, 0)) @ q.headat((0, 0, q.HIP), .01 + q.B['hunch'], 0., 0., (-.07, 0, .10)) @ Vector((0, .0, .345))
        u = t - b3
        if u < 0:
            nut.location = crown + Vector((.02, 0, 5.2 * u * u + .4 * -u))
        else:
            nut.location = crown + Vector((.02 + .62 * u, -.16 * u, 1.55 * u - 5.2 * u * u))
        nut.rotation_euler = (3 * u, 7 * max(u, 0) + 1.2 * u, .4)
    return f, [(b1 - .42, b1 + .10), (b2 - .42, b2 + .10), (b3 - .45, b3 + .75)]


# ------------------------------------------------------------------ F caught chewing
def Fshot():
    """0:11 everyone on guard, one of them is eating. All heads turn: he freezes with full cheeks, and swallows."""
    stage()
    sack_wall()
    S.SHAPE['fatfull'] = dict(S.SHAPE['fat'], cheek=1.62, jowl=1.66, puff=2.3)
    K.CAST['fatfull'] = dict(K.CAST['fat'], shape='fatfull')
    cast = {k: puppet(k) for k in ('skinny', 'fatfull', 'small', 'normal')}
    nut = walnut('nut', .056)
    q = cast['small']
    H.pose0(q)
    sash = {sd: on_front(q, sg * .13, q.HIP + .05, (-sg * .85, 0, -.35)) for sd, sg in (('L', 1), ('R', -1))}
    b1, b2, b3 = HEARD[17:20]

    def f(t):
        for n, q in cast.items():
            ph = dict(skinny=0., fatfull=1.3, small=2.1, normal=3.2)[n]
            loc = Vector((XS['fat' if n == 'fatfull' else n], .92, dict(small=SMALL_UP, fatfull=.15).get(n, 0.) - 0.))
            if n == 'fatfull':
                run = 1 - ease(b2 - .05, b2 + .04, t)
                c = run * math.sin(TAU * 1.5 * bp(t))                                       # chewing in time, three bites to two beats
                gulp = at(t, (b3 - .16, 0, 0), (b3, 1, 0), (b3 + .16, 0, 0))
                kw = dict(lean=.02, side=.012 * math.sin(1.1 * t), head=(.06 + .020 * c - .10 * ease(b2 - .06, b2 + .04, t) + .10 * gulp, .035 * c, .05 + .05 * run * math.sin(1.4 * t) + turn(t, b2 + .34, 0., .27, .22) + turn(t, b3 + .02, 0., -.27, .22)))
                H = headmat(q, **kw)
                hide = ease(b3 - .50, b3 + .10, t)
                mouth = take(H @ Vector((.055, q.My - .062, -.178 + .006 * c)), (-.6, .40, .68), (-1, .10, -.20))
                down = take((.34, -.52, q.HIP - .06), (-.35, -.30, .85), (-1, .10, -.20))
                hm = F.blend(mouth, down, hide, (.12, -.05, 0))
                gm = shoulder(q, -.46, tilt=.10)
                q.pose(loc=tuple(loc), gun=gm, gun_ob=q.gun, rifle=True, grips=((-.13, 0, -.012), (.26, 0, -.012)), hands={'L': hm, 'R': fist(gm)}, elbow={'L': V(.40, .30, -1.)}, fingers={'L': dict(shape='cup', r=.050), 'R': FIST}, ears=(.7 * at(t, (b2 - .06, 0, 0), (b2 + .04, 1, 0), (b2 + .4, .5, 0)),) * 2,
                       blink=shut(t, b1 - .1, b3 + .26), **kw, **alive(t, ph))
                q.head.matrix_local = H @ Matrix.Diagonal((1 + .030 * c - .05 * gulp, 1., 1 - .022 * c + .02 * gulp, 1))
                nut.matrix_world = world(q, loc) @ hm @ Matrix.Translation((0, -.030, -.092)) @ Matrix.Rotation(.6, 4, 'X')
                continue
            h = b2 + dict(skinny=.22, small=-.06, normal=.09)[n]                 # one notices, then the next
            home = dict(skinny=.16, small=-.05, normal=-.20)[n]
            at_him = dict(skinny=.66, small=-.76, normal=-.64)[n]
            look = home + .16 * math.sin(1.9 * (t - 11.2) + ph) * (1 - ease(h - .45, h - .1, t)) + turn(t, h, 0., at_him - home)
            tiltin = .05 * ease(b3 - .3, b3, t)
            hands = None
            if n == 'small':
                hands = sash
                q.gun.location = (0, 0, -9)
                q.pose(loc=tuple(loc), hands=hands, fingers={sd: dict(shape='rest', other='flat', mix=.5) for sd in 'LR'}, head=(.04 + tiltin + sway(t, ph), 0, look), lean=.02, blink=shut(t, b1 + .02, b3 + .26), **alive(t, ph))
            else:
                gm = shoulder(q, dict(skinny=-.27, normal=-.31)[n], z=dict(skinny=.46, normal=.50)[n], tilt=.10)
                q.pose(loc=tuple(loc), gun=gm, gun_ob=q.gun, rifle=True, grips=ONE, hands={'L': hang(q), 'R': fist(gm)}, fingers={'L': dict(shape='rest', other='flat', mix=.35), 'R': FIST},
                       head=(.05 + tiltin + sway(t, ph), .02 * math.sin(1.1 * t + ph), look), lean=.02, blink=shut(t, dict(skinny=b1 + .22, normal=b1 + .44)[n], dict(skinny=b3 + .10, normal=b3 - .08)[n]), **alive(t, ph))
    return f, [(b2 - .36, b2 + .12), (b3 - .1, b3 + .18)]


# ------------------------------------------------------------------ G three sugars
def G():
    """0:13 tea by the fire: one, two, three lumps into the fat one's tiny glass."""
    stage()
    for o in list(bpy.data.objects):
        if o.type == 'LIGHT':
            o.data.energy *= .62 if o.location.y < 0 else .8
    sacks((-1.55, -.45, .10, .15, .185, 2), (-.62, .66, .62, .15, .20, 3), (.74, 1.62, .10, .15, .185, 2))
    stones(41, [(-2.7, 1.7, .5), (2.6, 1.9, .5)])
    fire = F.N.build_campfire('fire')
    fire.location, fire.scale = (0, -.55, .02), (.74,) * 3
    glow = bpy.data.lights.new('glow', 'POINT')
    glow.color, glow.shadow_soft_size = (1, .42, .12), .12
    go = bpy.data.objects.new('glow', glow)
    F.sc.collection.objects.link(go)
    go.location = (0, -.55, .34)
    fat, no, sm = puppet('fat', 1.), puppet('normal', .7), puppet('small', .8)
    for q in (fat, no, sm):
        q.gun.location = (0, 0, -9)
    # a small waisted tea glass, a saucer, a bowl of lumps
    root = S.empty('tea')
    a = np.arange(36) / 36 * TAU
    def lathe(nm, prof, mat):
        lf = S.Loft(nm, 36, len(prof) - 1, mat, root, 0, subd=1)
        lf.set(np.stack([np.stack([r * np.cos(a), r * np.sin(a), np.full(36, z)], 1) for r, z in prof]), .3, .2)
        return lf.ob
    gl, nt, n_, l_, bs = S._mat('teaglass')
    bs.inputs['Base Color'].default_value, bs.inputs['Roughness'].default_value, bs.inputs['Alpha'].default_value = (.55, .62, .60, 1), .06, .10
    tea = S.mat_simple('tea', (.200, .026, .003), .12, coat=.6)
    white, gilt = S.mat_simple('china', (.62, .60, .54), .25, coat=.6), S.mat_simple('gilt', (.60, .36, .10), .3, 1.)
    lathe('glass', [(.001, 0), (.050, 0), (.054, .012), (.043, .050), (.046, .080), (.062, .128), (.064, .140), (.061, .140), (.057, .126)], gl)
    lathe('teain', [(.001, .008), (.046, .008), (.050, .014), (.039, .050), (.042, .080), (.052, .106), (.001, .107)], tea)
    lathe('rim', [(.0650, .134), (.0660, .138), (.0650, .142), (.0630, .142), (.0625, .138), (.0650, .134)], gilt)
    lathe('saucer', [(.001, -.012), (.050, -.012), (.098, .006), (.102, .010), (.098, .012), (.050, -.004), (.001, -.004)], white)
    sug = S.mat_simple('sugar', (.80, .78, .73), .75, bump=.9, scale=140)
    cubes = []
    for k in range(9):
        bpy.ops.mesh.primitive_cube_add(size=.054)
        o = bpy.context.object
        bv = o.modifiers.new('b', 'BEVEL')
        bv.width, bv.segments = .007, 3
        o.data.materials.append(sug)
        cubes.append(o)
    bowl = S.empty('bowl')
    root2, root = root, bowl
    lathe('bowlb', [(.001, 0), (.055, 0), (.110, .045), (.124, .080), (.118, .080), (.100, .046), (.050, .014), (.001, .014)], white)
    root = root2
    beats = HEARD[20:23]
    lap = {q.name: laps(q, **sit(q)) for q in (no, sm)}
    lap['small']['R'] = laps(sm, .64, .55, **sit(sm))['R']                                       # clear of the sugar bowl
    L0 = Vector((0, .42, 0))
    seat = dict(sit(fat), hip=(0, 0, .44))
    GL = Vector((-.09, -.72, .520))
    BOWL = Vector((.585, -.36, .43))                                                              # the sugar stands on a stump beside him
    log = stump('stump', .135, BOWL.z + .055)
    log.matrix_world = world(fat, L0) @ Matrix.Translation((BOWL.x, BOWL.y, -.05))
    stack = [Vector((-.010, .004, .100)), Vector((.013, -.010, .148)), Vector((-.003, .004, .194))]          # they pile up out of the glass

    def f(t):
        glow.energy = 5 + .7 * math.sin(t * 8.1) + .5 * math.sin(t * 13.3 + 1)
        F.N.fire_flicker(fire, (t / 1.3) % 1)
        for o in fire.children_recursive:
            if o.type == 'LIGHT':
                o.data.energy *= .30
        W = world(fat, L0)
        lift = .0
        root.matrix_world = W @ Matrix.Translation(GL + Vector((0, 0, lift)))
        bowl.matrix_world = W @ Matrix.Translation(BOWL)
        for k, o in enumerate(cubes[3:]):
            o.matrix_world = W @ Matrix.Translation(BOWL + Vector((.042 * math.cos(2.1 * k), .042 * math.sin(2.1 * k), .060 + .038 * (k // 3)))) @ Euler((.3 * k, .2 * k, .7 * k)).to_matrix().to_4x4()
        above, pick = GL + Vector((.075, -.03, .245)), BOWL + Vector((0, 0, .165))
        # hand: bowl -> over the glass -> let go -> bowl
        k = next((i for i, b in enumerate(beats) if t < b + .02), 3)
        u = 0.
        for b in beats:
            u = max(u, ease(b - .44, b - .15, t) * (1 - ease(b + .0, b + .24, t)))
        hp = pick.lerp(above, u) + Vector((.022 * (1 - u), -.03 + .015 * (1 - u), .07 * math.sin(math.pi * u) - .022 * (1 - u)))
        empty_ = max(ease(b - .13, b - .01, t) * (1 - (ease(b + .14, b + .30, t) if i < 2 else 0.)) for i, b in enumerate(beats))
        hm = take(hp + Vector((-.050 + .016, -.002, -.030 + .010)), (-.15 - .65 * u, -.90 + .38 * u, -.35 + .50 * u), (.15, .05, -.90))
        for i, o in enumerate(cubes[:3]):
            b = beats[i]
            goal = W @ (GL + stack[i])
            held = W @ (hp + Vector((-.050, 0, -.030)))                              # between finger and thumb
            if t < b - .42:
                o.matrix_world = Matrix.Translation((0, 0, -9)) if i and t < beats[i - 1] + .22 else Matrix.Translation(held)
            elif t < b - .13:
                o.matrix_world = Matrix.Translation(held) @ Euler((.2, .3, .4 * i)).to_matrix().to_4x4()
            else:
                e = min(1., max(0., (t - b + .13) / .13))
                p = (W @ (above + Vector((-.050, -.03, -.030)))).lerp(goal, e ** 1.9)
                o.matrix_world = Matrix.Translation(p) @ Euler((.2 * (1 - e) + [.35, -.30, .12][i] * e, .3 * (1 - e) + [.2, .25, -.2][i] * e, .4 * i)).to_matrix().to_4x4()
        sat = ease(beats[2] + .08, beats[2] + .40, t)
        fat.pose(loc=tuple(L0), lean=.05, hands={'R': take(GL + Vector((0, .006, -.012)), (.62, -.78, .06), (0, .06, 1)), 'L': hm}, fingers={'R': dict(shape='flat', other='rest', mix=.35), 'L': dict(shape='pinch', other='rest', mix=.45 * empty_)}, elbow={'L': V(1., .15, -.5)},
                 head=(.30 - .22 * sat + .05 * u * (1 - sat) + sway(t), .02 + .05 * (1 - u) * (1 - sat), -.08 + .34 * (1 - u) * (1 - sat) + .08 * sat), blink=shut(t, beats[0] + .34, beats[2] + .42), **seat, **alive(t, 1.))
        for q, x, yaw, sg in ((no, -1.02, .62, 1), (sm, 1.00, -.62, -1)):
            hh = lap[q.name]
            late = 0. if q is no else .13
            lookd = sum(ease(b - .12 + late, b + .12 + late, t) for b in beats)
            z = 0. if q is no else .10
            q.pose(loc=(x, .12, z), yaw=yaw, hands=hh, fingers={sd: dict(shape='rest', other='flat', mix=.2) for sd in 'LR'}, lean=.05 + .035 * lookd, head=(.12 + .04 * lookd - .26 * ease(beats[2] - .06 + 1.4 * late, beats[2] + .28 + 1.4 * late, t) + sway(t, x), .10 * sg * ease(beats[1] + .10 + late, beats[1] + .42 + late, t), sg * (.10 + .05 * lookd)),
                   ears=(.35 * sum(at(t, (b - .03, 0, 0), (b + .06, 1, 0), (b + .24, 0, 0)) for b in beats),) * 2, blink=shut(t, beats[1] - .30 + .24 * (sg > 0), beats[2] + .12 + .20 * (sg > 0)), **(sit(q)), **alive(t, x))
    return f, [(b - .42, b + .24) for b in beats]


# ------------------------------------------------------------------ H and I the rifle
def rifle_shot():
    """0:15 cleaning the rifle: down on the beat, it jams, he turns it over, and out comes a walnut."""
    stage()
    sacks((-1.05, .62, .04, .15, .20, 3), (-1.25, 1.35, -.98, .115, .185, 4))
    stones(51, [(-2.6, 1.9, .55), (2.5, 2.1, .55)])
    q, nut = puppet('normal', 1.3), walnut('nut', .046)
    b1, b2, b3, b4, b5 = HEARD[23:28]
    rod = S.empty('rodE')
    S.Cord('rodc', 40, S.mat_simple('rodm', (.30, .20, .09), .35, .9), rod, .0072).set([(x, 0, 0) for x in np.linspace(-.44, 0, 20)])
    knob = S.blob('rodk', [((.004, 0, 0), (.020, .020, .020)), ((-.440, 0, 0), (.020, .015, .015))], .005, 2, rod)
    knob.data.materials.append(S.mat_simple('rodk', (.45, .40, .30), .8, bump=.6, scale=90))
    A0, A1 = nrm(V(.97, .19, .20)), nrm(V(.86, -.16, -.46))
    ML = .5 * 0 + 1.12

    def cradle(c, axis, roll):
        # Finger row follows the bore. Roll the palm up from underneath the wood.
        front = nrm(np.cross(axis, V(0, 0, 1)))
        return hand(c, front * math.cos(roll) + np.cross(front, axis) * math.sin(roll), axis)

    def f(t):
        over = ease(b2 + .30, b3, t)
        shake = sum(jig(t, h, .05, 24, 9) for h in (b3 + .20, b3 + .42)) + .10 * at(t, (b4 - .14, 0, 0), (b4 - .06, -1, 0), (b4, 1, 0), (b4 + .20, 0, 0))
        back = ease(b5 - .30, b5 + .10, t)
        arc = math.sin(math.pi * over)
        aim = nrm(A0 * (1 - over) + A1 * over + V(0, .105 * arc, shake))
        muz = V(.175, -.535, .905) * (1 - over) + V(.21, -.67, .660) * over + V(-.08, .055, .035) * arc
        pos = muz - aim * ML
        gm = S.gun_matrix(tuple(pos), tuple(aim), (0, -.25, 1), scale=1.)
        # e = how far the knob sticks out of the muzzle
        e = at(t, (15.0, .38, 0), (b1 - .28, .39, 0), (b1, .12, -.9), (b1 + .07, .105, 0), (b1 + .12, .12, 0), (b2 - .24, .38, 0), (b2, .235, -1.7), (b2 + .03, .228, 0), (b2 + .10, .24, 0), (b2 + .17, .222, 0), (b2 + .25, .24, 0), (b2 + .46, .465, 0))
        bump = jig(t, b2, .012, 30, 9)
        ax = Matrix(np.stack([aim, nrm(np.cross(V(0, 0, 1), aim)), np.cross(aim, nrm(np.cross(V(0, 0, 1), aim)))], 1)).to_4x4()
        out = ease(b2 + .46, b3, t)
        up_ = nrm(V(0, -.25, 1) - aim * (V(0, -.25, 1) @ aim))
        # Leave room between the thumb and muzzle even at full insertion.
        e += .46 * max(0., .39 - e)
        k0 = Vector(muz + up_ * .026 + aim * (e + bump))
        k1 = Vector((.665, -.425, .735))
        # Lift clear of the falling muzzle, then ease the fist back toward the shoulder.
        kp = k0.lerp(k1, out) + Vector((.055 - .085 * out, .025 + .075 * out, .175)) * math.sin(math.pi * out ** .55)
        RM = Matrix.Translation(kp) @ F.blend(ax, Euler((.11, 1.04, -.12)).to_matrix().to_4x4(), out ** .59)
        rod.matrix_world = RM
        RM3 = np.array(RM.to_3x3())
        # Keep the thumb toward the cleaning tip and the entire fist fixed in rod space.
        Lh = hand(np.array(kp) - .12 * RM3[:, 0], RM3 @ V(0, -math.cos(.82), math.sin(.82)), -RM3[:, 0])
        Rh = cradle(gm @ Vector((.76, 0, .007)), aim, .62)
        look = turn(t, b5, .42, .02, .36) + .12 * ease(b4 + .02, b4 + .28, t) * (1 - ease(b5 - .36, b5, t))
        push = at(t, (b1 - .30, 0, 0), (b1, 1, 0), (b1 + .16, 1, 0), (b1 + .50, 0, 0))
        fell = ease(b4 + .02, b4 + .28, t) * (1 - back)                                          # he watches the walnut drop
        nod = .28 + .10 * push + .15 * over * (1 - back) + .13 * fell - .30 * ease(b5 - .34, b5, t) - .05 * at(t, (b2 - .02, 0, 0), (b2 + .06, 1, 0), (b2 + .4, .4, 0))
        q.pose(gun=gm, gun_ob=q.gun, rifle=True, hands={'L': Lh, 'R': Rh}, fingers={'R': dict(shape='grip', r=.038), 'L': dict(shape='grip', r=.0072)}, twist=.16, lean=.06 + .05 * push + .06 * over * (1 - .6 * back), side=.02,
               elbow={'L': V(.32 + .09 * out, .22 - .10 * out, -1), 'R': V(-.55, .15, -1)}, head=(nod + sway(t), .10 * at(t, (b2 + .05, 0, 0), (b2 + .3, 1, 0), (b3, 1, 0), (b4, 0, 0)) + .17 * ease(b5 + .06, b5 + .60, t), look), blink=shut(t, b2 + .16, b3 + .12, b5 + .34),
               ears=(.9 * at(t, (b5 + .26, 0, 0), (b5 + .34, 1, 0), (b5 + .56, 0, 0)), 0.), **sit(q), **alive(t, .5))
        # the walnut: squeezes out exactly on the beat, drops on the sack, rolls to a stop
        u = t - b4
        mz = Vector(muz + up_ * .026 + aim * .012)
        land = Vector((.44, -.965, .338))
        T = .20
        if u < -.06:
            nut.location, nut.scale = mz - Vector(aim) * .05, (.25,) * 3
        elif u < 0:
            k = (u + .06) / .06
            nut.location, nut.scale = mz + Vector(aim) * (.05 * k - .02), (.25 + .75 * k,) * 3
        elif u < T:
            k = u / T
            p0 = mz + Vector(aim) * .03
            nut.location, nut.scale = p0.lerp(land, k) + Vector((0, 0, .05 * 4 * k * (1 - k))), (1,) * 3
        else:
            k = ease(-.55, .55, u - T) * 2 - 1
            nut.location = land + Vector((.20 * k, -.01 * k, .030 * abs(math.sin(math.pi * min(1, (u - T) / .16))) * (u - T < .16)))
        nut.rotation_euler = (.5, .6 + 5.0 * max(0., min(u, .75)) ** .7, .3)
    return f, [(b1 - .28, b1 + .06), (b2 - .24, b2 + .28), (b3 - .40, b3 + .05), (b4 - .16, b4 + .50), (b5 - .30, b5 + .05)]


# ------------------------------------------------------------------ J feet
def J():
    """0:19 big feet on the beat, tiny feet twice as often to keep up."""
    stage(moss=.55)
    stones(61, [(-1.7, 1.2, .26), (2.0, 1.4, .34)])
    big, tiny = puppet('fat', .9), puppet('small', .9)
    yaw = math.radians(74)
    st = .36
    H.pose0(big)
    hip_ = take(front(big, .95 * big.R0, big.HIP + .045)[0], (-.42, -.90, -.24), (-1, .25, 0))          # his belly is in the way: one hand carries the rifle, the other rests on the sash

    def f(t):
        b = bp(t)
        go = .5 * st / .56 * (b - 28.5)
        for q, x, y, mult in ((big, .34, .12, .5), (tiny, -.78, -.12, 1.)):
            s = q.B['scale']
            w, mo = gait(q, b, .5 * st / .56)
            since = (b % 1) * .67
            if q is big:
                q.B['belly'] = q.belly0 * (1 + .14 * math.exp(-5 * since) * math.sin(15 * since))
            q.pose(loc=(x + math.sin(yaw) * go, y - math.cos(yaw) * go, .075), yaw=yaw, gun=carry(q, shoulder(q, -.42 if q is tiny else -.46, z=.54 if q is tiny else .42, tilt=.12 if q is tiny else .16, size=1.3 if q is tiny else 1., back=.15 if q is tiny else .08), w), gun_ob=q.gun, rifle=True,
                   **(dict(grips=((-.15, 0, -.012), (.26, 0, -.012)), hands={'L': carry(q, hip_, w)}, fingers={'L': dict(shape='rest', other='flat', mix=.5)}) if q is big else dict(grips=ONE, hands={'L': swing(q, b, w)}, fingers={'L': dict(shape='rest', other='flat', mix=.35)})), head=plus((.02, 0, -.2), mo['head']), **w, **dict(alive(t, x), tail=mo['tail'], scarf=mo['scarf'], ears=mo['ears']))
    return f, [(0, 99)]


# ------------------------------------------------------------------ K asleep on watch
def Kshot():
    """0:20 the old one on watch: his head sinks, and snaps up exactly on the beat."""
    stage()
    sacks((-3.2, -.75, 1.0, .22, .27, 4), (.55, 3.2, 1.05, .22, .27, 4), (-2.6, -1.0, 1.1, .66, .23, 3), (1.1, 2.9, 1.15, .66, .23, 3))
    q = puppet('old', 1.3)
    b = HEARD[30]

    def f(t):
        sink = ease(19.2, b - .20, t)
        up = at(t, (b - .33, 0, 0), (b - .24, -.05, 0), (b, 1., 1.6), (b + .08, 1.09, 0), (b + .26, 1, 0))
        nod = (.22 + .27 * sink) * (1 - up) - .06 * up
        look = turn(t, b + .46, .04, .42, .24)                                     # one sharp look, and he holds it
        gm = S.gun_matrix((-.33, -.47, .70), (-.03, .07, 1), (-.6, -1, 0), scale=1.)
        q.pose(yaw=.10, gun=gm, gun_ob=q.gun, rifle=True, grips=ONE, hands={'L': hang(q), 'R': fist(gm)}, fingers={'L': dict(shape='rest', other='flat', mix=.35), 'R': FIST}, lean=.10 + .10 * sink * (1 - up) - .03 * up, side=.04 * sink * (1 - up) + .008 * math.sin(1.2 * t),
               head=(nod + sway(t, 0, .008), .14 * sink * (1 - up), look), blink=1. - ease(b - .08, b + .02, t),
               ears=(1.0 * at(t, (b - .08, -.5, 0), (b + .02, 1, 0), (b + .4, .1, 0)), .9 * at(t, (b - .08, -.5, 0), (b + .03, 1, 0), (b + .44, 0, 0))), **alive(t, 0.))
    return f, [(b - .20, b + .12), (b + .10, b + .36), (b + .42, b + .70)]


# ------------------------------------------------------------------ L the flag
def L():
    """0:21 the flag on the ridge. No joke here."""
    stage()
    stones(81, [(.42, .62, .40), (-2.5, 1.2, .5), (2.4, 1.0, .42), (.95, .15, .22)])
    a, c = puppet('normal', 1.), puppet('small', 1.)
    flag = flag2.build_flag('flag')
    b1, b2 = HEARD[31:33]

    def f(t):
        flag_at(flag, Matrix.Translation((.10, .45, .02)) @ Euler((0, .008 * math.sin(2.3 * t), -.05)).to_matrix().to_4x4() @ Matrix.Scale(.98, 4), t)
        for q, x, y, yaw, sg, d in ((a, -.62, .0, .16, 1, 0.), (c, .88, -.10, -.18, -1, .17)):
            h = b2 + d
            gm = shoulder(q, -.30 if q is a else -.33, z=.40 if q is a else .54, tilt=.08, size=1. if q is a else 1.36)
            hh, ff = {'L': hang(q)}, {'L': dict(shape='rest', other='flat', mix=.35)}
            hh['R'], ff['R'] = fist(gm), FIST
            q.pose(loc=(x, y, 0), yaw=yaw, gun=gm, gun_ob=q.gun, rifle=True, grips=ONE, hands=hh, fingers=ff,
                   lean=-.075 * ease(h - .42, h + .06, t), head=(.03 - (.24 if q is a else .34) * ease(h - .46, h, t) + sway(t, x, .005), -.03 * sg, turn(t, h, .0, sg * .46, .44)), blink=shut(t, b1 + .10 + 1.6 * d), **alive(t, x))
    return f, []


# ------------------------------------------------------------------ M rifles up
def M():
    """0:22 rifles up, up, up; on the third the little one goes up with his."""
    stage()
    stones(91, [(-2.8, 1.0, .5), (2.9, 1.2, .5)])
    qs = [(puppet('normal', .8), -1.22, .10, .16), (puppet('fat', .8), .02, .0, 0.), (puppet('small', .9), 1.12, -.18, -.14)]
    hs = HEARD[33:36]
    side_ = {}
    for q, *_ in qs:
        H.pose0(q)
        side_[q.name] = take(front(q, .67 * q.R0, q.HIP - .003)[0], (-.65, -.70, -.35), (-.7, 1., 0))

    def pump(t):
        """1 at the top of each raise; the top is reached exactly on the beat."""
        a, b, c = hs
        return at(t, (a - .40, 0, 0), (a, 1., .8), (a + .10, 1.02, 0), (b - .34, .0, 0), (b, 1., 1.2), (b + .10, 1.02, 0), (c - .36, .0, 0), (c, 1., 1.2), (c + .10, 1.03, 0), (c + .5, 1., 0))

    def f(t):
        p = pump(t)
        fly = at(t, (hs[2] - .34, 0, 0), (hs[2], 1., 1.4), (hs[2] + .10, 1.05, 0), (hs[2] + .24, 1.02, -.2))
        squat = at(t, (hs[2] - .56, 0, 0), (hs[2] - .32, 1, 0), (hs[2] - .12, 0, 0))                # he bends his knees first
        for k, (q, x, y, yaw) in enumerate(qs):
            sx = -.98 * float(np.interp(.80, S.PROF, q.B['rx']))
            sh = V(sx, 0, q.HIP - .06 + .805 * q.TL)
            kick = 0.
            loc = [x, y, .035]
            if q.name == 'small':
                loc[2] = .40 * fly
                kick = fly
                pos = sh + V(-.27 + .05 * fly, -.36, .32 + .16 * p * (1 - fly) + .27 * fly)        # his arm is pulled out straight
                aim = (-.06 - .05 * p, .22, 1)
                grips, size = ((-.10, 0, -.012), (.12, 0, -.012)), 1.36
            else:
                pos = sh + V(-.29, -.455 if q.name == "fat" else -.32, .34 + .17 * p)
                aim = (-.10 - .05 * p, .22, 1)
                grips, size = ((-.115, 0, -.012), (.26, 0, -.012)), 1.
            gm = S.gun_matrix(tuple(pos), aim, (.10, -1, 0), scale=size)
            hands = None
            if q.name == 'small':
                out_ = take((.59, -.30, q.HIP + .62 * q.TL + .05 * math.sin(13 * (t - hs[2]))), (.68, -.56, .54), (-.25, -.95, .05))
                go_ = min(1., max(0., fly))
                hands, fing = {'L': F.blend(side_[q.name], out_, go_, (.10, -.14, 0))}, {'L': dict(shape='rest', other='spread', mix=go_)}
            else:
                hands, fing = {'L': side_[q.name]}, {'L': dict(shape='rest', other='flat', mix=.5)}
            st = q.B['stance']
            sw = math.sin(13 * (t - hs[2])) * kick
            feet = {'L': (.135 * st, -.02 - .10 * sw, -.02 * kick, .35 * kick, .2), 'R': (-.135 * st, -.02 + .10 * sw, -.02 * kick, .35 * kick, -.2)}
            q.pose(loc=tuple(loc), yaw=yaw, gun=gm, gun_ob=q.gun, rifle=True, grips=grips, hands=hands, fingers=fing, feet=feet, side=.02 * math.sin(1.2 * t + k) + .05 * sw * .5,
                   hip=(0, 0, q.HIP - (.055 * squat if q.name == 'small' else 0.)), head=(-.10 - .06 * p + (.15 * squat - .10 * fly if q.name == 'small' else 0.), .02 * math.sin(t + k), [.06, 0., -.05][k] + dict(fat=.46 * ease(hs[2] - .06, hs[2] + .28, t), normal=.30 * ease(hs[2] + .08, hs[2] + .44, t)).get(q.name, 0.)),
                   elbow={'R': V(-.65, 1., .10)}, ears=((.6 * fly,) * 2 if q.name == 'small' else (0, 0)), blink=shut(t, [22.62, 22.95, 22.5][k]), **alive(t, k))
    return f, [(hs[0] - .1, hs[0] + .06), (hs[1] - .32, hs[1] + .06), (hs[2] - .34, hs[2] + .24)]


# ------------------------------------------------------------------ N the map
def map_marks(sheet, parent):
    """Mountains, a sun and an arrow in ink, so anyone can see which way is up."""
    co = np.array([v.co for v in sheet.data.vertices])
    ink, red = S.mat_felt('ink', (.050, .028, .016)), S.mat_felt('inkr', (.40, .035, .022))
    def lay(pts, r, mat, nm):
        P = []
        for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
            for u in np.linspace(0, 1, 14, endpoint=False):
                P.append((x0 + (x1 - x0) * u, z0 + (z1 - z0) * u))
        P.append(pts[-1])
        Y = [co[np.argmin((co[:, 0] - x) ** 2 + (co[:, 2] - z) ** 2), 1] - .006 for x, z in P]
        Y = np.convolve(np.pad(Y, 3, 'edge'), np.ones(7) / 7, 'valid')
        S.Cord(nm, 120, mat, parent, r).set([(x, y, z) for (x, z), y in zip(P, Y)])
    lay([(-.32, -.10), (-.20, .07), (-.13, -.02), (.00, .16), (.12, -.01), (.18, .05), (.30, -.10)], .0068, ink, 'mk0')
    lay([(-.045, .10), (-.015, .065), (.015, .095), (.045, .060)], .0048, ink, 'mk1')
    lay([(.235 + .050 * math.cos(a), .165 + .050 * math.sin(a)) for a in np.linspace(0, TAU, 20)], .0062, red, 'mk2')
    lay([(-.30, .06), (-.30, .22)], .0068, red, 'mk3')
    lay([(-.335, .170), (-.30, .225), (-.265, .170)], .0068, red, 'mk4')
    lay([(-.30, -.19), (-.18, -.17), (-.08, -.21), (.04, -.18), (.16, -.20), (.27, -.17)], .0048, ink, 'mk5')


MAPY = [-.120, .66, -.168, .85]                                 # where thumb and fingers close on the curled edge


def Nshot():
    """0:24 two commanders and a map: upside down, until the old one turns it."""
    stage()
    sacks((-1.35, 1.35, .10, .16, .205, 5), (-3.2, -1.2, 1.4, .22, .27, 4), (1.3, 3.3, 1.5, .22, .27, 4))
    old, chip = puppet('old', 1.1), puppet('chip', 1.1)
    for q in (old, chip):
        q.gun.location = (0, 0, -9)
    mp = F.N.build_map('map')
    sheet = next(o for o in mp.children_recursive if o.type == 'MESH')
    map_marks(sheet, mp)
    b1, b2, b3, b4 = HEARD[36:40]
    lapo, lapc = {**laps(old, .83, **sit(old)), 'R': laps(old, .76, **sit(old))['R']}, laps(chip, **sit(chip))
    OL, CL = Vector((-.49, 0, .03)), Vector((.40, .0, .03))
    yo, yc = .20, -.10
    # the map leans back in the chipmunk's hands so that both of them, and we, can read it
    Mc = Matrix.Translation((.050, -.500, .655)) @ Euler((-.66, 0, 0)).to_matrix().to_4x4() @ Matrix.Scale(.86, 4)

    def f(t):
        spin = math.pi * (1 - at(t, (b2 + .02, 0, 0), (b3 - .02, 1., .5), (b3 + .10, 1.01, 0), (b3 + .3, 1., 0)))
        grab = max(ease(b2 - .40, b2, t) * (1 - ease(b2 + .26, b3 - .10, t)), ease(b3 - .06, b3 + .30, t))
        Mm = Mc @ Matrix.Translation((0, 0, .006 * math.sin(1.4 * t))) @ Euler((0, spin, 0)).to_matrix().to_4x4()
        mp.matrix_world = Mm
        us = ease(b4 - .16, b4 + .16, t)                                     # the old one a moment after the chipmunk
        uc = ease(b4 - .42, b4 - .08, t)
        read = at(t, (b1 - .30, 0, 0), (b1, 1, .8), (b1 + .12, 1.03, 0), (b1 + .3, 1, 0), (b2 + .1, 1, 0), (b3, 0, 0))              # heads tip over, trying to read it
        # chipmunk: holds the two long sides, opening the hands a little while the sheet turns
        busy = math.sin(math.pi * ease(b2 + .05, b3 - .02, t))
        Wc, Wo = world(chip, CL, yc), world(old, OL, yo)
        ic, io = Wc.inverted(), Wo.inverted()
        frame = Mc.to_3x3().normalized()
        hs = {}
        near = max(0., 1 - abs(t - 606 / 24) / .075)                         # the old one has just let go: the chipmunk's hand closes on the passing edge
        hs['L'] = F.hold(ic.to_3x3() @ frame, I4, tuple(ic @ (Mc @ Vector((.355 + .165 * busy - .13 * near, -.075 - .02 * busy - .05 * near, -.06)))), (-.9, -.30 - .22 * busy, -.40), (0, -.08, 1))
        hs['R'] = lapc['R']
        chip.pose(loc=tuple(CL), yaw=yc, hands=hs, fingers={'L': dict(shape='paper'), 'R': dict(shape='rest', other='flat', mix=.2)}, lean=.05, elbow={'L': V(.9, .1, -.45), 'R': V(-.9, .1, -.6)},
                  head=(.34 - .06 * at(t, (b3 - .1, 0, 0), (b3 + .1, 1, 0), (b3 + .35, 0, 0)) - .30 * uc + sway(t), .34 * read - .15 * ease(b4 + .04, b4 + .60, t), -.12 + .12 * uc), blink=shut(t, b1 + .28, b3 + .22, b4 + .34), **sit(chip), **alive(t, 1.))
        # the old one: thinks, reaches over, turns the corner round
        gone = max(spin - math.pi, -1.15)
        hold2 = ease(b3 - .06, b3 + .30, t)
        cor = Mc @ (Euler((0, gone * (1 - hold2), 0)).to_matrix() @ Vector((-.355, -.045, .04 - .10 * hold2)))                 # the sheet curls towards us at its edge
        touch = F.hold(io.to_3x3() @ frame, I4, tuple(io @ cor), (.95, -.10 - .38 * busy, .23 - .40 * busy), (0, .08, -1))
        beard = hand(headmat(old, hip=(0, 0, .40), lean=.04, head=(.26, 0, .4)) @ Vector((.07, old.My - .02, -.215)), (-.5, .6, .6), (.1, .2, -1))
        old.pose(loc=tuple(OL), yaw=yo, hands={'R': F.blend(lapo['R'], touch, grab, (-.05, -.10, .06)), 'L': lapo['L']}, fingers={'R': dict(shape='rest', other='paper', mix=grab), 'L': dict(shape='rest', other='flat', mix=.2)}, elbow={'R': V(-1., .25, -.55)}, lean=.04 + .07 * grab,
                 head=(.24 - .03 * read - .30 * us + sway(t, 2), .34 * read * (1 - ease(b2 - .5, b2 - .1, t)) + .13 * ease(b4 + .10, b4 + .60, t), .46 - .64 * us), blink=shut(t, b1 + .05, b2 + .24, b3 + .40),
                 ears=(0., .9 * at(t, (b4 + .24, 0, 0), (b4 + .33, 1, 0), (b4 + .54, 0, 0))), **sit(old), **alive(t, 2.))
    return f, [(b2 - .38, b2 + .05), (b2 + .10, b3 + .02), (b4 - .28, b4 + .05)]


def wall_shot():
    f, speed = wall_scene()
    return f, speed


CAMS = dict(
    A=dict(loc=(-.10, -6.3, 1.62), tgt=(-.05, .4, 1.29), lens=66, focus=(0, .50, 1.2), fstop=.34),
    B=dict(loc=(.02, -4.9, 1.62), tgt=(.02, .5, 1.25), lens=71, focus=(0, .48, 1.3), fstop=.36),
    C=dict(loc=(.30, -8.0, 2.05), tgt=(.10, 0, 1.36), lens=52, focus=(.4, -.3, 1.2), fstop=.42),
    D=dict(loc=(-.12, -5.4, 1.62), tgt=(-.06, 0, 1.22), lens=62, focus=(-.1, -.30, 1.5), fstop=.30),
    E=dict(loc=(.10, -4.7, 1.50), tgt=(.02, 0, 1.13), lens=80, focus=(0, -.42, 1.30), fstop=.24),
    F=dict(loc=(.02, -4.9, 1.62), tgt=(.02, .5, 1.25), lens=71, focus=(0, .48, 1.3), fstop=.36),
    G=dict(loc=(.02, -5.1, 1.60), tgt=(.02, .1, .80), lens=72, focus=(0, -.18, .9), fstop=.36),
    H=dict(loc=(.62, -3.5, 1.35), tgt=(.24, -.35, .93), lens=88, focus=(.22, -.42, .95), fstop=.24),
    I=dict(loc=(-.02, -4.9, 1.40), tgt=(-.06, -.2, .80), lens=66, focus=(.1, -.42, 1.0), fstop=.30),
    J=dict(loc=(.05, -3.7, .50), tgt=(.02, 0, .355), lens=64, focus=(.1, .0, .2), fstop=.40),
    K=dict(loc=(.35, -4.6, 1.45), tgt=(.02, 0, 1.14), lens=72, focus=(0, -.36, 1.25), fstop=.24),
    L=dict(loc=(.05, -7.0, .95), tgt=(.24, 0, 1.45), lens=60, focus=(-.2, -.05, 1.5), fstop=.36),
    M=dict(loc=(0, -7.0, 1.34), tgt=(0, 0, 1.25), lens=58, focus=(0, -.25, 1.4), fstop=.36),
    N=dict(loc=(-.02, -5.0, 1.72), tgt=(-.04, 0, .90), lens=74, focus=(0, -.36, 1.0), fstop=.30))
SCENE = dict(A=wall_shot, B=wall_shot, C=C, D=D, E=E, F=Fshot, G=G, H=rifle_shot, I=rifle_shot, J=J, K=Kshot, L=L, M=M, N=Nshot)
SPAN = {k: (2 * a, 2 * b) for k, (a, b) in F.CUTS.items()}
