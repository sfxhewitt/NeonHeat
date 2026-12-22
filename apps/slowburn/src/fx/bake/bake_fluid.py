"""Simulates the smoke, fire, dust and jet flipbooks of src/fx in 3D and renders them for relighting (offline; run once).
The fourth book, the thread of smoke, comes from bake_wisp.py.

Each flipbook is 8 x 8 frames of 128 px. Per pixel, all divided by alpha and spread outwards so filtering never picks up black:
  look.rgb   light answer: x and y slope (.5 = none), and the average over all directions (self shadowing)
  mass.rgb   alpha, heat (sqrt), and the front-to-back slope of the light answer
  flow.rg    how far this material moves by the next frame, in frame uv: .5 + .5 * sign * sqrt(|d| / FLOW)
The camera follows and zooms with the cloud, so every frame is filled; `zoom` and `rise` per frame go to flip.json.

usage: python3 bake_fluid.py <libfluid.so> <out dir> <blast|puff|jet|all> [--n 144] [--frames 64] [--px 128]
"""
import argparse, ctypes, json, os, time
import numpy as np
from scipy import fft, ndimage

F = ctypes.POINTER(ctypes.c_float)
FLOW = 0.12


def p(a):
    assert a.dtype == np.float32 and a.flags['C_CONTIGUOUS'], a.dtype
    return a.ctypes.data_as(F)


class Fluid:
    def __init__(s, lib, n, seed):
        s.lib, s.n, s.rng = lib, n, np.random.default_rng(seed)
        z = lambda: np.zeros((n, n, n), np.float32)
        s.u, s.v, s.w, s.d, s.t = z(), z(), z(), z(), z()  # velocity in domains per second, soot, temperature
        s.tmp = [z() for _ in range(5)]
        k = np.fft.fftfreq(n, 1.0 / n).astype(np.float32) * 2 * np.pi
        kr = np.fft.rfftfreq(n, 1.0 / n).astype(np.float32) * 2 * np.pi
        k[n // 2] = 0; kr[-1] = 0
        s.kz, s.ky, s.kx = k[:, None, None], k[None, :, None], kr[None, None, :]
        s.k2 = s.kx**2 + s.ky**2 + s.kz**2
        s.k2[s.k2 == 0] = 1
        s.calm = np.exp(-6.0 * (np.sqrt(s.k2) / (np.pi * n))**6)  # drains the grid scale each step, leaves the curls alone
        g = (np.arange(n, dtype=np.float32) + 0.5) / n
        s.z, s.y, s.x = np.meshgrid(g, g, g, indexing='ij')

    def noise(s, lo, hi, slope=0.0):
        """Band-limited Gaussian noise, unit deviation. lo, hi in waves per domain."""
        a = fft.rfftn(s.rng.standard_normal((s.n,) * 3).astype(np.float32), workers=2)
        k = np.sqrt(s.k2) / (2 * np.pi)
        m = 1 / (1 + (lo / np.maximum(k, 1e-3))**8) / (1 + (k / hi)**8) * np.maximum(k, 1)**slope
        r = fft.irfftn(a * m, s=(s.n,) * 3, workers=2).astype(np.float32)
        return (r - r.mean()) / r.std()

    def stir(s, amp, lo, hi, slope, mask=None):
        """Adds divergence-free turbulence of deviation amp (domains per second)."""
        a = [fft.rfftn(s.noise(lo, hi, slope), workers=2) for _ in range(3)]
        c = [1j * (s.ky * a[2] - s.kz * a[1]), 1j * (s.kz * a[0] - s.kx * a[2]), 1j * (s.kx * a[1] - s.ky * a[0])]
        r = [fft.irfftn(q, s=(s.n,) * 3, workers=2).astype(np.float32) for q in c]
        q = amp / (np.sqrt(sum((x * x).mean() for x in r) / 3) + 1e-9)
        for f, x in zip((s.u, s.v, s.w), r):
            f += x * q * (1 if mask is None else mask)

    def project(s, phi=None):
        a = [fft.rfftn(f, workers=2) for f in (s.u, s.v, s.w)]
        q = (s.kx * a[0] + s.ky * a[1] + s.kz * a[2]) / s.k2
        if phi is not None:
            q = q + 1j * fft.rfftn(phi, workers=2) / s.k2
        s.u, s.v, s.w = (fft.irfftn((f - k * q) * s.calm, s=(s.n,) * 3, workers=2).astype(np.float32) for f, k in zip(a, (s.kx, s.ky, s.kz)))

    def step(s, dt, phi=None, eps=0.0):
        n, k = s.n, dt * s.n
        cu, cv, cw = (f * np.float32(k) for f in (s.u, s.v, s.w))
        for name in 'uvwdt':
            f, o = getattr(s, name), np.empty_like(s.u)
            s.lib.advect(p(f), p(cu), p(cv), p(cw), p(o), p(s.tmp[0]), p(s.tmp[1]), p(s.tmp[2]), n, n, n)
            setattr(s, name, o)
        if eps:
            s.lib.confine(p(s.u), p(s.v), p(s.w), p(s.tmp[0]), p(s.tmp[1]), p(s.tmp[2]), p(s.tmp[3]), eps * dt, n, n, n)
        s.project(phi)

    def speed(s):
        return float(np.sqrt((s.u**2 + s.v**2 + s.w**2).max()))


def shoot(s, kappa, glow, late=1.0):
    """Orthographic view along -z. Returns premultiplied images: alpha, heat, six light answers, flow (domains per second)."""
    h = 1.0 / s.n
    d = s.d[::-1]
    t = np.clip(s.t[::-1], 0, None)
    sig = kappa * h * np.clip(d, 0, None) * (1 - 0.65 * np.clip(t * 1.6 - 0.6, 0, 1))  # burning gas is clearer than soot
    tv = np.cumsum(sig, 0); total = tv[-1]; tv = np.exp(-(tv - 0.5 * sig))
    w = sig * tv
    def lit(axis, rev):
        q = np.flip(sig, axis) if rev else sig
        c = np.cumsum(q, axis) - 0.5 * q
        c = np.flip(c, axis) if rev else c
        return (w * (0.62 * np.exp(-0.75 * c) + 0.38 * np.exp(-0.16 * c))).sum(0)
    six = [lit(2, True), lit(2, False), lit(1, True), lit(1, False), lit(0, False), lit(0, True)]  # +x -x +y -y front back
    alpha = 1 - np.exp(-total)
    heat = (glow * h * np.clip(t * 1.25 - 0.25, 0, None)**2.2 * tv).sum(0)
    ww = w + 1e-5 * tv
    n = ww.sum(0)
    return dict(alpha=alpha, heat=heat, six=six, fx=(ww * s.u[::-1]).sum(0) / n, fy=(ww * s.v[::-1]).sum(0) / n)


def bleed(img, a, rounds=24):
    """Spread colour from where there is smoke to where there is none."""
    w = np.clip(a, 0, 1) + 1e-6
    out = img / w[..., None] if img.ndim == 3 else img / w
    known = np.clip(a * 60, 0, 1)
    acc, aw = (out * (known[..., None] if img.ndim == 3 else known)), known.copy()
    res, rw = acc.copy(), aw.copy()
    for i in range(rounds):
        r = 1.0 * 1.35**i
        if r > img.shape[0] / 3: break
        ga = ndimage.gaussian_filter(acc, (r, r, 0) if img.ndim == 3 else r); gw = ndimage.gaussian_filter(aw, r)
        m = np.clip(1 - rw, 0, 1)
        k = (ga / (gw[..., None] + 1e-7)) if img.ndim == 3 else ga / (gw + 1e-7)
        res = res + k * (m * np.clip(gw * 50, 0, 1))[..., None] if img.ndim == 3 else res + k * m * np.clip(gw * 50, 0, 1)
        rw = rw + m * np.clip(gw * 50, 0, 1)
    return res / np.maximum(rw, 1e-6)[..., None] if img.ndim == 3 else res / np.maximum(rw, 1e-6)


def bake(kind, lib, n, frames, px, out):
    s = Fluid(lib, n, {'blast': 11, 'puff': 23, 'jet': 5}[kind])
    cx = cy = cz = 0.5
    ease = 1.0
    if kind == 'blast':
        dur, ease, kappa, glow, eps = 1.7, 1.45, 40.0, 17.0, 7.0
        r = np.sqrt((s.x - cx)**2 + (s.y - cy)**2 + (s.z - cz)**2)
        body = np.zeros_like(r)
        for _ in range(13):
            q = s.rng.normal(0, 0.06, 3); rr = s.rng.uniform(0.04, 0.09)
            body = np.maximum(body, 1 - np.sqrt((s.x - cx - q[0])**2 + (s.y - cy - q[1] * 0.8)**2 + (s.z - cz - q[2])**2) / rr)
        body = np.clip(body * 3 + 0.35 * s.noise(4, 14, -0.6), 0, 1) * (body > 0)
        s.d[:] = body; s.t[:] = np.clip(body * 1.3, 0, 1)
        s.stir(0.9, 2, 20, -1.1, np.clip(1.8 - r / 0.16, 0, 1))
        for _ in range(9):  # a few fingers that outrun the rest
            q = s.rng.normal(0, 1, 3); q[1] = abs(q[1]) * 0.9 - 0.2; q /= np.linalg.norm(q)
            c = ((s.x - cx) * q[0] + (s.y - cy) * q[1] + (s.z - cz) * q[2]) / (r + 1e-3)
            k = s.rng.uniform(2.2, 5.0) * np.exp((c - 1) * 22) * np.clip(2.0 - r / 0.1, 0, 1) * np.clip(r / 0.05, 0, 1)
            s.u += q[0] * k; s.v += q[1] * k; s.w += q[2] * k
        grain = np.clip(1 + 0.95 * s.noise(2, 9, -0.4), 0, 4)
        src = lambda t: 54.0 * np.exp(-t / 0.035) * s.t * grain
    elif kind == 'puff':
        dur, ease, kappa, glow, eps = 1.9, 1.4, 22.0, 0.0, 5.0
        r = np.sqrt((s.x - cx)**2 + (s.y - cy)**2 + (s.z - cz)**2)
        body = np.zeros_like(r)
        for _ in range(12):
            q = s.rng.normal(0, 0.06, 3); rr = s.rng.uniform(0.03, 0.085)
            body = np.maximum(body, 1 - np.sqrt((s.x - cx - q[0])**2 + (s.y - cy - q[1])**2 + (s.z - cz - q[2])**2) / rr)
        s.d[:] = np.clip(body * 2.0, 0, 1) * np.clip(0.62 + 0.42 * s.noise(4, 26, -0.7), 0.05, 1.2)
        s.t[:] = np.clip(body * 2.0, 0, 1)
        s.stir(1.1, 2, 26, -1.0, np.clip(1.8 - r / 0.14, 0, 1))
        for _ in range(12):
            q = s.rng.normal(0, 1, 3); q /= np.linalg.norm(q)
            c = ((s.x - cx) * q[0] + (s.y - cy) * q[1] + (s.z - cz) * q[2]) / (r + 1e-3)
            k = s.rng.uniform(1.5, 4.0) * np.exp((c - 1) * 26) * np.clip(2.0 - r / 0.09, 0, 1) * np.clip(r / 0.05, 0, 1)
            s.u += q[0] * k; s.v += q[1] * k; s.w += q[2] * k
        grain = np.clip(1 + 1.0 * s.noise(2, 12, -0.4), 0, 4)
        src = lambda t: 46.0 * np.exp(-t / 0.035) * s.t * grain
    elif kind == 'jet':
        dur, ease, kappa, glow, eps = 1.3, 1.45, 26.0, 13.0, 8.0
        cy = 0.10
        rad = np.sqrt((s.x - cx)**2 + (s.z - cz)**2)
        noz = (np.clip(1.4 - rad / 0.036, 0, 1) * np.clip(1.3 - np.abs(s.y - 0.09) / 0.045, 0, 1)).astype(np.float32)
        s.d[:] = noz; s.t[:] = noz
        s.stir(0.3, 3, 24, -0.9)
        src = lambda t: 34.0 * np.exp(-t / 0.05) * s.t
    else:
        raise SystemExit(f'unknown book {kind}')
    s.project()
    times = dur * (np.arange(frames + 1) / frames)**ease
    t, t0 = 0.0, time.time()
    shots, vel = [], []
    for i in range(frames):
        while t < times[i] - 1e-6:
            top = s.speed()
            dt = float(min(times[i] - t, 2.2 / n / max(top, 0.2), 0.02))
            phi = src(t)
            if kind == 'blast':
                s.v += dt * 1.7 * np.clip(s.t, 0, 1.2)
                drag = np.exp(-dt * 0.9)
                s.t = ndimage.gaussian_filter(s.t, 0.42 * s.n / 144, mode='wrap')  # mixing cools the skin first
                s.t *= np.exp(-dt * (0.35 + 0.8 * t + 5.5 * np.clip(0.86 - s.t, 0, 1))); np.clip(s.t, 0, None, s.t)
                s.d -= dt * (0.05 + 0.42 * max(0.0, t - 0.4)); np.clip(s.d, 0, 1.2, s.d)
            elif kind == 'puff':
                drag = np.exp(-dt * 1.6)
                s.t *= np.exp(-dt * 9)
                s.d -= dt * (0.03 + 0.17 * t); np.clip(s.d, 0, 1.2, s.d)
            elif kind == 'jet':
                on = float(np.clip((0.16 - t) / 0.05, 0, 1))
                s.v += on * noz * dt * 95; s.d = np.maximum(s.d, noz * on); s.t = np.maximum(s.t, noz * on * 1.25)
                s.v += dt * 0.5 * np.clip(s.t, 0, 1)
                drag = np.exp(-dt * 1.0)
                s.t *= np.exp(-dt * (3.2 + 2.0 * np.clip(1 - s.t, 0, 1))); s.d -= dt * (0.02 + 0.22 * t); np.clip(s.d, 0, 1.2, s.d)
            s.d = ndimage.gaussian_filter(s.d, 0.3, mode='wrap')
            s.u *= drag; s.v *= drag; s.w *= drag
            s.step(dt, phi, eps)
            t += dt
        shots.append(shoot(s, kappa, glow))
        if i % 8 == 0: print(kind, i, f't={t:.3f} v={s.speed():.2f} {time.time() - t0:.0f}s', flush=True)
    # Framing: a smooth zoom and centre that keep the cloud inside.
    g = (np.arange(n) + 0.5) / n
    ext, mid = [], []
    for q in shots:
        m = q['alpha'] + 0.6 * np.clip(q['heat'], 0, 1)
        px_, py_ = m.sum(0), m.sum(1)
        def span(a):
            c = np.cumsum(a) / max(a.sum(), 1e-9); return g[min(n - 1, np.searchsorted(c, 0.004))], g[min(n - 1, np.searchsorted(c, 0.996))]
        x0, x1 = span(px_); y0, y1 = span(py_)
        ext.append((x0, x1, y0, y1))
    ext = np.array(ext)
    if kind == 'jet':  # the nozzle stays put at the bottom of the frame: only zoom
        base = 0.055
        need = np.maximum(ext[:, 3] - base, 2 * np.maximum(0.5 - ext[:, 0], ext[:, 1] - 0.5)) * 1.06
        zoom = np.maximum.accumulate(ndimage.gaussian_filter1d(np.maximum.accumulate(need), 2.0)) / 2
        cyf = base + zoom
        cxf = np.full(frames, 0.5)
    else:
        cyf = ndimage.gaussian_filter1d((ext[:, 2] + ext[:, 3]) / 2, 4)
        cxf = np.full(frames, 0.5)
        need = np.max([cxf - ext[:, 0], ext[:, 1] - cxf, cyf - ext[:, 2], ext[:, 3] - cyf], 0) * 1.10
        zoom = np.maximum.accumulate(ndimage.gaussian_filter1d(np.maximum.accumulate(need), 2.0))
    zoom = np.minimum(zoom, 0.5)
    cols = 8; rows = -(-frames // cols)
    look = np.zeros((rows * px, cols * px, 3), np.float32); mass = np.zeros_like(look); flow = np.zeros((rows * px, cols * px, 3), np.float32)
    ss = 2
    q = (np.arange(px * ss) + 0.5) / (px * ss) - 0.5
    for i, sh in enumerate(shots):
        z, cxx, cyy = zoom[i], cxf[i], cyf[i]
        xs = (cxx + q * 2 * z) * n - 0.5; ys = (cyy - q * 2 * z) * n - 0.5  # image row 0 = top
        Y, X = np.meshgrid(ys, xs, indexing='ij')
        def grab(a):
            r = ndimage.map_coordinates(a, [Y, X], order=3 if z < 0.3 else 1, mode='constant', cval=0)
            return r.reshape(px, ss, px, ss).mean((1, 3))
        a = np.clip(grab(sh['alpha']), 0, 1)
        edge = np.minimum(1, np.minimum(np.arange(px) + 0.5, px - np.arange(px) - 0.5) / 5.0)
        fade = np.minimum.outer(edge, edge); a = a * fade
        six = [bleed(np.clip(grab(k), 0, None) * fade, a) for k in sh['six']]
        amb = sum(six) / 6
        bx, by, bz = (six[0] - six[1]) / 2, (six[2] - six[3]) / 2, (six[4] - six[5]) / 2
        heat = np.sqrt(1 - np.exp(-np.clip(grab(sh['heat']), 0, None))) * fade
        j = min(i + 1, frames - 1); dt = times[i + 1] - times[i]
        fx, fy = grab(sh['fx']), grab(sh['fy'])
        # where does the stuff at uv go by the next frame, in the next frame's own framing?
        ux = q.reshape(px, ss).mean(1)
        U, V = np.meshgrid(ux, -ux)
        nx_ = (cxx + U * 2 * z + fx * dt - cxf[j]) / (2 * zoom[j]); ny_ = (cyy + V * 2 * z + fy * dt - cyf[j]) / (2 * zoom[j])
        mvx, mvy = nx_ - U, ny_ - V
        solid = np.clip(a * 4, 0, 1)
        mvx, mvy = bleed(mvx * solid, solid), bleed(mvy * solid, solid)
        mvx, mvy = ndimage.gaussian_filter(mvx, 1.0), ndimage.gaussian_filter(mvy, 1.0)
        enc = lambda m: 0.5 + 0.5 * np.sign(m) * np.sqrt(np.clip(np.abs(m) / FLOW, 0, 1))
        r0, c0 = (i // cols) * px, (i % cols) * px
        sl = (slice(r0, r0 + px), slice(c0, c0 + px))
        look[sl] = np.stack([0.5 + bx * 0.5, 0.5 + by * 0.5, amb], -1)
        mass[sl] = np.stack([a, heat, 0.5 + bz * 0.5], -1)
        flow[sl] = np.stack([enc(mvx), enc(mvy), np.zeros_like(a)], -1)
    np.savez_compressed(os.path.join(out, f'{kind}.npz'), look=(np.clip(look, 0, 1) * 65535).astype(np.uint16), mass=(np.clip(mass, 0, 1) * 65535).astype(np.uint16), flow=(np.clip(flow, 0, 1) * 65535).astype(np.uint16))
    meta = dict(frames=frames, ease=ease, seconds=dur, zoom=[round(float(v), 4) for v in zoom], rise=[round(float(v), 4) for v in cyf])
    json.dump(meta, open(os.path.join(out, f'{kind}.json'), 'w'))
    print(kind, 'amb', look[..., 2].max(), 'slope', np.abs(look[..., :2] - 0.5).max(), 'zoom', zoom[0], zoom[-1], f'{time.time() - t0:.0f}s')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('lib'); ap.add_argument('out'); ap.add_argument('kind')
    ap.add_argument('--n', type=int, default=144); ap.add_argument('--frames', type=int, default=64); ap.add_argument('--px', type=int, default=128)
    a = ap.parse_args()
    lib = ctypes.CDLL(os.path.abspath(a.lib))
    lib.advect.argtypes = [F] * 8 + [ctypes.c_int] * 3
    lib.confine.argtypes = [F] * 7 + [ctypes.c_float] + [ctypes.c_int] * 3
    os.makedirs(a.out, exist_ok=True)
    for k in (['blast', 'puff', 'jet'] if a.kind == 'all' else [a.kind]):
        bake(k, lib, a.n, a.frames, a.px, a.out)
