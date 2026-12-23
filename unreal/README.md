# SLOWBURN in Unreal

A test, not a move: Lantern Row alone, rebuilt in Unreal Engine, to stand next to the browser version (`apps/slowburn`) on the same PC.
If it is not clearly better, the browser version stays the game.

```
Slowburn.uproject     Unreal 5.6 or newer (build.ps1 sets the version to the newest one installed)
build.ps1             does everything with nothing on screen: compile, build content, play itself, take pictures
Source/SlowburnCore   plain C++, no Unreal: the animation core, ported from apps/slowburn/src/anim and tested here on Linux
Source/Slowburn       the game: clock, Runner, guns, foes and ragdolls, effects, fights, display, self-playing test
Content/Data          all tuning, copied from the browser game by Tools/export.sh. Change it there, not in code
Scripts               Python that builds every material, mesh, sound and the map inside Unreal. Nothing is made by hand
Tools                 exports models, textures, sound and level data from the browser game into Import/
docs/AAA.md           what the big games do and where we stand
```

**Not in git:** `Import/` (made by `Tools/export.sh`), `Content/Slowburn` and `Content/Maps` (made by `Scripts/build_content.py`).

## Build

`powershell -ExecutionPolicy Bypass -File build.ps1`. It needs Unreal, and Microsoft's C++ build tools with a Windows SDK.
Progress is in `Saved/Build/status.json`; pictures and frame times from the self-played run are in `Shots/`.
Steps that use the graphics card wait until the PC has been untouched for 15 minutes.

## Only the look, without a compiler

`python look.py` builds the assets and the map and takes pictures, one Unreal run per step, nothing on screen, and stops.
`python look.py unpack "shots:03,05,dive"` retakes chosen pictures (mind the quotes in PowerShell). `python look.py film:0-211` films a dive recorded from the browser game.

## Where it stands (23 December 2026)

Done: every asset, the map, the lights, the set dressing. Pictures from the same spot as the browser game hold up well.
Not yet: the game code has never been compiled (no C++ tools on the PC yet), and the people in the pictures have only been seen in their rest pose; the fix is in and waits for the next run.

## Controls

WASD move, mouse look, left click fire, **right click slow motion and nothing else, Space jump and nothing else** (a dive on the run),
R reload, wheel or Q / E change gun, Backspace back to the last checkpoint. Pads work too: right trigger fire, left shoulder slow, A jump.

## Rules that carry over

British English for players. No blood. No names, places, logos or lines from any other game or film. Every number a designer would touch lives in `Content/Data`.
