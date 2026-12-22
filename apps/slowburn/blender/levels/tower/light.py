"""The one big light: a searchlight on a tower across the street, cut into squares by the east wall.

The game marches the key light through its shadow map, but weakens a shaft by the share of the light's *cone* that is lit
(content/post.json: volumetrics.cut, .saturate). Fifteen small windows light a few per cent of that cone, so `shafts` has to be
far above the usual 1 before anything shows; the renderer only multiplies by it. Judged in the real game: 20 is a hint, 60 to
100 is hard white shafts with gaps where bodies stand. (Tubes of haze along the shafts were tried instead: smooth, but every
pane of glass in the hall mirrors a lamp, so the panes blazed.)"""
import numpy as np
from .grid import *

KEY = '#f2f6ff'


def build(L):
    d = np.array(ray(AIM))
    # brightness where it lands: about 5 on somebody standing in a shaft, 3 on the west columns, 2 on the floor
    L.key_light(LAMP, np.array(AIM) + d * 15, KEY, light=175000, angle=8.6, reach=420, shafts=90.0)
