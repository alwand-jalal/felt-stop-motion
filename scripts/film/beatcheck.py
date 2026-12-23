"""Checks the movement curves themselves: when does each body land, compared with the song's beats?"""
import sys, types, json, re, math, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
s = open(HERE + '/film2.py').read()
ns = dict(math=math, np=np, TAU=math.tau, HEARD=json.load(open(HERE + '/beats.json'))['heard'])
exec(s[s.index('def at(t'):s.index('# ------------------------------------------------------------------ people')], ns)
H = ns['HEARD']
t = np.arange(-1, 5.3, .001)
def land(z, h, w=.16):
    """moment of the hardest stop near h: the biggest change of speed"""
    v = np.gradient(np.array([z(x) for x in t]), .001)
    a = np.abs(np.gradient(np.convolve(v, np.ones(15) / 15, 'same'), .001))
    k = (t > h - w) & (t < h + w)
    return t[k][np.argmax(a[k])]
print('landing, late(+)/early(-) in ms')
for n, k in (('skinny', 0), ('fat', 1), ('normal', 2), ('small', 3)):
    print('  %-7s comes up  %+.0f' % (n, 1000 * (land(lambda x: ns['rise'](x, H[k]), H[k]) - H[k])))
g = np.array([ns['groove'](x, 0) for x in t])
for k in range(1, 8):
    w = (t > H[k] - .2) & (t < H[k] + .2)
    print('  bounce %d lowest %+.0f' % (k, 1000 * (t[w][np.argmax(g[w])] - H[k])))
