"""The animator's hands. Turns the smooth film into photographs of puppets that somebody moved by hand.

- one photograph every two frames (12 a second, like the reel), and the photograph nearest a beat shows the landing itself
- a part is left alone until it has moved enough to be worth touching, then it is set down a little off: steps, not floating
- wool shifts where fingers touched it; the lamps are never exactly as bright twice
Everything depends only on the frame number, so a stopped render carries on with the very same poses.
"""
import json, math, os, zlib
import numpy as np
import bpy
from mathutils import Matrix, Quaternion, Vector
import squirrel as S
import clearfur as C

HEARD = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'beats.json')))['heard']
NEAR = [2 * round(12 * b) for b in HEARD]                       # the photograph nearest each beat
LAG = [b - k / 24 for b, k in zip(HEARD, NEAR)]
now = dict(fr=0, dry=False)
held, touched, wool, lamps = {}, set(), [], {}
people = {}
track, rec = {}, {}                                             # who -> what the head should really do, worked out for the whole scene
KEYS = ('nod', 'tip', 'look', 'side', 'twist', 'ear', 'scarf', 'lid')
DT = 1 / 96


def rng(*k):
    return np.random.default_rng(zlib.crc32(repr(k).encode()))


def clock(fr):
    """The moment of the film that this photograph shows."""
    t = fr / 24 + float(np.interp(fr, NEAR, LAG))
    return t if fr in NEAR else t + rng('clock', fr).uniform(-.36, .36) / 24


def study(f, t0, t1):
    """Run the scene once without a camera, look at what every head does, and act it out properly:
    a small move the other way first, a dip through the arc, a little too far and back; shoulders, scarf and ears come after."""
    rec.clear(), track.clear()
    now['rec'] = True
    T = np.arange(t0 - .8, t1 + .8, DT)
    for t in T[::2]:
        now['t'] = t
        f(t)
    now['rec'] = False

    def blur(x, s, late=0.):
        n = int(4 * s / DT) + 1
        k = np.exp(-.5 * (np.arange(-n, n + 1) * DT / s) ** 2)
        y = np.convolve(np.pad(x, n, 'edge'), k / k.sum(), 'valid')
        return np.interp(T - late, T, y)
    for who, r in rec.items():
        tt = np.array([x[0] for x in r])
        nod, tip, look = (np.interp(T, tt, np.array([x[1][k] for x in r])) for k in range(3))
        lids = np.interp(T, tt, [x[2] for x in r])
        speed = blur(np.gradient(look, DT), .035)

        def act(x, k):
            """The cartoon filter: x minus a little of its own acceleration gives lead-in and follow-through."""
            return np.clip(-k * np.gradient(np.gradient(blur(x, .060), DT), DT), -.075, .075)
        d = dict(look=act(look, .0042), nod=act(nod, .0036) + np.minimum(.030 * np.abs(speed), .085), tip=act(tip, .0042) + .07 * blur(look, .08, .06))
        slow = blur(look, .09, .10)
        d['twist'] = .32 * slow                                 # the shoulders come round after the head
        d['look'] = d['look'] - .8 * d['twist']                 # (which already carries the head a part of the way)
        d['side'] = .20 * blur(tip, .09, .08)
        v = blur(speed, .05, .07)
        d['ear'], d['scarf'] = np.clip(-.10 * v, -.35, .35), np.clip(.16 * v, -.45, .45)
        # eyes close through a big turn, unless they were about to blink anyway
        d['lid'] = np.zeros(len(T))
        big = np.abs(speed) > 1.55
        i = 0
        while i < len(T):
            if big[i]:
                j = i
                while j < len(T) and big[j]:
                    j += 1
                m = i + int(np.argmax(np.abs(speed[i:j])))
                w = np.abs(T - T[m])
                if lids[w < .55].max() < .3:
                    d['lid'] = np.maximum(d['lid'], np.clip(1.5 - w / .085, 0, 1))
                i = j
            i += 1
        track[who] = d


def extra(who):
    d = track.get(who)
    t = now.get('t', 0.)
    if d is None or now.get('rec'):
        return dict.fromkeys(KEYS, 0.)
    n = len(d['look'])
    i = (t - (now['t0'] - .8)) / DT
    return {k: float(np.interp(i, np.arange(n), d[k])) for k in KEYS}


def finish(who, k):
    """Add what study() worked out for this moment to a pose."""
    e = extra(who)
    h = k.get('head', (0, 0, 0))
    k['head'] = (h[0] + e['nod'], h[1] + e['tip'], h[2] + e['look'])
    k['side'], k['twist'] = k.get('side', 0.) + e['side'], k.get('twist', 0.) + e['twist']
    if 'ears' in k or 'scarf' in k or 'blink' in k:
        a = k.get('ears', (0, 0))
        k['ears'], k['scarf'], k['blink'] = (a[0] + e['ear'], a[1] + e['ear']), k.get('scarf', 0.) + e['scarf'], max(k.get('blink', 0.), e['lid'])
    return k


def nudge(who, part, val, slack, slip, uneven):
    """Leave the part where it is, or move it: never quite the distance that was meant."""
    val = np.atleast_1d(np.asarray(val, float))
    was = held.get((who, part))
    if was is None:
        held[who, part] = val
        return val
    d = val - was
    if np.linalg.norm(d) < slack:
        return was
    r = rng(who, part, now['fr'])
    new = val + r.normal(0, slip, val.shape) + d * uneven * np.clip(r.normal(), -1.6, 1.6)
    held[who, part] = new
    touched.add(who)
    return new


def nudge_matrix(who, part, m, slack=.004, turn=.011):
    """Things in the hands: held still until they really move, then set down where they belong."""
    m = Matrix(m)
    was = held.get((who, part))
    if was is not None:
        a, b = was.to_quaternion(), m.to_quaternion()
        if (m.translation - was.translation).length < slack and a.rotation_difference(b).angle % math.pi < turn:
            return was
        touched.add(who)
    held[who, part] = m
    return m


pose0 = fur0 = None


def pose(q, **k):
    n = q.name
    if now.get('rec'):
        rec.setdefault(n, []).append((now['t'], k.get('head', (0, 0, 0)), k.get('blink', 0.)))
        return
    people[n] = q
    k.setdefault('blink', 0.)
    finish(n, k)
    k['loc'] = tuple(nudge(n, 'loc', k.get('loc', (0, 0, 0)), .0045, 0, 0))
    k['yaw'] = float(nudge(n, 'yaw', k.get('yaw', 0.), .012, .003, .07)[0])
    k['lean'], k['side'], k['twist'] = map(float, nudge(n, 'body', [k.get(x, 0.) for x in ('lean', 'side', 'twist')], .011, .0035, .10))
    k['head'] = tuple(map(float, nudge(n, 'head', k.get('head', (0, 0, 0)), .019, .0040, .08)))
    k['ears'] = tuple(map(float, nudge(n, 'ears', k.get('ears', (0, 0)), .07, .030, .12)))
    k['tail'] = tuple(map(float, nudge(n, 'tail', k.get('tail', (0, 0)), .026, .011, .12)))
    k['scarf'] = float(nudge(n, 'scarf', k.get('scarf', 0.), .06, .025, .12)[0])
    k['breath'] = float(nudge(n, 'breath', k.get('breath', 0.), .45, .10, 0)[0])
    k['blink'] = round(4 * min(1., max(0., k.get('blink', 0.)))) / 4                # lids are swapped, not slid
    if k.get('gun') is not None:
        k['gun'] = nudge_matrix(n, 'gun', k['gun'])
    if k.get('hands'):
        k['hands'] = {sd: nudge_matrix(n, 'hand' + sd, m) for sd, m in k['hands'].items()}
    do = {}
    for i, sd in enumerate('LR'):                                                     # fingers: small shifts now and then, one or two at a time
        d = dict((k.get('fingers') or {}).get(sd) or {})
        ph = 1.7 * i + 2.3 * CASTN.index(n) if n in CASTN else i
        life = [.075 * math.sin(1.9 * now['t'] + ph + 1.1 * j) * math.sin(.83 * now['t'] + 2.1 * j + ph) for j in range(4)] + [.03 * math.sin(1.3 * now['t'] + ph)]
        d['wiggle'] = tuple(map(float, nudge(n, 'fingers' + sd, np.add(life, d.get('wiggle', (0,) * 5)), .045, .010, .10)))
        if d.get('other'):
            d['mix'] = float(np.clip(nudge(n, 'close' + sd, d.get('mix', 0.), .03, .008, .04)[0], 0, 1))
        do[sd] = d
    k['fingers'] = do
    if not now['dry']:
        pose0(q, **k)


CASTN = ('skinny', 'fat', 'small', 'normal', 'old', 'chip')


def fur(ob, *a, **k):
    """Same wool, plus four other ways it can lie after being touched."""
    ho = fur0(ob, *a, **k)
    if ob.name.startswith(CASTN) and ho.type == 'CURVES':
        nc = len(ho.data.curves)
        p = np.empty(len(ho.data.points) * 3, 'f4')
        ho.data.position_data.foreach_get('vector', p)
        p = p.reshape(nc, -1, 3)
        root, s = p[:, 0], np.linspace(0, 1, p.shape[1])[None, :, None] ** 1.4
        ln = np.linalg.norm(p[:, -1] - root, axis=1)[:, None, None]
        ways = [p.ravel()]
        for w in range(4):
            f = np.stack([S.wob(root, 900 + 31 * w + c, 13., 1) for c in range(3)], 1)      # patches about as big as a fingertip
            f *= np.clip(S.wob(root, 1400 + w, 5., 1) * 2.2 + .55, 0, 1)[:, None]            # and not everywhere
            ways.append((p + f[:, None] * s * np.minimum(ln, .045) * .13).astype('f4').ravel())     # a hair's breadth: the markings must not flicker
        wool.append((next(c for c in CASTN if ob.name.startswith(c)), ho, ways, [0, 0]))            # [way it lies, way last written]
    return ho


def install():
    global pose0, fur0
    pose0, fur0 = S.Squirrel.pose, S.fur
    S.Squirrel.pose, S.fur = pose, fur


def photograph(f, fr, dry=False):
    """Set the puppets up for the photograph at frame fr."""
    now.update(fr=fr, dry=dry)
    touched.clear()
    now['t'] = clock(fr)
    f(now['t'])
    worn = {}
    for i, (who, ho, ways, cur) in enumerate(wool):
        r = rng('wool', i, fr)
        w = int(r.integers(5)) if r.random() < (.80 if who in touched else .25) else cur[0]
        cur[0] = w
        if dry:
            continue
        q = next((x for x in people.values() if ho.name.startswith(x.name + '_')), None)
        if q is not None and C._part(q, ho) is not None:
            worn.setdefault(q.name, []).append((ho, ways[w]))        # combed over the clothes below
        elif w != cur[1]:
            ho.data.position_data.foreach_set('vector', ways[w])
            ho.data.update_tag()
            cur[1] = w
    if dry:
        return
    for n, items in worn.items():
        C.tidy(people[n], items)
        C.tidy_cores(people[n])
    for o in bpy.data.objects:
        if o.type == 'LIGHT' and o.data.type == 'AREA':
            e = lamps.setdefault(o.name, o.data.energy)
            o.data.energy = e * (1 + float(np.clip(rng('lamp', o.name, fr).normal(0, .007), -.016, .016)))
