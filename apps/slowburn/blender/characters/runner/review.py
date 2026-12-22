"""Pictures of the finished Runner, from the exported files only.

    python3 blender/characters/runner/review.py <sheet> [--dir /tmp/nh/runner/out] [--spp 32] [--size 480x640]
sheets: turn, close, poses, phone, hero, all in poses dumped from the game's animator (run poses.mts first). Rendered by common/softview.py (a second a frame); --cycles for path tracing."""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
import json                                                                    # noqa: E402

import numpy as np                                                            # noqa: E402

from common import glb                                                        # noqa: E402
from common.rig import APP, Rig, qaxis, qrot                                    # noqa: E402

OUT = '/tmp/nh/runner/review'


class Runner:
    def __init__(self, folder, name='runner'):
        self.m = glb.read_glb(f'{folder}/{name}.glb')
        side = json.load(open(f'{folder}/{name}.json'))
        r = Rig.load()
        names, par, head = r.names[:], r.parent[:], [h for h in r.head]
        for b in side['extraBones']:
            names.append(b['name']); par.append(names.index(b['parent'])); head.append(b['head'])
        self.rig = Rig(names, par, np.array(head), r.tips, side['chains'])
        assert self.m['joints'] == names
        self.W = glb.dense_weights(self.m['J'], self.m['W'], len(names))
        self.folder, self.name = folder, name

    def pose(self, local=None, coat=None):
        """local = (hips, quats) of the core bones; coat = kwargs for `stream` or None (hang with the hips)."""
        wp, wq = self.rig.fk(*(local or self.rig.rest()))
        if coat is not None:
            wp, wq = stream(self.rig, wp, wq, **coat)
        self.wp, self.wq = wp, wq
        return self

    def posed(self):
        m = self.m
        T = self.rig.skin_dirs(m['T'][:, :3], self.W, self.wp, self.wq)
        return self.rig.skin(m['P'], self.W, self.wp, self.wq), self.rig.skin_dirs(m['N'], self.W, self.wp, self.wq), np.c_[T, m['T'][:, 3]]

    def show(self, mat, offset=(0, 0, 0), yaw=0.0):
        from common import preview as pv
        m = self.m
        P = self.rig.skin(m['P'], self.W, self.wp, self.wq)
        N = self.rig.skin_dirs(m['N'], self.W, self.wp, self.wq)
        q = qaxis((0, 1, 0), yaw)
        self.P = qrot(q, P) + np.asarray(offset, float)
        uv = np.c_[m['UV'][:, 0], 1 - m['UV'][:, 1]]
        return pv.add('runner', self.P, m['I'], qrot(q, N), uv, [mat])


def material(d, name='runner', glow=5.0):
    from common import preview as pv
    ext = lambda n: next(p for p in (f'{d}/{name}_{n}.png', f'{d}/{name}_{n}.avif') if os.path.exists(p))
    paths = []
    for n in ('albedo', 'nrm', 'mask'):
        p = ext(n)
        if p.endswith('.avif'):
            from PIL import Image
            q = f'/tmp/nh/runner/review/_{name}_{n}.png'
            os.makedirs(os.path.dirname(q), exist_ok=True)
            Image.open(p).convert('RGB').save(q, compress_level=1)
            p = q
        paths.append(p)
    return pv.pbr(name, *paths, glow_strength=glow)


POSES = '/tmp/nh/runner/pose/poses.json'     # written by poses.mts: the game's own animator and coat solver


def guns(R, sockets=None):
    """Plain stand-in pistols: at the animator's weapon sockets when the pose has them, else as content/anim.json says."""
    from common import mesh as M
    from common.part import chamfer_box
    g = json.load(open(APP + '/content/anim.json'))['grip']
    out = []
    for k, s in enumerate('lr'):
        if sockets:
            x = np.array(sockets[k])
            o, q = x[:3], x[3:]
            place = lambda V: qrot(q, V) + o
        else:
            i = R.rig.index['hand_' + s]
            o, b, u = (np.array(g[s][n], float) for n in ('pos', 'barrel', 'up'))
            place = lambda V: qrot(R.wq[i], o - R.rig.head[i] * 0 + np.outer(V[:, 2], b) + np.outer(V[:, 1], u) + np.outer(V[:, 0], np.cross(u, b))) + R.wp[i]
        for half, c in (((.0135, .049, .0225), (0, -.005, -.001)), ((.0135, .016, .095), (0, .060, .045)), ((.0040, .002, .020), (0, .026, .040))):
            V, F = chamfer_box(half, .003)
            if half[1] > .03:
                V[:, 2] += V[:, 1] * .25
            out.append((place(V + np.array(c)), M.tris(F), (.05, .05, .06), .3))
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument('sheet')
    a.add_argument('--dir', default='/tmp/nh/runner/out')
    a.add_argument('--spp', type=int, default=24)
    a.add_argument('--size', default='')
    a.add_argument('--only', type=int, nargs='*')
    a.add_argument('--grey', action='store_true')
    a.add_argument('--cycles', action='store_true')
    a.add_argument('--out', default='')
    o = a.parse_args()
    os.makedirs(OUT, exist_ok=True)
    R = Runner(o.dir)
    size = tuple(map(int, o.size.split('x'))) if o.size else None
    shots, cols = [], 4
    look = 'grey' if o.grey else 'neon'
    G = json.load(open(POSES))
    game = lambda n, **k: dict(game=n, **k)
    if o.sheet == 'turn':
        size = size or (360, 560)
        shots = [game('idle', ang=180 + 45 * k, tgt=(0, .95, 0), dist=4.2, h=1.35, fov=28) for k in range(8)]
    elif o.sheet == 'close':
        size, cols = size or (600, 480), 3
        for n, ang, t, d, h, f, gun in (('idle', 197, (0, 1.68, 0), 1.25, .20, 26, 0), ('idle', 180, (0, 1.30, -.12), 1.65, .15, 26, 0), ('idle', 212, (.02, 1.04, -.1), 1.35, .20, 26, 0),
                                        ('idle', 14, (0, 1.64, .05), 1.35, .02, 26, 0), ('idle', 330, (-.03, 1.22, .05), 1.7, .1, 26, 0), ('ready', 150, (.05, 1.42, .52), 1.1, .30, 26, 1),
                                        ('run1', 200, (0, .35, 0), 1.9, .3, 26, 0), ('idle', 45, (0, .22, .05), 1.4, .30, 26, 0), ('idle', 148, (.0, .72, -.1), 1.7, .1, 26, 0)):
            shots.append(game(n, ang=ang, tgt=t, dist=d, h=t[1] + h, fov=f, gun=gun))
    elif o.sheet == 'poses':
        size = size or (460, 400)
        for n, ang in (('run0', 205), ('run2', 160), ('sprint0', 200), ('strafeL', 190), ('back', 185), ('crouch', 205), ('aimup', 200), ('flinch', 200),
                       ('diveF1', 215), ('diveR0', 180), ('diveR1', 170), ('diveL1', 195), ('diveB1', 200), ('land1', 190), ('roll', 215), ('slide', 215)):
            shots.append(game(n, ang=ang, tgt='hips', dist=3.3, h=None, fov=40, gun=1))
    elif o.sheet == 'phone':
        size, cols = size or (478, 220), 4
        for n, ang in (('ready', 186), ('run0', 186), ('run2', 190), ('strafeL', 184), ('diveR0', 184), ('diveR1', 180), ('diveL1', 188), ('diveF1', 190)):
            shots.append(game(n, ang=ang, tgt='hips', dist=3.3, h=None, fov=45, gun=1))
    elif o.sheet == 'hero':
        size, cols = size or (956, 440), 1
        shots = [game('diveR1', ang=168, tgt='hips', dist=2.0, h=None, fov=46, gun=1), game('ready', ang=194, tgt=(.18, 1.25, 0), dist=1.9, h=1.65, fov=46, gun=1)]
    fs = []
    if not o.cycles:
        from common.softview import Soft
        from PIL import Image
        view = Soft(f'{o.dir}/runner')
    for i, s in enumerate(shots):
        if o.only and i not in o.only:
            continue
        g = G[s['game']]
        R.wp, R.wq = np.array(g['p']).reshape(-1, 3), np.array(g['q']).reshape(-1, 4)
        t = s['tgt']
        if isinstance(t, str):
            t = R.wp[0] + np.array([0, .12, 0])
        e = orbit(s['ang'], s['dist'], (t[1] + .55) if s['h'] is None else s['h'], t)
        fn = f'{OUT}/{o.sheet}_{i:02d}.png'
        gun = guns(R, g['guns']) if s.get('gun') else []
        if o.cycles:
            from common import preview as pv
            pv.reset()
            R.show(material(o.dir))
            mat = pv.pbr('gun', base=(.05, .05, .06), rough=.3) if gun else None
            for V, F, _, _ in gun:
                pv.add('gun', V, F, mats=[mat], smooth=False)
            pv.stage(look, turn=s['ang'] - 180, centre=(t[0], 1.0, t[2]))
            pv.beauty(fn, e, t, size=size, spp=o.spp, fov=s['fov'], exposure=.35 if look == 'neon' else 0)
        else:
            im = view.shot(*R.posed(), e, t, fov=s['fov'], size=size, look=look, turn=s['ang'] - 180, extra=gun, exposure=1.25 if look == 'neon' else 1.0)
            Image.fromarray(im).save(fn)
        fs.append(fn)
    out = o.out or f'{OUT}/{o.sheet}.png'
    subprocess.run([sys.executable, APP + '/tools/sheet.py', out, str(min(cols, len(fs)))] + fs)
    print('sheet', out)


def orbit(angle, dist, height, target):
    """0 = in front (the face), 180 = behind, 90 = the character's left."""
    a = np.radians(angle)
    return np.array([target[0] + dist * np.sin(a), height, target[2] + dist * np.cos(a)])


if __name__ == '__main__':
    main()
