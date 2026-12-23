"""The scenes of a new film. This starter has three short scenes on beats 0 to 7 that show the right way to do the hard things:

A  an upright rifle in ONE hand low on the wood, the other arm hanging, heads that turn on a beat
B  sitting: hips at .40, open hands resting on the real cloth (thighs, or the sash when a belly is in the way)
C  a walk: feet on the beat, no sliding, the free arm swinging against its leg

Copy a scene, change it, give it a letter in SCENE, CAMS and SPAN. shots2.py holds 14 finished scenes to borrow from
(marching with a flag, turban, moustache, tea and sugar, cleaning a rifle, feet, asleep on watch, salute, map).
"""
from shots2 import *            # all helpers: take, hang, fist, laps, on_front, shoulder, gait, sit, stage, sacks, at, ease, turn, shut ...
import film2 as K


def Ascene():
    """Two on watch. One looks over, the other notices a moment later."""
    stage()
    stones(12, [(-2.6, 1.5, .42), (2.5, 1.4, .38)])
    a, b = puppet('normal', 1.), puppet('skinny', 1.)            # build once; detail 1 near, .6 far
    b1, b2 = HEARD[1], HEARD[2]

    def f(t):                                                     # t = seconds into the film. Only smooth functions of t in here.
        for q, x, yaw, ph, h, look in ((a, -.45, .12, 0., b1, .55), (b, .55, -.14, 2., b2 - .10, -.50)):
            gm = shoulder(q, -.30, z=.44, tilt=.09)               # the rifle first, then the hand from the rifle
            q.pose(loc=(x, 0, 0), yaw=yaw, gun=gm, gun_ob=q.gun, rifle=True, grips=ONE,
                   hands={'R': fist(gm), 'L': hang(q)},           # one fist on the wood below the lock, the free arm hangs
                   fingers={'R': FIST, 'L': dict(shape='rest', other='flat', mix=.35)},
                   head=(.03 + sway(t, ph), 0, turn(t, h, .0, look)), lean=.02, blink=shut(t, b1 - .2 + .23 * ph), **alive(t, ph))
    return f, []


def Bscene():
    """Two sitting. The hands of a slim one lie on his thighs; a fat one's belly is in the way, so his lie on his sash."""
    stage()
    sacks((-1.30, -.25, .06, .16, .21, 3), (.22, 1.42, .06, .16, .21, 3))
    stones(31, [(-2.5, 1.8, .5), (2.6, 2.0, .5)])
    a, b = puppet('normal', 1.), puppet('fat', 1.)
    for q in (a, b):
        q.gun.location = (0, 0, -9)                               # no rifle in this scene
    lap = laps(a, .72, **sit(a))                                      # poses him once, then samples the cloth that is really there
    H.pose0(b, lean=.04, **sit(b))
    sash = {sd: on_front(b, sg * .40, .40 + .12, (-sg * .80, 0, -.40)) for sd, sg in (('L', 1), ('R', -1))}
    b1 = HEARD[4]

    def f(t):
        for q, x, yaw, hands, ph, late in ((a, -.76, .16, lap, 0., 0.), (b, .82, -.16, sash, 1.4, .14)):
            nod = .10 * at(t, (b1 + late - .25, 0, 0), (b1 + late, 1, 0), (b1 + late + .12, .8, 0), (b1 + late + .5, 0, 0))
            q.pose(loc=(x, 0, .02), yaw=yaw, hands=hands, fingers={sd: dict(shape='rest', other='flat', mix=.2 if q is a else .5) for sd in 'LR'}, lean=.05 if q is a else .04,
                   head=(.08 + nod + sway(t, ph), .02, turn(t, b1 + late + .5, .0, .45 if q is a else -.40)), blink=shut(t, b1 + .30 + late), **sit(q), **alive(t, ph))
    return f, []


def Cscene():
    """Walking: a foot comes down on every beat, the standing foot never slides, the free arm swings against its leg."""
    stage(moss=.6)
    stones(61, [(-2.2, 1.6, .34), (2.4, 1.5, .38)])
    q = puppet('normal', 1.)
    yaw, G = math.radians(62), .5 * .34 / .56                     # G = ground covered on each beat

    def f(t):
        b = bp(t)
        w, mo = gait(q, b, G)
        go = G * (b - bp(4.7))
        lf = alive(t)
        lf.update(tail=mo['tail'], scarf=mo['scarf'], ears=mo['ears'])
        gm = shoulder(q, -.29, z=.42, tilt=.16, back=.19)
        q.pose(loc=(math.sin(yaw) * go, -math.cos(yaw) * go, .035), yaw=yaw, gun=carry(q, gm, w), gun_ob=q.gun, rifle=True, grips=ONE,
               hands={'L': swing(q, b, w)}, fingers={'L': dict(shape='rest', other='flat', mix=.35)},
               head=plus((.02, 0, -.42 + sway(t)), mo['head']), blink=shut(t, 4.6), **w, **lf)
    return f, []


SCENE = dict(A=Ascene, B=Bscene, C=Cscene)
CAMS = dict(A=dict(loc=(.05, -5.6, 1.62), tgt=(.05, 0, 1.10), lens=58, focus=(0, -.30, 1.3), fstop=.36),
            B=dict(loc=(.05, -5.6, 1.45), tgt=(.03, 0, .84), lens=62, focus=(0, -.35, 1.0), fstop=.36),
            C=dict(loc=(.10, -5.8, 1.40), tgt=(.05, 0, .92), lens=60, focus=(0, -.10, 1.0), fstop=.38))
SPAN = dict(A=(0, 48), B=(48, 96), C=(96, 128))                   # frames at 24 a second; always even; cuts fall on a beat or just before it
