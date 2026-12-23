"""Photographs the map, and moments of a dive through it, from inside the editor with nothing on screen, and then closes it.

  UnrealEditor.exe Look.uproject /Game/Maps/LanternRow -ExecutePythonScript="<path>/shots.py" -RenderOffscreen -unattended -nosplash

SB_VIEWS=03,05,dive picks spots.  SB_FILM=0-211 films the dive frame by frame instead, into Shots/film.
"""
import json
import os
import sys
import time
import traceback
from pathlib import Path

import unreal as ue

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'Scripts'))
import sbset                                            # noqa: E402

OUT = ROOT / 'Shots'
OUT.mkdir(exist_ok=True)
VIEWS = json.loads((ROOT / 'Content/Data/views.json').read_text())
PICK = os.environ.get('SB_VIEWS', '01,03,05,06,08,10,12,15,dive').split(',')
FILM = os.environ.get('SB_FILM', '')
FIRST = float(os.environ.get('SB_WARM', '150'))
log = []


def note(s):
    log.append(f'{time.strftime("%H:%M:%S")} {s}')
    (OUT / 'look.txt').write_text('\n'.join(log), encoding='utf-8')


def stills(eye, rain, dive):
    for k, v in sorted(VIEWS.items()):
        if k[:2] not in PICK:
            continue

        def go(v=v):
            eye.aim(ue.Vector(*v['cam']), ue.Vector(*v['at']), v['fov'])
            eye.mood(0)
            rain.at(0, 1)
        note(k)
        yield f'look_{k}', go, 260
    if 'dive' in PICK:
        for i, cam, to, fov in ((30, None, None, 0), (46, None, None, 0), (46, (2.1, 0.9, -3.0), 'chest', 42), (66, (-2.7, 0.75, -6.4), 'chest', 46), (92, None, None, 0), (120, (1.9, 0.5, -8.6), 'chest', 48), (178, None, None, 0)):
            def go(i=i, cam=cam, fov=fov):
                f = dive.show(i)
                rain.at(dive.clock[i], f['scale'])
                chest = f['hero']['p'][9:12]
                if cam:
                    eye.aim(sbset.P(cam), sbset.P(chest), fov)
                else:
                    eye.core(f['cam'])
                at = eye.a.get_actor_location()
                eye.mood(f['burn'], (sbset.P(chest) - at).length(), 2.0 if cam else 4.0)
            note(f'dive {i}')
            yield f'dive_{i:03d}{"_side" if cam else ""}', go, 200


def film(eye, rain, dive):
    a, b = (int(x) for x in FILM.split('-'))
    for i in range(a, b + 1):
        def go(i=i):
            f = dive.show(i)
            rain.at(dive.clock[i], f['scale'])
            eye.core(f['cam'])
            chest = sbset.P(f['hero']['p'][9:12])
            eye.mood(f['burn'], (chest - eye.a.get_actor_location()).length(), 4.0)
        if i % 20 == 0:
            note(f'frame {i}')
        yield f'dive_{i:04d}', go, 200 if i == a else 3


try:
    ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level('/Game/Maps/LanternRow')
    sbset.dress()
    rain = sbset.Rain((-9, -14, 0.0), (7, 3, 9.0))
    dive = sbset.Dive() if FILM or 'dive' in PICK else None
    eye = sbset.Eye()
    if FILM:
        (OUT / 'film').mkdir(exist_ok=True)
        plan = film(eye, rain, dive)
    else:
        plan = stills(eye, rain, dive)
    v = VIEWS['03_mouth']
    eye.aim(ue.Vector(*v['cam']), ue.Vector(*v['at']), v['fov'])
    note(f'set dressed; waiting {FIRST:.0f} s for shaders')
    taking = sbset.Camera(OUT / 'film' if FILM else OUT, plan, *((1920, 1080) if FILM else (2560, 1440)), eye, note, FIRST, 20 if FILM else 40)
except Exception:                                       # noqa: BLE001
    note('STOPPED\n' + traceback.format_exc())
