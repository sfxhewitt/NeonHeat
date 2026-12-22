"""One-off previews: python3 -m nhf.quick out.png id:pose[:kit[:yaw]] ... [--clay] [--cam ex,ey,ez,tx,ty,tz,fov] [--size WxH] [--lights neon] [--spp 4]
Each figure gets its own cell; --one puts them side by side in a single picture. Uses the last painted textures in /tmp/nh/foes/out when present."""
import importlib, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
from nhf import rig, view
import build as Bd


def shipped(id, d='/tmp/nh/foes/out'):
    """A stand-in Model made from exported files, so nothing has to be rebuilt."""
    import json
    from nhf.model import Model
    d = d if os.path.exists(f'{d}/{id}.glb') else rig.CHARS; g = rig.Glb(f'{d}/{id}.glb'); m = Model(id); m.extra = json.load(open(f'{d}/{id}.json')).get('extraBones', []) if os.path.exists(f'{d}/{id}.json') else []; m.P, m.N, m.UV, m.J4, m.W4, m.F, m.K = g.P, g.N, g.U, g.J, g.W, g.F, g.K
    class P: pass
    m.parts = []
    for k in range(5): p = P(); p.kit = k; m.parts.append(p)
    m.FP = g.K[g.F[:, 0]].astype(int); m.img = tuple(np.asarray(Image.open(rig.tex_file(d, id, k)).convert('RGB')) for k in ('albedo', 'nrm', 'mask')); return m


def main():
    av = sys.argv[1:]; opt = lambda k, x: av[av.index(k) + 1] if k in av else x; vals = {av[i + 1] for i, a in enumerate(av[:-1]) if a in ('--cam', '--size', '--lights', '--spp', '--amt', '--dir', '--gap')}; a = [x for x in av if x[:2] != '--' and x not in vals]; W, H = map(int, opt('--size', '460x620').split('x')); L = opt('--lights', 'neon'); c = opt('--cam', ''); ims = []; cache = {}; sc = None
    for i, q in enumerate(a[1:]):
        q = q.split(':'); id = q[0]; pose = q[1] if len(q) > 1 and q[1] else Bd.POSE[id]; kit = int(q[2]) if len(q) > 2 and q[2] else 1; yaw = float(q[3]) if len(q) > 3 else 0
        if id not in cache:
            if '--clay' in av: cache[id] = importlib.import_module(id).build().finish(pack=False, verbose=False)
            else: cache[id] = shipped(id, opt('--dir', '/tmp/nh/foes/out'))
        fr = 0
        if '#' in pose: pose, fr = pose.split('#')
        if '--one' in av: sc = sc or view.Scene(); gap = float(opt('--gap', '1.25')); cache[id].put(sc, pose, int(fr), kit, Bd.GLOW[id], float(opt('--amt', '6')), ((i - (len(a) - 2) / 2) * gap, 1.5 if id == 'drone' else 0, 0), yaw, '--clay' in av); continue
        s = view.Scene(); cache[id].put(s, pose, int(fr), kit, Bd.GLOW[id], float(opt('--amt', '6')), (0, 0, 0), yaw, '--clay' in av); d = dict(dict(fov=21, d=5.4, y=.98, eye=1.45), **Bd.CAM.get(id, {}))
        if id != 'drone': s.floor()
        v = list(map(float, c.split(','))) if c else [d['d'] * np.sin(.5), d['eye'], d['d'] * np.cos(.5), 0, d['y'], 0, d['fov']]; ims.append(s.render(view.camera(v[:3], v[3:6], v[6]), W, H, int(opt('--spp', '4')), L))
    if sc: sc.floor(); v = list(map(float, c.split(','))) if c else [0, 1.4, 9, 0, 1.0, 0, 16]; ims = [sc.render(view.camera(v[:3], v[3:6], v[6]), W, H, int(opt('--spp', '4')), L)]
    view.sheet(ims, min(len(ims), 6), a[0])


if __name__ == '__main__': main()
