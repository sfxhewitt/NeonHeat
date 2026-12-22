"""Gets the OFL fonts the signage is set in (npm @fontsource, latin subsets) and turns them into TTF in /tmp/nh/tex/fonts.

  python3 -I blender/textures/fetch_fonts.py        (needs npm, fonttools, brotli)
"""
import glob
import json
import os
import subprocess
import tarfile

from fontTools.ttLib import TTFont

OUT = "/tmp/nh/tex/fonts"
NPM = "/tmp/nh/tex/npm"
HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.normpath(os.path.join(HERE, "../../../../packages/ui/src/fonts"))
WANT = {
    "big-shoulders-display": (500, 700, 900), "anton": (400,), "archivo-black": (400,), "monoton": (400,), "tilt-neon": (400,), "mr-dafoe": (400,),
    "bungee": (400,), "bungee-inline": (400,), "bodoni-moda": (500, 800), "grenze-gotisch": (500, 700, 900), "dela-gothic-one": (400,), "caveat-brush": (400,),
    "gochi-hand": (400,), "ibm-plex-mono": (400, 600), "ibm-plex-sans-condensed": (400, 600, 700), "syne": (600, 800), "unbounded": (500, 800), "climate-crisis": (400,),
    "silkscreen": (400, 700), "jersey-10": (400,), "barlow-condensed": (500, 600, 700, 900), "limelight": (400,), "shrikhand": (400,), "sedgwick-ave-display": (400,),
    "knewave": (400,), "league-gothic": (400,), "saira-stencil-one": (400,), "rubik-mono-one": (400,), "stardos-stencil": (700,), "poiret-one": (400,), "staatliches": (400,),
}

os.makedirs(OUT, exist_ok=True)
os.makedirs(NPM, exist_ok=True)
rows = []
for name, weights in WANT.items():
    if not glob.glob(f"{NPM}/fontsource-{name}-*.tgz"):
        subprocess.run(["npm", "pack", f"@fontsource/{name}", "--silent"], cwd=NPM, check=True, stdout=subprocess.DEVNULL)
    tgz = glob.glob(f"{NPM}/fontsource-{name}-*.tgz")[0]
    with tarfile.open(tgz) as t:
        meta = json.load(t.extractfile("package/package.json"))
        lic = meta.get("license")
        assert lic == "OFL-1.1", (name, lic)
        text = t.extractfile("package/LICENSE").read().decode("utf8", "replace").strip().splitlines()
        for w in weights:
            src = f"package/files/{name}-latin-{w}-normal.woff2"
            tmp = f"{OUT}/{name}-{w}.woff2"
            with open(tmp, "wb") as f:
                f.write(t.extractfile(src).read())
            ft = TTFont(tmp)
            ft.flavor = None
            ft.save(f"{OUT}/{name}-{w}.ttf")
            os.remove(tmp)
    rows.append({"name": name, "weights": weights, "version": meta["version"], "licence": lic, "copyright": next((x.strip() for x in text if "opyright" in x), "")})
for w in ("500-normal", "600-normal", "700-normal", "700-italic"):
    ft = TTFont(f"{UI}/chakra-petch-latin-{w}.woff2")
    ft.flavor = None
    ft.save(f"{OUT}/chakra-petch-{w.replace('-normal', '')}.ttf")
with open(f"{OUT}/fonts.json", "w") as f:
    json.dump(rows, f, indent=1)
print(len(rows), "families")
for r in rows:
    print(r["name"], r["version"], r["licence"], "|", r["copyright"][:110])
