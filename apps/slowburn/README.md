# NEON HEAT: SLOWBURN

A third-person slow-motion shooter set in Vey City, after the events of NEON HEAT. Its own app, beside the original. **Desktop first** (the owner's call, 22 Dec 2026, after playing it on a PC); phones come second.

- **Play:** https://sfxhewitt.github.io/NeonHeat/slowburn/ (a PC with a mouse and a graphics card)
- **Run:** `pnpm slowburn` (http://localhost:5199), **build:** `pnpm slowburn:build`, **test:** `pnpm test`, `pnpm slowburn:e2e`
- **How it is built:** [`SPEC.md`](SPEC.md) (design, art direction, formats, budgets). Module interfaces: `src/core/contracts.ts`.

| At a desk | Gamepad | Does |
|---|---|---|
| WASD, mouse | sticks | run, look |
| left click | right trigger | shoot |
| **right click** | left bumper | slow motion on and off, nothing else |
| **Space** | A | dive the way you run; a hop when standing still |
| R, Q or wheel, 1 to 5 | X, Y | reload, next gun, pick a gun |
| Esc | Start | pause |

| Folder | What |
|---|---|
| `src/game` | the rules: Runner, guns, Slowburn clock, camera, aiming, score, level flow |
| `src/physics` | Jolt world, ragdolls, breakable glass and props |
| `src/anim`, `src/ai` | animation and aiming; foes, squads, encounters, boss |
| `src/render`, `src/render/post`, `src/fx` | lighting, materials, reflections; bloom, haze and the Slowburn look; particles, glass, rain |
| `src/input`, `src/ui`, `src/audio` | touch, HUD and menus; music and sound |
| `blender` | the scripts that make every model and level. Levels, guns and props are built in Blender and baked in Cycles; the characters are shaped, rigged and painted by our own Python, with Blender used for unwrapping, occlusion and clean-up. `blender/lib/README.md` is the level guide, `blender/blendfiles.py` writes editable .blend files |
| `content` | every tuning number and the story lines |
| `labs` | test page per module; `labs/game.html` is the whole game without sound |

Handy URL options: `?level=lantern|choir|tower|helipad|testroom`, `&play` (skip the title), `&tier=low|mid|high|max`, `&bot` (it plays itself), `&god`, `&heatwave`, `&still` (nothing moves until `__lab.step(seconds)`).
Rebuild a level: `python3 blender/levels/lantern.py final` (needs `pip install bpy xatlas`).
