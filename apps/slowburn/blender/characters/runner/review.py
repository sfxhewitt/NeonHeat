"""Pictures of the finished Runner, from the exported files only.

    python3 blender/characters/runner/review.py <sheet> [--dir /tmp/nh/runner/out] [--spp 32] [--size 480x640]
sheets: turn, close, poses, phone, grey, wire"""
import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
import json                                                                    # noqa: E402

import numpy as np                                                            # noqa: E402

from common import glb, preview as pv                                         # noqa: E402
from common.rig import APP, CHARS, Clips, Rig, blend, qaxis, qbetween, qmul, qrot, stream   # noqa: E402
from runner import body as bd                                                 # noqa: E402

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

    def show(self, mat, offset=(0, 0, 0), yaw=0.0):
        m = self.m
        P = self.rig.skin(m['P'], self.W, self.wp, self.wq)
        N = self.rig.skin_dirs(m['N'], self.W, self.wp, self.wq)
        q = qaxis((0, 1, 0), yaw)
        self.P = qrot(q, P) + np.asarray(offset, float)
        uv = np.c_[m['UV'][:, 0], 1 - m['UV'][:, 1]]
        return pv.add('runner', self.P, m['I'], qrot(q, N), uv, [mat])


def material(d, name='runner', glow=9.0):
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


def guns(R):
    """Plain stand-in pistols in both fists, to judge the grip (origin, barrel and up as content/anim.json says)."""
    g = json.load(open(APP + '/content/anim.json'))['grip']
    mat = pv.pbr('gun', base=(.05, .05, .06), rough=.3)
    from common.part import chamfer_box
    for s in 'lr':
        i = R.rig.index['hand_' + s]
        o, b, u = (np.array(g[s][k], float) for k in ('pos', 'barrel', 'up'))
        for half, c in (((.0135, .044, .022), (0, -.004, -.001)), ((.0135, .016, .095), (0, .060, .045)), ((.0040, .002, .020), (0, .026, .040))):
            V, F = chamfer_box(half, .003)
            if half[1] > .03:
                V[:, 2] += V[:, 1] * .25
            V = V + np.array(c)
            P = o + np.outer(V[:, 2], b) + np.outer(V[:, 1], u) + np.outer(V[:, 0], np.cross(u, b))
            W = qrot(R.wq[i], P) + R.wp[i]
            pv.add('gun', W, F, mats=[mat], normals=None, smooth=False)


def two_guns(cl, clip='Pistol_Aim_Neutral', u=0.0, base=None):
    """Mirror the right arm of an aiming clip to the left, so both guns point ahead."""
    h, q = (base or cl.pose(clip, u=u))
    a = cl.pose('Pistol_Aim_Neutral', u=0)[1]
    q = q.copy()
    B = bd.B
    f = np.array([1, -1, -1, 1.0])
    for n in ('clav_', 'uarm_', 'farm_', 'hand_'):
        q[B[n + 'r']] = a[B[n + 'r']]
        q[B[n + 'l']] = a[B[n + 'r']] * f
    # swing both arms out so they run parallel
    q[B['uarm_r']] = qmul(qaxis((0, 1, 0), 20), q[B['uarm_r']])
    q[B['uarm_l']] = qmul(qaxis((0, 1, 0), -20), q[B['uarm_l']])
    return h, q


def dive(cl):
    """Hand-made sideways dive to the character's right: body laid out, guns forward, legs trailing."""
    B = bd.B
    h, q = two_guns(cl)
    q = q.copy()
    e = lambda ax, d: qaxis(ax, d)
    for n in ('spine1', 'spine2', 'spine3'):
        q[B[n]] = e((0, 0, 1), 7)
    q[B['neck']] = e((0, 0, 1), 9)
    q[B['head']] = e((0, 0, 1), 12)
    q[B['thigh_l']] = qmul(e((0, 0, 1), 14), e((1, 0, 0), 12))
    q[B['calf_l']] = e((1, 0, 0), 42)
    q[B['thigh_r']] = qmul(e((0, 0, 1), 4), e((1, 0, 0), -24))
    q[B['calf_r']] = e((1, 0, 0), 66)
    for s in 'lr':
        q[B['foot_' + s]] = e((1, 0, 0), 38)
        q[B['toe_' + s]] = e((1, 0, 0), 5)
    q[0] = qmul(e((0, 0, 1), 72), e((0, 1, 0), 8))        # lean to -X
    return np.array([0, 1.05, 0]), q


def main():
    a = argparse.ArgumentParser()
    a.add_argument('sheet')
    a.add_argument('--dir', default='/tmp/nh/runner/out')
    a.add_argument('--spp', type=int, default=24)
    a.add_argument('--size', default='')
    a.add_argument('--only', type=int, nargs='*')
    a.add_argument('--grey', action='store_true')
    a.add_argument('--out', default='')
    o = a.parse_args()
    os.makedirs(OUT, exist_ok=True)
    R = Runner(o.dir)
    cl = Clips()
    size = tuple(map(int, o.size.split('x'))) if o.size else None
    shots, cols = [], 4
    look = 'grey' if o.grey else 'neon'
    ready = two_guns(cl, base=cl.pose('Idle_Loop', u=0))
    low = (ready[0], blend(cl.pose('Idle_Loop', u=0), ready, .42)[1])
    hang = dict(wind=(0, 0, 0), stiff=.55)
    if o.sheet == 'turn':
        size = size or (360, 560)
        for k in range(8):
            shots.append(dict(pose=low, coat=hang, ang=180 + 45 * k, tgt=(0, .95, 0), dist=4.2, h=1.35, fov=28))
    elif o.sheet == 'close':
        size, cols = size or (560, 460), 3
        for ang, t, d, h, f, gun in ((200, (0, 1.68, 0), 1.25, .18, 26, 0), (178, (0, 1.25, -.05), 1.7, .25, 26, 0), (205, (.02, 1.02, -.1), 1.2, .18, 26, 0),
                                     (18, (0, 1.62, .05), 1.4, .02, 26, 0), (325, (-.05, 1.2, .05), 1.8, .1, 26, 0), (60, (.32, 1.18, .38), 1.0, .25, 24, 1),
                                     (225, (0, .42, 0), 2.0, .3, 26, 0), (40, (0, .20, .05), 1.3, .35, 26, 0), (160, (.0, .62, -.1), 1.7, .1, 26, 0)):
            shots.append(dict(pose=low, coat=hang, ang=ang, tgt=t, dist=d, h=t[1] + h, fov=f, gun=gun))
    elif o.sheet in ('poses', 'phone'):
        size = size or ((480, 400) if o.sheet == 'poses' else (478, 220))
        cols = 3 if o.sheet == 'poses' else 4
        run = dict(wind=(0, 0, -1.25), stiff=.25, curl=.15)
        P = [('Sprint_Loop', .0, run, 0), ('Sprint_Loop', .30, run, 0), ('Sprint_Loop', .62, run, 0), ('aim', 0, hang, 1), ('Pistol_Aim_Up', 0, hang, 0), ('Roll', .30, dict(wind=(0, .3, -1), stiff=.5), 0),
             ('Slide_Loop', .3, dict(wind=(0, .6, -1.2), stiff=.4), 0), ('Hit_Knockback', .30, dict(wind=(0, .5, 1.2), stiff=.4), 0), ('dive', 0, dict(wind=(2.3, .55, -.35), stiff=.2, spread=.12, curl=.3), 1), ('Crouch_Idle_Loop', .3, hang, 0),
             ('NinjaJump_Idle_Loop', .3, dict(wind=(0, 1.3, -.4), stiff=.35, spread=.15), 0), ('Jog_Fwd_Loop', .5, run, 1)]
        for n, u, c, gun in P:
            ps = ready if n == 'aim' else dive(cl) if n == 'dive' else cl.pose(n, u=u)
            if gun and n not in ('aim', 'dive'):
                ps = two_guns(cl, base=ps)
            for ang in ((205,) if o.sheet == 'phone' else (212,)):
                if o.sheet == 'phone':
                    shots.append(dict(pose=ps, coat=c, ang=ang - 12, tgt='hips', dist=3.6, h=None, fov=42, gun=gun))
                else:
                    shots.append(dict(pose=ps, coat=c, ang=ang if n != 'dive' else 165, tgt='hips', dist=3.3, h=None, fov=38, gun=gun))
    elif o.sheet == 'hero':
        size, cols = size or (956, 440), 1
        shots = [dict(pose=dive(cl), coat=dict(wind=(2.3, .55, -.35), stiff=.2, spread=.12, curl=.3), ang=165, tgt='hips', dist=2.4, h=None, fov=42, gun=1),
                 dict(pose=ready, coat=hang, ang=196, tgt=(.15, 1.15, 0), dist=2.3, h=1.55, fov=45, gun=1)]
    fs = []
    for i, s in enumerate(shots):
        if o.only and i not in o.only:
            continue
        pv.reset()
        R.pose(s['pose'], s.get('coat'))
        mat = material(o.dir)
        ob = R.show(mat)
        if s.get('gun'):
            guns(R)
        t = s['tgt']
        if t == 'hips':
            t = R.wp[0] + np.array([0, .12, 0])
        e = pv.orbit(s['ang'], s['dist'], (t[1] + .55) if s['h'] is None else s['h'], t)
        pv.stage(look, turn=s['ang'] - 180, centre=(t[0], 1.0, t[2]))
        fn = f'{OUT}/{o.sheet}_{i:02d}.png'
        pv.beauty(fn, e, t, size=size, spp=o.spp, fov=s['fov'], exposure=.35 if look == 'neon' else 0)
        fs.append(fn)
        print(fn, flush=True)
    out = o.out or f'{OUT}/{o.sheet}.png'
    subprocess.run([sys.executable, APP + '/tools/sheet.py', out, str(min(cols, len(fs)))] + fs)
    print('sheet', out)


if __name__ == '__main__':
    main()
