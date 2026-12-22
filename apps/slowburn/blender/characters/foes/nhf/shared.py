"""Parts several foes use: closed gloves, boots, pouches, straps, buckles, tubes. Left side; mirror for the right."""
import numpy as np
from . import body, geo, rig, sdf as S
from .geo import slab, flat, soften

WR = rig.H['hand_l']            # wrist
GRIP = WR + [.086, -.032, .012]  # centre of a held grip; its axis runs along +-Z, the weapon's up is +Z


def fist(paint, tris=300, fat=1.0, cuff=True, name='glove', extra=None, kit=0, dens=1.15, bulk=0.0):
    """Gloved hand closed round a grip."""
    zo = .011; r = .0108 * fat; f = S.box(.046, .0145 * fat, .043, .012).at(.052, .002, zo - .002).add(S.box(.018, .020 * fat, .031, .013).at(.012, 0, .002), .02)
    f = f.add(S.capsule([.03, -.008, zo + .028], [.052, -.012, zo + .038], .017 * fat), .012)
    kn = [(.0335, .099, 1.0), (.0115, .103, 1.04), (-.0105, .099, 1.0), (-.0315, .090, .9)]
    for z, x, k in kn:
        z = z + zo
        a = [np.array([x - .012, .001, z]), np.array([x + .017 * k, -.014, z * .98]), np.array([x + .004 * k, -.050 * k, z * .96]), np.array([x - .030, -.056 * k, z * .95]), np.array([x - .046, -.044 * k, z * .95])]
        g = S.capsule(a[0], a[1], r * 1.12, r * 1.06) | S.capsule(a[1], a[2], r * 1.06, r) | S.capsule(a[2], a[3], r, r * .95) | S.capsule(a[3], a[4], r * .95, r * .85); f = f.add(g, .005)
    th = [np.array([.030, -.012, zo + .034]), np.array([.060, -.030, zo + .050]), np.array([.088, -.040, zo + .048]), np.array([.106, -.043, zo + .042])]
    f = f.add(S.capsule(th[0], th[1], .0155 * fat, .0135 * fat) | S.capsule(th[1], th[2], .0135 * fat, .012 * fat) | S.capsule(th[2], th[3], .012 * fat, .0102 * fat), .006)
    if bulk: f = f.grow(bulk)
    if cuff: f = f.add(S.cone(.030 * fat, .037 * fat, .020, .004, 'x').warp(lambda p: p * [-1, 1, 1]).scale(1, .86, 1.06).at(-.012, 0, .002), .010)
    if extra: f = extra(f)
    g = f.at(*WR); p = geo.solid(name, g, WR + [-.045, -.09, -.07], WR + [.14, .05, .10], 'hand_l', .0026, tris, paint=paint, kit=kit, dens=dens, econ=.003); w = p.V[:, 0] - WR[0]; t = np.clip((.004 - w) / .03, 0, 1) * .5; W = np.zeros((len(p.V), 22)); W[:, rig.B['hand_l']] = 1 - t; W[:, rig.B['farm_l']] = t; p.W = W; return p


def boot(paint, tris=300, top=.30, shaft=(.056, .066), sole=.030, toe=1.0, flare=0.0, name='boot', extra=None, heel=.0, kit=0, dens=1.0, width=1.0, sx=.088):
    """Boot on foot_l/toe_l/calf_l: sole at y = 0, shaft up to `top`."""
    w = .050 * width; so = S.prism([(-.034 * width, -.098), (.030 * width, -.098), (.040 * width, -.05), (.036 * width, .02), (.056 * width, .10), (.052 * width, .165), (.026 * width, .198 * toe), (-.012 * width, .203 * toe), (-.038 * width, .185), (-.044 * width, .11), (-.034 * width, .02), (-.040 * width, -.05)], sole / 2, .006, 'y').at(0, sole / 2 + .001, 0)
    R = [(.0, w * .82, .135, 0, .045, 2.6), (.03, w * .86, .137, 0, .046, 2.5), (.055, w * .80, .128, 0, .036, 2.3), (.085, w * .74, .098, 0, .008, 2.2), (.12, w * .82, .070, 0, -.030, 2.1), (.17, w * .94, .062, .002, -.042, 2)]
    if top > .2: R += [(max(.21, top * .75), shaft[0] * .98, shaft[1] * 1.0, .003, -.046, 2)]
    up = S.rings([r for r in R if r[0] < top - .012] + [(top, shaft[0] + flare, shaft[1] + flare, .004, -.044 if top > .2 else -.028, 2)], 'y')
    toe_ = S.ellipsoid(w * .92, .042, .075).at(.006 * width, .032, .125 * toe); f = up.add(toe_, .03).both(S.half([0, -1, 0], -.004), .002) | so
    if heel: f = f | S.box(w * .78, heel / 2, .034, .006).at(0, heel / 2, -.062)
    if extra: f = extra(f)
    g = f.at(sx, 0, 0); p = geo.solid(name, g, [sx - .11, -.004, -.16], [sx + .11, top + .02, .245], 'foot_l', .0036, tris, paint=paint, kit=kit, dens=dens); y, z = p.V[:, 1], p.V[:, 2]; W = np.zeros((len(p.V), 22)); t = np.clip((z - .085) / .06, 0, 1) * (y < .11); k = np.clip((y - .075) / .10, 0, 1); k = k * k * (3 - 2 * k); W[:, rig.B['toe_l']] = t * (1 - k); W[:, rig.B['calf_l']] = k; W[:, rig.B['foot_l']] = 1 - W.sum(1); p.W = W; return p


def boxy(name, w, h, d, bone, M=None, t=(0, 0, 0), r=.006, cham=.003, paint=None, taper=0.0, kit=0, dens=1.0, back=False, round_=1, **kw):
    """Box with bevelled front: w (u) x h (v), depth d out along the chart's normal, back face open unless back."""
    o = soften([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], r, round_) if r else np.array([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]); return slab(name, flat(M, t), o, bone, top=d, thick=d, cham=cham, grid=(9, 9), paint=paint, kit=kit, dens=dens, back=back, **kw)


def look(n, up=(0, 1, 0)):
    """Rotation whose +Z looks along n and +Y is near up (columns = u, v, normal)."""
    n = np.asarray(n, float); n = n / np.linalg.norm(n); r = np.cross(up, n); r = r / np.linalg.norm(r) if np.linalg.norm(r) > 1e-6 else np.array([1.0, 0, 0]); return np.stack([r, np.cross(n, r), n], 1)


def on_wrap(wrap, a, l, h=0.0, spin=0.0, tilt=None):
    """Frame (M, t) sitting on a body wrap at angle a, level l."""
    p = wrap.P(np.array(a, float), np.array(l, float), h); n = wrap.N(np.array(a, float), np.array(l, float)); ax = wrap.P(np.array(a, float), np.array(l + .01, float), h) - p; M = look(n if tilt is None else tilt, ax)
    if spin: M = M @ S.rotm([0, 0, 1], spin)
    return M, p


def strap(name, pts, w, th, bone, up=None, paint=None, kit=0, wrap=None, n=None, dens=1.0, closed=False):
    """Flat band along points. With wrap: pts are (angle, level) on it and the band lies on the surface."""
    pts = np.asarray(pts, float)
    if wrap is not None:
        q = geo.smooth_path(np.c_[pts, np.zeros(len(pts))], n or 3 * len(pts))[:, :2] if len(pts) > 2 else np.linspace(pts[0], pts[1], n or 6); h = 0.0; P = wrap.P(q[:, 0], q[:, 1], h); N = wrap.N(q[:, 0], q[:, 1])
    else: P = geo.smooth_path(pts, n or 3 * len(pts)) if len(pts) > 2 else np.linspace(pts[0], pts[1], n or 2); N = np.asarray(up, float)
    c = min(th * .45, .0025); sec = [(-w / 2, 0), (w / 2, 0), (w / 2, th - c), (w / 2 - c, th), (-w / 2 + c, th), (-w / 2, th - c)]; return geo.sweep(name, P, sec, bone, up=N if np.ndim(N) == 2 else N, paint=paint, kit=kit, dens=dens, angle=40, caps=not closed)
