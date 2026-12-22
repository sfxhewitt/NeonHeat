"""The twenty tiling material layers.

  tools/heavy.sh cpu python3 -I blender/textures/materials.py [names...] [--raw DIR] [--fast]

Writes public/assets/textures/<name>_{a,n}.avif and materials.json. --raw also keeps lossless PNGs for the review renders;
--fast writes only those.
Scans come from fetch.py. Order is fixed by SPEC 3.1.
"""
from __future__ import annotations

import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402
from texlib import *  # noqa: E402,F403
import texlib as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "../../public/assets/textures"))

# name: metal, metres per repeat, normal strength, wetness, surface
META = {
    "asphalt": (0.0, 3.0, 1.0, 0.95, "asphalt"),
    "concrete": (0.0, 3.0, 1.0, 0.7, "concrete"),
    "concrete_panel": (0.0, 3.6, 1.0, 0.55, "concrete"),
    "paving": (0.0, 2.8, 1.0, 0.9, "concrete"),
    "brick": (0.0, 2.0, 1.0, 0.55, "concrete"),
    "metal_painted": (0.0, 2.0, 1.0, 0.35, "metal"),
    "metal_brushed": (1.0, 1.2, 1.0, 0.2, "metal"),
    "metal_plate": (0.9, 1.2, 1.0, 0.7, "metal"),
    "corrugated": (0.8, 1.6, 1.0, 0.4, "metal"),
    "marble_black": (0.0, 3.0, 1.0, 0.25, "marble"),
    "marble_white": (0.0, 3.0, 1.0, 0.25, "marble"),
    "wood_dark": (0.0, 1.6, 1.0, 0.3, "wood"),
    "velvet": (0.0, 1.4, 1.0, 0.05, "fabric"),
    "tiles": (0.0, 1.2, 1.0, 0.45, "tile"),
    "plaster": (0.0, 2.6, 1.0, 0.45, "concrete"),
    "carpet": (0.0, 1.5, 1.0, 0.1, "fabric"),
    "rubber": (0.0, 1.0, 1.0, 0.5, "plastic"),
    "brass": (1.0, 1.2, 1.0, 0.15, "metal"),
    "gravel": (0.0, 1.8, 1.0, 0.8, "dirt"),
    "leather": (0.0, 0.6, 1.0, 0.1, "fabric"),
}
QUALITY = json.load(open(f"{HERE}/quality.json")) if os.path.exists(f"{HERE}/quality.json") else {}  # encode.py
RECIPES = {}


def recipe(fn):
    RECIPES[fn.__name__] = fn
    return fn


def scan(asset, disp=False):
    """A scan with its borders healed: some carry a pale one-pixel line there, which draws a grid once it repeats."""
    k, s = 2, T.scan(asset, disp)
    for m in s.values():
        for ax in (0, 1):
            b = np.moveaxis(m, ax, 0)
            p, q = b[-k - 1].copy(), b[k].copy()
            for i in range(2 * k):
                t = (i + 1) / (2 * k + 1)
                b[i - k] = p * (1 - t) + q * t
    return s


COOL = (0.93, 0.985, 1.10)
NEUTRAL = (0.985, 0.995, 1.03)


def grey(a, mean, keep=0.25, cool=COOL, flat=1.0, sigma=200, k=1.0):
    """Take the scan's light and colour cast out: even brightness across the tile, cool grey, set mean."""
    a = flatten_mul(a, sigma, flat)
    y = luma(a)
    if k != 1.0:
        g = np.power(np.maximum(y / y.mean(), 1e-3), k - 1)
        a = a * g[..., None]
    return np.clip(set_mean(tint(desat(a, 1 - keep), cool), mean), 0.003, 0.75)


def flat_surface(a=(0.2, 0.2, 0.2), r=0.5, n=S):
    z = np.zeros((n, n), f32)
    return {"a": np.ones((n, n, 1), f32) * np.asarray(a, f32), "r": z + r, "p": z.copy(), "q": z.copy()}


def damp(seed, lo=3, hi=260, beta=2.35, a=-1.1, b=1.8):
    """Where a film of water or polish lingers, 0..1, with feathered edges. lo = 3 keeps patches under a third of the tile."""
    return smooth(a, b, spectral(seed, beta, lo, hi))


def tides(seed, level=0.3, w=0.06, lo=3, hi=60):
    """Thin mineral rings left by puddles that dried."""
    z = spectral(seed, 2.9, lo, hi)
    return (np.exp(-((z - level) / w) ** 2) * smooth(-0.8, 0.8, spectral(seed + 1, 2.2, 4, 80))).astype(f32)


# ------------------------------------------------------------------ street
@recipe
def asphalt():
    s = scan("Asphalt031", disp=True)
    y = luma(flatten_mul(s["a"], 90, 1.0))
    y = y / y.mean()
    stone = smooth(0.95, 1.7, y)  # crowns of the aggregate, polished by feet and tyres
    pit = smooth(0.8, 0.3, y)
    g = 0.043 * np.power(np.clip(y, 0.15, 3), 1.35)
    fleck = smooth(0.86, 0.98, blur(white(3), 0.9) * 0 + spectral(3, 0.6, 180, 700) * 0.25 + 0.5) * stone
    a = tint(np.repeat(g[..., None], 3, 2), COOL)
    a = mix(a, a * np.array([1.9, 1.75, 1.55], f32), fleck * 0.8)
    bind = smooth(0.0, 1.5, spectral(11, 2.3, 4, 90))  # bitumen that bled to the top: dark, smooth
    a = a * (1 - 0.38 * bind)[..., None]
    wet = damp(12)
    r = 0.80 - 0.26 * stone + 0.10 * pit
    r = mix(r, 0.42 - 0.12 * stone, bind * 0.7)
    r = mix(r, 0.30 - 0.06 * stone, wet * 0.62)
    c = scan("Asphalt026C")
    crack = smooth(0.80, 0.45, c["ao"] / np.percentile(c["ao"], 60)) * smooth(-0.6, 0.9, spectral(14, 2.0, 3, 20))
    a = a * (1 - 0.6 * crack)[..., None]
    r = mix(r, 0.85, crack * 0.6)
    keep = (1 - 0.35 * wet)
    s["p"] = s["p"] * 1.7 * keep + c["p"] * 0.45
    s["q"] = s["q"] * 1.7 * keep + c["q"] * 0.45
    s["a"], s["r"] = np.clip(a, 0.012, 0.3), r
    return s


@recipe
def concrete():
    s = scan("Concrete017", disp=True)
    b = scan("Concrete030", disp=True)
    a = grey(s["a"], 0.165, 0.2, k=1.2)
    y = luma(a)
    a = a * np.maximum(1.0, 0.80 * blur(y, 14) / np.maximum(y, 1e-3))[..., None]  # lift the black pocks: they would repeat
    m = luma(grey(b["a"], 1.0, 0.0, k=0.8, sigma=120))
    a = a * (0.72 + 0.28 * m)[..., None]
    fine = spectral(21, 1.0, 60, 900)
    a = a * (1 + 0.05 * fine)[..., None]
    wet, ring = damp(22), tides(23)
    a = a * (1 - 0.32 * wet)[..., None] * (1 + 0.12 * ring)[..., None]
    pore = smooth(0.82, 0.5, b["ao"])
    a = a * (1 - 0.45 * pore)[..., None]
    pol = norm01(-luma(s["a"]))
    r = 0.80 - 0.20 * pol + 0.05 * fine
    r = r - 0.36 * wet + 0.10 * ring + 0.1 * pore
    s["p"] = s["p"] * 0.9 + b["p"] * 0.8
    s["q"] = s["q"] * 0.9 + b["q"] * 0.8
    s["a"], s["r"] = a, r
    return s


@recipe
def concrete_panel():
    """Fair-faced concrete cast in 1.8 x 0.9 m shutters: tie holes, leaky joints, runs under the holes."""
    M = 3.6
    c, b = scan("Concrete017"), scan("Concrete030")
    un = units([(1, [1, 1], 0.0)] * 4, M, 0.007, 31, wobble=0.0012)
    (ca, cr, cp, cq, cao), fx, fy = sample_per_unit([c["a"], b["r"], b["p"] * 0.9 + c["p"] * 0.6, b["q"] * 0.9 + c["q"] * 0.6, b["ao"]], un, 32)
    cp, cq = cp * fx, cq * fy
    a = grey(ca, 0.215, 0.12, sigma=300, flat=0.8, k=0.9)
    tone = per_unit(un, 33, kind="normal", hi=1.0)
    a = a * (1 + 0.085 * tone)[..., None]
    d = un["d"]
    # grout leaks out of the shutter joints: a darker, denser, smoother lip
    leak = np.exp(-np.maximum(d, 0) / 0.022) * smooth(-0.9, 1.2, spectral(34, 1.8, 5, 120))
    a = a * (1 - 0.33 * leak)[..., None]
    joint = smooth(0.002, -0.002, d)
    a = mix(a, a * 0.28, joint)
    fine = spectral(35, 1.1, 40, 900)
    a = a * (1 + 0.035 * fine)[..., None]
    r = 0.60 + 0.10 * (norm01(cr) - 0.5) + 0.05 * per_unit(un, 36) - 0.14 * leak + 0.03 * fine
    # tie holes: six a panel, plugged 6 mm deep
    yy, xx = np.mgrid[0:S, 0:S].astype(f32)
    px = (xx + 0.5) / S * M
    py = (yy + 0.5) / S * M
    dx = np.abs(np.mod(px - 0.30 + 0.3, 0.6) - 0.3)
    dy = np.abs(np.mod(py - 0.225 + 0.225, 0.45) - 0.225)
    hr = np.hypot(dx, dy) + 0.0006 * spectral(37, 2.0, 60, 400)
    hole = smooth(0.0165, 0.0135, hr)
    lip = np.exp(-((hr - 0.0185) / 0.004) ** 2)
    a = mix(a, a * 0.36, hole) * (1 + 0.1 * lip)[..., None]
    r = mix(r, 0.85, hole)
    tops = [(0.30 / M + 0.6 / M * i, 0.225 / M + 0.45 / M * j + 0.004) for i in range(6) for j in range(8)]
    run = drips(38, 40, length=(0.03, 0.16), width=(3, 11), top=tops, wobble=0.5)
    seep = drips(39, 60, length=(0.03, 0.2), width=(3, 16), top=[(i / 97, j / 4) for i in range(97) for j in range(4)], wobble=0.5)
    dirt = np.maximum(run * 0.9, seep * 0.7) * (0.6 + 0.4 * norm01(spectral(40, 1.4, 20, 300)))
    a = mix(a, a * np.array([0.52, 0.50, 0.50], f32), dirt)
    r = r - 0.16 * dirt
    wet = damp(41)
    r = r * (1 - 0.30 * wet)
    a = a * (1 - 0.12 * wet)[..., None]
    h = np.where(d > 0, 0, 0).astype(f32) - 0.006 * joint - 0.0045 * hole + 0.0012 * per_unit(un, 42)
    h = h + 0.0010 * leak
    s = {"a": a, "r": r, "p": cp * 0.8, "q": cq * 0.8}
    return add_height(s, blur(h, 1.0), M, 0.8)


@recipe
def paving():
    """Flamed granite flags in broken courses. Each flag sits at its own slight angle, so each one finds a different neon."""
    M = 2.8
    g = rng(51)
    rows = []
    for i in range(6):
        k = [4, 3, 5, 4, 3, 4][i]
        w = g.uniform(0.75, 1.35, k)
        rows.append((g.choice([0.42, 0.5, 0.5]), list(w), g.random()))
    un = units(rows, M, 0.009, 52, wobble=0.0022)
    t = scan("large_floor_tiles_02")
    gr = scan("Granite002A")
    # faces: the middle of one clean 1 m flag of the scan, mirrored and shifted per unit
    face = {}
    for k in ("a", "r", "p", "q"):
        x = t[k][60:640, 720:1330]
        x = np.concatenate([x, x[::-1]], 0)
        x = np.concatenate([x, x[:, ::-1]], 1)
        face[k] = cv2.resize(x, (S, S), interpolation=cv2.INTER_CUBIC) if k != "a" else cv2.resize(x, (S, S), interpolation=cv2.INTER_CUBIC)
    (fa, fr, ga), _, _ = sample_per_unit([face["a"], face["r"], gr["a"]], un, 53, rot=False)
    speck = luma(flatten_mul(ga, 40, 1.0))
    speck = speck / speck.mean()
    a = grey(fa, 0.105, 0.22, sigma=160, k=1.3)
    a = a * (0.62 + 0.38 * np.power(speck, 1.4))[..., None]
    tone = per_unit(un, 54, kind="normal", hi=1.0)
    hue = per_unit(un, 55)
    a = a * (1 + 0.16 * tone)[..., None] * np.stack([1 + 0.05 * hue, 1 + 0 * hue, 1 - 0.05 * hue], -1)
    d = un["d"]
    rag = d + 0.0035 * np.minimum(0, spectral(56, 1.7, 30, 500) + 0.35)  # nibbled arrises
    face_m = smooth(-0.001, 0.0025, rag)
    grit = spectral(57, 0.9, 80, 1000)
    ja = np.array([0.030, 0.031, 0.030], f32) * (1 + 0.35 * grit)[..., None]
    moss = smooth(0.3, 1.5, spectral(58, 2.0, 4, 120)) * (1 - face_m)
    ja = mix(ja, np.array([0.022, 0.036, 0.018], f32) * (1 + 0.3 * grit)[..., None], moss)
    a = mix(ja, a, face_m)
    flame = spectral(59, 1.5, 60, 700)
    r = 0.60 + 0.10 * (norm01(fr) - 0.5) + 0.10 * per_unit(un, 60) + 0.05 * flame
    foot = damp(61, beta=2.6)  # polish from feet, plus standing damp
    r = mix(r, 0.26 + 0.05 * per_unit(un, 62), foot * 0.72)
    r = mix(0.72 + 0.1 * grit, r, face_m)
    edge_grime = np.exp(-np.maximum(d, 0) / 0.03) * smooth(-0.6, 1.0, spectral(63, 1.9, 5, 200))
    a = a * (1 - 0.36 * edge_grime)[..., None]
    a = a * (1 - 0.2 * foot)[..., None]
    h = 0.006 * bevel(np.maximum(rag, 0), 0.010) * face_m - 0.004 * (1 - face_m)
    h = h + 0.00016 * flame * face_m + 0.0006 * grit * (1 - face_m) + 0.0011 * per_unit(un, 64) * face_m
    s = {"a": np.clip(a, 0.01, 0.4), "r": r, "p": np.zeros((S, S), f32), "q": np.zeros((S, S), f32)}
    add_height(s, blur(h, 0.9), M)
    s["p"] += per_unit(un, 65, kind="normal", hi=0.010) * face_m
    s["q"] += per_unit(un, 66, kind="normal", hi=0.010) * face_m
    return s


def segment(mask, min_px=400):
    """Label blobs of a wrapping mask: bricks out of a scanned wall. Returns ids (0 = none) and the count."""
    n, lab = cv2.connectedComponents(mask.astype(np.uint8), connectivity=4)
    parent = np.arange(n)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a, b in ((lab[0], lab[-1]), (lab[:, 0], lab[:, -1])):
        for i, j in {(int(i), int(j)) for i, j in zip(a, b) if i and j}:
            parent[find(i)] = find(j)
    root = np.array([find(i) for i in range(n)])
    lab = root[lab]
    cnt = np.bincount(lab.ravel(), minlength=n)
    lab[cnt[lab] < min_px] = 0
    return lab, n


@recipe
def brick():
    """Engineering brick, plum and blue-black, from a scan. Every brick is found and given its own tone, gloss and lean."""
    s = scan("brick_wall_10", disp=True)
    h = blur(s["h"], 1.4)
    loc = h - blur(h, 46)
    m = loc > (np.percentile(loc, 12) + np.percentile(loc, 75)) / 2 - 0.02
    m = np.pad(m.astype(np.uint8), 32, mode="wrap")
    m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)), cv2.MORPH_OPEN, np.ones((15, 15), np.uint8))
    lab, n = segment(m[32:-32, 32:-32], 1200)
    # grow the labels over the mortar so that soft edges read the right brick
    lp = np.pad(lab, 32, mode="wrap")
    _, near = cv2.distanceTransformWithLabels((lp == 0).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    table = np.zeros(near.max() + 1, np.int64)
    table[near[lp > 0]] = lp[lp > 0]
    lab = table[near][32:-32, 32:-32]
    face = smooth(0.25, 0.8, blur(np.clip((loc - np.percentile(loc, 8)) / (np.percentile(loc, 60) - np.percentile(loc, 8)), 0, 1), 1.2))
    g = rng(71)
    tone = g.normal(0, 1, n).clip(-1.8, 1.8).astype(f32)[lab]
    glaze = g.beta(0.7, 1.7, n).astype(f32)[lab]  # how glassy the kiln left it
    a = flatten_mul(s["a"], 220, 0.8)
    b = desat(a, 0.38) * np.array([0.86, 1.0, 1.36], f32)
    b = b * (0.058 / float(luma(b)[face > 0.8].mean())) * (1 + 0.20 * tone)[..., None]
    b = np.maximum(b, 0.010)
    mort = desat(a, 0.9) * np.array([0.94, 0.99, 1.08], f32)
    mort = mort * (0.125 / float(luma(mort)[face < 0.2].mean()))
    soot = damp(73, hi=200)
    mort = mort * (1 - 0.40 * soot)[..., None]
    a = mix(mort, b, face)
    salt = smooth(1.2, 2.8, spectral(74, 1.7, 5, 400)) * (0.4 + 0.6 * norm01(spectral(76, 0.8, 100, 900)))
    a = mix(a, np.array([0.27, 0.28, 0.30], f32), salt * 0.35)
    a = a * (1 - 0.18 * soot)[..., None]
    fine = spectral(77, 0.9, 80, 900)
    det = norm01(luma(s["a"]) * face, 5, 98)
    r = 0.62 - 0.34 * glaze + 0.05 * tone + 0.10 * det + 0.03 * fine
    r = mix(0.88, r, face)
    wet = damp(78)
    r = r * (1 - 0.34 * wet)
    r = mix(r, 0.85, salt * 0.6)
    run = drips(79, 22, length=(0.1, 0.45), width=(5, 20), wobble=0.6)
    a = a * (1 - 0.30 * run)[..., None]
    r = r - 0.16 * run
    s["a"], s["r"] = np.clip(a, 0.008, 0.4), r
    s["p"] = s["p"] * 1.0 + g.normal(0, 0.022, n).clip(-0.05, 0.05).astype(f32)[lab] * face
    s["q"] = s["q"] * 1.0 + g.normal(0, 0.022, n).clip(-0.05, 0.05).astype(f32)[lab] * face
    return s


@recipe
def plaster():
    """Painted render that has had a hard life: flaked patches from the scan, hairline cracks, long dirty runs."""
    M = 2.6
    s, b = scan("PaintedPlaster015", disp=True), scan("Plaster004", disp=True)
    c = desat(s["a"], 0.0)
    warmth = (c[..., 0] - c[..., 2]) / np.maximum(luma(c), 1e-3)
    flake = blur(smooth(0.22, 0.34, blur(warmth, 1.0)), 0.8)  # the scan's bare patches are the warm ones
    big = blur(flake, 26)  # the widest ones would be recognised every 2.6 m: let them half heal
    flake = flake * smooth(0.55, 0.20, big) * 0.62
    a = grey(s["a"], 0.30, 0.10, NEUTRAL, k=1.0, sigma=260)
    m = luma(grey(b["a"], 1.0, 0.0, k=1.2, sigma=120))
    a = a * (0.8 + 0.2 * m)[..., None]
    y = luma(a)
    paint = a * (float(np.median(y[flake < 0.1])) / np.maximum(blur(y, 80), 1e-3))[..., None]
    under = np.array([0.150, 0.146, 0.142], f32) * (np.power(np.clip(y / max(1e-3, float(y[flake > 0.5].mean())), 0.4, 1.8), 1.3))[..., None]
    a = mix(paint * (0.30 / 0.30), under, flake)
    lip = sat(blur(flake, 3) * 2 - 1) * (1 - flake)
    a = a * (1 + 0.12 * lip)[..., None]
    f, _, _ = worley(86, 7, jitter=1.0, k=2)
    cr = f[..., 1] - f[..., 0]
    cr = warp(cr, 26 * spectral(87, 2.0, 6, 160), 26 * spectral(88, 2.0, 6, 160))
    crack = smooth(0.0030, 0.0008, cr) * smooth(-0.1, 0.9, spectral(89, 2.0, 3, 24))
    a = a * (1 - 0.62 * crack)[..., None]
    streak = damp(82, hi=300) * norm01(spectral(82, 1.5, 3, 300, ax=1.8, ay=0.16))
    run = drips(83, 52, length=(0.12, 0.6), width=(3, 17), wobble=0.7)
    dirt = sat(0.55 * streak + 0.72 * run)
    a = mix(a, a * np.array([0.46, 0.45, 0.46], f32), dirt)
    r = 0.62 + 0.10 * (norm01(m) - 0.5) + 0.03 * spectral(84, 1.0, 60, 900)
    r = mix(r, 0.86, flake) - 0.18 * run * (1 - flake) + 0.1 * crack
    wet = damp(85)
    r = r - 0.24 * wet
    a = a * (1 - 0.20 * wet)[..., None]
    soft = 0.9 * (1 - 0.6 * smooth(0.10, 0.40, big))
    s["p"], s["q"] = s["p"] * soft + b["p"] * 0.30, s["q"] * soft + b["q"] * 0.30
    s["a"], s["r"] = a, r
    return add_height(s, -0.0009 * flake - 0.0010 * blur(crack, 1.0), M)


@recipe
def gravel():
    s = scan("Gravel035", disp=True)
    a = grey(s["a"], 0.105, 0.35, sigma=140, k=1.15)
    deep = smooth(0.55, 0.12, s["ao"])
    a = a * (1 - 0.6 * deep)[..., None]
    wet = damp(91)
    y = luma(s["a"])
    r = 0.62 - 0.16 * norm01(y) + 0.22 * deep
    r = mix(r, 0.26 + 0.25 * deep, wet * 0.72)
    a = a * (1 - 0.25 * wet)[..., None]
    s["p"], s["q"] = s["p"] * 1.1, s["q"] * 1.1
    s["a"], s["r"] = a, r
    return s


# ------------------------------------------------------------------ metal
@recipe
def metal_painted():
    """Two coats of equipment paint over primer over steel. Neutral, so the vertex tint picks the colour."""
    M = 2.0
    n1 = spectral(101, 2.15, 6, 420)
    cl = smooth(0.2, 2.2, spectral(102, 2.4, 3, 24))  # chips come in clusters
    z = n1 + 1.1 * cl
    chip = smooth(2.08, 2.12, z)
    prim = smooth(1.86, 1.90, z)
    scr = scratches(103, 420, length=(0.01, 0.16), width=(0.8, 1.8)) * smooth(-0.9, 0.8, spectral(104, 2.0, 3, 20))
    prim = np.maximum(prim, smooth(0.2, 0.45, scr) * 0.85)
    chip = np.maximum(chip, smooth(0.62, 0.85, scr) * 0.9)
    fade = spectral(105, 2.0, 3, 90, ax=1.8, ay=0.5)
    fine = spectral(106, 0.8, 100, 1000)
    a = np.ones((S, S, 3), f32) * np.array([0.235, 0.242, 0.258], f32) * (1 + 0.045 * fade + 0.018 * fine)[..., None]
    a = mix(a, np.array([0.37, 0.368, 0.362], f32), prim * 0.8)
    steel = np.array([0.17, 0.172, 0.185], f32) * (1 + 0.25 * spectral(107, 1.4, 40, 700))[..., None]
    rust = np.array([0.098, 0.050, 0.030], f32) * (1 + 0.35 * spectral(108, 1.2, 40, 800))[..., None]
    rusty = smooth(-0.1, 1.1, spectral(109, 2.0, 5, 200))
    a = mix(a, mix(steel, rust, rusty), chip)
    halo = sat(blur(chip, 8) * 1.7 - chip) * rusty
    a = mix(a, a * np.array([0.60, 0.43, 0.33], f32), halo * 0.8)
    ys, xs = np.nonzero((chip * rusty)[::8, ::8] > 0.6)
    pick = rng(110).permutation(len(ys))[:400]
    run = drips(111, 54, length=(0.05, 0.30), width=(2.0, 6.0), top=[(xs[i] * 8 / S, ys[i] * 8 / S) for i in pick], wobble=0.6)
    dirt = drips(112, 40, length=(0.2, 0.8), width=(8, 40), wobble=0.5)
    grub = damp(116, hi=400)
    a = mix(a, a * np.array([0.56, 0.38, 0.28], f32), run * 0.8)
    a = a * (1 - 0.30 * dirt)[..., None] * (1 - 0.16 * grub)[..., None]
    peel = spectral(113, 1.2, 110, 420)  # orange peel of a sprayed coat
    chalk = damp(114)
    r = 0.24 + 0.26 * chalk + 0.03 * fade + 0.02 * fine
    r = mix(r, 0.55, prim)
    r = mix(r, mix(0.32, 0.82, rusty), chip)
    r = r + 0.20 * halo + 0.12 * dirt + 0.18 * run
    h = 0.000022 * peel - 0.00024 * blur(prim, 0.8) - 0.00034 * blur(chip, 0.8) + 0.00006 * chip * spectral(115, 1.0, 100, 900)
    h = h + 0.0011 * spectral(117, 3.0, 2, 9)  # sheet metal is never flat: slow swells bend the reflections
    s = flat_surface()
    s["a"], s["r"] = np.clip(a, 0.01, 0.6), r
    return add_height(s, h, M)


@recipe
def metal_brushed():
    M = 1.2
    line = spectral(121, 0.7, 2, 1000, ax=0.012, ay=1.0)
    line = unit(line + 0.6 * spectral(122, 0.9, 2, 1000, ax=0.03, ay=1.0))
    a = np.ones((S, S, 3), f32) * np.array([0.500, 0.520, 0.556], f32) * (1 + 0.045 * line)[..., None]
    wipe = norm01(scan("Metal055A")["r"], 2, 99)  # cloth marks
    film = smooth(-1.8, 2.2, spectral(124, 3.0, 3, 60, ax=0.55, ay=1.0))  # breath and grease: slow and faint, metal shows everything
    band = norm01(spectral(128, 1.8, 3, 200, ax=0.05, ay=1.0))
    scr = scratches(125, 110, length=(0.02, 0.18), width=(0.7, 1.4), angle=0.0, spread=0.5)
    r = 0.275 + 0.032 * line + 0.05 * film + 0.04 * wipe + 0.02 * band + 0.12 * scr
    a = a * (1 - 0.05 * film)[..., None] * (1 + 0.12 * scr)[..., None]
    s = flat_surface()
    s["a"], s["r"] = np.clip(a, 0, 0.75), r
    s["q"] = 0.030 * line
    s["p"] = 0.004 * spectral(126, 1.0, 20, 300)
    return add_height(s, 0.0004 * spectral(129, 3.0, 2, 8), M)


@recipe
def metal_plate():
    s = scan("DiamondPlate008C", disp=True)
    M = 1.2
    h = s["h"]
    lug = smooth(0.35, 0.8, blur(h, 1.5) - blur(h, 60) + 0.35)
    cav = smooth(0.15, 0.9, cavity(h, 9)) * (1 - lug)
    base = luma(grey(s["a"], 1.0, 0.0, sigma=160, k=1.3))
    a = np.ones((S, S, 3), f32) * np.array([0.215, 0.225, 0.245], f32) * (base * (1 + 0.05 * spectral(131, 1.2, 60, 900)))[..., None]
    worn = lug * smooth(-0.8, 0.9, spectral(132, 1.8, 4, 80))
    a = mix(a, np.array([0.50, 0.515, 0.54], f32), worn * 0.85)
    grime = sat(cav * 0.8 + 0.5 * smooth(0.2, 1.6, spectral(133, 1.9, 4, 160)) * (1 - lug))
    a = mix(a, np.array([0.050, 0.046, 0.045], f32), grime * 0.72)
    rust = smooth(0.9, 1.9, spectral(134, 1.7, 5, 300)) * (1 - worn)
    a = mix(a, np.array([0.12, 0.060, 0.035], f32) * (1 + 0.3 * spectral(135, 1.0, 80, 900))[..., None], rust * 0.7)
    wet = damp(136)
    r = 0.44 + 0.10 * (norm01(s["r"]) - 0.5)
    r = mix(r, 0.20, worn * 0.9)
    r = mix(r, 0.70, grime * 0.6)
    r = mix(r, 0.82, rust * 0.7)
    r = mix(r, r * 0.5, wet * 0.6 * (1 - lug))
    scr = scratches(137, 160, length=(0.02, 0.16), width=(0.8, 1.5))
    a = a * (1 + 0.5 * scr)[..., None]
    r = r - 0.08 * scr
    s["p"], s["q"] = s["p"] * 1.15, s["q"] * 1.15
    s["a"], s["r"] = np.clip(a, 0.01, 0.7), r
    return s


@recipe
def corrugated():
    s = scan("CorrugatedSteel005", disp=True)
    M = 1.6
    base = luma(grey(s["a"], 1.0, 0.0, sigma=160, k=1.2))
    _, cid, n = worley(141, 46, jitter=1.0, k=2)
    spang = blur(rng(142).normal(0, 1, n).clip(-2, 2).astype(f32)[cid], 1.0)  # zinc spangle
    a = np.ones((S, S, 3), f32) * np.array([0.345, 0.365, 0.395], f32) * (base * (1 + 0.045 * spang))[..., None]
    ridge = norm01(blur(s["h"], 4))
    bloom = damp(143, hi=400) * norm01(spectral(143, 1.6, 4, 400, ax=2.0, ay=0.35))
    a = mix(a, np.array([0.30, 0.31, 0.33], f32), bloom * 0.5)
    tops = [(x, y) for x in np.arange(0.05, 1, 0.1) for y in (0.15, 0.35, 0.55, 0.75, 0.95)]
    run = drips(144, 34, length=(0.08, 0.5), width=(2.5, 8), top=tops, wobble=0.25)
    rz = spectral(145, 1.75, 5, 400, ax=2.2, ay=0.5)
    rust = sat(run * 1.05 + 0.9 * smooth(1.55, 2.2, rz))
    a = mix(a, np.array([0.125, 0.066, 0.040], f32) * (1 + 0.35 * spectral(146, 1.1, 60, 900))[..., None], rust * 0.8)
    grime = drips(147, 90, length=(0.2, 0.9), width=(5, 20), wobble=0.2) * (1 - 0.6 * ridge)
    a = a * (1 - 0.5 * grime)[..., None] * (0.80 + 0.20 * ridge)[..., None]
    r = 0.33 + 0.03 * spang + 0.10 * (norm01(s["r"]) - 0.4)
    r = mix(r, 0.60, bloom * 0.6)
    r = mix(r, 0.80, rust * 0.8)
    r = r + 0.16 * grime
    r = r * (1 - 0.22 * damp(148))
    s["a"], s["r"] = np.clip(a, 0.01, 0.6), r
    return add_height(s, 0.0006 * spectral(149, 3.0, 2, 8), M)


@recipe
def brass():
    s = scan("Metal048C")
    M = 1.2
    line = spectral(151, 0.8, 2, 900, ax=0.02, ay=1.0)
    tarn = smooth(-1.6, 2.2, spectral(152, 2.5, 3, 300, ax=0.7, ay=1.0))
    pit = smooth(0.5, 0.9, norm01(s["r"], 1, 99.7))
    a = np.ones((S, S, 3), f32) * np.array([0.69, 0.462, 0.190], f32) * (1 + 0.03 * line)[..., None]
    a = mix(a, np.array([0.40, 0.235, 0.095], f32), tarn * 0.36)
    a = mix(a, np.array([0.13, 0.095, 0.060], f32), pit * 0.6)
    wipe = norm01(scan("Metal055A")["r"], 2, 99)
    r = 0.185 + 0.035 * line + 0.065 * tarn + 0.05 * wipe + 0.22 * pit
    scr = scratches(154, 140, length=(0.02, 0.14), width=(0.7, 1.3))
    r = r + 0.12 * scr
    s = flat_surface()
    s["a"], s["r"] = np.clip(a, 0, 0.75), r
    s["q"] = 0.016 * line
    return add_height(s, -0.00012 * blur(pit, 1.5) + 0.0004 * spectral(155, 3.0, 2, 8), M)


# ------------------------------------------------------------------ stone, timber, tile
@recipe
def marble_black():
    """Near-black stone: the scan's lace of hairlines, and a few long white bolts right across the slab."""
    s = scan("Marble016")
    y = flatten(luma(s["a"]), 200, 1.0)
    vein = np.power(norm01(y, 2, 99.9), 1.7)
    c1, h1 = veins(164, 1, -1, 0.16, 0.0016, 0.012)
    c2, h2 = veins(165, 2, 1, 0.20, 0.0008, 0.006)
    c3, h3 = veins(167, 1, 3, 0.22, 0.0005, 0.004, 1.4)
    rag = norm01(spectral(166, 1.3, 20, 700))
    bold = sat(c1 * (0.45 + 0.75 * rag) + 0.22 * h1 * rag * rag + 0.7 * c2 * (0.3 + 0.7 * rag) + 0.12 * h2 * rag + 0.45 * c3 * rag)
    cloud = spectral(161, 2.4, 3, 90)
    a = np.ones((S, S, 3), f32) * np.array([0.0115, 0.0125, 0.0155], f32) * (1 + 0.22 * cloud)[..., None]
    a = a + (vein * 0.30)[..., None] * np.array([0.97, 0.99, 1.04], f32)
    a = mix(a, np.array([0.58, 0.585, 0.60], f32), bold)
    prints = damp(162, 5, 300)
    wipe = norm01(scan("Metal055A")["r"], 2, 99)
    r = 0.060 + 0.07 * prints + 0.085 * wipe + 0.04 * vein
    scr = scratches(163, 120, length=(0.02, 0.14), width=(0.6, 1.1))
    r = r + 0.10 * scr
    s = flat_surface()
    s["a"], s["r"] = np.clip(a, 0.008, 0.7), r
    return s


@recipe
def marble_white():
    """White statuary with long smoky diagonals, a few with a dark core."""
    s = scan("Marble012")
    y = flatten(luma(s["a"]), 260, 1.0)
    grain = 1 - norm01(y, 0.3, 97)
    c1, h1 = veins(174, 1, 1, 0.17, 0.0030, 0.045, fade=0.35)
    c2, h2 = veins(175, 1, 2, 0.20, 0.0014, 0.020, fade=0.7)
    c3, h3 = veins(176, 3, 1, 0.24, 0.0006, 0.007, 1.4)
    rag = norm01(spectral(177, 1.6, 8, 600))
    smoke = sat(0.95 * h1 * (0.35 + 0.65 * rag) + 0.60 * h2 * rag + 0.25 * h3 * rag + 0.08 * damp(178, hi=300))
    core = sat(1.0 * c1 * (0.35 + 0.65 * rag) + 0.85 * c2 * (0.2 + 0.8 * rag) + 0.6 * c3 * rag)
    a = np.ones((S, S, 3), f32) * np.array([0.668, 0.672, 0.680], f32) * (1 + 0.012 * spectral(171, 1.6, 6, 300))[..., None]
    a = mix(a, np.array([0.27, 0.288, 0.325], f32), smoke * 0.85)
    a = mix(a, np.array([0.33, 0.345, 0.375], f32), np.power(grain, 1.7) * (0.25 + 0.5 * h1))
    a = mix(a, np.array([0.095, 0.102, 0.122], f32), core * 0.85)
    prints = damp(172, 5, 300)
    wipe = norm01(scan("Metal055A")["r"], 2, 99)
    r = 0.070 + 0.08 * prints + 0.09 * wipe + 0.04 * core
    scr = scratches(173, 120, length=(0.02, 0.14), width=(0.6, 1.1))
    r = r + 0.10 * scr
    s = flat_surface()
    s["a"], s["r"] = np.clip(a, 0.05, 0.74), r
    return s


@recipe
def wood_dark():
    """Lacquered boards, 0.16 m wide, staggered butt joints, lacquer worn through along the edges."""
    M = 1.6
    g = rng(181)
    rows = [(1.0, list(g.uniform(0.7, 1.3, g.integers(1, 3))), g.random()) for _ in range(10)]
    un = units(rows, M, 0.0022, 182, wobble=0.0004)
    w = scan("Wood067")
    o = scan("Wood051")
    (wa, wr, wp, wq, oa), fx, fy = sample_per_unit([w["a"], w["r"], w["p"], w["q"], o["a"]], un, 183)
    y = luma(flatten_mul(wa, 120, 0.9))
    y = y / y.mean()
    y2 = luma(oa)
    y2 = y2 / y2.mean()
    y = np.power(y, 0.9) * (0.55 + 0.45 * np.power(y2, 1.5))
    tone = per_unit(un, 184, kind="normal", hi=1.0)
    hue = per_unit(un, 185)
    base = np.stack([0.066 + 0.008 * hue, 0.040 + 0.002 * hue, 0.028 - 0.001 * hue], -1).astype(f32)
    a = base * (y * (1 + 0.20 * tone))[..., None]
    d = un["d"]
    wear = np.exp(-np.maximum(d, 0) / 0.007) * smooth(-0.6, 1.6, spectral(186, 1.8, 5, 300, ax=0.3, ay=1.0))
    rub = smooth(0.0, 2.6, spectral(187, 1.9, 3, 400, ax=0.25, ay=1.0))
    a = mix(a, a * 1.9 + 0.012, sat(wear + 0.5 * rub) * 0.6)
    joint = smooth(0.0006, -0.0006, d)
    a = mix(a, np.array([0.008, 0.007, 0.007], f32), joint)
    pore = norm01(wr)
    r = 0.17 + 0.12 * pore + 0.04 * per_unit(un, 188)
    r = r + 0.30 * sat(wear + 0.7 * rub)
    r = r + 0.12 * damp(189, 4)
    r = mix(r, 0.8, joint)
    scr = scratches(190, 110, length=(0.02, 0.2), width=(0.7, 1.4), angle=0.0, spread=0.6)
    r = r + 0.13 * scr
    a = a * (1 + 0.5 * scr)[..., None]
    h = 0.0011 * bevel(np.maximum(d, 0), 0.0028) - 0.0016 * joint + 0.00022 * per_unit(un, 191)
    s = {"a": np.clip(a, 0.006, 0.3), "r": r, "p": wp * fx * 0.40, "q": wq * fy * 0.40}
    add_height(s, blur(h, 0.9), M)
    s["q"] += per_unit(un, 192, kind="normal", hi=0.006) * (1 - joint)
    return s


@recipe
def tiles():
    """Hand-pressed glazed tiles, 100 mm. Every one a hair out of true; grease in the grout."""
    M = 1.2
    k = 12
    un = units([(1, [1] * k, 0.0)] * k, M, 0.0032, 201, wobble=0.00035)
    tone = per_unit(un, 203, kind="normal", hi=1.0)
    u, v, d = un["u"], un["v"], un["d"]
    edge = np.exp(-np.maximum(d, 0) / 0.0040)
    fine = spectral(204, 1.6, 8, 120)
    a = np.ones((S, S, 3), f32) * np.array([0.425, 0.445, 0.456], f32) * (1 + 0.075 * tone + 0.015 * fine - 0.14 * edge)[..., None]
    # crazing: one tile in six, fine and pale
    f, _, _ = worley(205, 96, jitter=1.0, k=2)
    old = per_unit(un, 206) > 0.66
    craze = smooth(0.0007, 0.0001, f[..., 1] - f[..., 0]) * old
    a = a * (1 - 0.20 * craze)[..., None]
    # knocked corners: a clean shell-shaped break down to the clay
    g = rng(207)
    pick = g.random(un["n"]) < 0.10
    cx = (g.choice([-1, 1], un["n"]) * 0.049).astype(f32)[un["id"]]
    cy = (g.choice([-1, 1], un["n"]) * 0.049).astype(f32)[un["id"]]
    rad = g.uniform(0.008, 0.024, un["n"]).astype(f32)[un["id"]]
    dist = np.hypot(u - cx, (v - cy) * 1.15) + 0.0014 * spectral(208, 2.0, 20, 260)
    chip = smooth(rad + 0.0004, rad - 0.0004, dist) * pick[un["id"]]
    clay = np.array([0.165, 0.138, 0.122], f32) * (1 + 0.16 * spectral(209, 1.0, 100, 900))[..., None]
    a = mix(a, clay, chip)
    grout_m = smooth(0.0006, -0.0006, d)
    grime = damp(210, hi=300)
    grout = mix(np.array([0.120, 0.120, 0.117], f32) * np.ones((S, S, 1), f32), np.array([0.030, 0.029, 0.027], f32), grime)
    a = mix(a, grout, grout_m)
    film = damp(211)
    run = drips(212, 40, length=(0.06, 0.4), width=(3, 12), top=[(i / 60, j / k) for i in range(60) for j in range(k)], wobble=0.5)
    dirt = sat(0.22 * film + 0.65 * run + 0.55 * edge * grime)
    a = mix(a, a * np.array([0.42, 0.40, 0.37], f32), dirt * 0.75)
    r = 0.075 + 0.025 * per_unit(un, 213) + 0.24 * film + 0.12 * run + 0.10 * edge
    r = mix(r, 0.85, sat(grout_m + chip * 0.9))
    r = r + 0.10 * craze
    depth = chip * (0.0006 + 0.0012 * sat((rad - dist) / np.maximum(rad, 1e-4)))
    h = 0.0013 * bevel(np.maximum(d, 0), 0.0045) - 0.0016 * grout_m - depth + 0.00004 * spectral(214, 2.2, 10, 90)
    h = h + grout_m * 0.0002 * spectral(215, 1.2, 80, 900)
    s = flat_surface()
    s["a"], s["r"] = np.clip(a, 0.02, 0.7), r
    add_height(s, blur(h, 0.9), M)
    s["p"] += per_unit(un, 216, kind="normal", hi=0.014) * (1 - grout_m)
    s["q"] += per_unit(un, 217, kind="normal", hi=0.014) * (1 - grout_m)
    return s


# ------------------------------------------------------------------ soft
@recipe
def velvet():
    """Velvet, nap running down. Even from a distance; close to, a few hand strokes where the pile was pushed the other way.
    Quiet on purpose: curtains and seats bring their own folds."""
    M = 1.4
    up = blur(scratches(227, 9, length=(0.10, 0.34), width=(26, 70), curve=0.9, angle=1.3, spread=0.5), 16)
    down = blur(scratches(228, 9, length=(0.10, 0.34), width=(26, 70), curve=0.9, angle=1.8, spread=0.5), 16)
    crush = spectral(222, 2.1, 3, 320, ax=1.4, ay=0.55)  # no favourite size, so no net shows
    lean = np.tanh(0.55 * crush + 1.1 * (up - down))
    pile = spectral(225, 0.4, 160, 1000, ax=1.6, ay=0.5)
    nap = spectral(226, 1.2, 30, 500, ax=1.8, ay=0.30)
    a = np.ones((S, S, 3), f32) * np.array([0.080, 0.080, 0.087], f32)
    a = a * np.exp(0.17 * lean + 0.12 * pile + 0.07 * nap)[..., None]
    r = 0.62 - 0.06 * lean + 0.04 * pile + 0.02 * nap
    s = flat_surface()
    s["a"], s["r"] = np.clip(a, 0.015, 0.4), r
    s["p"] = 0.06 * pile + 0.022 * nap
    s["q"] = 0.055 * lean + 0.05 * np.roll(pile, 5, 0)
    return s


@recipe
def carpet():
    """Cut pile with a tone-on-tone ring pattern: the Choir's circle, if you look."""
    M = 1.5
    c = scan("Carpet012", disp=True)
    y = luma(flatten_mul(c["a"], 60, 1.0))
    y = np.power(y / y.mean(), 0.75)
    yy, xx = np.mgrid[0:S, 0:S].astype(f32)
    jx, jy = 2.2 * spectral(231, 1.0, 60, 600), 2.2 * spectral(232, 1.0, 60, 600)
    cell = S / 5
    pat = np.zeros((S, S), f32)
    for ox, oy in ((0, 0), (0.5, 0.5)):
        dx = np.mod(xx + jx - ox * cell, cell) - cell / 2
        dy = np.mod(yy + jy - oy * cell, cell) - cell / 2
        rr = np.hypot(dx, dy) / cell
        for r0, wd in ((0.46, 0.022), (0.36, 0.05), (0.21, 0.018), (0.09, 0.07)):
            pat = np.maximum(pat, smooth(wd, wd * 0.6, np.abs(rr - r0)))
    a = np.ones((S, S, 3), f32) * np.array([0.062, 0.062, 0.070], f32) * y[..., None]
    a = a * (0.80 + 0.75 * pat)[..., None]
    worn = damp(233, beta=2.8)
    a = a * (1 + 0.14 * worn)[..., None]
    r = 0.93 - 0.05 * pat
    s = {"a": np.clip(a, 0.006, 0.4), "r": r, "p": c["p"] * 0.55, "q": c["q"] * 0.55}
    return add_height(s, 0.0016 * blur(pat, 4), M)


@recipe
def rubber():
    """Stud flooring: low discs, scuffed on top, dust and wet between. Matt black so LED tiles stay the brightest thing."""
    M = 1.0
    k = 20
    yy, xx = np.mgrid[0:S, 0:S].astype(f32)
    cell = S / k
    row = np.floor(yy / cell)
    col = np.floor((xx + (row % 2) * cell / 2) / cell) % k
    dx = np.mod(xx + (row % 2) * cell / 2, cell) - cell / 2
    dy = np.mod(yy, cell) - cell / 2
    rr = np.hypot(dx, dy) / cell * (M / k)  # metres from the stud's centre
    R = 0.0165
    stud = smooth(R + 0.0022, R - 0.0016, rr)
    top = smooth(R - 0.0008, R - 0.003, rr)
    each = rng(246).random(k * k).astype(f32)[(row * k + col).astype(int)]
    c = scan("Rubber004")
    fine = spectral(241, 0.9, 80, 1000)
    a = np.ones((S, S, 3), f32) * np.array([0.0215, 0.022, 0.0245], f32) * (1 + 0.06 * fine)[..., None]
    worn = damp(242, hi=300)
    rim = np.exp(-((rr - R + 0.0022) / 0.0016) ** 2)
    scuff = top * (0.35 * worn + 0.35 * each * each) + rim * 0.5 * worn
    a = a * (1 + 1.1 * scuff)[..., None]
    scr = scratches(243, 300, length=(0.01, 0.12), width=(0.8, 2.0), curve=0.8) * top
    a = a + (0.022 * scr)[..., None]
    dust = (1 - stud) * (0.25 + 0.75 * damp(244, hi=500))
    base = np.exp(-((rr - R - 0.0022) / 0.0018) ** 2)
    a = mix(a, np.array([0.048, 0.048, 0.051], f32), sat(dust * 0.42 + base * 0.30))
    r = 0.44 + 0.03 * fine
    r = r - 0.10 * top + 0.20 * scuff + 0.20 * dust + 0.08 * scr
    wet = damp(245) * (1 - stud)
    r = r - 0.30 * wet
    h = 0.0016 * stud - 0.0003 * top * (rr / R) ** 2
    s = {"a": np.clip(a, 0.01, 0.2), "r": r, "p": c["p"] * 0.30, "q": c["q"] * 0.30}
    return add_height(s, blur(h, 1.2), M, 0.9)


@recipe
def leather():
    """Black upholstery hide: tight grain, soft pulls and creases, a sheen where people have sat."""
    s = scan("Leather032")
    M = 0.6
    y = luma(grey(s["a"], 1.0, 0.0, sigma=60))
    crease = np.zeros((S, S), f32)
    for i, (kx, ky) in enumerate(((2, 1), (1, -3), (3, 2))):
        c, _ = veins(251 + 7 * i, kx, ky, 0.10, 0.0030, 0.01, 0.5)
        crease = np.maximum(crease, c * 0.8)
    a = np.ones((S, S, 3), f32) * np.array([0.044, 0.0425, 0.045], f32) * np.power(np.clip(y, 0.3, 3), 0.7)[..., None]
    worn = smooth(-1.6, 2.0, spectral(291, 3.6, 2, 40))
    a = a * (0.90 + 0.25 * worn)[..., None] * (1 - 0.28 * crease)[..., None]
    r = 0.44 + 0.12 * (norm01(s["r"]) - 0.5) - 0.13 * worn + 0.08 * crease
    s["a"], s["r"] = np.clip(a, 0.01, 0.3), r
    s["p"], s["q"] = s["p"] * 1.35, s["q"] * 1.35
    return add_height(s, -0.0008 * blur(crease, 3) + 0.0012 * spectral(293, 3.4, 2, 9), M)


def veins(seed, kx, ky, bend, core, halo, wiggle=1.0, fade=1.0):
    """Long wandering lines across a tile (kx, ky whole numbers so they wrap). Returns (core 0..1, soft halo 0..1).
    core and halo are half widths in tiles; the lines swell and fade along their length."""
    yy, xx = np.mgrid[0:S, 0:S].astype(f32) / S
    jx = 0.010 * wiggle * spectral(seed + 1, 2.7, 5, 400)
    jy = 0.010 * wiggle * spectral(seed + 2, 2.7, 5, 400)
    slow = spectral(seed, 5.0, 1, 7)
    t = kx * (xx + jx) + ky * (yy + jy) + bend * warp(slow, jx * S, jy * S)
    gx = np.roll(t, -1, 1) - np.roll(t, 1, 1)
    gy = np.roll(t, -1, 0) - np.roll(t, 1, 0)
    gx, gy = gx - np.round(gx), gy - np.round(gy)
    g = blur(np.hypot(gx, gy), 3) * S / 2
    g = np.maximum(g, 0.45 * np.hypot(kx, ky))
    d = np.abs(t - np.round(t)) / g
    sw = np.clip(0.8 + 0.6 * spectral(seed + 500, 2.4, 2, 40), 0.12, 2.4)
    fade = 1 - fade * (1 - smooth(-1.0, 0.9, spectral(seed + 900, 2.6, 2, 14)))  # fade: how much of its length a vein may lose
    return (np.exp(-(d / np.maximum(core * sw, 1e-5)) ** 2) * fade).astype(f32), (np.exp(-d / np.maximum(halo * sw, 1e-5)) * fade).astype(f32)


# ------------------------------------------------------------------ build
def build(name, raw=None, fast=False):
    t = time.time()
    s = RECIPES[name]()
    a, n = finish(s)
    assert np.isfinite(a).all() and np.isfinite(n).all(), f"{name}: not a number"
    qa, qn = QUALITY.get(f"{name}_a", 50), QUALITY.get(f"{name}_n", 56)
    a8, n8 = to8(srgb(np.clip(a, 0, 0.75)), 3), to8(n, 4)
    if raw:
        os.makedirs(raw, exist_ok=True)
        Image.fromarray(a8).save(f"{raw}/{name}_a.png")
        Image.fromarray(n8).save(f"{raw}/{name}_n.png")
    ka = kn = 0
    if not fast:
        ka = save_avif(f"{OUT}/{name}_a.avif", a8, qa)
        kn = save_avif(f"{OUT}/{name}_n.avif", n8, qn)
    y = luma(a)
    r = n[..., 2]
    print(f"{name:15s} albedo {y.mean():.3f} [{np.percentile(y, 1):.3f} {np.percentile(y, 99):.3f}]  rough {r.mean():.2f} "
          f"[{np.percentile(r, 2):.2f} {np.percentile(r, 98):.2f}]  {ka // 1024:4d} + {kn // 1024:4d} KB  {time.time() - t:.1f}s", flush=True)
    return ka + kn


def write_json():
    layers = []
    for k, (metal, metres, normal, wet, surf) in META.items():
        layers.append({"name": k, "albedo": f"{k}_a.avif", "nrm": f"{k}_n.avif", "metal": metal, "metres": metres, "normal": normal, "wetness": wet, "surface": surf})
    put(f"{OUT}/materials.json", ('{\n  "layers": [\n' + ",\n".join("    " + json.dumps(x) for x in layers) + "\n  ]\n}\n").encode())


if __name__ == "__main__":
    args = sys.argv[1:]
    raw = None
    if "--raw" in args:
        i = args.index("--raw")
        raw = args[i + 1]
        del args[i:i + 2]
    fast = "--fast" in args
    args = [x for x in args if x != "--fast"]
    os.makedirs(OUT, exist_ok=True)
    total = sum(build(n, raw, fast) for n in (args or META))
    write_json()
    size = sum(os.path.getsize(f"{OUT}/{k}_{c}.avif") for k in META for c in "an" if os.path.exists(f"{OUT}/{k}_{c}.avif"))
    print(f"built {total / 1e6:.2f} MB; all layers {size / 1e6:.2f} MB")
