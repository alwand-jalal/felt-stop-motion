"""Run in Blender background mode. No render or frame change required."""
import os
import sys
import time
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film2
import shots2
import clearfur as C


def read(ob):
    data = ob.data
    if ob.type == 'MESH':
        p = np.empty(len(data.vertices)*3, 'f4')
        data.vertices.foreach_get('co', p)
        return p
    p = np.empty(len(data.points)*3, 'f4')
    data.position_data.foreach_get('vector', p)
    return p


def radii(ob):
    r = np.empty(len(ob.data.points), 'f4')
    ob.data.attributes['radius'].data.foreach_get('value', r)
    return r.reshape(len(ob.data.curves), -1)


def bends(seg):
    unit = C._unit(seg)
    cosine = C._dot(unit[:, 1:], unit[:, :-1])
    return np.degrees(np.arccos(cosine.clip(-1, 1)))


CUFF = [0]          # wool of the wrist that lies against the inside of its own sleeve: hidden there, so it is only reported


def measure(q, items, cores, cloth, after):
    inside = hidden = core_hits = rim_hits = 0
    stretch = bend = added = 0.
    shortest = 1.
    CUFF[0] = 0
    for ob, base in items + cores:
        part = C._part(q, ob)
        m = C._matrix(q, ob)
        p = C._apply(m, (read(ob) if after else base).reshape(-1, 3))
        assert np.isfinite(p).all()
        if part in q.cuff.values():
            sleeve = C._Tube(q.slv['L' if part is q.cuff['L'] else 'R'])
            sd, _ = sleeve.sample(p[(p-sleeve.c[-1]) @ sleeve.end <= 0])
            extra = np.count_nonzero(np.isfinite(sd) & (sd > -.0040001))
            CUFF[0] += int(extra)
        if ob.type == 'MESH':
            tube = C._Tube(part)
            d, _ = tube.sample(p[(p-tube.c[-1]) @ tube.end <= 0])
            core_hits += np.count_nonzero(np.isfinite(d) & (d > -.0040001))
            continue
        p = p.reshape(len(ob.data.curves), -1, 3)
        if after:
            gone = (radii(ob) == 0).all(1)
            hidden += gone.sum()
            if gone.any():
                assert part == 'coat'
                assert (C._contacts(cloth, p[gone, 0])[0] > 0).all()
            old = C._apply(m, base.reshape(-1, 3)).reshape(p.shape)
            p = p[~gone]
            seg = np.diff(p, axis=1)
            original = np.diff(old[~gone], axis=1)
            ratio = C._length(seg).sum(1)/C._length(original).sum(1)
            stretch = max(stretch, ratio.max(initial=0))
            shortest = min(shortest, ratio.min(initial=1))
            angles = bends(seg)
            bend = max(bend, angles.max(initial=0))
            added = max(added, (angles-bends(original)).max(initial=0))
        flat = p.reshape(-1, 3)
        if part == 'coat':
            # Bypass the solver's strand and radial culls on readback.
            hits = np.zeros(len(flat), dtype=bool)
            for tube in cloth:
                ids = np.flatnonzero(tube.near(flat.T))
                if len(ids):
                    d, _ = tube.sample(flat[ids])
                    hits[ids] |= d < tube.pad
            inside += hits.sum()
        else:
            tube = C._Tube(part)
            rim_hits += len(C._rim_hits(tube, p))
            d, _ = tube.sample(flat[(flat-tube.c[-1]) @ tube.end <= 0])
            inside += np.count_nonzero(np.isfinite(d) & (d > -.0040001))
    return inside, core_hits, rim_hits, stretch, bend, hidden, added, shortest


def run(name):
    q = film2.puppet(name, .3)
    items, cores = [], []
    for ob in q.root.children_recursive:
        part = C._part(q, ob)
        if part is None:
            continue
        if ob.type == 'CURVES':
            items.append((ob, read(ob)))
        elif ob.type == 'MESH' and part != 'coat':
            cores.append((ob, read(ob)))
    assert len(cores) == 4 and len(items) >= 12
    poses = [('bow', dict(head=(.75, 0, 0))), ('turn', dict(head=(0, 0, .9))),
             ('tip', dict(head=(0, .45, 0))), ('sit', shots2.sit(q))]
    failures = []
    for label, pose in poses:
        q.pose(**pose)
        cloth = C._cloth(q)
        before, cb, rb = measure(q, items, cores, cloth, False)[:3]
        start = time.perf_counter()
        C.tidy(q, items)
        C.tidy_cores(q)
        elapsed = time.perf_counter()-start
        after, ca, ra, stretch, bend, hidden, added, shortest = measure(q, items, cores, cloth, True)
        print(f'{name:6} {label:4} hair {before}->{after} cores {cb}->{ca} rims {rb}->{ra} '
              f'stretch {stretch:.5f}x min {shortest:.4f}x bend {bend:.2f} deg '
              f'added {added:.3f} deg hidden {hidden} (in the sleeve ends {CUFF[0]}, not seen) {elapsed:.4f}s', flush=True)
        if after or ca or ra:
            failures.append((name, label, after, ca, ra))
        if label == 'bow':
            saved = [read(o) for o, _ in items+cores] + [radii(o) for o, _ in items]
    q.pose(**poses[0][1])
    C.tidy(q, items)
    C.tidy_cores(q)
    repeat = [read(o) for o, _ in items+cores] + [radii(o) for o, _ in items]
    assert all(np.array_equal(a, b) for a, b in zip(saved, repeat)), name+' pose history leaked'
    return failures


if __name__ == '__main__':
    failures = []
    for name in ('old', 'fat', 'normal'):
        failures.extend(run(name))
    if failures:
        raise AssertionError(f'FUR STILL INSIDE CLOTH {failures}')
    print('PASS all poses and repeat checks', flush=True)
