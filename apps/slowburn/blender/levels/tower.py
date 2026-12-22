"""Level 3: Kurogane Tower. A marble lobby at three in the morning: black mirror floor, eight white columns, water on slate,
glass everywhere, and one red square.
    python3 blender/levels/tower.py plan | floors | nav | check | stats | quick [view...] | sheet
    tools/heavy.sh blender python3 blender/levels/tower.py look|view [name...] | walk | none | draft | mid | final
The pieces are in tower/: grid (numbers, palette), entrance, atrium, water, desk, mezz, lifts, city, play (gameplay, views), tools."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 'lib')]
from nhkit import Level, preview                                                    # noqa: E402
from tower import atrium, city, desk, entrance, grid, lifts, mezz, play, quick, tools, water  # noqa: E402

L = Level('tower', 'Kurogane Tower', 'Visitors must be expected', bounds=((-16, -12, 0), (16, 44.5, 13.2)), ambience='lobby', music='tower', exposure=1.0)
L.group(0, 'red', 'steady', speed=2.0, min=0.35, max=1.0)
L.group(1, grid.CITY, 'steady', min=0.6, max=1.0)
L.group(2, grid.WARM, 'steady', min=0.5, max=1.0)
L.sky('#1b2a4a', 0.35)
L.fog('#0c1322', density=0.024, falloff=0.07)
L.weather(rain=0.7, wind=(0.3, 0.8))

d = grid.shaft()
mid = (grid.W, grid.SLOTS[2], grid.SLOT_Z + grid.SLOT_H / 2)
L.key_light([mid[i] - d[i] * 42 for i in range(3)], [mid[i] + d[i] * 15 for i in range(3)], '#eef4ff', light=15000, angle=31, reach=140, shafts=1.0)

tools.atlas_guard()
preview._shafts = quick.shafts       # see its docstring
for part in (atrium, water, entrance, desk, mezz, lifts, city, play):
    part.build(L)

if __name__ == '__main__':
    own = dict(tools.COMMANDS, quick=quick.quick, sheet=quick.sheet)
    if len(sys.argv) > 1 and sys.argv[1] in own:
        own[sys.argv[1]](L, sys.argv[2:])
    else:
        L.main()
