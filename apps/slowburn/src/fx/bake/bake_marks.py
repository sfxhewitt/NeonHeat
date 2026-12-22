"""Draws the decal atlas of src/fx: 4 x 4 cells of 256 px, from height fields (offline; run once).

Channels: relief.rgb = normal x, normal y (up is +), tone (0 deep and dark, .5 the wall itself, 1 fresh pale chalk)
          cover.rgb  = coverage, bright edge (fresh fracture faces, bare metal, glass cracks), height for parallax (.5 = wall)
usage: python3 bake_marks.py <out dir>
"""
import os, sys
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

S = 512  # drawn at twice the size
g = (np.arange(S) + 0.5) / S * 2 - 1
X, Y = np.meshgrid(g, -g)
R = np.hypot(X, Y)
A = np.arctan2(Y, X)
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def noise(rng, freq, octaves=4, gain=0.5):
    out = np.zeros((S, S)); amp = 1.0; tot = 0
    for o in range(octaves):
        f = int(freq * 2**o) + 3
        n = rng.standard_normal((f + 2, f + 2))
        out += amp * ndimage.map_coordinates(n, np.meshgrid(np.linspace(0.5, f, S), np.linspace(0.5, f, S), indexing='ij'), order=3)
        tot += amp * amp; amp *= gain
    return out / np.sqrt(tot)


def ring_noise(rng, freq, octaves=3):
    """Noise around the angle, periodic."""
    out = np.zeros((S, S)); amp = 1.0
    for o in range(octaves):
        f = freq * 2**o; v = rng.standard_normal(f); v = np.concatenate([v, v[:4]])
        out += amp * ndimage.map_coordinates(v, [((A + np.pi) / (2 * np.pi) * f)], order=3, mode='nearest') ; amp *= 0.5
    return out


def web(rng, spokes, rings, r0, grow, wob=0.3):
    """Cells of a spider's web: returns id, distance to the nearest border, centre x, y."""
    pts = [(rng.normal(0, 0.01), rng.normal(0, 0.01))]
    r, n = r0, spokes
    for k in range(rings):
        a0 = rng.uniform(0, 6.28)
        for i in range(n):
            a = a0 + (i + rng.uniform(-0.35, 0.35)) / n * 2 * np.pi; q = r * (1 + rng.uniform(-wob, wob))
            pts.append((q * np.cos(a), q * np.sin(a)))
        r *= grow; n = int(n * 1.28)
    pts = np.array(pts)
    d, i = cKDTree(pts).query(np.stack([X.ravel(), Y.ravel()], -1), k=2)
    p, q = pts[i[:, 0]], pts[i[:, 1]]
    mid = (p + q) / 2; dirn = q - p; dirn /= np.linalg.norm(dirn, axis=1, keepdims=True)
    edge = np.abs(((np.stack([X.ravel(), Y.ravel()], -1) - mid) * dirn).sum(1))
    return i[:, 0].reshape(S, S), edge.reshape(S, S), pts


def cracks(rng, n, r0, r1, width, branch=0.5, wiggle=0.10):
    """Hairlines running outwards: returns 0..1 darkness."""
    out = np.zeros((S, S))
    def line(x, y, a, length, w):
        m = max(3, int(length * 90)); seg = length / m; da = 0
        pts = []
        for i in range(m):
            da = da * 0.8 + rng.normal(0, wiggle); a2 = a + da * 0.6
            x += np.cos(a2) * seg; y += np.sin(a2) * seg
            pts.append((x, y, w * (1 - i / m)**0.7))
            if rng.random() < branch / m * 2.2 and length > 0.12: line(x, y, a2 + rng.choice([-1, 1]) * rng.uniform(0.35, 0.9), length * (1 - i / m) * rng.uniform(0.3, 0.7), w * 0.7)
        for (px, py, pw) in pts:
            c, r = int((px + 1) / 2 * S), int((1 - py) / 2 * S); k = 7
            if c < k or r < k or c >= S - k or r >= S - k: continue
            sl = (slice(r - k, r + k + 1), slice(c - k, c + k + 1))
            out[sl] = np.maximum(out[sl], np.exp(-((X[sl] - px)**2 + (Y[sl] - py)**2) / (2 * (pw * 0.5 + 0.0012)**2)))
    for i in range(n):
        a = (i + rng.uniform(-0.4, 0.4)) / n * 2 * np.pi
        line(np.cos(a) * r0, np.sin(a) * r0, a, (r1 - r0) * rng.uniform(0.45, 1.0), width)
    return np.clip(out, 0, 1)


def finish(h, tone, cover, bright, strength=1.0):
    """h in cell half-widths."""
    gy, gx = np.gradient(h, 2 / S)
    n = np.stack([-gx * strength, gy * strength, np.ones_like(h)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    edge = np.clip((1 - np.maximum(np.abs(X), np.abs(Y))) * 14, 0, 1)
    c = np.clip(cover, 0, 1) * edge
    return [n[..., 0] * 0.5 + 0.5, n[..., 1] * 0.5 + 0.5, np.clip(tone, 0, 1), c, np.clip(bright, 0, 1), np.clip(0.5 + h * 1.6, 0, 1)]


def crater(seed, chips=1.0, crack=9, pale=0.8):
    """Concrete, plaster, brick: a deep hole in a ragged shallow bowl with chalk dust round it."""
    rng = np.random.default_rng(seed)
    rag = ring_noise(rng, 7, 4)
    bowl = 0.36 * chips * (1 + 0.24 * rag)
    core = 0.13 * (1 + 0.16 * ring_noise(rng, 6, 3))
    idx, edge, pts = web(rng, 7, 5, 0.12, 1.5)
    tilt = rng.normal(0, 1, (len(pts), 2))
    inside = smooth(bowl, bowl - 0.05, R)
    fine = noise(rng, 10, 5, 0.62)
    facet = (tilt[idx, 0] * (X - pts[idx, 0]) + tilt[idx, 1] * (Y - pts[idx, 1])) * 0.55
    h = -0.13 * inside * (0.55 + 0.45 * smooth(bowl, core, R)) + inside * (facet + 0.012 * fine)
    h -= 0.30 * smooth(core, core * 0.45, R)
    c = cracks(rng, crack, 0.26 * chips, 0.95, 0.009, 0.7)
    h -= 0.03 * c
    lip = np.exp(-((R - bowl) / 0.035)**2)
    h += 0.018 * lip * (1 + 0.5 * fine)
    dust = np.clip(1.1 - R / (0.74 + 0.12 * rag), 0, 1)**1.35 * np.clip(0.8 + 0.4 * noise(rng, 6, 4), 0, 1.5)
    tone = 0.5 + 0.38 * pale * dust * (1 - inside) + inside * (0.30 * pale + 0.09 * fine) - 0.62 * smooth(core * 1.35, core * 0.6, R) - 0.42 * c * (1 - inside)
    cover = np.maximum.reduce([inside, 0.8 * dust, 0.95 * c])
    return finish(h, tone, cover, inside * np.clip(facet * 14, 0, 1) * 0.5 + 0.3 * lip, 1.0)


def marble(seed):
    """Stone tile: smooth shell-shaped flakes, white inside, long clean cracks."""
    rng = np.random.default_rng(seed)
    h = np.zeros((S, S)); flake = np.zeros((S, S)); rim = np.zeros((S, S))
    for i in range(9):
        a = rng.uniform(0, 6.28); d = rng.uniform(0.0, 0.2); r = rng.uniform(0.13, 0.30)
        cx, cy = np.cos(a) * d, np.sin(a) * d
        q = np.hypot((X - cx) * rng.uniform(0.8, 1.3), Y - cy) * (1 + 0.10 * ring_noise(rng, 5, 2)) / r
        bowl = -0.10 * np.clip(1 - q * q, 0, 1)**0.6 * (1 + 0.035 * np.cos(q * 13))
        rim = np.maximum(rim, np.exp(-((q - 1) / 0.07)**2)); h = np.minimum(h, bowl); flake = np.maximum(flake, smooth(1.0, 0.93, q))
    core = 0.09 * (1 + 0.2 * ring_noise(rng, 6, 3))
    h -= 0.26 * smooth(core, core * 0.4, R)
    c = cracks(rng, 11, 0.18, 0.98, 0.0075, 1.0, 0.05)
    h -= 0.035 * c
    dust = np.clip(0.9 - R / 0.6, 0, 1)**2 * np.clip(0.7 + 0.4 * noise(rng, 7, 4), 0, 1.3)
    tone = 0.5 + 0.46 * flake + 0.3 * dust * (1 - flake) - 0.75 * smooth(core * 1.3, core * 0.5, R) - 0.45 * c * (1 - flake)
    return finish(h, tone, np.maximum.reduce([flake, 0.55 * dust, 0.95 * c]), np.clip(0.8 * rim * flake + 0.25 * c, 0, 1))


def metal(seed, hole):
    rng = np.random.default_rng(seed)
    rag = ring_noise(rng, 6, 3)
    dent = 0.42 * (1 + 0.08 * rag); core = (0.17 if hole else 0.0) * (1 + 0.2 * ring_noise(rng, 7, 3))
    h = -0.13 * np.exp(-(R / dent)**2 * 2.2)
    lip = np.exp(-((R - core * 1.28) / 0.05)**2) if hole else 0 * R
    h += 0.06 * lip * (1 + 0.35 * rag)
    if hole: h -= 0.32 * smooth(core * 1.05, core * 0.7, R)
    scratch = np.clip(ring_noise(rng, 60, 1), 0, 2) * np.clip(1 - np.abs(R - 0.3) / 0.22, 0, 1)
    bare = np.clip(1.25 - R / 0.30, 0, 1) if hole else np.clip(1.1 - R / 0.26, 0, 1) * np.clip(0.6 + 0.5 * noise(rng, 12, 3), 0, 1)
    burn = np.clip(1 - np.abs(R - 0.36) / 0.2, 0, 1) * 0.35
    tone = 0.5 + 0.40 * bare + 0.10 * scratch - 0.26 * burn - (0.95 * smooth(core * 1.12, core * 0.72, R) if hole else 0.0)
    cover = np.maximum.reduce([np.clip(1.2 - R / 0.36, 0, 1), 0.5 * burn, 0.4 * scratch])
    return finish(h, tone, cover, np.clip(0.95 * lip + 0.55 * bare + 0.4 * scratch, 0, 1), 1.1)


def wood(seed):
    rng = np.random.default_rng(seed)
    st = noise(rng, 5, 2)
    grain = ndimage.gaussian_filter(rng.standard_normal((S, S)), (34, 1.6)); grain /= grain.std()
    w = 0.16 * (1 + 0.35 * ndimage.gaussian_filter(rng.standard_normal((S, S)), (6, 40)) / 0.0165 * 0.5)
    tear = np.abs(X) / np.clip(w, 0.05, 1) + (np.abs(Y) / (0.56 + 0.12 * grain))**2.2
    body = smooth(1.0, 0.8, tear)
    core = smooth(0.15, 0.09, np.hypot(X, Y * 0.72) * (1 + 0.1 * st))
    spl = np.clip(grain, 0, 3) * smooth(1.5, 0.9, tear)
    h = -0.09 * body - 0.28 * core + 0.045 * spl
    tone = 0.5 + 0.36 * body + 0.07 * grain * body - 0.85 * core + 0.16 * np.clip(spl, 0, 1) * (1 - body)
    return finish(h, tone, np.maximum(body, 0.85 * smooth(1.45, 1.0, tear) * (grain > 0.55)), 0.35 * np.clip(spl, 0, 1), 0.8)


def glass(seed, spokes, rings):
    """Laid on a pane: hair cracks that catch the light, crushed white in the middle."""
    rng = np.random.default_rng(seed)
    c = cracks(rng, spokes, 0.03, 0.99, 0.0062, 0.9, 0.035)
    r = 0.12
    for _ in range(rings):
        n = rng.integers(7, 12); wob = ring_noise(rng, int(n), 1) * 0.045
        arc = np.exp(-((R - r * (1 + wob)) / 0.0045)**2) * smooth(-0.35, 0.25, ring_noise(rng, 6, 2) + 0.25)
        c = np.maximum(c, arc * 0.85); r *= rng.uniform(1.35, 1.6)
    crush = np.clip(1.1 - R / (0.085 * (1 + 0.3 * ring_noise(rng, 9, 3))), 0, 1)
    idx, edge, pts = web(rng, spokes, 5, 0.12, 1.55)
    tilt = rng.normal(0, 1, (len(pts), 2))
    h = (tilt[idx, 0] * (X - pts[idx, 0]) + tilt[idx, 1] * (Y - pts[idx, 1])) * 0.10 * np.clip(1.1 - R, 0, 1) - 0.02 * c + 0.03 * crush * noise(rng, 30, 2)
    halo = np.exp(-(R / 0.2)**2) * 0.25
    return finish(h, 0.5 + 0.5 * np.maximum(crush, c), np.maximum.reduce([c * np.clip(1.25 - R * 0.75, 0, 1), crush, halo]), np.maximum(c, crush * 0.8), 1.0)


def spokes_and_rings(rng, n, first, grow):
    """A star of straight radial cracks joined by chords: cell id, distance to the nearest crack, crack strength there."""
    wx, wy = X + 0.012 * noise(rng, 5, 3), Y + 0.012 * noise(rng, 5, 3)
    r, a = np.hypot(wx, wy), np.arctan2(wy, wx)
    lines = [np.sort((np.arange(n) + rng.uniform(-0.34, 0.34, n)) / n * 2 * np.pi - np.pi)]
    fine = []  # further out every sector splits once more
    for i in range(n):
        lo = lines[0][i]; hi = lines[0][(i + 1) % n] + (2 * np.pi if i == n - 1 else 0); fine += [lo, lo + (hi - lo) * rng.uniform(0.36, 0.64)]
    lines.append(np.array(fine))
    cell = np.zeros((S, S), int); edge = np.full((S, S), 9.0); mid = np.zeros((S, S)); base = 0
    split = 0.27
    for level, ln in enumerate(lines):
        m = len(ln); on = (r < split) if level == 0 else (r >= split)
        q = np.mod(a - ln[0], 2 * np.pi) + ln[0]
        k = np.clip(np.searchsorted(ln, q, side='right') - 1, 0, m - 1)
        lo = ln[k]; hi = np.where(k == m - 1, ln[0] + 2 * np.pi, ln[(k + 1) % m])
        c = (lo + hi) / 2; rho = r * np.cos(q - c)
        side = np.minimum(r * np.sin(np.clip(q - lo, 0, 1.5)), r * np.sin(np.clip(hi - q, 0, 1.5)))
        steps = np.cumprod(np.concatenate([[first], np.full(7, grow)]))
        th = steps[None] * (1 + rng.uniform(-0.16, 0.16, (m, 8)))
        ring = (rho[..., None] > th[k]).sum(-1)
        across = np.abs(rho[..., None] - th[k]).min(-1)
        cell = np.where(on, base + k * 10 + ring, cell); edge = np.where(on, np.minimum(side, across), edge)
        mid = np.where(on, c, mid); base += m * 10
    return cell, edge, r, a, mid, base


def slam(seed):
    """What a body leaves in a wall: tilted plates, a crushed middle, long branching cracks."""
    rng = np.random.default_rng(seed)
    cell, edge, r, a, mid, n = spokes_and_rings(rng, 9, 0.085, 1.5)
    cx = ndimage.mean(X, cell, np.arange(n)); cy = ndimage.mean(Y, cell, np.arange(n))
    cx, cy = np.nan_to_num(cx), np.nan_to_num(cy); pr = np.hypot(cx, cy)
    reach = 0.60 * (1 + 0.26 * rng.standard_normal(n))
    on = (pr < reach)[cell].astype(float)
    push = np.clip(1 - pr / 0.72, 0, 1)
    tx = cx / (pr + 0.05) * rng.uniform(0.15, 0.9, n) + rng.normal(0, 0.28, n); ty = cy / (pr + 0.05) * rng.uniform(0.15, 0.9, n) + rng.normal(0, 0.28, n)
    plate = (tx[cell] * (X - cx[cell]) + ty[cell] * (Y - cy[cell])) * 0.40 - 0.085 * push[cell] * rng.uniform(0.5, 1.3, n)[cell]
    fine = noise(rng, 12, 5, 0.6)
    wide = 0.0035 + 0.011 * np.clip(1 - r / 0.55, 0, 1) * np.clip(0.8 + 0.5 * noise(rng, 6, 2), 0.2, 1.6)
    gap = np.exp(-(edge / wide)**2)
    lost = ((rng.random(n) < np.clip(0.75 - pr * 1.5, 0.06, 0.7)) & (pr < 0.46))[cell].astype(float)
    c = cracks(rng, 13, 0.34, 0.99, 0.0085, 1.1, 0.07)
    h = on * plate - 0.05 * on * gap - 0.035 * c - 0.075 * lost + 0.012 * fine * (0.25 * on + lost)
    dust = np.clip(1.0 - r / 0.85, 0, 1)**1.4 * np.clip(0.7 + 0.45 * noise(rng, 6, 4), 0, 1.4)
    tone = 0.5 + 0.10 * on * (rng.random(n)[cell] - 0.4) + 0.30 * dust + lost * (0.24 + 0.08 * fine) - 0.62 * on * gap - 0.45 * c * (1 - on)
    lips = np.clip(np.exp(-((edge - wide * 1.9) / 0.006)**2) * on, 0, 1)
    cover = np.maximum.reduce([on * np.maximum(0.50 + 0.42 * lost, 0.95 * gap), 0.55 * dust, 0.95 * c])
    return finish(ndimage.gaussian_filter(h, 0.8), tone, cover, 0.6 * lips + 0.2 * lost, 1.0)


def scorch(seed):
    rng = np.random.default_rng(seed)
    ray = ring_noise(rng, 46, 3); ray2 = ring_noise(rng, 11, 3)
    n = noise(rng, 5, 5, 0.6)
    reach = 0.60 + 0.075 * ray + 0.065 * ray2
    soot = np.clip(1.2 - R / np.clip(reach, 0.2, 1), 0, 1)**0.9
    soot = np.clip(soot * (1.02 + 0.28 * n), 0, 1)
    ash = np.exp(-((R - 0.2) / 0.13)**2) * np.clip(0.4 + 0.5 * noise(rng, 14, 4), 0, 1)
    return finish(0.004 * n * soot, 0.06 + 0.30 * ash, soot**1.2 * 0.94, 0 * R, 1.0)


def scuff(seed):
    rng = np.random.default_rng(seed)
    st = ndimage.gaussian_filter(rng.standard_normal((S, S)), (1.3, 60)); st /= st.std()
    st2 = ndimage.gaussian_filter(rng.standard_normal((S, S)), (4, 90)); st2 /= st2.std()
    m = np.exp(-((Y - 0.05 * st2) / 0.34)**2 - (X / 0.62)**4)
    s = np.clip(0.55 * st + 0.6 * st2 + 0.2, 0, 2) * m
    return finish(-0.006 * s, 0.5 + 0.22 * np.clip(st2, -1, 1) * m + 0.12, np.clip(s * 0.6, 0, 0.8), 0.12 * s, 1.0)


def melt(seed):
    """Plastic, rubber, cloth: a soft-lipped dark hole."""
    rng = np.random.default_rng(seed)
    w = 1 + 0.10 * ring_noise(rng, 5, 2)
    core = 0.17 * w
    lip = np.exp(-((R - core * 1.5) / 0.055)**2)
    h = 0.055 * lip - 0.26 * smooth(core * 1.2, core * 0.7, R)
    tone = 0.5 - 0.12 * np.clip(1.2 - R / 0.36, 0, 1) - 0.8 * smooth(core * 1.25, core * 0.75, R) + 0.14 * lip
    return finish(h, tone, np.clip(1.3 - R / (0.33 * w), 0, 1), 0.3 * lip, 1.0)


if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    cells = [crater(1), crater(2, 0.86, 7), crater(3, 1.12, 11), metal(4, True),
             metal(5, False), marble(6), marble(7), wood(8),
             glass(9, 15, 5), glass(10, 11, 4), slam(11), slam(12),
             scorch(13), scuff(14), melt(15), scorch(16)]
    a = np.zeros((6, 1024, 1024), np.float32)
    for i, c in enumerate(cells):
        for k, m in enumerate(c):
            a[k, (i // 4) * 256:(i // 4 + 1) * 256, (i % 4) * 256:(i % 4 + 1) * 256] = m.reshape(256, 2, 256, 2).mean((1, 3))
    np.savez_compressed(os.path.join(out, 'marks.npz'), a=(np.clip(a, 0, 1) * 65535).astype(np.uint16))
    print('marks', a.shape)
