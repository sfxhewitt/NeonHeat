# Working on this folder

- Read README.md first. This is the Unreal test of Lantern Row; `apps/slowburn` is the shipped game and its tuning files are the source of truth.
- **The PC is shared.** Do everything with nothing on screen (`build.ps1`). Anything that works the graphics card or opens a window waits until the PC has been untouched for 15 minutes. If somebody comes back, stop what you started.
- Loop: `build.ps1 -Steps compile` until clean, `-Steps content`, `-Steps test`, then look at every picture in `Shots/` and read `Shots/report.txt`. Judge it like a player: what are the three weakest things? Fix those, go round again.
- The code was first written on a machine without Unreal. Expect the first compile to turn up wrong API names: fix them at the root, keep the design.
- Content is made by `Scripts/build_content.py` only. If something needs changing in a material or the map, change the script and run that step again (`-Steps content -ContentSteps materials,map`).
- `Saved/content_report.txt` lists every property this engine version did not accept: deal with each one.
- Do not install anything, accept any licence or sign in to anything without Danny saying so in chat.
- Commit to the branch `slowburn-unreal`. Never commit `Import/`, `Content/Slowburn`, `Content/Maps` or anything of Epic's.
