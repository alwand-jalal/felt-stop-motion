"""Pose-local cloth clearance for squirrel wool. No dependency graph evaluation."""
import numpy as np


def _matrix(q, ob):
    m = np.eye(4)
    while ob != q.root:
        local = ob.matrix_local
        # Blender can still report the previous evaluated local transform.
        current = ob.matrix_parent_inverse @ ob.matrix_basis
        m = np.asarray(local if local == current else current) @ m
        ob = ob.parent
    return m


def _apply(m, p):
    out = p @ m[:3, :3].T
    out += m[:3, 3]
    return out


def _dot(a, b):
    return np.einsum('...i,...i->...', a, b)


def _length(a):
    return np.sqrt(_dot(a, a))


def _unit(a):
    return a / np.maximum(_length(a), 1e-12)[..., None]


def _mix(a, b, t):
    return a + (b - a) * t[:, None]


class _Tube:
    """Ring coordinates with an optional open angular interval for lapels."""
    def __init__(self, loft, chest=None):
        self.loft = loft
        g = loft.grid
        self.pad = loft.off / .8 + .004
        self.lo = g.min((0, 1)) - self.pad
        self.hi = g.max((0, 1)) + self.pad
        self.sheet = not loft.closed
        self.c = g.mean(1)
        self.axis = None
        if chest is not None:
            # The torso rings are parallel even where the belly bulges.
            ring = chest.grid[0]
            k = len(ring)//4
            self.axis = _unit(np.cross(ring[0] - ring[2*k], ring[k] - ring[3*k]))
            self.z = g.mean(1) @ self.axis
            if self.sheet:
                cc = chest.grid.mean(1)
                self.c = np.array([np.interp(self.z, cc @ self.axis, v) for v in cc.T]).T
        self.step = np.diff(self.c, axis=0)
        self.inv = 1 / np.maximum(_dot(self.step, self.step), 1e-12)
        self.end = _unit(self.step[-1])
        self.straight = np.max(_length(np.cross(self.end, self.step))) < 1e-8
        r = g - self.c[:, None]
        x = self.x = _unit(r[:, 0])
        normal = _unit(np.cross(x, r[:, loft.cols // 4]))
        y = self.y = _unit(np.cross(normal, x))
        # Ellipses and folds make the actual polar angle nonuniform.
        a = np.unwrap(np.arctan2(_dot(r, y[:, None]), _dot(r, x[:, None])), axis=1)
        a[:, 0] = 0
        if not self.sheet:
            a = np.column_stack((a, np.full(len(g), 2*np.pi)))
            g = np.concatenate((g, g[:, :1]), axis=1)
        self.g = g
        self.radius = _length(g - self.c[:, None])
        self.angles = np.maximum.accumulate(a, axis=1)
        # Seed the angular search from a coarse table per ring. Each
        # bin is smaller than a grid interval on the closed tubes.
        if not self.sheet:
            offset = 10*np.arange(len(g))[:, None]
            bins = offset + np.arange(256)*(2*np.pi/256)
            self.lookup = (np.searchsorted((self.angles+offset).ravel(), bins, 'right')
                           - np.arange(len(g))[:, None]*g.shape[1]-1)
        self.skip = None
        if loft.skip:
            self.skip = getattr(loft, '_clearfur_skip', None)
            if self.skip is None:
                self.skip = loft._clearfur_skip = np.array([
                    [loft.skip(i/loft.nu, (j+.5)/loft.nv) for i in range(loft.nu)]
                    for j in range(loft.nv)])
        self.limit = np.maximum(self.radius[:-1].max(1), self.radius[1:].max(1)) + self.pad
        self.inner = self.radius.min() - .004

    def near(self, p):
        x, y, z = p
        return ((x >= self.lo[0]) & (x <= self.hi[0]) &
                (y >= self.lo[1]) & (y <= self.hi[1]) &
                (z >= self.lo[2]) & (z <= self.hi[2]))

    def along(self, p):
        if self.axis is not None:
            z = p @ self.axis
            # Torso and lapel heights are uniformly spaced.
            j = ((z-self.z[0])*(len(self.step)/(self.z[-1]-self.z[0]))).astype(int)
            j = j.clip(0, len(self.step)-1)
            return j, (z-self.z[j]) / (self.z[j+1]-self.z[j])
        if self.straight:
            z = p @ self.end
            levels = self.c @ self.end
            j = (np.searchsorted(levels, z)-1).clip(0, len(self.step)-1)
            return j, (z-levels[j]) / (levels[j+1]-levels[j])
        # Search both segments sharing the closest ring.
        d = _dot(self.c, self.c) - (2*p) @ self.c.T
        k = d.argmin(1)
        j = np.maximum(k-1, 0)
        h = np.minimum(k, len(self.step)-1)
        def project(i):
            v = p-self.c[i]
            t = _dot(v, self.step[i])*self.inv[i]
            return t, _length(v-self.step[i]*t.clip(0, 1)[:, None])
        a, da = project(j)
        b, db = project(h)
        left = da <= db
        j = np.where(left, j, h)
        t = np.where(left, a, b)
        return j, np.where(((j == 0) & (t < 0)) | ((j == len(self.step)-1) & (t > 1)), t, t.clip(0, 1))

    def sample(self, p):
        return self._surface(p, *self.along(p), False)

    def exterior(self, p, normals):
        j, t = self.along(p)
        v = p - _mix(self.c[j], self.c[j+1], t)
        ids = np.flatnonzero((t >= 0) & (t <= 1) & (_dot(v, v) <= self.limit[j]**2))
        if not len(ids):
            return ids, None, None
        d, normal = self._surface(p[ids], j[ids], t[ids], normals)
        return ids, d, normal

    def _surface(self, p, j, t, normals):
        v = p - _mix(self.c[j], self.c[j+1], t)
        angle = np.arctan2(_dot(v, _mix(self.y[j], self.y[j+1], t)),
                           _dot(v, _mix(self.x[j], self.x[j+1], t))) % (2*np.pi)
        n = self.g.shape[1]
        if self.sheet:
            # Lapel width varies substantially from neck to chest.
            i = (angle*(n-1)/self.angles[j,-1]).astype(int).clip(0, n-2)
        else:
            i = self.lookup[j, (angle*(256/(2*np.pi))).astype(int) % 256].clip(0, n-2)
        # Refine the column using both bounding rings.
        def at(k):
            return (1-t)*self.angles[j,k] + t*self.angles[j+1,k]
        low, high = at(i), at(i+1)
        adjust = (angle > high) | (angle < low)
        if adjust.any():
            i = (i + (angle > high) - (angle < low)).clip(0, n-2)
            low, high = at(i), at(i+1)
        u = ((angle-low)/np.maximum(high-low, 1e-10)).clip(0, 1)
        def radius(k):
            return (1-u)*self.radius[k,i] + u*self.radius[k,i+1]
        dist = _length(v) - ((1-t)*radius(j) + t*radius(j+1))
        outside = (t < 0) | (t > 1)
        if self.sheet:
            outside |= (angle < low) | (angle > high)
        if self.skip is not None:
            outside |= self.skip[j,i]
        dist[outside] = np.inf
        if not normals:
            return dist, _unit(v)
        # Only evaluate face normals for actual penetrations.
        hit = np.flatnonzero(dist < self.pad)
        result = np.zeros_like(p)
        if not len(hit):
            return dist, result
        j, i, t, u = j[hit], i[hit], t[hit], u[hit]
        a, b = self.g[j,i], self.g[j,i+1]
        c, d = self.g[j+1,i], self.g[j+1,i+1]
        normal = _unit(np.cross(_mix(b-a, d-c, t), _mix(c-a, d-b, u)))
        normal[_dot(normal, v[hit]) < 0] *= -1
        # At a rim use the shorter escape through the end plane.
        axis = self.axis if self.axis is not None else self.end
        for k, sign in ((0, -1), (len(self.c)-1, 1)):
            direction = axis if k or self.axis is not None else _unit(self.step[0])
            cap = ((p[hit]-self.c[k]) @ direction)*sign
            use = (j == (k if not k else k-1)) & (cap > dist[hit]-self.pad)
            normal[use] = direction*sign
            dist[hit[use]] = cap[use]+self.pad
        result[hit] = normal
        return dist, result


def _cloth(q):
    return ([_Tube(l, q.jacket) for l in [q.jacket, q.shirt, *q.collar]] +
            ([_Tube(q.waist, q.jacket)] if getattr(q, 'waist', None) is not None and q.waist.grid is not None else []) +
            [_Tube(q.pelvis)] + [_Tube(group[s]) for group in (q.slv, q.cuff, q.leg) for s in 'LR'])


def _contacts(tubes, p, normals=False):
    depth = np.zeros(len(p))
    push = np.zeros_like(p) if normals else None
    xyz = p.T.copy() if len(p) > 5000 else p.T
    if len(p) > 2000:
        lo, hi = xyz.min(1), xyz.max(1)
        tubes = [tube for tube in tubes if not ((tube.lo > hi) | (tube.hi < lo)).any()]
    for tube in tubes:
        idx = np.flatnonzero(tube.near(xyz))
        if not len(idx):
            continue
        near, d, n = tube.exterior(p[idx], normals)
        if not len(near):
            continue
        idx = idx[near]
        hit = tube.pad-d > depth[idx]
        ids = idx[hit]
        depth[ids] = tube.pad-d[hit]
        if normals:
            push[ids] = n[hit]
    return depth, push


def _redirect(p, idx, blocked):
    """Where two folds meet, try the closest clear heading at full length."""
    k = p.shape[1]-1
    idx = idx[blocked(p[idx])]
    for count in (32, 128):
        if not len(idx):
            return
        # Equal-area directions on a sphere, in small batches for busy poses.
        i = np.arange(count)
        z = (2*i+1)/count-1
        r = np.sqrt(1-z*z)
        a = i*np.pi*(3-np.sqrt(5))
        dirs = np.stack([r*np.cos(a), r*np.sin(a), z], axis=1)
        unresolved = []
        for start in range(0, len(idx), 64):
            ids = idx[start:start+64]
            arc = np.cumsum(_length(np.diff(p[ids], axis=1)), axis=1)
            arc = np.pad(arc, ((0, 0), (1, 0)))
            trial = p[ids, None, :1] + arc[:, None, :, None]*dirs[None, :, None]
            bad = blocked(trial.reshape(-1, k+1, 3)).reshape(len(ids), count)
            score = _unit(p[ids, -1]-p[ids, 0]) @ dirs.T
            score[bad] = -2
            good = ~bad.all(1)
            p[ids[good], 1:] = trial[good, score[good].argmax(1), 1:]
            unresolved.append(ids[~good])
        idx = np.concatenate(unresolved)
    for _ in range(24):
        if not len(idx):
            return
        p[idx, 1:] = p[idx, :1] + .75*(p[idx, 1:]-p[idx, :1])
        idx = idx[blocked(p[idx])]


def _comb(tubes, p):
    """Tilt a contacting fibre as a whole. Preserve arc length and pin its root."""
    hidden = _contacts(tubes, p[:, 0])[0] > 0
    idx = np.flatnonzero(~hidden)
    changed = np.empty(0, dtype=int)
    for attempt in range(6):
        if not len(idx):
            break
        strands = p[idx]
        depth, normal = _contacts(tubes, strands[:, 1:].reshape(-1, 3), True)
        depth = depth.reshape(len(idx), -1)
        rows = np.flatnonzero(depth.max(1) > 0)
        if not len(rows):
            break
        idx = idx[rows]
        if attempt == 0:
            changed = idx
        strands = strands[rows]
        arc = np.cumsum(_length(np.diff(strands, axis=1)), axis=1)
        col = (depth[rows]/np.maximum(arc, 1e-10)).argmax(1)
        n = normal.reshape(len(depth), -1, 3)[rows, col]
        root = strands[:, 0]
        direction = _unit(strands[:, -1]-root)
        slope = _dot(direction, n)
        tangent = _unit(direction - slope[:, None]*n)
        lift = slope + (depth[rows, col]+.00005)/np.maximum(arc[np.arange(len(idx)), col], 1e-10)
        lift = np.clip(lift, -.99, min(.98, .1+attempt*.12))
        direction = tangent*np.sqrt(1-lift**2)[:, None] + n*lift[:, None]
        p[idx, 1:] = root[:, None] + arc[..., None]*direction[:, None]
    else:
        def blocked(strands):
            d = _contacts(tubes, strands[:, 1:].reshape(-1, 3))[0]
            return d.reshape(len(strands), -1).max(1) > 0
        _redirect(p, idx, blocked)
    return hidden, changed


def _tuck(tube, p):
    idx = np.arange(len(p))
    for _ in range(20):
        if not len(idx):
            break
        d, radial = tube.sample(p[idx])
        hit = np.isfinite(d) & (d > -.004)
        idx = idx[hit]
        p[idx] -= (d[hit]+.0042)[:, None]*radial[hit]
    return p


def _bore(tube, flat):
    # Beyond the opening the toes can be closer to the knee than the
    # ankle. They are free even when the leg doubles back above them.
    h = flat @ tube.end - tube.c[-1] @ tube.end
    ids = np.flatnonzero(h <= 0)
    if tube.straight:
        v = flat[ids]-tube.c[-1]
        return ids[_dot(v, v)-h[ids]**2 >= tube.inner**2]
    # Any centre within the minimum bore radius certifies clearance.
    # Try the nearest ring along the end tangent before the full search.
    levels = (tube.c[-1]-tube.c[::-1]) @ tube.end
    k = np.searchsorted(np.maximum.accumulate(levels), -h[ids]).clip(0, len(levels)-1)
    delta = flat[ids]-tube.c[-1-k]
    keep = _dot(delta, delta) >= tube.inner**2
    return ids[keep]


def _rim_hits(tube, p):
    """Test the crossing itself, even if neither control point hits the wall."""
    h = p.reshape(-1, 3) @ tube.end - tube.c[-1] @ tube.end
    h = h.reshape(p.shape[:2])
    i, j = np.nonzero((h[:, :-1] > 0) != (h[:, 1:] > 0))
    if not len(i):
        return i
    t = h[i, j]/(h[i, j]-h[i, j+1])
    rim = _mix(p[i, j], p[i, j+1], t) - tube.c[-1]
    a = np.arctan2(rim @ tube.y[-1], rim @ tube.x[-1]) % (2*np.pi)
    r = np.interp(a, tube.angles[-1], tube.radius[-1])
    return np.unique(i[_length(rim) > r-.004])


def _limb(tube, p):
    if p.ndim == 2:
        ids = _bore(tube, p)
        p[ids] = _tuck(tube, p[ids])
        return
    root = p[:, 0].copy()
    _limb(tube, root)
    p += (root-p[:, 0])[:, None]

    def hits(strands):
        points = strands[:, 1:].reshape(-1, 3)
        ids = _bore(tube, points)
        d, radial = tube.sample(points[ids])
        wall = np.isfinite(d) & (d > -.004)
        rim = _rim_hits(tube, strands)
        # A rim hit should turn the strand back to its root's side.
        normals = np.vstack((radial[wall], np.broadcast_to(tube.end, (len(rim), 3))))
        rows, first = np.unique(np.r_[ids[wall]//(p.shape[1]-1), rim], return_index=True)
        return rows, normals[first]

    idx = np.arange(len(p))
    for attempt in range(5):
        rows, n = hits(p if not attempt else p[idx])
        if not len(rows):
            return
        idx = idx[rows]
        arc = np.cumsum(_length(np.diff(p[idx], axis=1)), axis=1)
        direction = _unit(p[idx, -1]-root[idx])
        beyond = (root[idx]-tube.c[-1]) @ tube.end > 0
        n[beyond] = -tube.end
        tangent = direction-_dot(direction, n)[:, None]*n
        direction = _unit(tangent-(.08+.17*attempt)*n)
        p[idx, 1:] = root[idx, None]+arc[..., None]*direction[:, None]

    def blocked(strands):
        bad = np.zeros(len(strands), dtype=bool)
        bad[hits(strands)[0]] = True
        return bad
    _redirect(p, idx, blocked)


def _part(q, ob):
    if not ob.name.startswith(q.name):
        return
    tag = ob.name[len(q.name):]
    if tag.startswith(('_skull', '_tailcore', '_mo1', '_mo-1', '_brow')):
        return 'coat'
    for side in 'LR':
        if tag.split('.')[0] in ('_paw'+side+'_c', '_paw'+side+'_c_fur'):
            return q.leg[side]
        if tag.startswith('_hand'+side+'_c'):
            return q.cuff[side]


def _original(q, data, field, size):
    cache = q.__dict__.setdefault('_clearfur', {})
    if data not in cache:
        base = cache[data] = np.empty(size, 'f4')
        if field == 'co':
            data.vertices.foreach_get('co', base)
        else:
            data.attributes['radius'].data.foreach_get('value', base)
    return cache[data]


def tidy(q, items):
    """Comb the current pose from (hair object, untouched local positions) pairs."""
    tubes = _cloth(q)
    upper = np.max([tube.hi for tube in tubes], axis=0)
    limbs = {tube.loft: tube for tube in tubes if tube.loft is not getattr(q, 'waist', None)}
    for ob, base in items:
        part = _part(q, ob)
        if part is None:
            continue
        data = ob.data
        count = len(data.curves)
        if not count:
            continue
        m = _matrix(q, ob)
        src = base.reshape(count, -1, 3)
        rad = _original(q, data, 'radius', base.size//3).copy()
        if part == 'coat':
            # Cull entire fibres in object space against the back/top
            # of the cloth union before transforming all three coordinates.
            axis = 1 if '_tailcore' in ob.name else 2
            coord = src.reshape(-1, 3) @ m[axis, :3].astype('f4')
            candidates = np.flatnonzero((coord <= upper[axis]-m[axis, 3]+1e-5)
                                        .reshape(count, -1).any(1))
            local = src[candidates]
            p = _apply(m, local.reshape(-1, 3)).reshape(local.shape)
            hidden, changed = _comb(tubes, p)
            rad.reshape(count, -1)[candidates[hidden]] = 0
            out = src.copy()
            out[candidates[changed]] = _apply(np.linalg.inv(m), p[changed])
        else:
            tube = limbs[part]
            plane = (m[:3, :3].T @ tube.end).astype('f4')
            end = (tube.c[-1]-m[:3, 3]) @ tube.end
            height = src.reshape(-1, 3) @ plane
            ids = np.flatnonzero((height <= end+1e-6).reshape(count, -1).any(1))
            local = src[ids]
            p = _apply(m, local.reshape(-1, 3)).reshape(local.shape)
            _limb(tube, p)
            out = src.copy()
            out[ids] = _apply(np.linalg.inv(m), p.reshape(-1, 3)).reshape(local.shape)
        data.position_data.foreach_set('vector', out.ravel())
        data.attributes['radius'].data.foreach_set('value', rad)
        data.update_tag()


def tidy_cores(q):
    """Fit the original hand and paw meshes to the posed cuffs and hems."""
    for parent in (q.handL, q.handR, q.shoeL, q.shoeR):
        for ob in parent.children:
            part = _part(q, ob)
            if part is None or ob.type != 'MESH':
                continue
            data = ob.data
            base = _original(q, data, 'co', 3*len(data.vertices))
            m = _matrix(q, ob)
            p = _apply(m, base.reshape(-1, 3))
            _limb(_Tube(part), p)
            data.vertices.foreach_set('co', _apply(np.linalg.inv(m), p).astype('f4').ravel())
            data.update()
