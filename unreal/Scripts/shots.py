"""Photographs the map from the level's own camera spots, from inside the editor, with nothing on screen, and then closes it.

  UnrealEditor.exe Look.uproject /Game/Maps/LanternRow -ExecutePythonScript="<path>/shots.py" -RenderOffscreen -unattended -nosplash
"""
import json
import math
import time
from pathlib import Path

import unreal as ue

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'Shots'
OUT.mkdir(exist_ok=True)
VIEWS = json.loads((ROOT / 'Content/Data/views.json').read_text())
PICK = ['01', '03', '05', '06', '08', '10', '12', '15', '17']
views = [(k, v) for k, v in sorted(VIEWS.items()) if k[:2] in PICK] or sorted(VIEWS.items())[:9]
FIRST, EACH, WIDE, HIGH = 240.0, 14.0, 2560, 1440      # seconds: shaders arriving, then light settling at each spot
log = []
state = {'i': -1, 't': time.time(), 'snap': False, 'busy': False}


def alive(on):
    # Without this the editor closes as soon as the script's last line has run.
    try:
        ue.EditorPythonScripting.set_keep_python_script_alive(on)
    except Exception as e:                              # noqa: BLE001
        note(f'keep alive: {e}')


def note(s):
    log.append(f'{time.strftime("%H:%M:%S")} {s}')
    (OUT / 'look.txt').write_text('\n'.join(log))


def go(v):
    a, b = ue.Vector(*v['cam']), ue.Vector(*v['at'])
    r = ue.MathLibrary.find_look_at_rotation(a, b)
    ue.get_editor_subsystem(ue.UnrealEditorSubsystem).set_level_viewport_camera_info(a, r)


def tick(_):
    if state['busy']:
        return
    state['busy'] = True
    try:
        now = time.time() - state['t']
        i = state['i']
        if i < 0:
            if now > FIRST:
                state.update(i=0, t=time.time(), snap=False)
                go(views[0][1])
        elif i >= len(views):
            if now > 6:
                note('done')
                ue.unregister_slate_post_tick_callback(handle)
                alive(False)
        elif not state['snap'] and now > EACH:
            name = views[i][0]
            ue.AutomationLibrary.take_high_res_screenshot(WIDE, HIGH, str(OUT / f'look_{name}.png'))
            note(f'{name} at {views[i][1]["cam"]}')
            state.update(snap=True, t=time.time())
        elif state['snap'] and now > 5:
            state.update(i=i + 1, t=time.time(), snap=False)
            if i + 1 < len(views):
                go(views[i + 1][1])
    except Exception as e:                              # noqa: BLE001
        note(f'stopped: {e}')
        ue.unregister_slate_post_tick_callback(handle)
        alive(False)
    finally:
        state['busy'] = False


alive(True)
ue.get_editor_subsystem(ue.LevelEditorSubsystem).load_level('/Game/Maps/LanternRow')
for c in ('ShowFlag.Game 1', 'r.ScreenPercentage 100', 'r.EditorViewportGameView 1', 'viewmode lit', 'r.RayTracing.ForceAllRayTracingEffects -1'):
    ue.SystemLibrary.execute_console_command(None, c)
try:
    ue.get_editor_subsystem(ue.LevelEditorSubsystem).editor_set_game_view(True)
except Exception as e:                                  # noqa: BLE001
    note(f'game view: {e}')
note(f'{len(views)} views, waiting {FIRST:.0f} s for shaders')
go(views[0][1])
handle = ue.register_slate_post_tick_callback(tick)
