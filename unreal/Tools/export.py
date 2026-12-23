"""Turns the browser game's finished assets into files Unreal can import.

usage: python3 export.py <app dir> <dump dir> <unreal dir> [level]

Writes   <unreal>/Import/{Level,Characters,Weapons,Props,Fx}/*.glb, Textures/*.png, Audio/*.wav
and      <unreal>/Content/Data/*.json  (tuning copied as it is; the level in Unreal's axes and centimetres).

Axes. The game is right-handed, metres, +Y up, facing +Z, left +X. Unreal's glTF importer maps (x, y, z) to (x, z, y) * 100,
which leaves a character facing +Y with its left on +X: the same way round as Epic's own mannequins. Everything here follows
that one rule, so a rotation (x, y, z, w) becomes (-x, -z, -y, w).
"""
import json, math, os, shutil, struct, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image
from glb import Glb

APP, DUMP, UE = (Path(p).resolve() for p in sys.argv[1:4])
LEVEL = sys.argv[4] if len(sys.argv) > 4 else 'lantern'
ASSETS = APP / 'public/assets'
IMPORT = UE / 'Import'
DATA = UE / 'Content/Data'
LAYERS = [m['name'] for m in json.loads((ASSETS / 'textures/materials.json').read_text())['layers']]


# ------------------------------------------------------------------ reading the dump
class Dump:
    def __init__(self, name):
        self.meshes = json.loads((DUMP / f'{name}.json').read_text())
        self.bin = (DUMP / f'{name}.bin').read_bytes()

    def attr(self, m, k):
        a = m['attrs'].get(k)
        return None if a is None else np.frombuffer(self.bin, '<f4', a['count'] * a['size'], a['at']).reshape(a['count'], a['size'])

    def index(self, m):
        return np.frombuffer(self.bin, '<u4', m['index']['count'], m['index']['at']).reshape(-1, 3)


# ------------------------------------------------------------------ the level's looks
def level_meshes():
    d = Dump(f'levels_{LEVEL}_level')
    names = {}
    for m in d.meshes:
        kind = m['name'].split('_')[0]
        pos, nrm, uv, tri = d.attr(m, 'position'), d.attr(m, 'normal'), d.attr(m, 'uv'), d.index(m)
        col = d.attr(m, 'color')
        g = Glb()
        prims = []
        if kind in ('static', 'gate'):
            layer = np.rint(d.attr(m, '_mat')[:, 0]).astype(int)[tri[:, 0]]
            for k in sorted(set(layer)):
                prims.append(g.primitive(tri[layer == k], LAYERS[k], pos, nrm, uv, None, col))
        elif kind == 'emit':
            fx, grp, neon = (d.attr(m, k) for k in ('_fx', '_grp', '_neon'))
            f = np.rint(fx[:, 0]).astype(int)[tri[:, 0]]
            # The second UV set carries the light group and the neon's number; the slot says which effect it runs.
            extra = np.concatenate([grp if grp is not None else np.full((len(pos), 1), -1), neon if neon is not None else np.full((len(pos), 1), -1)], 1)
            for k in sorted(set(f)):
                slot = 'emit_screen' if k in (6, 7) else 'emit_neon'
                prims.append(g.primitive(tri[f == k], slot, pos, nrm, uv, extra, col))
        else:
            prims.append(g.primitive(tri, kind, pos, nrm, uv, None, col))
        g.save(IMPORT / 'Level' / f"{m['name']}.glb", [g.mesh(m['name'], prims)])
        names[m['name']] = kind
    return names


# ------------------------------------------------------------------ people
RIG = json.loads((APP / 'content/rig.json').read_text())['bones']


def people(ids):
    """All bodies share one bone list (every coat bone of every character), so they share one Unreal skeleton."""
    extra = {}
    for i in ids:
        for b in json.loads((ASSETS / f'characters/{i}.json').read_text()).get('extraBones', []):
            extra.setdefault(b['name'], b)
    bones = [{'name': 'root', 'parent': None, 'head': [0, 0, 0]}] + [{'name': b['name'], 'parent': RIG[b['parent']]['name'] if b['parent'] >= 0 else 'root', 'head': b['head']} for b in RIG]
    bones += list(extra.values())
    where = {b['name']: k for k, b in enumerate(bones)}
    head = {b['name']: np.array(b['head'], np.float64) for b in bones}
    for i in ids:
        file = json.loads((ASSETS / f'characters/{i}.json').read_text())
        d = Dump(f'characters_{i}')
        own = {b['name']: np.array(b['head']) for b in file.get('extraBones', [])}
        at = {**head, **own}
        g = Glb()
        nodes = []
        for b in bones:
            p = np.zeros(3) if b['parent'] is None else at[b['parent']]
            nodes.append({'name': b['name'], 'translation': (at[b['name']] - p).tolist()})
        for k, b in enumerate(bones):
            kids = [where[c['name']] for c in bones if c['parent'] == b['name']]
            if kids:
                nodes[k]['children'] = kids
        g.j['nodes'] = nodes
        ibm = np.zeros((len(bones), 16), np.float32)
        for k, b in enumerate(bones):
            m = np.eye(4)
            m[3, :3] = -at[b['name']]
            ibm[k] = m.reshape(-1)
        g.j['skins'] = [{'joints': list(range(len(bones))), 'skeleton': 0, 'inverseBindMatrices': g.put(ibm, 'MAT4')}]
        prims = []
        for m in d.meshes:
            j = np.rint(d.attr(m, 'skinIndex')).astype(int)
            remap = np.array([where[n] for n in m['joints']])
            # Swappable kit pieces (masks, hoods, packs) keep a slot each, so one body can wear any of them.
            slot = 'body' if m['name'] in (i, 'body', 'skin') else m['name']
            prims.append(g.primitive(d.index(m), slot, d.attr(m, 'position'), d.attr(m, 'normal'), d.attr(m, 'uv'), tangent=d.attr(m, 'tangent'), joints=remap[j], weights=d.attr(m, 'skinWeight')))
        body = g.mesh(f'SK_{i}', prims, skin=0)
        g.save(IMPORT / 'Characters' / f'SK_{i}.glb', [0, body])
    return bones


def singles(dump, folder, prefix, slot):
    d = Dump(dump)
    for m in d.meshes:
        g = Glb()
        M = np.array(m['matrix']).reshape(4, 4).T
        pos = d.attr(m, 'position') @ M[:3, :3].T + M[:3, 3]
        g.save(IMPORT / folder / f"{m['name']}.glb", [g.mesh(m['name'], [g.primitive(d.index(m), slot, pos, d.attr(m, 'normal') @ M[:3, :3].T, d.attr(m, 'uv'))])])


# ------------------------------------------------------------------ broken glass
def shards(n=8, seed=5):
    """Sharp, uneven, three to five sided slivers with real thickness, one metre across; the game scales them."""
    r = np.random.default_rng(seed)
    for s in range(n):
        k = int(r.integers(3, 6))
        a = np.sort(r.uniform(0, 2 * math.pi, k) * .35 + np.arange(k) * 2 * math.pi / k)
        rad = r.uniform(.24, .5, k)
        P = np.stack([np.cos(a) * rad * r.uniform(.45, 1), np.sin(a) * rad], 1)
        t = .012
        pos, nrm, uv, tri = [], [], [], []

        def face(pts, n):
            b = len(pos)
            pos.extend(pts); nrm.extend([n] * len(pts)); uv.extend([(p[0] + .5, p[1] + .5) for p in pts])
            tri.extend([[b, b + i, b + i + 1] for i in range(1, len(pts) - 1)])
        face([(x, y, t) for x, y in P], (0, 0, 1))
        face([(x, y, -t) for x, y in P[::-1]], (0, 0, -1))
        for i in range(k):
            p, q = P[i], P[(i + 1) % k]
            e = q - p
            face([(*p, -t), (*q, -t), (*q, t), (*p, t)], (e[1] / np.linalg.norm(e), -e[0] / np.linalg.norm(e), 0))
        g = Glb()
        g.save(IMPORT / 'Fx' / f'shard_{s}.glb', [g.mesh(f'shard_{s}', [g.primitive(np.array(tri), 'shard', np.array(pos, np.float32), np.array(nrm, np.float32), np.array(uv, np.float32))])])


# ------------------------------------------------------------------ pictures and sound
def pictures(ids):
    out = IMPORT / 'Textures'
    out.mkdir(parents=True, exist_ok=True)

    def save(src, name, mode='RGB'):
        im = Image.open(src)
        im.convert('RGBA' if mode == 'RGBA' else 'RGB').save(out / f'{name}.png', compress_level=3)
    for n in LAYERS:
        save(ASSETS / f'textures/{n}_a.avif', f'T_{n}_A')
        save(ASSETS / f'textures/{n}_n.avif', f'T_{n}_N')
    save(ASSETS / 'textures/signage.avif', 'T_signage_A', 'RGBA')
    for folder, i in [('characters', c) for c in ids] + [('weapons', 'weapons'), ('props', 'props')]:
        for part, tag in (('albedo', 'A'), ('nrm', 'N'), ('mask', 'M')):
            src = next(p for e in ('webp', 'avif', 'png') if (p := ASSETS / folder / f'{i}_{part}.{e}').exists())
            save(src, f'T_{i}_{tag}')


def sounds():
    """Cuts the packed sound banks back into single files, each at the length and loudness it was mixed at."""
    out = IMPORT / 'Audio'
    out.mkdir(parents=True, exist_ok=True)
    ix = json.loads((ASSETS / 'audio/index.json').read_text())
    rate, made = ix['rate'], {}
    tmp = Path('/tmp/ue_audio')
    tmp.mkdir(exist_ok=True)
    for name, p in ix['packs'].items():
        if name not in ('core', 'more', 'core.s', 'street', 'ui', 'ui.s', 'foes', 'hold'):
            continue
        ch = p['channels']
        raw = tmp / f"{name.replace('.', '_')}.raw"
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(ASSETS / 'audio' / p['file']), '-f', 's16le', '-ac', str(ch), '-ar', str(rate), str(raw)], check=True)
        pcm = np.fromfile(raw, '<i2').reshape(-1, ch)
        # The marker is a click at a known sample: it cancels whatever delay the encoder added.
        shift = 0
        if p.get('marker'):
            head = np.abs(pcm[:p['marker'] * 3].astype(np.int32)).max(1)
            shift = int(np.argmax(head > head.max() * .5)) - p['marker'] if head.max() > 500 else 0
        for clip, takes in p['clips'].items():
            for at, n in takes:
                k = made[clip] = made.get(clip, 0) + 1
                cut = pcm[max(0, at + shift):at + shift + n]
                if len(cut) < 64:
                    continue
                import wave
                with wave.open(str(out / f"{clip.replace('.', '_')}_{k}.wav"), 'wb') as w:
                    w.setnchannels(ch); w.setsampwidth(2); w.setframerate(rate); w.writeframes(cut.astype('<i2').tobytes())
    for f in (f'{LEVEL}.s', f'{LEVEL}.m', f'{LEVEL}.d', 'title.s'):
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(ASSETS / f'audio/{f}.m4a'), str(out / f"music_{f.replace('.', '_')}.wav")], check=True)
    return made


# ------------------------------------------------------------------ the level's facts, in Unreal's axes
P3 = lambda v: [round(v[0] * 100, 2), round(v[2] * 100, 2), round(v[1] * 100, 2)]
S3 = lambda v: [round(abs(v[0]) * 100, 2), round(abs(v[2]) * 100, 2), round(abs(v[1]) * 100, 2)]
D3 = lambda v: [round(v[0], 5), round(v[2], 5), round(v[1], 5)]
Q4 = lambda q: [-q[0], -q[2], -q[1], q[3]]
YAW = lambda a: round(90 - math.degrees(a), 3)


def level_facts(names, clips):
    d = json.loads((ASSETS / f'levels/{LEVEL}/level.json').read_text())
    box = lambda b: {'min': P3(b['min']), 'max': P3(b['max'])}
    key = d['keyLight']
    out = {
        'id': d['id'], 'title': d['title'], 'subtitle': d['subtitle'], 'bounds': box(d['bounds']),
        'start': {'pos': P3(d['playerStart']['pos']), 'yaw': YAW(d['playerStart']['yaw'])},
        'exit': {'pos': P3(d['exit']['pos']), 'radius': d['exit']['radius'] * 100},
        'groups': d['groups'], 'fog': d['fog'], 'weather': {'rain': d['weather']['rain'], 'wind': [d['weather']['wind'][0], d['weather']['wind'][1]]},
        'key': {'pos': P3(key['pos']), 'target': P3(key['target']), 'color': key['color'], 'intensity': key['intensity'], 'angle': math.degrees(key['angle']), 'range': key['range'] * 100},
        'lights': [{'id': l['id'], 'type': l['type'], 'pos': P3(l['pos']), 'color': l['color'], 'intensity': l['intensity'], 'range': l['range'] * 100, 'group': l['group'],
                    **({'dir': D3(l['dir']) if l['type'] == 'spot' else P3(l['dir'])} if 'dir' in l else {}), **({'angle': math.degrees(l['angle'])} if 'angle' in l else {})} for l in d['lights']],
        'boxes': [{'c': P3(c['c']), 'h': S3(c['h']), 'mat': c['mat'], **({'q': Q4(c['q'])} if 'q' in c else {})} for c in d['colliders']],
        'hulls': [{'points': [x for i in range(0, len(h['points']), 3) for x in P3(h['points'][i:i + 3])], 'mat': h['mat']} for h in d['hulls']],
        'gates': [{'id': g['id'], 'mesh': g['node'], 'c': P3(g['collider']['c']), 'h': S3(g['collider']['h']), 'move': P3(g['move']), 'open': g['start'] == 'open'} for g in d['gates']],
        'glass': [{'id': g['id'], 'pos': P3(g['pos']), 'q': Q4(g['q']), 'size': [g['size'][0] * 100, g['size'][1] * 100, g['size'][2] * 100], 'kind': g['kind'], 'tint': g['tint']} for g in d['glass']],
        'props': [{'type': p['type'], 'pos': P3(p['pos']), 'q': Q4(p['q'])} for p in d['props']],
        'neon': [{'id': n['id'], 'pos': P3(n['pos']), 'half': S3(n['half']), 'color': n['color']} for n in d['neon']],
        'covers': [{'pos': P3(c['pos']), 'dir': D3(c['dir']), 'low': c['height'] == 'low'} for c in d['covers']],
        'spawns': {s['id']: {'pos': P3(s['pos']), 'yaw': YAW(s['yaw'])} for s in d['spawns']},
        'encounters': [{'id': e['id'], 'title': e['title'], 'trigger': box(e['trigger']), 'waves': e['waves'], 'gates': e['gates'], 'checkpoint': {'pos': P3(e['checkpoint']['pos']), 'yaw': YAW(e['checkpoint']['yaw'])}} for e in d['encounters']],
        'pickups': [{'kind': p['kind'], 'pos': P3(p['pos'])} for p in d['pickups']],
        'meshes': names,
    }
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / f'{LEVEL}.json').write_text(json.dumps(out, separators=(',', ':')))
    for f in ('feel', 'weapons', 'enemies', 'physics', 'anim', 'rig', 'encounters', 'story'):
        shutil.copy(APP / f'content/{f}.json', DATA / f'{f}.json')
    for f in ('clips.json', 'clips.bin'):
        shutil.copy(ASSETS / 'anim' / f, DATA / f)
    (DATA / 'props.json').write_text((ASSETS / 'props/props.json').read_text())
    (DATA / 'guns.json').write_text((ASSETS / 'weapons/weapons.json').read_text())
    (DATA / 'layers.json').write_text((ASSETS / 'textures/materials.json').read_text())
    (DATA / 'sounds.json').write_text(json.dumps(clips, separators=(',', ':')))
    (DATA / 'bodies.json').write_text(json.dumps({i: json.loads((ASSETS / f'characters/{i}.json').read_text()) for i in PEOPLE}, separators=(',', ':')))


PEOPLE = ['runner', 'scrapper']
if __name__ == '__main__':
    shutil.rmtree(IMPORT, ignore_errors=True)
    names = level_meshes()
    bones = people(PEOPLE)
    singles('weapons_weapons', 'Weapons', '', 'weapons')
    singles('props_props', 'Props', '', 'props')
    shards()
    pictures(PEOPLE)
    clips = sounds()
    level_facts(names, clips)
    print(len(names), 'level meshes;', len(bones), 'bones;', sum(clips.values()), 'sounds')
