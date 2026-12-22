"""Build foes. usage: python3 build.py <id...> [--clay] [--fast] [--ss 2] [--ship | --out dir] [--noprev] [--clip name --frame n] [--lights studio|neon|warm|cold]
--clay: geometry previews only. --draft: 512 px, for looking at paint. --fast: 1024 px and few AO rays. --good: what ships (1024 px, light on memory). --ss 2 supersamples but needs 2.5 GB. --ship: write to public/assets/characters. Previews: /tmp/nh/foes/<id>_*.png."""
import importlib, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nhf import model, rig, view

GLOW = {'scrapper': (.78, 1.0, .03), 'chorister': (1.0, .03, .66), 'guard': (1.0, .04, .075), 'heavy': (1.0, .04, .075), 'boss': (1.0, .04, .075), 'drone': (1.0, .04, .075)}
OUT = '/tmp/nh/foes'


CAM = {'boss': dict(d=7.4, y=1.13, eye=1.5, fov=21), 'drone': dict(d=2.6, y=0, eye=.7, fov=24), 'heavy': dict(d=5.7, y=.99)}


POSE = {'scrapper': '@scrapper_smg', 'chorister': '@chorister_smg', 'guard': '@guard_smg', 'heavy': '@heavy_cannon', 'boss': '@boss_cannon', 'drone': 'T'}


def turn(m, n=4, clip=None, f=0, kits=(1, 2, 3, 4), W=460, H=620, lights='studio', clay=False, amt=5, spp=4, fov=21, d=5.4, y=.98, eye=1.35, a0=25):
    c = dict(dict(fov=fov, d=d, y=y, eye=eye), **CAM.get(m.name, {})); ims = []
    for i in range(n):
        a = np.radians(a0 + 360 / n * i); s = view.Scene(); m.put(s, clip or POSE[m.name], f, kits[i % len(kits)], GLOW[m.name], amt, clay=clay)
        if m.name != 'drone': s.floor()
        ims.append(s.render(view.camera([c['d'] * np.sin(a), c['eye'], c['d'] * np.cos(a)], [0, c['y'], 0], c['fov']), W, H, spp, lights))
    return ims


def main():
    av = sys.argv[1:]; opt = lambda k, d: type(d)(av[av.index(k) + 1]) if k in av else d; vals = {av[i + 1] for i, a in enumerate(av[:-1]) if a in ('--ss', '--clip', '--frame', '--out', '--tex', '--lights')}; ids = [a for a in av if not a.startswith('--') and a not in vals]; clay = '--clay' in av; fast = '--fast' in av; ship = '--ship' in av
    for i in ids:
        t = time.time(); m = importlib.import_module(i).build(); m.tex = 512 if '--draft' in av else m.tex; m.finish(pack=not clay)
        if clay: view.sheet(turn(m, 4, opt('--clip', ''), opt('--frame', 0), clay=True, spp=1), 4, f'{OUT}/{i}_clay.png'); print(f'{time.time() - t:.1f}s', flush=True); continue
        draft = '--draft' in av; good = '--good' in av; model.SPEED = 9 if draft or fast else 6 if good else 4; m.tex = 512 if draft else 1024 if fast else m.tex
        m.bake(m.tex * opt('--ss', 1), 8 if draft else 20 if fast else 32 if good else 48); m.paint(); m.save(rig.CHARS if ship else opt('--out', f'{OUT}/draft' if draft else f'{OUT}/out'))
        if '--noprev' not in av: view.sheet(turn(m, 4, opt('--clip', ''), opt('--frame', 0), lights=opt('--lights', 'studio')), 4, f'{OUT}/{i}_turn.png')
        print(f'{time.time() - t:.1f}s', flush=True)


if __name__ == '__main__': main()
