"""The flag of Kurdistan the way a puppet maker would sew it: three strips of thick dyed wool, a felt sun with 21 rays
stitched on both sides, running stitches in cotton, soft heavy folds and a frayed end."""
import math
import numpy as np
import bpy
import neon_assets as N
import squirrel as S

W_, H_, X0, Z0 = 1.24, .86, .030, 1.86
RED, WHITE, GREEN, SUN = (.46, .004, .008), (.70, .64, .52), (.004, .135, .030), (1., .41, .0)


def surface(u, v, ph):
    """u 0 at the pole .. 1 at the loose end, v 0 bottom .. 1 top. Heavy cloth: it hangs from its top corner, so the folds lean."""
    u, v = np.asarray(u, float), np.asarray(v, float)
    t = 2 * math.pi
    d = 1 - v                                                        # hangs more the further from the top
    env = np.clip(u, 0, 1) ** .85
    f = t * (1.42 * u + .30 * d * u - ph)
    y = env * (.135 * np.sin(f) + .034 * np.sin(2 * f + .9 + 1.6 * v)) + .020 * np.sin(t * (2.6 * u + .9 * d)) * u * (1 - .4 * u)
    x = X0 + W_ * (u - .055 * u ** 1.4 - .060 * u * u * d) + .012 * env * np.sin(2 * f + 1.2)
    z = Z0 + H_ * v - .150 * u ** 1.55 + .022 * env * np.cos(f + .6) - .018 * np.sin(math.pi * u) * d
    return np.stack(np.broadcast_arrays(x, y, z), -1)


def lay(u, v, ph, off):
    """The same places lifted off the cloth by off along its normal."""
    e = 1e-3
    p = surface(u, v, ph)
    n = np.cross(surface(np.asarray(u) + e, v, ph) - p, surface(u, np.asarray(v) + e, ph) - p)
    return p + n / np.linalg.norm(n, axis=-1, keepdims=True) * off


class Flag:
    def __init__(self, name, root):
        thread = S.mat_simple('fl_thread', (.62, .56, .43), .9)
        self.parts, self.lofts = [], []
        strips = [('red', RED, 2 / 3, 1.), ('white', WHITE, 1 / 3 - .012, 2 / 3 + .012), ('green', GREEN, 0., 1 / 3)]
        for k, (nm, c, a, b) in enumerate(strips):
            m = S.mat_felt(f'fl_{nm}', c)
            l = S.Loft(f'{name}_{nm}', 72, 18, m, root, .011, closed=False)
            self.lofts.append(l)
            U, V_ = np.meshgrid(np.linspace(0, 1, 73), np.linspace(a, b, 19))
            U = U + .006 * np.sin(23 * V_ + k) * (U > .99)             # cut by hand
            self.parts.append((lambda ph, l=l, U=U, V_=V_, o=.0015 if nm == 'white' else .0045: l.set(lay(U, V_, ph, -o - .0044), W_, H_ / 3)))
            l.set(lay(U, V_, 0, 0), W_, H_ / 3)
            l.fuzz(5200, tuple(np.array(c) * 1.15), 700 + k, .011)
            e = S.Loft(f'{name}_{nm}_fray', 1, 18, m, root, .004, closed=False)
            Ue, Ve = np.meshgrid(np.array([.985, 1.004]), np.linspace(a, b, 19))
            self.parts.append((lambda ph, l=e, U=Ue, V_=Ve: l.set(lay(U, V_, ph, 0), .02, H_ / 3)))
            e.set(lay(Ue, Ve, 0, 0), .02, H_ / 3)
            e.fuzz(1100, tuple(np.array(c) * 1.1), 720 + k, .036)
        # the sun, on both faces
        ms = S.mat_felt('fl_sun', SUN)
        A = np.arange(21 * 8) / (21 * 8) * 2 * math.pi
        tri = np.abs(((A * 21 / (2 * math.pi)) % 1) * 2 - 1)            # 1 at a tip, 0 in the notch
        rim = .124 + .128 * tri ** 1.12
        q = np.linspace(.02, 1, 11)[:, None]
        for sd in (1, -1):
            l = S.Loft(f'{name}_sun{sd}', 21 * 8, 10, ms, root, .0075, subd=0)
            self.lofts.append(l)
            a = A * sd + math.pi / 2
            U, V_ = .5 + q * rim * np.cos(a) / W_, .5 + q * rim * np.sin(a) / H_
            self.parts.append((lambda ph, l=l, U=U, V_=V_, o=.0075 * sd: l.set(lay(U, V_, ph, o), .8, .2)))
            l.set(lay(U, V_, 0, 0), .8, .2)
            l.fuzz(1500, tuple(np.array(SUN) * 1.1), 740 + sd, .008)
            aa = np.linspace(0, 2 * math.pi, 240)
            self._cord(f'{name}_sst{sd}', 240, thread, root, .5 + .112 * np.cos(aa) / W_, .5 + .112 * np.sin(aa) / H_, .0165 * sd, 3)
        n = 300
        u = np.linspace(.006, .992, n)
        for sd in (1, -1):
            for k, v in enumerate((2 / 3 + .012, 1 / 3 - .012, .018, .982)):
                self._cord(f'{name}_st{k}{sd}', n, thread, root, u, np.full(n, v) + .0016 * np.sin(31 * u + k), .0090 * sd, 3)
        for m in {p.mat for p in self.lofts}:                        # deep dye, hardly any bloom on the wool
            for nd in m.node_tree.nodes:
                if nd.type == 'BSDF_PRINCIPLED':
                    nd.inputs['Sheen Weight'].default_value = .12
        self.set(0.)

    def _cord(self, name, n, mat, root, u, v, off, dash):
        c = S.Cord(name, n, mat, root, .0042, dash=dash)
        self.parts.append(lambda ph: c.set(lay(u, v, ph, off)))

    def set(self, ph):
        for f in self.parts:
            f(ph)


_flags = {}


def build_flag(name='flag'):
    root = N.build_flag(name)                                        # pole, brass ball and ties stay
    for o in list(root.children_recursive):
        if o.name.startswith(f'{name}_cloth') or 'hem' in o.name or 'stitch' in o.name:
            bpy.data.objects.remove(o, do_unlink=True)
    _flags[root.name] = Flag(root.name + '_new', root)
    return root


def flag_wave(root, phase=0.):
    _flags[root.name].set(phase)
