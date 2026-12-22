"""Level 1: Lantern Row. A dripping alley, a market street full of paper lanterns, a noodle bar made of glass, a flooded shrine square
under a footbridge, and the last tram. 77 x 29 m, start to finish along +y.

    python3 blender/levels/lantern.py plan
    tools/heavy.sh blender python3 blender/levels/lantern.py look 03_mouth 06_glass 10_square

Light: warm paper lanterns, bulbs and the bar are steady (base). Group 0 = magenta, failing: the alley blade, the karaoke arches, the gantry.
Group 1 = cyan: washing machines, drinks machines, the tram gate. Group 2 = amber beacons on whatever is shut. Key = the flood on the bridge."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'lib'), HERE]
from nhkit import Level  # noqa: E402
from lantern import alley, bar, gate, ground, over, paper, parts, play, row, skyline, square  # noqa: E402

class Row(Level):
    """Here a tint is the colour the paint should have, not a multiplier: most of our textures are dark already."""

    def add(self, geo, *a, mat=None, tint=None, **kw):
        if isinstance(tint, str):
            tint = parts.toned(mat or self._style['mat'], tint)
        return super().add(geo, *a, mat=mat, tint=tint, **kw)


L = Row('lantern', 'Lantern Row', 'Rain, noodles, trouble', bounds=((-14.4, -15.0, 0), (14.4, 62.2, 9.0)), ambience='street', seed=11)
L.group(0, 'magenta', 'flicker', speed=1.0, min=.3, max=1.0)
L.group(1, 'cyan', 'steady', min=1.0, max=1.0)
L.group(2, 'amber', 'pulse', speed=.7, min=.35, max=1.0)
L.sky('#1b2350', .32, horizon='#3a2f5c')
L.fog('#151a3a', density=.013, falloff=.15)
L.weather(rain=.8, wind=(.7, -.35))
L.key_light(square.LENS, square.AIM, '#b4ccff', light=320, angle=58, reach=26, shafts=.45)

for m in (ground, alley, row, bar, over, square, gate, skyline, paper):
    m.build(L)

# Sixteen lights may glow in the haze: one per lantern string, sign or lamp cluster. All others only light and glint.
HALOS = ('string', 'blade', 'gantry', 'bowl', 'bar', 'cross', 'arch', 'tram', 'tree')
for q in L.store.lights:
    q.volumetric = q.id in HALOS

L.start((2.7, -11.4, 0), yaw=180)
L.exit((gate.CX, 61.0, 0), radius=1.4)
play.spawns(L)
play.fights(L)
play.things(L)
play.probes(L)
play.views(L)


def stats():
    """Triangles, area and lights: what the budgets are measured in."""
    import numpy as np
    from collections import Counter
    st = L.store
    tri, area, em = Counter(), Counter(), Counter()
    for p in st.parts:
        k = p.kind if p.kind in ('emit', 'decal', 'glass') else 'static'
        tri[p.chunk] += len(p.geo.t)
        em[k] += len(p.geo.t)
        if k == 'static':
            area[p.chunk] += float(np.linalg.norm(p.geo.face_normals(), axis=1).sum() / 2) * p.lm ** 2
    print('triangles', sum(tri.values()), dict(em))
    for c in tri:
        print(f'  {c:8s} {tri[c]:7d}  lightmap area {area[c]:6.0f} m2')
    print('lightmap area', round(sum(area.values())), '-> about', round((2048 ** 2 * .78 / max(sum(area.values()), 1)) ** .5, 1), 'texels per metre at 2048')
    print('lights', len(st.lights), 'volumetric', sum(q.volumetric for q in st.lights), 'neons', L._neon, 'panes', len(st.panes), 'props', len(st.props), Counter(p.type for p in st.props))
    print('boxes', len(st.boxes), 'hulls', len(st.hulls), 'covers', len(st.covers), 'emitters', len(st.emitters))


if __name__ == '__main__':
    if 'stats' in sys.argv:
        stats()
        sys.argv.remove('stats')
        if len(sys.argv) == 1:
            sys.exit()
    L.main()
