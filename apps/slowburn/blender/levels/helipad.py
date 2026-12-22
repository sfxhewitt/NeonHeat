"""Level 4, `helipad`: a roof in a storm. Stair head -> plant deck -> ramp -> landing pad, a boss, an aircraft, a very large sign.
    python3 blender/levels/helipad.py plan | clay [view...] | check
    tools/heavy.sh blender python3 blender/levels/helipad.py look | view [name...] | walk | none | draft | mid | final
`flash` before look/view adds the lightning (group 0), which is left out of normal previews; bakes always contain it."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helipad import aircraft, base, city, cover, deck, light, pad, paper, play, sign, stairhead, tools, views  # noqa: E402

L = base.L
light.build()
stairhead.build()
deck.build()
pad.build()
cover.build()
aircraft.build()
paper.build()
sign.build()
city.build()
play.build()
views.build()

if __name__ == '__main__':
    tools.main()
