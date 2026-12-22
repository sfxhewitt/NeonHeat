"""The Choir Loft: Mother Lune's nightclub, seized. Lobby, throat of light, two-storey hall, VIP lounge, drum room. 26 x 54 m.
    python3 blender/levels/choir.py plan
    tools/heavy.sh blender python3 blender/levels/choir.py look | view [name...] | walk | none | draft | mid | final
    tools/heavy.sh blender python3 blender/levels/choir.py mix <view...>     one render, six moods: every light group alone and together
    python3 blender/levels/choir.py clay [view...] | glow <view...> | count | nav     Workbench shapes; rough light per group; budgets; walkable mesh
The level is in blender/levels/choir/: start with dims.py (the numbers) and light.py (who lights what)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, 'choir'), os.path.join(HERE, '..', 'lib')]
from nhkit import Level  # noqa: E402
import backstage, bar, booths, encounters, gallery, light, lobby, loft, stage, throat, views  # noqa: E402,E401

L = Level('choir', 'The Choir Loft', 'Darling, do mind the glass', bounds=((-16.6, -21.0, 0), (13.4, 33.4, 8.3)), ambience='club', music='choir', exposure=1.0, seed=11)
light.setup(L)
for area in (lobby, throat, loft, bar, booths, stage, gallery, backstage, light, encounters, views):
    area.build(L)
light.finish(L)

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] in ('mix', 'clay', 'glow', 'count', 'nav', 'planes', 'meter', 'seen'):
        import mixer
        getattr(mixer, sys.argv[1])(L, sys.argv[2:])
    else:
        L.main()
