"""Original soundtrack for the felt-squirrel Peshmerga film: a small mountain march, synthesised from nothing.

Run with Blender's bundled Python (needs only numpy):
    /Applications/Blender.app/Contents/Resources/<ver>/python/bin/python3.13 music.py
Writes soundtrack.wav next to this file: 48 kHz, 24-bit stereo, exactly 26.75 s.

89.6 bpm, beat 0 at 0.07 s. The march is in Hijaz on D (Eb a little high, F# a little low), the portrait
and the campfire in Bayati on D, with a neutral second (E half-flat) that is meant to sit between Eb and E.
No samples: Karplus-Strong double courses, modal drums, additive reed, synthesised room and valley.
"""
import os
import sys
import time
import wave

import numpy as np

SR, BPM, T0, DUR = 48000, 89.6, .07, 26.75
N = int(round(DUR * SR))
PAD = 3 * SR
LEN = N + PAD
TAU = 2 * np.pi
HERE = os.path.dirname(os.path.abspath(__file__))
POSES = dict(A=0, B=32, C=49, D=70, E=101, F=134, G=158, H=183, I=189, J=225, K=236, L=250, M=266, N=285, END=321)
CUT = {k: v / 12 for k, v in POSES.items()}


def bt(b):
    """Time of beat b."""
    return T0 + b * 60 / BPM


def rng_for(name):
    return np.random.default_rng([ord(c) for c in name] + [1986])


# ------------------------------------------------------------------ filters (analogue prototypes, applied by FFT)
def lp(f, fc, q=.707):
    s = 1j * f / fc
    return 1 / (s * s + s / q + 1)


def hp(f, fc, q=.707):
    s = 1j * f / fc
    return s * s / (s * s + s / q + 1)


def bp(f, fc, q):
    s = 1j * f / fc
    return (s / q) / (s * s + s / q + 1)


def peak(f, fc, db, q):
    s, a = 1j * f / fc, 10 ** (db / 40)
    return (s * s + s * a / q + 1) / (s * s + s / (a * q) + 1)


def shelf(f, fc, db, high):
    """First-order shelf."""
    s, a = 1j * f / fc, 10 ** (db / 20)
    return (1 + a * s) / (1 + s) if high else (a + s) / (1 + s)


def filt(x, H, pad=4096):
    """Filter along the last axis by a function H(f); short signals get their own small FFT."""
    n = x.shape[-1]
    m = 2 ** int(np.ceil(np.log2(n + pad)))
    f = np.fft.rfftfreq(m, 1 / SR)
    return np.fft.irfft(np.fft.rfft(x, m) * H(f), m)[..., :n]


def conv(x, ir):
    n = x.shape[-1]
    m = 2 ** int(np.ceil(np.log2(n + ir.shape[-1])))
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[..., :n]


def slow(n, rate, rng, smooth=True):
    """Slow random curve, about unit deviation, `rate` new values a second."""
    k = int(n / SR * rate) + 4
    x = np.arange(n) / SR * rate
    p = rng.standard_normal(k)
    i = x.astype(int)
    u = x - i
    if smooth:
        u = u * u * (3 - 2 * u)
    return p[i] * (1 - u) + p[i + 1] * u


def read_at(y, pos):
    """Cubic read of y at fractional positions."""
    i = np.clip(pos.astype(int), 1, len(y) - 3)
    u = pos - i
    a, b, c, d = y[i - 1], y[i], y[i + 1], y[i + 2]
    return b + .5 * u * (c - a + u * (2 * a - 5 * b + 4 * c - d + u * (3 * (b - c) + d - a)))


# ------------------------------------------------------------------ buses
BUS = {k: np.zeros((2, LEN)) for k in ('snare', 'daf', 'rings', 'lute1', 'lute2', 'reed', 'drone', 'fx')}


def put(bus, x, t, pan=0., gain=1.):
    """Add a mono or stereo clip at time t; pan -1..1, constant power plus a small interaural delay."""
    i = int(round(t * SR))
    if x.ndim == 1:
        th = (pan + 1) * np.pi / 4
        d = int(round(abs(pan) * 14))
        gl, gr = np.cos(th) * 1.414 * gain, np.sin(th) * 1.414 * gain
        parts = ((0, gl, d if pan > 0 else 0), (1, gr, d if pan < 0 else 0))
        for ch, g, k in parts:
            a = max(0, i + k)
            m = min(len(x) - (a - i - k), LEN - a)
            BUS[bus][ch, a:a + m] += g * x[a - i - k:a - i - k + m]
    else:
        a = max(0, i)
        m = min(x.shape[1] - (a - i), LEN - a)
        BUS[bus][:, a:a + m] += gain * x[:, a - i:a - i + m]


HUM = rng_for('human')


def hum(ms=3.5, cap=8.):
    """A few milliseconds of hand."""
    return float(np.clip(HUM.normal(0, ms), -cap, cap)) / 1000


# ------------------------------------------------------------------ snare
SN = rng_for('snare')


def snare_hit(vel, wire=1., body=1., click=1.):
    r = SN
    n = int(.42 * SR)
    t = np.arange(n) / SR
    v = vel * (1 + r.normal(0, .05))
    bend = 1 + .07 * np.exp(-t / .012) * v
    x = np.zeros(n)
    for f, tau, a in ((212, .060, 1.), (338, .042, .62), (476, .030, .40), (662, .020, .26), (905, .013, .15)):
        f *= 1 + r.normal(0, .004)
        x += a * (1 + r.normal(0, .18)) * np.sin(TAU * np.cumsum(f * bend) / SR + r.uniform(0, .5)) * np.exp(-t / tau)
    x *= .55 * body
    # stick: a very short, soft-edged tap
    tap = r.standard_normal(n) * np.exp(-t / .0016) * (1 - np.exp(-t / .0002))
    x += .55 * click * filt(tap, lambda f: lp(f, 3200 + 2800 * v) * hp(f, 500))
    # wires: they answer the skin a moment later and rattle on
    env = (1 - np.exp(-t / .0022)) * (.80 * np.exp(-t / (.030 + .022 * v)) + .20 * np.exp(-t / (.085 + .05 * v)))
    flutter = 1 + .35 * np.sin(TAU * 212 * t + r.uniform(0, 6)) + .18 * slow(n, 400, r)
    fc = 2900 * (1 + r.normal(0, .06))
    w = filt(r.standard_normal(n) * env * flutter,
             lambda f: hp(f, 1150) * lp(f, 5200 + 2600 * v) * peak(f, fc, 4, 1.) * shelf(f, 7500, -5, True))
    x += .95 * wire * w
    x[-2400:] *= np.linspace(1, 0, 2400)
    return x * v ** 1.35


def snare(t, vel, exact=False, **k):
    put('snare', snare_hit(vel, **k), t + (0 if exact else hum()), .17 + SN.normal(0, .015))


def roll(t0, t1, v0, v1, curve=1.6, rate=60 / BPM / 16):
    """Buzz roll: 64th-note bounces, alternating hands, swelling from v0 to v1. Ends just before t1."""
    m = int(round((t1 - t0) / rate))
    for k in range(m):
        u = k / max(m - 1, 1)
        v = v0 + (v1 - v0) * u ** curve
        v *= (1., .74, .90, .68)[k % 4] * (1 + SN.normal(0, .08))
        snare(t0 + (t1 - t0) * k / m + SN.normal(0, .0022), v, True, body=.55, click=.45, wire=1.15)


def rim(t, vel, f=1., exact=False, bus='snare', pan=.2):
    """Stick on the rim: small dry wood."""
    r = SN
    n = int(.12 * SR)
    s = np.arange(n) / SR
    x = np.zeros(n)
    for fr, tau, a in ((820, .010, 1.), (1370, .008, .8), (2150, .006, .5), (3300, .004, .25)):
        x += a * np.sin(TAU * fr * f * (1 + r.normal(0, .012)) * s + r.uniform(0, 1)) * np.exp(-s / tau)
    x += .5 * filt(r.standard_normal(n) * np.exp(-s / .0012), lambda q: lp(q, 5000) * hp(q, 700))
    put(bus, .5 * x * vel ** 1.3, t + (0 if exact else hum()), pan)


# ------------------------------------------------------------------ daf: skin, and the iron rings inside the frame
DF = rng_for('daf')
NR = 16
RING_IN = np.zeros((NR, 2, LEN))


def ring_irs():
    r = rng_for('rings')
    n = int(.16 * SR)
    t = np.arange(n) / SR
    out = []
    for _ in range(NR):
        x = np.zeros(n)
        for _ in range(13):
            f = 10 ** r.uniform(np.log10(2800), np.log10(12500))
            x += r.uniform(.3, 1) * (3600 / f) ** .6 * np.sin(TAU * f * t + r.uniform(0, 6)) * np.exp(-t / r.uniform(.006, .034))
        out.append(x / np.sqrt(np.sum(x * x)))
    return np.array(out)


def jingle(t, amp, tau=.085, count=46, rise=.004, span=None):
    """A handful of rings falling back on the frame: sparse ticks, thinning out."""
    r = DF
    k = max(3, int(count * (1 + r.normal(0, .1))))
    dt = r.exponential(tau, k) + rise * r.uniform(0, 1, k) if span is None else np.sort(r.uniform(0, span, k))
    a = amp * r.lognormal(-.35, .6, k) * (np.exp(-dt / (tau * 2.2)) if span is None else 1.) / np.sqrt(count) * 2.
    i = np.clip(((t + dt) * SR).astype(int), 0, LEN - 1)
    w = r.integers(0, NR, k)
    p = np.clip(r.normal(-.1, .4, k), -.9, .9)
    s = r.choice([-1., 1.], k)
    np.add.at(RING_IN, (w, 0, i), a * s * np.cos((p + 1) * np.pi / 4))
    np.add.at(RING_IN, (w, 1, i), a * s * np.sin((p + 1) * np.pi / 4))


def dum(t, vel, exact=False, rings=1., long=1.):
    """Open stroke near the middle of a big frame drum, tuned close to D."""
    r = DF
    n = int(1.1 * SR)
    s = np.arange(n) / SR
    v = vel * (1 + r.normal(0, .04))
    f0 = 74.5 * (1 + r.normal(0, .006))
    bend = 1 + .16 * v * np.exp(-s / .028)
    x = np.zeros(n)
    for ra, tau, a in ((1, .24, .80), (1.593, .16, .66), (2.135, .115, .56), (2.295, .10, .30), (2.653, .085, .24),
                       (2.917, .07, .17), (3.5, .055, .15), (4.06, .045, .12), (5.1, .032, .09)):
        x += a * (1 + r.normal(0, .12)) * np.sin(TAU * np.cumsum(f0 * ra * bend) / SR) * np.exp(-s / (tau * long))
    x *= 1 - np.exp(-s / .0009)
    th = r.standard_normal(n) * np.exp(-s / .0055)
    x += 1.3 * filt(th, lambda f: lp(f, 750 + 900 * v) * hp(f, 120))
    x[-4800:] *= np.linspace(1, 0, 4800)
    t += 0 if exact else hum(2.5, 6)
    put('daf', .8 * x * v ** 1.25, t, -.10 + r.normal(0, .02))
    if rings:
        jingle(t + .004, .30 * rings * v ** 1.4, .10, 34)


def tek(t, vel, exact=False, rings=1., soft=False):
    """Finger stroke at the edge."""
    r = DF
    n = int(.30 * SR)
    s = np.arange(n) / SR
    v = vel * (1 + r.normal(0, .06))
    x = np.zeros(n)
    k = .72 if soft else 1.
    for f, tau, a in ((168, .045, .35), (296, .040, .55), (431, .034, .7), (590, .026, .6), (815, .020, .5),
                      (1130, .014, .4), (1570, .010, .3), (2140, .007, .2)):
        f *= k * (1 + r.normal(0, .015))
        x += a * (1 + r.normal(0, .2)) * np.sin(TAU * f * s + r.uniform(0, .8)) * np.exp(-s / tau)
    sl = r.standard_normal(n) * np.exp(-s / (.006 if soft else .009))
    x = .5 * x + (.45 if soft else .8) * filt(sl, lambda f: bp(f, 1900 * k, .6) * lp(f, 6500))
    t += 0 if exact else hum(3.2)
    put('daf', .62 * x * v ** 1.3, t, -.16 + r.normal(0, .03))
    if rings:
        jingle(t + .002, .42 * rings * v ** 1.3, .07, 40)


# ------------------------------------------------------------------ tanbur: Karplus-Strong double courses
LU = rng_for('tanbur')


def ks(freq, dur, events, t60, damp, off=None):
    """Plucked string. Loop = integer delay + 3-tap damping + cubic fractional delay, run one period at a time."""
    n = int(dur * SR)
    period = SR / freq
    D = int(np.floor(period - 2))
    d = period - 1 - D
    lag = [np.prod([(d - j) / (k - j) for j in range(4) if j != k]) for k in range(4)]
    h = np.convolve(lag, [damp / 2, 1 - damp, damp / 2])
    x = np.zeros(n)
    G = np.full(n, 10 ** (-3 / (freq * t60)))
    for t, e in events:
        i = int(t * SR)
        if i >= n:
            continue
        m = min(len(e), n - i)
        x[i:i + m] += e[:m]
        if i > 0:                                         # the plectrum touches the string before it lets go again
            G[max(0, i - int(.9 * period)):i] *= .5
    if off is not None and off < dur:
        G[int(off * SR):] *= 10 ** (-3 / (freq * .16))    # finger lifts
    p = D + 6
    y = np.zeros(n + p)
    for i in range(0, n, D):
        m = min(D, n - i)
        y[p + i:p + i + m] = x[i:i + m] + G[i:i + m] * np.convolve(y[p + i - D - 5:p + i - D + m], h, 'valid')
    return y[p:]


def pluck(freq, vel, pos, down=True):
    """One period of excitation: the corner of a plucked string, softened by the plectrum, plus some scrape."""
    r = LU
    period = SR / freq
    n = int(period) + 1
    pos = np.clip(pos + r.normal(0, .012), .06, .45)
    x = np.where(np.arange(n) < pos * n, 1 - pos, -pos) * (1.3 if down else -1.15)
    x = x + r.standard_normal(n) * (.16 + .16 * vel)
    k = np.hanning(int(SR * (.00052 - .00030 * np.clip(vel, 0, 1)) * (1 + r.normal(0, .08))) + 3)
    x = np.convolve(x, k / k.sum())
    return (x - x.mean()) * vel ** 1.25


def lute(t, midi, dur, vel, trem=0, mute=False, slide=None, bus='lute1', pan=-.26, exact=False, ring=0., swell=None,
         pos=.17, grace=None):
    """A note on the double course. trem = strokes per beat; slide = (semitones, seconds); grace = midi of an ornament."""
    r = LU
    t = t + (0 if exact else hum(3.0, 7))
    f = 440 * 2 ** ((midi - 69) / 12)
    if grace is not None:
        lute(t - .062, grace, .055, vel * .62, bus=bus, pan=pan, exact=True)
        vel *= .92
    total = dur + (.30 if not mute else .1) + ring
    if trem:
        step = 60 / BPM / trem
        m = max(1, int(round(dur / step)))
        ts = [k * step + (r.normal(0, .0025) if k else 0) for k in range(m)]
        vs = []
        for k in range(m):
            u = k / max(m - 1, 1)
            s = 1. if swell is None else swell[0] + (swell[1] - swell[0]) * u
            vs.append(vel * s * ((1. if k == 0 else .80) if k % 2 == 0 else .62) * (1 + r.normal(0, .07)))
    else:
        ts, vs = [0.], [vel]
    t60 = (3.4 if midi < 60 else 2.6) * (1 + r.normal(0, .05))
    damp = .30 if midi < 60 else .24
    if mute:
        t60, damp = .17, .55
    det = 3.2 * (1 + r.normal(0, .2))                      # cents between the two strings of the course
    gap = .0035 + abs(r.normal(0, .0012))
    out = []
    for s, cents in enumerate((-det / 2, det / 2)):
        fs = f * 2 ** (cents / 1200)
        ev = []
        for k, (a, v) in enumerate(zip(ts, vs)):
            first = (s == 0) == (k % 2 == 0)
            ev.append((a + (0 if first else gap), pluck(fs, v * (1 if first else .82), pos, k % 2 == 0)))
        y = ks(fs, total + .05, ev, t60 * (1 + r.normal(0, .06)), damp, off=dur + ring)
        if slide:
            n = len(y)
            u = np.clip(np.arange(n) / SR / slide[1], 0, 1)
            rate = 2 ** (slide[0] * u * u * (3 - 2 * u) / 12)
            pos_ = np.cumsum(rate) - rate[0]
            y = read_at(y, np.minimum(pos_, n - 4)) * (pos_ < n - 4)
        out.append(y)
    n = min(map(len, out))
    a, b = out[0][:n], out[1][:n]
    fade = np.ones(n)
    fade[-1200:] = np.linspace(1, 0, 1200)
    q = np.arange(int(.02 * SR)) / SR                      # the plectrum itself, on every stroke
    for e, v in zip(ts, vs):
        tick = r.standard_normal(len(q)) * np.exp(-q / .0018) * (1 - np.exp(-q / .0003))
        c = 3400 * (1 + r.normal(0, .1))
        put(bus, .55 * v ** 1.3 * filt(tick, lambda f: bp(f, c, .8), 1024), t + e, pan)
    put(bus, a * fade, t, np.clip(pan - .10, -1, 1), .5)
    put(bus, b * fade, t, np.clip(pan + .10, -1, 1), .5)


def strum(t, notes, vel, dur, spread=.011, up=False, exact=False, **k):
    t = t + (0 if exact else hum(3.0, 7))
    seq = notes[::-1] if up else notes
    for i, m in enumerate(seq):
        lute(t + i * spread, m, dur - i * spread, vel * (1 - .06 * i), exact=True, **k)


def body_ir():
    """Small carved bowl with a thin wooden face."""
    r = rng_for('bowl')
    n = int(.14 * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for f, tau, a in ((148, .030, .35), (236, .034, .8), (327, .028, .9), (468, .022, .75), (634, .018, .62), (872, .014, .55),
                      (1190, .011, .46), (1660, .008, .40), (2310, .006, .34), (3120, .0045, .26), (4300, .003, .16)):
        x += a / (tau * SR / 2) * np.sin(TAU * f * t + r.uniform(-.4, .4)) * np.exp(-t / tau)      # a = gain at resonance
    x *= 1.7
    x[0] += .50
    return x


# ------------------------------------------------------------------ balaban / shimshal: an additive reed with breath
RD = rng_for('reed')


def reed(notes, breath=.5, bright=1., pan=.12, gain=1., release=.16):
    """One breath. notes = (start, end, midi, level); legato between them."""
    r = RD
    a0 = notes[0][0] - .070
    n = int((notes[-1][1] + release * 2.2 - a0) * SR)
    t = np.arange(n) / SR + a0
    semi, amp, since = np.full(n, float(notes[0][2])), np.zeros(n), np.full(n, 9.)
    for s, e, m, v in notes:
        k = t >= s - .012
        semi[k] = m
        since[k] = t[k] - s
        amp[k] = v
        amp[(t >= s - .024) & (t < s + .010)] *= .72        # the tongue barely touches between notes
    amp[t > notes[-1][1]] = 0

    def smooth(x, sec):
        w = np.hanning(int(sec * SR) | 1)
        h = len(w) // 2
        y = np.concatenate([np.full(h, x[0]), x, np.full(h, x[-1])])
        return conv(np.concatenate([y, np.zeros(len(w))]), w / w.sum())[2 * h:2 * h + n]
    semi = smooth(semi, .075)
    amp = np.maximum(smooth(np.concatenate([[0], amp[1:]]), .085), 0)
    rel = t > notes[-1][1] - .02
    amp[rel] = np.maximum(amp[rel], 0)
    vib = np.clip((since - .20) / .45, 0, 1)
    rate = 5.1 + .35 * slow(n, 1.5, r)
    semi = semi + .19 * vib * np.sin(TAU * np.cumsum(rate) / SR) + .035 * slow(n, 3, r) - .75 * np.exp(-(t - a0) / .055)
    f = 440 * 2 ** ((semi - 69) / 12)
    ph = TAU * np.cumsum(f) / SR
    lvl = amp * (1 + .10 * vib * np.sin(TAU * np.cumsum(rate) / SR - .6) + .05 * slow(n, 9, r))
    x = np.zeros(n)
    for k in range(1, 17):
        fk = k * f
        if fk.max() > 12000:
            break
        form = .25 + np.exp(-((fk - 520) / 330) ** 2) + .75 * np.exp(-((fk - 1150) / 420) ** 2) + .42 * np.exp(-((fk - 2700) / 700) ** 2)
        a = k ** -.85 * (1. if k % 2 else .62) * form * np.clip(lvl, 0, 1.4) ** (1 + (.16 / bright) * (k - 1))
        x += a * (1 + .05 * slow(n, 14, r)) * np.sin(k * ph + r.uniform(0, 6))
    nz = r.standard_normal(n)
    air = filt(nz, lambda q: hp(q, 700) * lp(q, 5200) * peak(q, 1700, 5, 1.))
    chiff = np.exp(-np.clip(since + .012, 0, 9) / .035)
    x += breath * air * lvl * (.16 + .10 * chiff) * (1 + .45 * np.sin(ph))
    x[-600:] *= np.linspace(1, 0, 600)
    put('reed', .34 * gain * x, a0, pan)


# ------------------------------------------------------------------ drone
def drone(points, notes, seed, gain, top=900.):
    """Low held fifth, two breathing voices a few cents apart. points = (seconds, level)."""
    r = rng_for(seed)
    t = np.arange(LEN) / SR
    env = np.interp(t, [p[0] for p in points], [p[1] for p in points])
    w = np.hanning(int(.12 * SR) | 1)
    env = conv(np.concatenate([env, np.zeros(len(w))]), w / w.sum())
    env = env[len(w) // 2:len(w) // 2 + LEN]
    out = np.zeros((2, LEN))
    for m, lev in notes:
        f0 = 440 * 2 ** ((m - 69) / 12)
        for ch in range(2):
            c = 2 ** ((2.1 if ch else -2.1) * (1 + r.normal(0, .2)) / 1200)
            ph = TAU * f0 * c * t + .012 * np.cumsum(slow(LEN, 2.5, r)) * TAU * f0 * c / SR * .1
            for k in range(1, 13):
                if k * f0 > 2600:
                    break
                a = lev * k ** -1.05 * (1.15 if k in (2, 3, 4) else 1) * (1 + .28 * slow(LEN, 1.6, r))
                out[ch] += a * np.sin(k * ph + r.uniform(0, 6))
    air = np.array([r.standard_normal(LEN) for _ in range(2)])
    out = filt(out, lambda f: lp(f, top) * hp(f, 55), 65536) + .10 * filt(air, lambda f: bp(f, 420, .7) * lp(f, 1500), 65536)
    BUS['drone'] += gain * out * env


# ------------------------------------------------------------------ small sounds
FX = rng_for('fx')


def magazine(t):
    """Pose 201: the magazine slides home. A short scrape, wood-and-steel clack exactly at t, a tiny spring after it."""
    r = FX
    n = int(.40 * SR)
    s = np.arange(n) / SR
    x = np.zeros(n)
    for f, tau, a in ((410, .016, .7), (760, .014, 1.), (1240, .011, .9), (1890, .008, .6),      # stock and receiver
                      (2730, .020, .32), (3610, .026, .24), (4870, .018, .15), (6350, .012, .08)):    # steel
        x += a * np.sin(TAU * f * s + r.uniform(0, .6)) * np.exp(-s / tau)
    x += 1.1 * filt(r.standard_normal(n) * np.exp(-s / .0022), lambda f: lp(f, 5200) * hp(f, 300))
    put('fx', .62 * x, t, .05)
    y = np.zeros(n)
    for f, tau, a in ((1510, .009, 1.), (2480, .012, .7), (3950, .016, .4)):
        y += a * np.sin(TAU * f * s + r.uniform(0, 1)) * np.exp(-s / tau)
    put('fx', .17 * y, t + .046, .10)
    m = int(.20 * SR)
    u = np.arange(m) / m
    sc = filt(r.standard_normal(m), lambda f: bp(f, 2100, .9) * lp(f, 5000)) * u ** 1.6 * (1 - u) ** .35 * (1 + .5 * slow(m, 90, r))
    put('fx', .13 * sc, t - .235, -.02)


def step(t, vel, pan):
    """A klash shoe on moss and grit."""
    r = FX
    n = int(.17 * SR)
    s = np.arange(n) / SR
    g = np.zeros(n)
    k = r.integers(0, int(.10 * SR), 90)
    np.add.at(g, k, r.normal(0, 1, 90) * np.exp(-k / SR / .035))
    x = filt(g, lambda f: bp(f, 1500 * (1 + r.normal(0, .1)), .5) * lp(f, 4200)) * 1.3
    x += .5 * filt(r.standard_normal(n) * np.exp(-s / .018), lambda f: lp(f, 260) * hp(f, 60)) * 2
    put('fx', .5 * vel * x, t + hum(4), pan)


# ------------------------------------------------------------------ the score
D2, A2, D3, A3, D4 = 38, 45, 50, 57, 62
Eb4, Fs4, G4, A4, Bb4, C5, D5, Eb5, Fs5 = 63.10, 65.88, 67, 69, 70, 72, 74, 75.10, 77.88       # Hijaz, as a fretless hand leans it
En4, F4 = 63.55, 65                                                                             # Bayati: E half-flat


def groove(b0, b1, level, skip=(), drag=True, lift=0.):
    """The march itself: dum on 1 and 3, tek on 2 and 4, the little snare talking in between."""
    b = b0
    while b < b1 - 1e-6:
        u = level * (1 + lift * (b - b0) / max(b1 - b0, 1))
        q = round((b % 1) * 4)
        odd = int(b) % 2 == 1
        if not any(abs(b - s) < .13 for s in skip):
            if q == 0:
                (tek if odd else dum)(bt(b), (.80 if odd else .95) * u)
                if odd:
                    dum(bt(b), .42 * u, rings=0)
                    if drag:
                        snare(bt(b) - .066, .20 * u, body=.5)
                        snare(bt(b) - .033, .26 * u, body=.5)
                snare(bt(b), (.84 if odd else .66) * u)
            elif q == 2:
                tek(bt(b), .40 * u, soft=True, rings=.8)
                snare(bt(b), .42 * u)
            elif q == 3:
                snare(bt(b), .50 * u)
                if odd:
                    tek(bt(b), .30 * u, soft=True, rings=.5)
            elif q == 1 and odd:
                snare(bt(b), .20 * u, body=.6)
        b += .25


def line(notes, vel, octave=0, bus='lute1', pan=-.26, **k):
    """Melody: (beat, length in beats, midi[, accent[, options]])."""
    for e in notes:
        b, d, m = e[:3]
        acc = e[3] if len(e) > 3 else 1.
        o = dict(k)
        o.update(e[4] if len(e) > 4 else {})
        lute(bt(b), m + octave, d * 60 / BPM * .97, vel * acc, bus=bus, pan=pan, **o)


def cb(name):
    """Beat number (fractional) of a cut."""
    return (CUT[name] - T0) * BPM / 60


def score():
    # ---- A: the wall. Barrels come up on a climbing line, then knock softly onto the stones.
    dum(bt(0), .80, True, long=1.2)
    jingle(bt(0) + .02, .30, .30, 60)
    strum(bt(0), [D3, A3, D4], .62, 1.6, .016, exact=True, ring=.5)
    line([(.5, .25, D4, .62), (.75, .25, Eb4, .68), (1., .25, Fs4, .76), (1.25, .25, G4, .84),
          (1.5, 1.5, A4, .95, dict(trem=8, swell=(.75, 1.))), (3., .25, G4, .8), (3.25, .25, Fs4, .72), (3.5, .36, Eb4, .78)], .74)
    dum(bt(2), .55)
    tek(bt(1), .30, soft=True)
    tek(bt(2.5), .28, soft=True)
    tek(bt(3), .42)
    for p, v, f in ((25.0, .34, .84), (26.3, .26, 1.0), (27.6, .32, .92), (28.6, .22, 1.08)):
        rim(p / 12, v, f, True, 'fx', (-.45, .35, -.15, .5)[int(p) - 25])
    roll(bt(3), CUT['B'], .10, .52)

    # ---- B: three squirrels, three notes, each from its own place along the wall.
    snare(CUT['B'], .74, True)
    tek(CUT['B'], .55, True)
    dum(bt(4), .82, True)
    strum(bt(4), [D3, A3], .60, .30, exact=True)
    for k, (b, m, g) in enumerate(((4.5, D4, 60), (5., Fs4, G4), (5.5, A4, Bb4))):
        lute(bt(b), m, .17, .74 + .05 * k, grace=g, pan=(-.55, -.1, .35)[k])
        tek(bt(b), .46 + .07 * k, rings=.8)
        snare(bt(b) + 60 / BPM / 4, .22 + .04 * k, body=.7)
    lute(bt(5.75), G4, .15, .62)
    roll(bt(5.5), bt(6), .12, .50)

    # ---- C, D: the column marches; the tune, then its answer an octave up the mountain.
    cd = cb('D')
    dum(bt(6), 1., True)
    snare(bt(6), .88, True)
    jingle(bt(6), .42, .16, 60)
    groove(6.25, 12.3, .90, skip=(cd, cb('E')), lift=.12)
    line([(6., .75, A4, 1.), (6.75, .25, Bb4, .75), (7., .5, A4, .92, dict(grace=Bb4)), (7.5, .25, G4, .78), (7.75, .25, Fs4, .74),
          (8., .55, G4, .92)], .86)
    snare(CUT['D'], .86, True)
    snare(CUT['D'] - .036, .32, True, body=.6)
    tek(CUT['D'], .80, True, rings=1.2)
    dum(CUT['D'], .55, True)
    answer = [(9.25, .25, C5, .80), (9.5, .25, Bb4, .82), (9.75, .25, A4, .76),
              (10., .5, C5, .98, dict(grace=D5)), (10.5, .25, Bb4, .78), (10.75, .25, A4, .76), (11., .25, G4, .90), (11.25, .25, A4, .76),
              (11.5, .5, Fs4, .90), (12., .25, Eb4, .84), (12.25, .22, D4, .80)]
    lute(CUT['D'], D5, .40, .96, exact=True, trem=8)
    lute(CUT['D'], D4, .40, .62, exact=True, bus='lute2', pan=.34)
    line(answer, .90)
    line(answer, .58, -12, 'lute2', .34)
    for b in (6, 7, 8, 9, 10, 11, 12):
        lute(bt(b), D3 if b != 11 else 55, .42, .56, bus='lute2', pan=.34, ring=.1)
        if b not in (8, 12):
            strum(bt(b + .5), [A3, D4], .34, .13, .007, up=True, bus='lute2', pan=.34)

    # ---- E: the portrait. The drums step back and the reed speaks, in Bayati.
    dum(CUT['E'], .60, True, long=1.15)
    strum(CUT['E'], [D3, A3, D4], .46, 1.1, .020, exact=True, ring=.3)
    reed([(CUT['E'], bt(13.5), A4, .92), (bt(13.5), bt(14), G4, .80), (bt(14), bt(14.75), F4, .90), (bt(14.75), bt(15), En4, .72),
          (bt(15), bt(15.5), F4, .82), (bt(15.5), bt(16), En4, .78), (bt(16), bt(16.62), D4, .74)], breath=.55)
    for b, v in ((13, .34), (15, .36), (16, .30)):
        dum(bt(b), v, rings=.5)
    for b, v in ((14, .30), (14.5, .18), (15.5, .20)):
        tek(bt(b), v, soft=True, rings=.9)
    line([(13.5, .5, A3, .8), (14., .5, D4, .9), (14.5, .5, A3, .7), (15., .5, D3, .95), (15.5, .5, A3, .75), (16., .5, D4, .8)], .44, ring=.35)

    # ---- F: one ducks (poses 137-141), waits, and pops back up (145-150).
    tek(CUT['F'], .62, True)
    snare(CUT['F'], .44, True)
    lute(CUT['F'], D4, .16, .74, exact=True, grace=Eb4)
    lute(bt(17), A4, .46, .84, trem=8, slide=(-7., .36))
    snare(bt(17), .34)
    dum(bt(17.5), .52, rings=.5)
    rim(bt(17.75), .32, 1.1)
    for k, (m, v) in enumerate(((D4, .52), (Eb4, .58), (Fs4, .66), (G4, .74))):
        lute(bt(18 + k / 8), m, .07, v)
    snare(bt(18), .30)
    lute(bt(18.5), A4, .20, .90, grace=Bb4)
    tek(bt(18.5), .66, rings=1.2)
    dum(bt(18.5), .44, rings=0)
    line([(18.75, .20, A4, .6), (19., .25, G4, .72), (19.25, .28, F4, .6)], .74)
    snare(bt(19), .32)
    dum(bt(19), .42, rings=.4)

    # ---- G: the fire. A slow strum on G, then home to D; almost no drum, only a palm keeping time.
    strum(CUT['G'], [43, D3, 55, 58], .32, 1.1, .034, exact=True, ring=.5)
    dum(CUT['G'], .20, True, rings=.5)
    tek(CUT['G'], .26, True, soft=True)
    line([(20.25, .25, D4, .8), (20.5, .5, F4, .9), (21.5, .25, D4, .8), (21.75, .25, En4, .8), (22., .6, D4, .9)], .32, ring=.45)
    strum(bt(21), [D3, A3], .31, .9, .026, ring=.4)
    for b, v in ((20, .19), (21, .22), (22, .19)):
        dum(bt(b), v, rings=.3)
    reed([(bt(20.5), bt(21.25), A3, .40), (bt(21.25), bt(22.45), D4, .46)], breath=.7, bright=.8, gain=.62)

    # ---- H, I: hands at work. Muted strings and rim, a held breath, the click at 16.75 s, then the drum gathers.
    dum(CUT['H'], .44, True, rings=.5, long=1.2)
    lute(CUT['H'], D3, .20, .70, exact=True, mute=True)
    for b, m, v in ((23, D3, .64), (23.25, D3, .48), (23.75, D3, .50), (24, 51.1, .62), (24.25, D3, .42), (24.5, D3, .52)):
        lute(bt(b), m, .16, v, mute=True, pos=.12)
    lute(CUT['I'], 51.1, .16, .60, exact=True, mute=True)
    rim(CUT['I'], .42, 1., True)
    for b, v, f in ((23, .34, 1.), (24, .40, 1.), (24.5, .30, 1.12)):
        rim(bt(b), v, f)
    dum(bt(24), .34, rings=.3)
    jingle(bt(23.5), .16, count=70, span=.75)
    magazine(201 / 12)
    dum(bt(25), .50, rings=0, long=1.2)
    strum(bt(25), [D3, A3], .40, .5, .012, ring=.2)
    for b, m, v in ((25.5, D3, .46), (25.75, D3, .40), (26, 51.1, .60), (26.25, D3, .44), (26.5, 53.88, .62), (26.75, D3, .48),
                    (27, 55, .72), (27.25, 53.88, .60), (27.5, A3, .80), (27.75, 55, .62)):
        lute(bt(b), m, .18, v, mute=b < 26.9, pos=.13)
    for b, v in ((26, .46), (26.5, .34), (27, .62), (27.5, .60)):
        dum(bt(b), v, rings=.5)
    rim(bt(25.5), .30)
    rim(bt(26), .34)
    roll(bt(26), CUT['J'], .05, .62, 1.9)

    # ---- J: feet.
    snare(CUT['J'], .80, True)
    tek(CUT['J'], .60, True)
    dum(bt(28), 1., True)
    snare(bt(28), .62, True)
    groove(28.25, 29.2, .92, skip=(cb('K'),))
    for b, p in ((28, -.35), (28.08, .3), (28.5, .1), (29, .4), (29.07, -.2)):
        step(bt(b), .8 if b % 1 < .2 else .4, p)
    strum(bt(28), [D3, A3, D4], .72, .30)
    line([(28.5, .25, D4, .8), (28.75, .25, Eb4, .82), (29., .25, Fs4, .95)], .80)
    line([(28.5, .25, D4, .8), (28.75, .25, Eb4, .82), (29., .25, Fs4, .95)], .5, -12, 'lute2', .34)

    # ---- K: the ridges. Drums stop; the reed calls and the valley answers.
    dum(CUT['K'], .42, True, rings=.8, long=1.3)
    jingle(CUT['K'], .20, .35, 50)
    tek(CUT['K'], .50, True)
    reed([(CUT['K'], bt(30.25), D5, .82), (bt(30.25), bt(30.5), C5, .66), (bt(30.5), bt(31.02), A4, .74)], breath=1.0, bright=.9, gain=.66, pan=.18)
    lute(CUT['K'], D3, 1.0, .36, exact=True, ring=.5)
    lute(bt(30), A3, .8, .26, ring=.4)
    lute(bt(30.5), D4, .5, .24, ring=.3)
    roll(bt(30.5), bt(31), .04, .24)

    # ---- L: the flag. The ground shifts to C and G and the line climbs.
    dum(bt(31), .86, True)
    snare(bt(31), .66, True)
    jingle(bt(31), .36, .2, 60)
    climb = [(31., .5, G4, .84), (31.5, .5, A4, .90), (32., .5, Bb4, .96), (32.5, .5, C5, 1.)]
    line([(b, d, m, a, dict(trem=8, swell=(.85, 1.05))) for b, d, m, a in climb], .78)
    for b, m in ((31, 48), (31.5, 55), (32, 48), (32.5, 55)):
        lute(bt(b), m, .30, .58, bus='lute2', pan=.34)
    reed([(bt(b), bt(b + d), m, .74 + .24 * (b - 31) / 1.5) for b, d, m, _ in climb], breath=.45, bright=1.1, gain=.80)
    for b, v in ((31.5, .46), (32, .74), (32.5, .66), (32.75, .60)):
        dum(bt(b), v, rings=.6)
    tek(bt(32), .60)
    for b, v in ((31.25, .30), (31.5, .48), (31.75, .42)):
        snare(bt(b), v)
    roll(bt(32), bt(33), .16, .68, 1.5)

    # ---- M: rifles up. Everybody on the beat, rings on the lift between.
    for b, v in ((33, 1.06), (34, 1.), (35, 1.02)):
        dum(bt(b), v, True, rings=1.3, long=1.15)
        tek(bt(b), .80 * v, True)
        snare(bt(b), .96 * v, True)
        jingle(bt(b), .46, .15, 60)
        strum(bt(b), [D3, A3, D4], .84, .42, .009, exact=True, bus='lute2', pan=.34, ring=.1)
        if b < 35:
            tek(bt(b + .5), .70, rings=1.3)
            snare(bt(b + .5), .50)
            snare(bt(b + .75), .54)
            snare(bt(b + .25), .26, body=.6)
    snare(bt(34) - .066, .28)
    snare(bt(34) - .033, .34)
    peak_ = [(33., .75, D5, 1., dict(trem=8)), (33.75, .25, Eb5, .86), (34., .5, Fs5, 1., dict(trem=8)), (34.5, .25, Eb5, .84), (34.75, .25, D5, .82),
             (35., .34, C5, .96)]
    line(peak_, 1.10)
    line([e[:4] for e in peak_], .62, -12, 'lute2', .30)
    reed([(bt(b), bt(b + d), e[0], .98) for b, d, *e in peak_], breath=.4, bright=1.25, gain=.92)

    # ---- N: map and binoculars. The tune walks down and comes home on beat 37; one last quiet pluck on 38.
    cn = CUT['N']
    dum(cn, .72, True)
    snare(cn, .46, True)
    strum(cn, [55, D4, Bb4], .72, .26, .013, exact=True)
    line([(35.75, .25, A4, .84), (36., .5, G4, .92, dict(grace=A4)), (36.5, .25, Fs4, .80), (36.75, .25, Eb4, .78)], .76)
    line([(36., .5, 55, .9), (36.5, .5, 48, .8)], .52, 0, 'lute2', .34)
    tek(bt(36), .46)
    dum(bt(36), .56)
    tek(bt(36.5), .30, soft=True)
    for b, v in ((35.75, .28), (36, .40), (36.25, .18), (36.5, .28), (36.75, .30)):
        snare(bt(b), v)
    roll(bt(36.5), bt(37), .05, .26)
    reed([(cn, bt(35.75), Bb4, .84), (bt(35.75), bt(36), A4, .74), (bt(36), bt(36.5), G4, .80), (bt(36.5), bt(36.75), Fs4, .70),
          (bt(36.75), bt(37), Eb4, .70), (bt(37), bt(38.4), D4, .72)], breath=.5, gain=.85, release=.45)
    dum(bt(37), .80, True, long=1.5)
    snare(bt(37), .34, True)
    jingle(bt(37), .30, .30, 60)
    strum(bt(37), [D3, A3, D4, Fs4], .70, 2.6, .020, exact=True, ring=.5)
    lute(bt(38), D5, 1.4, .34, ring=.5, pos=.42)
    dum(bt(38), .26, rings=.6, long=1.3)

    # ---- the ground under it all
    c = CUT
    drone([(0, 0.), (.25, .75), (c['B'], .85), (c['C'], .8), (c['D'], .95), (c['E'] - .05, .95), (c['E'] + .3, .85), (c['F'], .75), (c['F'] + .2, .45),
           (c['G'] - .1, .45), (c['G'] + .3, .62), (c['H'], .55), (c['H'] + .3, .70), (16.60, .95), (16.74, .55), (17.2, .75), (c['J'], 1.),
           (c['K'], .8), (c['K'] + .3, .85), (c['L'] - .1, .8), (c['L'] + .1, .15), (c['M'] - .1, .15), (c['M'], 1.15), (c['N'], 1.), (bt(37), 1.), (25.6, .85), (26.75, 0.), (40, 0.)],
          [(D2, .8), (A2, .55), (D3, .60), (A3, .22)], 'droneD', .10)
    drone([(0, 0.), (c['L'] - .12, 0.), (c['L'] + .05, 1.), (c['M'] - .12, 1.15), (c['M'] + .02, 0.), (40, 0.)],
          [(36, .8), (43, .6), (48, .6), (55, .25)], 'droneC', .10)
    drone([(0, 0.), (c['H'], 0.), (16.5, .34), (16.74, .0), (17.4, .16), (c['J'] - .1, .34), (c['J'], 0.), (40, 0.)],
          [(39.1, .7), (51.1, .6)], 'droneT', .09, 700)                                 # a semitone rubbing against D, only in H and I


# ------------------------------------------------------------------ space
def space():
    r = rng_for('space')

    def tail(sec, bands, ch):
        n = int(sec * SR)
        t = np.arange(n) / SR
        x = np.zeros(n)
        for (lo, hi), rt, g in bands:
            x += g * filt(r.standard_normal(n), lambda f: hp(f, lo) * lp(f, hi)) * 10 ** (-3 * t / rt)
        return x
    def unit(x):
        f = np.fft.rfftfreq(len(x), 1 / SR)
        return x / np.sqrt(np.mean(np.abs(np.fft.rfft(x)[(f > 200) & (f < 3000)]) ** 2))
    room, val = [], []
    for ch in range(2):
        x = tail(.6, (((90, 500), .42, .9), ((500, 2500), .38, 1.), ((2500, 9000), .24, .8)), ch) * .5
        x *= 1 - np.exp(-np.arange(len(x)) / SR / .006)
        e = np.zeros(len(x))
        for k in range(9):
            i = int((.0045 + .0042 * k + r.uniform(0, .003)) * SR)
            e[i] += r.choice([-1, 1]) * .82 ** k * 9
        x += filt(e, lambda f: lp(f, 5200) * hp(f, 150))
        room.append(unit(x))
        y = tail(2.9, (((110, 500), 2.0, .8), ((500, 1800), 1.8, 1.), ((1800, 5000), 1.0, .6)), ch)
        y *= 1 - np.exp(-np.arange(len(y)) / SR / .09)
        y = np.concatenate([np.zeros(int(.045 * SR)), y])
        for d, g in (((.335, 34.), (.670, 16.)) if ch == 0 else ((.502, 26.), (.837, 11.))):      # ridges answering on the half and quarter beat
            i, m = int(d * SR), int(.05 * SR)
            b = r.standard_normal(m) * np.hanning(m) * g / np.sqrt(m) * 6
            y[i:i + m] += filt(b, lambda f: lp(f, 2200) * hp(f, 250))
        val.append(unit(y))
    return np.array(room), np.array(val)


def reverb(x, ir):
    m = np.array([x[0] * .72 + x[1] * .28, x[1] * .72 + x[0] * .28])
    return conv(m, ir)


# ------------------------------------------------------------------ mastering
def kweight(f):
    """BS.1770 K-weighting from its 48 kHz biquads."""
    z = np.exp(-1j * TAU * f / SR)
    a = (1.53512485958697 - 2.69169618940638 * z + 1.19839281085285 * z * z) / (1 - 1.69065929318241 * z + .73248077421585 * z * z)
    return a * (1 - 2 * z + z * z) / (1 - 1.99004745483398 * z + .99007225036621 * z * z)


def blocks(x, win=.4, hop=.1):
    y = filt(x, kweight, 65536)
    c = np.concatenate([[0], np.cumsum(np.sum(y * y, 0))])
    w, h = int(win * SR), int(hop * SR)
    i = np.arange(0, x.shape[1] - w + 1, h)
    return (c[i + w] - c[i]) / w


def lufs(x):
    p = blocks(x)
    p = p[p > 10 ** ((-70 + .691) / 10)]
    g = p[p > p.mean() * .1]
    return -.691 + 10 * np.log10(g.mean())


def upsample(x, k):
    n = x.shape[-1]
    X = np.fft.rfft(x)
    Y = np.zeros(x.shape[:-1] + (n * k // 2 + 1,), complex)
    Y[..., :X.shape[-1]] = X * k
    return np.fft.irfft(Y, n * k)


def glue(x, thr=-19., ratio=2., att=.018, rel=.20):
    """Gentle bus compressor, detector in 1 ms steps."""
    h = SR // 1000
    m = x.shape[1] // h
    e = np.sqrt(np.mean(filt(x, lambda f: hp(f, 90), 65536)[:, :m * h].reshape(2, m, h) ** 2, axis=(0, 2)) + 1e-12)
    db = 20 * np.log10(e)
    want = np.minimum(0, (thr - db) * (1 - 1 / ratio))
    g = np.zeros(m)
    s, ka, kr = 0., np.exp(-1 / (att * 1000)), np.exp(-1 / (rel * 1000))
    for i in range(m):
        k = ka if want[i] < s else kr
        s = k * s + (1 - k) * want[i]
        g[i] = s
    G = np.interp(np.arange(x.shape[1]), (np.arange(m) + .5) * h, g)
    return x * 10 ** (G / 20), g


def tape(x, drive=1.35, bias=.045):
    """Soft, slightly lopsided saturation at 4x, so nothing folds back."""
    u = upsample(x, 4)
    y = (np.tanh(drive * u + bias) - np.tanh(bias)) / drive
    n = x.shape[-1]
    Y = np.fft.rfft(y)[..., :n // 2 + 1] / 4
    return np.fft.irfft(Y, n)


B = 16


def true_peaks(x):
    """4x oversampled peak of every 16-sample block."""
    m = x.shape[1] // B
    return np.abs(upsample(x, 4)).max(0)[:m * B * 4].reshape(m, B * 4).max(1)


def limit(x, p, ceil):
    """Look-ahead true-peak limiter: 3 ms ahead, 90 ms release. p = true_peaks(x)."""
    m = len(p)
    need = np.minimum(1, ceil / np.maximum(p, 1e-9))
    L = 9
    pad = np.pad(need, L, constant_values=1)
    ahead = np.lib.stride_tricks.sliding_window_view(pad, 2 * L + 1).min(1)
    g, s, kr = np.zeros(m), 1., np.exp(-B / SR / .09)
    for i in range(m):
        s = min(ahead[i], 1 - (1 - s) * kr)
        g[i] = s
    w = np.hanning(L + 2)
    g = np.convolve(np.pad(g, (L + 2) // 2, mode='edge'), w / w.sum(), 'valid')[:m]
    G = np.interp(np.arange(x.shape[1]), (np.arange(m) + .5) * B, g)
    return x * G, g


# every bus is set to a K-weighted level measured in one shot, so the balance survives changes to the instruments
LEVEL = dict(snare=('D', -20.5), daf=('D', -18.5), rings=('D', -32.), lute1=('D', -18.5), lute2=('D', -25.), reed=('E', -20.5), drone=('D', -30.),
             fx=('I', -35.))
ROOM = dict(snare=.42, daf=.32, rings=.36, lute1=.34, lute2=.38, reed=.34, drone=.12, fx=.40)
VALLEY = dict(snare=.15, daf=.13, rings=.10, lute1=.16, lute2=.14, reed=.26, drone=.05, fx=.16)


def valley_ride():
    """The valley opens at the lookout, the peak and the end, and closes round the fire and the close work."""
    c, t = CUT, np.arange(LEN) / SR
    p = [(0, 1.1), (c['C'], .8), (c['E'], .9), (c['G'] - .1, .8), (c['G'], .55), (c['H'], .55), (c['J'], .7), (c['K'] - .02, .8), (c['K'], 1.9), (c['L'], 1.5),
         (c['M'], 1.4), (c['N'], 1.3), (26.75, 1.3), (60, 1.3)]
    return np.interp(t, *zip(*p))


def main():
    t0 = time.time()
    score()
    irs = ring_irs()
    BUS['rings'] += sum(conv(RING_IN[k], irs[k]) for k in range(NR))
    ir = body_ir()
    for b in ('lute1', 'lute2'):
        BUS[b] = filt(conv(BUS[b], ir), lambda f: hp(f, 75) * shelf(f, 2600, 4.0, True) * shelf(f, 9000, -4, True), 65536)
    BUS['reed'] = filt(BUS['reed'], lambda f: hp(f, 160) * shelf(f, 5000, -3, True), 65536)
    BUS['snare'] = filt(BUS['snare'], lambda f: hp(f, 130) * peak(f, 420, -2.5, 1.2), 65536)
    BUS['daf'] = filt(BUS['daf'], lambda f: hp(f, 42) * peak(f, 150, 1.5, .9), 65536)
    BUS['rings'] = filt(BUS['rings'], lambda f: hp(f, 1800) * shelf(f, 7000, -4, True), 65536)
    print(f'synth {time.time() - t0:.1f} s')

    room, val = space()
    ride = valley_ride()
    dry, rm, vl = (np.zeros((2, LEN)) for _ in range(3))
    for b, x in BUS.items():
        shot, level = LEVEL[b]
        k = list(POSES)
        a, z = CUT[shot], CUT[k[k.index(shot) + 1]]
        y = filt(x, kweight, 65536)[:, int(a * SR):int(z * SR)]
        x *= 10 ** ((level + .691) / 20) / np.sqrt(np.sum(np.mean(y * y, 1)))
        dry += x
        rm += x * ROOM[b]
        vl += x * VALLEY[b] * ride
    # keep the low end out of the reverbs
    wet = reverb(filt(rm, lambda f: hp(f, 140), 65536), room) + reverb(filt(vl, lambda f: hp(f, 220), 65536), val)
    mix = dry + 1.0 * wet
    r = rng_for('air')
    hiss = filt(np.array([r.standard_normal(LEN) for _ in range(2)]), lambda f: bp(f, 500, .3) * lp(f, 6000), 65536)
    mix += hiss * 10 ** (-67 / 20)                                                   # the room's own air
    mix = mix[:, :N]

    mix = filt(mix, lambda f: hp(f, 34) * shelf(f, 110, -1.0, False) * peak(f, 310, -1.5, .8) * peak(f, 3400, -1.0, .9)
               * shelf(f, 9000, -1.0, True) * lp(f, 18500), 65536)
    mix *= 10 ** ((-17.5 - lufs(mix)) / 20)
    mix, gr = glue(mix)
    print(f'glue: mean {gr.mean():.1f} dB, most {gr.min():.1f} dB')
    mix *= 10 ** ((-15.5 - lufs(mix)) / 20)
    mix = tape(mix)

    # a natural last breath: the ring-out is already decaying, this only makes sure it reaches zero
    t = np.arange(N) / SR
    f0, f1 = 25.95, DUR - .012
    u = np.clip((t - f0) / (f1 - f0), 0, 1)
    fade = np.cos(u * np.pi / 2) ** 1.5
    fade[t >= f1] = 0
    fin = np.clip(t / .004, 0, 1)
    gain, pk = 1., true_peaks(mix)
    for _ in range(5):
        y, g = limit(mix * gain, pk * gain, 10 ** (-1.35 / 20))
        y = y * fade * fin
        gain *= 10 ** ((-14.0 - lufs(y)) / 20)
    y -= y.mean(1, keepdims=True) * fade
    tp = 20 * np.log10(np.abs(upsample(y, 4)).max())
    print(f'limiter: most {20 * np.log10(g.min()):.1f} dB, working {100 * np.mean(g < .98):.0f}% of the time')
    print(f'{lufs(y):.2f} LUFS, true peak {tp:.2f} dBTP, dc {np.abs(y.mean(1)).max():.1e}')

    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'soundtrack.wav')
    q = np.round(np.clip(y, -1, 1) * (2 ** 23 - 1)).astype('<i4').T.reshape(-1)
    raw = q.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    with wave.open(out, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(3)
        w.setframerate(SR)
        w.writeframes(raw)
    if '--stems' in sys.argv:
        np.savez(os.path.splitext(out)[0] + '_stems.npz', **{k: v[:, :N].astype(np.float32) for k, v in BUS.items()}, wet=wet[:, :N].astype(np.float32))
    print(f'{out}  ({time.time() - t0:.1f} s)')


if __name__ == '__main__':
    main()
