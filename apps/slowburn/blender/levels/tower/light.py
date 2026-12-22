"""The one big light: a searchlight on the tower across the street, cut into squares by the east wall.

The game marches the key light through its shadow map, but weakens a shaft by the share of the light's *cone* that is lit
(post.json: volumetrics.cut, .saturate). Fifteen small windows light a few per cent of that cone, so on its own it would hardly
show. Hence two things: `shafts` is far above 1 (the renderer only multiplies by it), which keeps bodies cutting the light;
and each of the six shafts that really cross the nave gets a lamp of its own, a tube of haze from its window to the stone it
ends on. Those lamps are haze and reflections only; they add nothing to the bake."""
import numpy as np
from .grid import *

KEY = '#f2f6ff'
BEAM = 0.8                          # radius of a shaft, metres


def build(L):
    d = np.array(shaft())
    mid = np.array((W, SLOTS[2], SLOT_Z + SLOT_H / 2))
    # brightness where it lands: about 5 on somebody standing in a shaft, 3 on the west columns, 2 on the floor
    L.key_light(mid - d * 42, mid + d * 15, KEY, light=16000, angle=30, reach=150, shafts=20.0)
    for y in SLOTS[1::2]:                                    # the other three strike an east column straight away
        for z in SQUARES:
            a = np.array((W, y, z + SLOT_W / 2))
            t = min(a[2] / -d[2], (W + CX - CS / 2) / -d[0])  # to the floor, or to the face of the west column
            L._level_light('tube', a + d * t / 2, KEY, 170, None, dir=d * t / 2, reach=BEAM / 0.75, name='shaft')
