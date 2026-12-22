"""The thread of smoke that climbs off a hot barrel: half a million motes carried by a smooth, slowly changing swirl, so
the stream stretches, folds and curls like incense. Same output as bake_fluid.py (book "wisp").
usage: python3 bake_wisp.py <out dir>
"""
import json, os, sys, time
import numpy as np
from scipy import fft, ndimage

out = sys.argv[1]
rng = np.random.default_rng(12)
FRAMES, PX, N3, M, DUR, EASE, FLOW = 64, 128, 64, 700_000, 2.8, 1.1, 0.12
NOZ = (0.5, 0.05, 0.5)


def swirl(n, lo, hi):
    """Divergence-free periodic noise, unit deviation, [axis][z][y][x]."""
    k = np.fft.fftfreq(n, 1 / n); kr = np.fft.rfftfreq(n, 1 / n)
    kz, ky, kx = k[:, None, None], k[None, :, None], kr[None, None, :]
    q = np.sqrt(kx**2 + ky**2 + kz**2)
    m = ((q >= lo) & (q <= hi)) / np.maximum(q, 1)
    a = [fft.rfftn(rng.standard_normal((n, n, n))) * m for _ in range(3)]
    c = [1j * (ky * a[2] - kz * a[1]), 1j * (kz * a[0] - kx * a[2]), 1j * (kx * a[1] - ky * a[0])]
    v = np.stack([fft.irfftn(x, s=(n, n, n)) for x in c]); return (v / v.std()).astype(np.float32)


big, small = swirl(32, 1, 3), swirl(48, 3, 7)


def wind(p, t, age):
    def take(f, scale, drift):
        n = f.shape[1]; q = ((p * scale + drift) % 1.0) * n
        c = np.stack([q[:, 2], q[:, 1], q[:, 0]])
        return np.stack([ndimage.map_coordinates(f[i], c, order=1, mode='grid-wrap') for i in range(3)], -1)
    h = np.clip((p[:, 1:2] - NOZ[1]) / 0.75, 0, 1)
    v = take(big, 0.9, np.array([0.0, -0.13 * t, 0.07 * t])) * (0.015 + 0.17 * h**0.8) + take(small, 1.0, np.array([0.05 * t, -0.22 * t, 0.0])) * (0.10 * h**1.3)
    v[:, 1] += 0.44 - 0.18 * h[:, 0]
    return v


born = np.sort(rng.uniform(-0.05, 1.75, M)); r = 0.0085 * np.sqrt(rng.random(M)); a = rng.random(M) * 2 * np.pi
pos = np.stack([NOZ[0] + r * np.cos(a), np.full(M, NOZ[1]), NOZ[2] + r * np.sin(a)], -1).astype(np.float32)
times = DUR * (np.arange(FRAMES + 1) / FRAMES)**EASE
look = np.zeros((1024, 1024, 3)); mass = np.zeros((1024, 1024, 3)); flow = np.zeros((1024, 1024, 3))
enc = lambda m: 0.5 + 0.5 * np.sign(m) * np.sqrt(np.clip(np.abs(m) / FLOW, 0, 1))
t, t0 = 0.0, time.time()
for i in range(FRAMES):
    while t < times[i] - 1e-6:
        dt = min(0.02, times[i] - t); on = born < t + dt
        p = pos[on]; v = wind(p, t, None); v2 = wind(p + v * dt * 0.5, t + dt * 0.5, None)
        pos[on] = p + v2 * np.minimum(dt, t + dt - born[on])[:, None].astype(np.float32); t += dt
    on = born < t; p = pos[on]; age = t - born[on]
    keep = np.clip(1.25 - age / 1.75, 0, 1) * np.clip(age / 0.05, 0.25, 1)
    S = 384
    ix = np.clip((p[:, 0] * S).astype(int), 0, S - 1); iy = np.clip(((1 - p[:, 1]) * S).astype(int), 0, S - 1)
    img = np.bincount(iy * S + ix, keep, S * S).reshape(S, S)
    v = wind(p, t, None) if len(p) else np.zeros((0, 3))
    vx = np.bincount(iy * S + ix, keep * v[:, 0], S * S).reshape(S, S); vy = np.bincount(iy * S + ix, keep * v[:, 1], S * S).reshape(S, S)
    b = lambda m, s: ndimage.gaussian_filter(m, s)
    fine = b(img, 1.1).reshape(PX, 3, PX, 3).mean((1, 3)); soft = b(img, 3.0).reshape(PX, 3, PX, 3).mean((1, 3))
    alpha = 1 - np.exp(-(fine + 0.25 * soft) * 0.085)
    g = np.clip((p * N3).astype(int), 0, N3 - 1)
    d3 = ndimage.gaussian_filter(np.bincount(g[:, 2] * N3 * N3 + g[:, 1] * N3 + g[:, 0], keep, N3**3).reshape(N3, N3, N3), 1.0)[::-1]
    sig = d3 * 0.012; tv = np.exp(-(np.cumsum(sig, 0) - 0.5 * sig)); w = sig * tv + 1e-9
    def lit(ax, rev):
        q = np.flip(sig, ax) if rev else sig; c = np.cumsum(q, ax) - 0.5 * q; c = np.flip(c, ax) if rev else c
        return (w * np.exp(-0.9 * c)).sum(0) / w.sum(0)
    six = [ndimage.zoom(lit(*k)[::-1], PX / N3, order=1) for k in ((2, True), (2, False), (1, True), (1, False), (0, False), (0, True))]
    amb = sum(six) / 6
    mix = b(img, 6) + 1e-3
    fx, fy = ((b(m, 6) / mix).reshape(PX, 3, PX, 3).mean((1, 3)) for m in (vx, vy)); dt = times[i + 1] - times[i]
    sl = (slice((i // 8) * PX, (i // 8 + 1) * PX), slice((i % 8) * PX, (i % 8 + 1) * PX))
    e = np.minimum(1, np.minimum(np.arange(PX) + 0.5, PX - np.arange(PX) - 0.5) / 5); alpha = alpha * np.minimum.outer(e, e)
    look[sl] = np.stack([0.5 + (six[0] - six[1]) * 0.35, 0.5 + (six[2] - six[3]) * 0.35, amb], -1)
    mass[sl] = np.stack([alpha, 0 * alpha, 0.5 + (six[4] - six[5]) * 0.25], -1)
    flow[sl] = np.stack([enc(fx * dt), enc(fy * dt), 0 * fx], -1)
q = lambda m: (np.clip(m, 0, 1) * 65535).astype(np.uint16)
np.savez_compressed(os.path.join(out, 'wisp.npz'), look=q(look), mass=q(mass), flow=q(flow))
json.dump(dict(frames=FRAMES, ease=EASE, seconds=DUR, zoom=[0.5] * FRAMES, rise=[0.5] * FRAMES), open(os.path.join(out, 'wisp.json'), 'w'))
print('wisp', f'{time.time() - t0:.0f}s', 'alpha', mass[..., 0].max())
