"""Checks what was shipped: names, budgets, origins, boxes against props.json, normals, UVs, texel density, file sizes.
usage: python3 blender/weapons/check.py [public/assets dir]   (light: no queue needed). Exit code 1 on any failure."""
import json
import os
import sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from armkit import glb  # noqa: E402

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(f'{HERE}/../../public/assets')
GUNS = ['wpn_' + n for n in ('twins', 'hornet', 'loudhailer', 'longshot', 'shunt', 'enemy_smg', 'enemy_shotgun', 'enemy_rifle', 'enemy_cannon', 'enemy_pistol')]
PROPS = 'crate crate_plastic cardbox barrel coolant bottle bottle_tall glass_tumbler bowl stool chair chair_lounge table_round table_long noodle_stool lantern trash_bag trash_can cone sign_board table planter monitor briefcase cash_box speaker mic_stand light_stand drinks_trolley vending stanchion desk_lamp vase sculpture suitcase extinguisher gas_bottle toolbox plank brick_chunk stone_chunk ac_unit crate_metal umbrella fire_drum'.split()
PIECES = ['piece_' + n for n in 'plank_a plank_b plank_c plastic_a plastic_b metal_a metal_b stone_a stone_b stone_c stone_d card_a card_b'.split()]
SURF = 'concrete asphalt metal glass wood marble plastic fabric water armour tile dirt'.split(); BREAK = 'none planks glass plastic metal card stone explode'.split()
SMALL = 'bottle bottle_tall glass_tumbler bowl plank brick_chunk stone_chunk cash_box noodle_stool cardbox cone toolbox monitor briefcase sign_board'.split(); LARGE = 'vending drinks_trolley table_long chair_lounge sculpture'.split()
bad = []


def fail(s):
    bad.append(s); print('  FAIL', s)


def mesh_checks(name, g, dens):
    P, N, I, U = g['P'], g['N'], g['I'], g['U']; T = P[I]; fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); a = np.linalg.norm(fn, axis=1) / 2
    if not g['identity']:
        fail(f'{name}: node has a transform')
    if (a < 1e-10).mean() > .01:
        fail(f'{name}: {(a < 1e-10).sum()} degenerate triangles')
    if np.abs(np.linalg.norm(N, axis=1) - 1).max() > .02:
        fail(f'{name}: normals not unit length')
    k = a > 1e-9; dots = np.einsum('ij,ij->i', N[I].mean(1)[k], fn[k] / np.linalg.norm(fn[k], axis=1, keepdims=True))
    if (dots < .2).mean() > .004:
        fail(f'{name}: {(dots < .2).sum()} triangles face away from their normals')
    if U.min() < 0 or U.max() > 1:
        fail(f'{name}: uv outside 0..1')
    q = U[I]; ua = np.abs((q[:, 1, 0] - q[:, 0, 0]) * (q[:, 2, 1] - q[:, 0, 1]) - (q[:, 1, 1] - q[:, 0, 1]) * (q[:, 2, 0] - q[:, 0, 0])) / 2; k = a > 2e-6
    d = np.sqrt(ua[k] / a[k]); w = a[k]; o = np.argsort(d); c = np.cumsum(w[o]) / w.sum(); dens[name] = [float(d[o][np.searchsorted(c, x)]) for x in (.1, .5, .9)]
    return len(I)


def main():
    sizes = {}; dens = {}
    for s in ('weapons', 'props'):
        d = f'{ROOT}/{s}'; sizes[s] = sum(os.path.getsize(f'{d}/{f}') for f in os.listdir(d) if not f.startswith('.')); ims = [Image.open(f'{d}/{s}_{k}.avif') for k in ('albedo', 'nrm', 'mask')]
        if len({i.size for i in ims}) != 1 or ims[0].size[0] != 2048:
            fail(f'{s}: textures are {[i.size for i in ims]}, want 2048')
        for f in sorted(os.listdir(d)):
            print(f'  {f:22s} {os.path.getsize(f"{d}/{f}") / 1024:7.0f} KB')
    w = glb.read(f'{ROOT}/weapons/weapons.glb'); wj = json.load(open(f'{ROOT}/weapons/weapons.json')); tot = 0
    for n in GUNS:
        if n not in w:
            fail(f'{n} missing'); continue
        t = mesh_checks(n, w[n], dens); tot += t; P = w[n]['P']; j = wj[n]; lo, hi = P.min(0), P.max(0)
        if t > 3000:
            fail(f'{n}: {t} triangles')
        if abs(j['length'] - (hi[2] - lo[2])) > .002:
            fail(f'{n}: length {j["length"]} but mesh {hi[2] - lo[2]:.3f}')
        if not (0 <= j['muzzle'][2] - hi[2] < .012 and abs(j['muzzle'][0]) < .002):
            fail(f'{n}: muzzle {j["muzzle"]} not at the front (mesh ends at {hi[2]:.3f})')
        if j['eject'][0] > 0:
            fail(f'{n}: ejects to the left')
        for k in ('support', 'mag', 'eject'):
            if np.any(np.array(j[k]) < lo - .03) or np.any(np.array(j[k]) > hi + .03):
                fail(f'{n}: {k} {j[k]} is off the gun')
        # the grip really is at the origin: solid geometry within 4 cm in every sideways direction
        g = P[(np.abs(P[:, 1]) < .03) & (np.abs(P[:, 2]) < .04) & (np.abs(P[:, 0]) < .021)]
        if len(g) < 6 or abs(g[:, 0].max() + g[:, 0].min()) > .004:
            fail(f'{n}: nothing centred on the grip')
        print(f'{n:20s} {t:5d} tris  length {j["length"]:.3f}  px/m {np.array(dens[n]) * 2048}'.replace('\n', ''))
    print(f'guns: {tot} triangles')
    p = glb.read(f'{ROOT}/props/props.glb'); pj = json.load(open(f'{ROOT}/props/props.json')); tot = 0
    for n in PROPS + sorted(set(pj) - set(PROPS)):
        if n not in pj or f'prop_{n}' not in p:
            fail(f'{n} missing'); continue
        d = pj[n]; g = p[d['mesh']]; t = mesh_checks(d['mesh'], g, dens); tot += t; P = g['P']; lo, hi = P.min(0), P.max(0); h = np.array(d['half']); e = (hi - lo) / 2
        if np.abs(lo + hi).max() / 2 > .0015:
            fail(f'{n}: origin is {np.round((lo + hi) / 2, 4)} off the centre of its box')
        want = h if d['shape'] != 'cylinder' else np.array([h[0], h[1], h[0]])
        if d['shape'] == 'cylinder':
            if abs(max(e[0], e[2]) - h[0]) > .002 or abs(e[1] - h[1]) > .002:
                fail(f'{n}: cylinder {h} but mesh {np.round(e, 4)}')
        elif np.abs(e - want).max() > .002:
            fail(f'{n}: half {h} but mesh {np.round(e, 4)}')
        if d['surface'] not in SURF or d['breaks'] not in BREAK or d['mass'] <= 0:
            fail(f'{n}: bad record {d}')
        lim = 250 if n in SMALL else 1200 if n in LARGE else 700
        if t > lim:
            fail(f'{n}: {t} triangles, limit {lim}')
        vol = 8 * h[0] * h[1] * h[2] * (np.pi / 4 if d['shape'] == 'cylinder' else 1); print(f'{n:16s} {t:5d} tris  {np.round(h * 2, 3)}  {d["mass"]:5} kg  {d["mass"] / vol:6.0f} kg/m3  px/m {np.round(np.array(dens[d["mesh"]]) * 2048)}')
    for n in PIECES:
        if n not in p:
            fail(f'{n} missing'); continue
        t = mesh_checks(n, p[n], dens); tot += t; P = p[n]['P']
        if np.abs(P.min(0) + P.max(0)).max() > .003:
            fail(f'{n}: origin off centre')
    print(f'props + pieces: {tot} triangles'); print({k: f'{v / 1048576:.2f} MB' for k, v in sizes.items()})
    if sizes['weapons'] > 1.6 * 1048576:
        fail('weapons over 1.6 MB')
    if sizes['props'] > 2.2 * 1048576:
        fail('props over 2.2 MB')
    print('ALL GOOD' if not bad else f'{len(bad)} problem(s)'); sys.exit(1 if bad else 0)


main()
