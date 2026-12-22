"""Packs every drawn piece into the signage atlas.

  python3 -I blender/textures/atlas.py [--quality 72] [--only signs_row,...] [--repack]      (needs fetch_fonts.py once)

Writes public/assets/textures/signage.avif (2048 x 2048, RGB + alpha) and signage.json:
  {name: {u0, v0, u1, v1, kind, w, h}}   v = 0 at the TOP of the picture; w, h = natural size in metres.
Pieces keep their place from build to build (see pins); --repack starts afresh and breaks every level's UVs.
Gutters: cut-outs sit in clear space with their colour bled outwards, everything else has its edge pixels repeated, so
mipmaps and the screen glitch (which slides a few texels sideways) never pick up a neighbour.
"""
import hashlib
import importlib
import inspect
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import signlib as L  # noqa: E402
import texlib as T  # noqa: E402
from signreg import PIECES  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "../../public/assets/textures"))
CACHE = "/tmp/nh/tex/pieces"
N = 2048
MODULES = ("signs_row", "signs_paper", "signs_club", "signs_tower", "signs_grime")
# Soft or simple pictures need fewer texels than small print: share of the drawn size that goes into the atlas.
SCALE = {"mark_kurogane": 0.56, "floor_helipad": 0.857, "screen_stage": 0.875, "arrow_paint": 0.7, "crest_choir": 0.875, "lantern_lamp": 0.8, "lantern_wave": 0.8, "lantern_night": 0.8,
         "wordmark_kurogane": 0.875, "arrow_chevrons": 0.75, "stencil_nobills": 0.85, "stencil_keepclear": 0.85, "stencil_bay": 0.85, "graf_rust": 0.85, "graf_vesper": 0.9, "screen_pulse": 0.875,
         "grime_puddle": 0.7, "grime_drips": 0.7, "grime_stain": 0.7, "grime_soot": 0.5, "grime_run": 0.75, "grime_rust": 0.75, "grime_seam": 0.8, "grime_foot": 0.75, "grime_moss": 0.8, "grime_scuffs": 0.8,
         "grime_gum": 0.6, "grime_impact": 0.85, "grime_crack": 0.85, "sign_repair": 0.95, "sign_reception": 0.85, "sign_noodle_v": 0.9}
SCALE_REST = 0.92


def px(n):
    """Size of a piece in the atlas."""
    p = PIECES[n]
    if p["w"] == N:
        return p["w"], p["h"]
    k = SCALE.get(n, SCALE_REST)
    return int(round(p["w"] * k)), int(round(p["h"] * k))


def gut(p):
    if p["w"] == N:
        return 0, 4
    return (5 if p["alpha"] else 6 if p["kind"] in ("screen", "sign") else 4), 4


def render():
    """name -> RGBA float array at atlas size; pieces whose code has not changed come from the cache."""
    os.makedirs(CACHE, exist_ok=True)
    base = open(L.__file__).read() + open(os.path.join(HERE, "texlib.py")).read()
    for m in MODULES:
        importlib.import_module(m)
    src = {m: open(os.path.join(HERE, f"{m}.py")).read() for m in MODULES}
    shared = "".join(src.values())  # helpers count for every piece: take the pieces themselves out, keep the rest
    for p in PIECES.values():
        shared = shared.replace(inspect.getsource(p["fn"]), "")
    res = {}
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
    for n, p in PIECES.items():
        if only and p["fn"].__module__ not in only:
            continue
        layered = n in ("poster_wall", "poster_scraps", "sticker_sheet")
        key = hashlib.sha1((base + shared + (src["signs_paper"] if layered else inspect.getsource(p["fn"])) + repr((n, p["w"], p["h"], px(n)))).encode()).hexdigest()[:16]
        f = f"{CACHE}/{n}_{key}.npy"
        if not os.path.exists(f):
            r = p["fn"](p["w"], p["h"])
            r = L.shrink(r, size=px(n)) if r.shape[:2] != px(n)[::-1] else r
            for old in os.listdir(CACHE):
                if old.startswith(n + "_") and len(old) == len(n) + 21:
                    os.remove(f"{CACHE}/{old}")
            np.save(f, (np.clip(r, 0, 1) * 65535).astype(np.uint16))
            print("drew", n, flush=True)
        res[n] = np.load(f).astype(np.float32) / 65535
    return res


def pack(sizes, pinned=None):
    """MaxRects, best short side fit. sizes: [(name, (w, h))] -> {name: (x, y)} or None if they do not fit.
    pinned: {name: (x, y)} places that are taken already and stay as they are."""
    free = [(0, 0, N, N)]
    pos = {}
    pinned = pinned or {}
    for n, (w, h) in sorted(sizes, key=lambda s: s[0] not in pinned):
        best = (0, *pinned[n]) if n in pinned else None
        for fx, fy, fw, fh in [] if best else free:
            if w <= fw and h <= fh:
                s = (min(fw - w, fh - h), max(fw - w, fh - h), fy, fx)
                if best is None or s < best[0]:
                    best = (s, fx, fy)
        if best is None:
            return None, n
        x, y = best[1:]
        pos[n] = (x, y)
        nf = []
        for fx, fy, fw, fh in free:
            if x >= fx + fw or x + w <= fx or y >= fy + fh or y + h <= fy:
                nf.append((fx, fy, fw, fh))
                continue
            if x > fx:
                nf.append((fx, fy, x - fx, fh))
            if x + w < fx + fw:
                nf.append((x + w, fy, fx + fw - x - w, fh))
            if y > fy:
                nf.append((fx, fy, fw, y - fy))
            if y + h < fy + fh:
                nf.append((fx, y + h, fw, fy + fh - y - h))
        free = [a for i, a in enumerate(nf) if not any(j != i and a[0] >= b[0] and a[1] >= b[1] and a[0] + a[2] <= b[0] + b[2] and a[1] + a[3] <= b[1] + b[3] and (a != b or j < i) for j, b in enumerate(nf))]
    return pos, None


def pins(sizes):
    """Levels bake these UVs into their meshes, so a piece that has a place in signage.json keeps it, to the texel."""
    try:
        with open(f"{OUT}/signage.json") as f:
            old = json.load(f)
    except FileNotFoundError:
        return {}
    res = {}
    for n, r in old.items():
        assert n in PIECES, f"{n} is in signage.json but nobody draws it"
        gx, gy = gut(PIECES[n])
        assert (round((r["u1"] - r["u0"]) * N), round((r["v1"] - r["v0"]) * N)) == px(n), f"{n} may not change size"
        res[n] = (round(r["u0"] * N) - gx, round(r["v0"] * N) - gy)
    return res


def arrange(sizes):
    keys = [lambda s: (-max(s[1]), -min(s[1])), lambda s: (-s[1][0] * s[1][1],), lambda s: (-s[1][1], -s[1][0]), lambda s: (-(s[1][0] + s[1][1]),), lambda s: (-s[1][0], -s[1][1])]
    pinned = {} if "--repack" in sys.argv else pins(sizes)
    if pinned:
        pos, bad = pack(sorted(sizes.items(), key=lambda s: -max(s[1])), pinned)
        if not pos:
            raise SystemExit(f"no room left for {bad}")
        return pos
    first = [x for x in sizes.items() if x[1][0] >= N]
    rest = [x for x in sizes.items() if x[1][0] < N]
    for k in keys:
        pos, bad = pack(first + sorted(rest, key=k))
        if pos:
            return pos
    g = np.random.default_rng(7)
    for t in range(400):
        j = {n: g.uniform(0.78, 1.22) for n, _ in rest}
        pos, bad = pack(first + sorted(rest, key=lambda s: -max(s[1]) * j[s[0]]))
        if pos:
            return pos
    raise SystemExit(f"does not fit (stuck at {bad}); area {sum(w * h for w, h in sizes.values()) / N / N:.3f}")


def bleed(rgb, a):
    """Spread the colour of covered texels into clear ones, near first."""
    out, w = rgb * (a > 0.02)[..., None], (a > 0.02).astype(np.float32)
    acc, done = out.copy(), w.copy()
    for s in (0.8, 1.6, 3.2, 6.4, 12.8):
        c, k = L.blur(out, s), L.blur(w, s)
        m = (done < 0.5) & (k > 1e-3)
        acc[m] = c[m] / k[m][..., None]
        done[m] = 1
    return acc


def main():
    q = int(sys.argv[sys.argv.index("--quality") + 1]) if "--quality" in sys.argv else 72
    art = render()
    if "--only" in sys.argv:  # just fill the cache
        return
    sizes = {n: (px(n)[0] + 2 * gut(p)[0], px(n)[1] + 2 * gut(p)[1]) for n, p in PIECES.items()}
    print(f"{len(sizes)} pieces, area {sum(w * h for w, h in sizes.values()) / N / N:.3f}")
    pos = arrange(sizes)
    img = np.zeros((N, N, 4), np.float32)
    img[..., :3] = 0.03
    table = {}
    for n, p in PIECES.items():
        gx, gy = gut(p)
        x, y = pos[n]
        r = art[n]
        if p["alpha"] and p["kind"] != "sign":
            r = np.concatenate([bleed(r[..., :3], r[..., 3]), r[..., 3:]], -1)
        if p["wrap"]:
            r = np.pad(r, ((0, 0), (gx, gx), (0, 0)), mode="wrap") if gx else r
            r = np.pad(r, ((gy, gy), (0, 0), (0, 0)), mode="edge")
        else:
            r = np.pad(r, ((gy, gy), (gx, gx), (0, 0)), mode="edge")
        if p["alpha"] and not p["wrap"]:
            m = np.zeros(r.shape[:2], np.float32)
            m[gy:-gy, gx:-gx] = 1
            r[..., 3] *= m
        img[y:y + r.shape[0], x:x + r.shape[1]] = r
        table[n] = {"u0": round((x + gx) / N, 6), "v0": round((y + gy) / N, 6), "u1": round((x + gx + px(n)[0]) / N, 6), "v1": round((y + gy + px(n)[1]) / N, 6), "kind": p["kind"], "w": round(p["mw"], 3), "h": round(p["mh"], 3)}
    a8 = np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8)
    im = Image.fromarray(a8)
    im.save("/tmp/nh/tex/signage.png")
    T.save_avif(f"{OUT}/signage.avif", im, q, 5)
    T.put(f"{OUT}/signage.json", ("{\n" + ",\n".join(f"  {json.dumps(k)}: {json.dumps(v)}" for k, v in sorted(table.items())) + "\n}\n").encode())
    print(f"signage.avif {os.path.getsize(OUT + '/signage.avif') / 1024:.0f} KB at q{q}, {len(table)} names")


if __name__ == "__main__":
    main()
