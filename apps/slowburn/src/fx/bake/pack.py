"""Packs the baked arrays into the images src/fx/textures.ts loads. Lossy, so every image carries related channels.

  flip_look.avif  2048: light slope x, slope y, average      (books: blast, puff / jet, wisp)
  flip_mass.avif  2048: alpha (grey)
  flip_heat.avif  1024: heat, front-to-back slope
  flip_flow.avif  1024: motion to the next frame
  marks_relief.avif, marks_cover.avif  1024: decals
usage: python3 pack.py <dir with npz> <out dir>
"""
import json, os, sys
import numpy as np
from PIL import Image

src, out = sys.argv[1], sys.argv[2]
BOOKS = ['blast', 'puff', 'jet', 'wisp']
half = lambda a: a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2, -1).mean((1, 3))
u8 = lambda a: np.clip(np.round(a * 255), 0, 255).astype(np.uint8)
look = np.zeros((2048, 2048, 3)); mass = np.zeros((2048, 2048, 3)); flow = np.zeros((1024, 1024, 3)); heat = np.zeros((1024, 1024, 3))
look[..., :2] = 0.5; flow[..., :2] = 0.5; heat[..., 1] = 0.5
meta = []
for i, k in enumerate(BOOKS):
    path = os.path.join(src, k + '.npz')
    if not os.path.exists(path): meta.append(None); continue
    z = np.load(path); m = json.load(open(path.replace('.npz', '.json')))
    y, x = (i // 2) * 1024, (i % 2) * 1024
    look[y:y + 1024, x:x + 1024] = z['look'] / 65535; mass[y:y + 1024, x:x + 1024] = z['mass'] / 65535
    y //= 2; x //= 2
    flow[y:y + 512, x:x + 512] = half(z['flow'] / 65535)
    h = half(z['mass'] / 65535); heat[y:y + 512, x:x + 512, 0] = h[..., 1]; heat[y:y + 512, x:x + 512, 1] = h[..., 2]
    # zoom(f) = 1 - a * exp(-f / b), relative to the last frame
    zf = np.array(m['zoom']) / m['zoom'][-1]; f = np.arange(len(zf)); best = (9e9, 0, 1)
    for b in np.linspace(2, 40, 191):
        e = np.exp(-f / b); a = ((1 - zf) * e).sum() / (e * e).sum(); err = ((1 - a * e - zf)**2).sum()
        if err < best[0]: best = (err, a, b)
    meta.append(dict(book=k, ease=m['ease'], seconds=m['seconds'], a=round(float(best[1]), 4), b=round(float(best[2]), 2)))
os.makedirs(out, exist_ok=True)
def save(name, a, q, grey=False):
    im = Image.fromarray(u8(a[..., 0]) if grey else u8(a))
    p = os.path.join(out, name)
    im.save(p, quality=q, subsampling='4:4:4', speed=2) if not grey else im.save(p, quality=q, speed=2)
    back = np.asarray(Image.open(p).convert('RGB')).astype(float) / 255
    ref = np.repeat(a[..., :1], 3, 2) if grey else a
    print(f'{name:20s} {os.path.getsize(p) / 1024:7.0f} KB  rms {np.sqrt(((back - ref)**2).mean((0, 1))).round(4)}')
save('flip_look.avif', look, 62); save('flip_mass.avif', mass[..., :1], 66, True)
save('flip_heat.avif', heat, 66); save('flip_flow.avif', flow, 72)
m = np.load(os.path.join(src, 'marks.npz'))['a'] / 65535
save('marks_relief.avif', np.stack([m[0], m[1], m[2]], -1), 72); save('marks_cover.avif', np.stack([m[3], m[4], m[5]], -1), 70)
json.dump(meta, open(os.path.join(out, 'flip.json'), 'w'), indent=1); print(meta)
