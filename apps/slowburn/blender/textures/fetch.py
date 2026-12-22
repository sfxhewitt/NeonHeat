"""Downloads the CC0 scans the recipes start from (2K JPG) into /tmp/nh/tex/src/<id>/, one folder each.

  python3 -I blender/textures/fetch.py [ids...]        (ph:<id> = Poly Haven, otherwise ambientCG)
"""
import json
import os
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

SRC = os.environ.get("NH_TEX_SRC", "/tmp/nh/tex/src")
KEEP = ("Color", "NormalGL", "Roughness", "Displacement", "AmbientOcclusion", "Metalness")
PH = {"Diffuse": "Color", "nor_gl": "NormalGL", "Rough": "Roughness", "Displacement": "Displacement", "AO": "AmbientOcclusion"}
# what materials.py uses
USED = [
    "Asphalt026C", "Asphalt031", "Carpet012", "Concrete017", "Concrete030", "CorrugatedSteel005", "DiamondPlate008C", "Granite002A",
    "Gravel035", "Leather032", "Marble012", "Marble016", "Metal048C", "Metal055A", "PaintedPlaster015", "Plaster004",
    "Rubber004", "Wood051", "Wood067", "ph:brick_wall_10", "ph:large_floor_tiles_02",
]


def curl(url, out):
    r = subprocess.run(["curl", "-sS", "-L", "-m", "300", "-o", out, "-w", "%{http_code} %{size_download}", url], capture_output=True, text=True)
    return r.stdout + r.stderr


def ambient(i):
    d = f"{SRC}/{i}"
    if os.path.isdir(d) and len(os.listdir(d)) >= 3:
        return i, "cached"
    os.makedirs(d, exist_ok=True)
    z = f"{d}.zip"
    s = curl(f"https://ambientcg.com/get?file={i}_2K-JPG.zip", z)
    with zipfile.ZipFile(z) as f:
        for n in f.namelist():
            for k in KEEP:
                if os.path.basename(n).endswith(f"_{k}.jpg"):
                    with f.open(n) as a, open(f"{d}/{k}.jpg", "wb") as b:
                        b.write(a.read())
    os.remove(z)
    return i, s


def poly(i):
    d = f"{SRC}/{i}"
    if os.path.isdir(d) and len(os.listdir(d)) >= 3:
        return i, "cached"
    os.makedirs(d, exist_ok=True)
    curl(f"https://api.polyhaven.com/files/{i}", f"{d}/files.json")
    with open(f"{d}/files.json") as fh:
        f = json.load(fh)
    got = []
    for k, v in PH.items():
        if k in f:
            r = f[k].get("2k") or f[k]["1k"]
            curl((r.get("jpg") or r["png"])["url"], f"{d}/{v}.jpg")
            got.append(v)
    return i, ",".join(got)


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as ex:
        for i, s in ex.map(lambda x: poly(x[3:]) if x.startswith("ph:") else ambient(x), sys.argv[1:] or USED):
            print(i, s, flush=True)
