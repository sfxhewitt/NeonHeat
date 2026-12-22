"""Picks the AVIF quality of every layer so that all forty files look equally good inside a byte budget, then writes them.

  tools/heavy.sh cpu python3 -I blender/textures/encode.py RAWDIR [--budget 5.0] [--only a,b] [--fast]

RAWDIR holds the lossless PNGs of materials.py --raw. Error is judged against each picture's own fine detail: noise hides
loss, so gravel may lose more than marble. The choice is kept in quality.json, which materials.py reads.
--fast keeps the last choice and only writes the files.
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from materials import META, OUT, write_json  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
QJ = f"{HERE}/quality.json"
GRID = {"a": (22, 32, 42, 52, 64), "n": (26, 36, 46, 56, 68)}
FLOOR = {"a": np.array([1.6, 1.4, 1.8]), "n": np.array([1.1, 1.1, 2.0])}
K = {"a": 0.32, "n": 0.50}


def enc(im, q, speed):
    b = io.BytesIO()
    im.save(b, "AVIF", quality=int(q), subsampling="4:4:4", speed=speed, range="full", max_threads=2)
    return b.getvalue()


def main():
    args = sys.argv[1:]
    budget = float(args.pop(args.index("--budget") + 1)) if "--budget" in args else 5.0
    only = args.pop(args.index("--only") + 1).split(",") if "--only" in args else list(META)
    raw = [a for a in args if not a.startswith("--")][0]
    chosen = json.load(open(QJ)) if os.path.exists(QJ) else {}
    if "--fast" in args:
        total = 0
        for n in only:
            for c in "an":
                d = enc(Image.open(f"{raw}/{n}_{c}.png").convert("RGB"), chosen.get(f"{n}_{c}", 50), 6)
                with open(f"{OUT}/{n}_{c}.avif", "wb") as f:
                    f.write(d)
                total += len(d)
        write_json()
        print(f"{total / 1e6:.2f} MB")
        return
    tab = {}
    for n in only:
        for c in "an":
            im = Image.open(f"{raw}/{n}_{c}.png").convert("RGB")
            a = np.asarray(im).astype(np.float32)
            low = np.asarray(im.resize((256, 256), Image.BOX).resize(im.size, Image.BICUBIC)).astype(np.float32)
            tol = FLOOR[c] + K[c] * (a - low).std(axis=(0, 1))
            row = []
            for q in GRID[c]:
                d = enc(im, q, 7)
                b = np.asarray(Image.open(io.BytesIO(d)).convert("RGB")).astype(np.float32)
                e = np.sqrt(((a - b) ** 2).mean(axis=(0, 1))) / tol
                row.append((q, len(d), float(np.sqrt((e ** 2).mean()))))
            tab[f"{n}_{c}"] = row
            print(f"{n}_{c}", " ".join(f"q{q}:{s // 1024}K/{e:.2f}" for q, s, e in row), flush=True)

    def pick(row, e):
        q, s, er = (np.array(x, float) for x in zip(*row))
        qq = np.interp(-e, -er, q)
        return qq, np.exp(np.interp(qq, q, np.log(s)))
    lo, hi = 0.2, 3.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if sum(pick(r, mid)[1] for r in tab.values()) > budget * 1e6 * len(only) / len(META):
            lo = mid
        else:
            hi = mid
    print(f"error level {hi:.3f}")
    total = 0
    for k, r in tab.items():
        q = int(round(pick(r, hi)[0]))
        chosen[k] = q
        d = enc(Image.open(f"{raw}/{k}.png").convert("RGB"), q, 3)
        with open(f"{OUT}/{k}.avif", "wb") as f:
            f.write(d)
        total += len(d)
        print(f"{k:18s} q{q} {len(d) / 1024:.0f} KB", flush=True)
    with open(QJ, "w") as f:
        f.write(json.dumps(chosen, indent=1) + "\n")
    write_json()
    print(f"total {total / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
