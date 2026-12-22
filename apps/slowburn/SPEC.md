# NEON HEAT: SLOWBURN (build spec)

> **Changed 22 Dec 2026: desktop first.** The owner played it on a PC and chose that; phones come second. At a desk right click is slow
> motion and nothing else, Space is jump (a dive on the run) and nothing else. Touch keeps one button for both, as described below.

A landscape, third-person slow-motion shooter set in **Vey City**, the world of NEON HEAT. New app, own look,
same universe. Everything is original: no name, character, place, line, layout, logo, tune or level from any other game or
film, in code, comments, art or copy. (`tests/unit/ip-rules.test.ts` scans this folder.) British English in player-facing text.

## 1. The game in one page

**Fantasy.** You are the Runner: a courier in a pearl-white rain coat with a stolen reflex chip behind your ear. Kurogane has
taken Vesper. You go and get her back, one long wet night, through three places and up onto a roof.

**The hook: SLOWBURN.** One button. The world drops to about a sixth of its speed; you do not. Push the stick when you press it and
you *dive* that way, guns up. Touch anyone on screen and you put rounds in them; touch them again while they are in the air and
you put in more. Every hit jolts the body and is *banked*. When time snaps back, everything banked lets go at once and they are
**hurled** through the noodle bar, the window, the balcony rail. Over the top on purpose. Never gory: sparks, glass, chrome dust and neon, no blood.

**Loop.** Enter a space, fight breaks out, Slowburn, juggle people through the scenery, the last one gets a slow orbiting
camera, move on. Knock-outs refill the BURN meter. Style is scored. Between areas pick one of three chip upgrades.
Four levels of 3 to 5 minutes plus HEATWAVE (endless waves in any cleared level).

| Level | id | Place | Look | Foes |
|---|---|---|---|---|
| 1 Lantern Row | `lantern` | rain-soaked market alley, noodle bar, small square with a shrine and a footbridge | magenta, cyan and warm paper lanterns on wet asphalt; steam; rain | Rustmouth scrappers for hire (acid yellow, triangles) |
| 2 The Choir Loft | `choir` | Mother Lune's nightclub, seized: mirrored lobby, two-storey dance floor with LED floor, bar, stage, VIP gallery | deep violet and magenta, lasers, light that pulses to the music, gold trim | Choir turncoats (magenta, circles) and guards |
| 3 Kurogane Tower | `tower` | black-and-white marble lobby, eight columns, water wall, reception, glass mezzanine, lift hall | cold white shafts through three storeys of glass, red accents, mirror-black floor | Kurogane guards (red, squares), heavies, snipers |
| 4 Helipad | `helipad` | rooftop in a storm: pad with lights, plant room, aerials, giant sign | blue lightning, red beacons, sheets of rain, city glow below | the Auditor (boss, exo-frame), drones |

People: **Litany** (Null Saints, your voice in the ear, dry), **Vesper** (Glasshounds, the one we rescue), **Mother Lune**
(Velvet Choir, "darling"), **Gaffer Odge** (Rustmouth), **Mr Sato-Reyes** (Kurogane, polite and awful). Voice: short, dry, funny.

## 2. Art direction

Reference feeling: a wet city at 3 a.m. photographed on fast film. Realistic materials and light, stylised shapes and colour.
- **Dark, never murky.** Near-black blue-violet base (#0b0d1a). Every frame has one dominant neon, one opposing accent and one warm
  practical. The Runner is pearl white so the neon paints them. Foes are dark with one bright faction light.
- **Faction light = shape + colour**: Glasshounds/Runner cyan #2bf0ff diamond; Rustmouth acid #e6ff2b triangle; Choir magenta #ff2bd6 circle; Kurogane red #ff3b4e square.
- **Surfaces tell you it rained / it is expensive / it is loud**: puddles, drips, condensation; polished marble with fingerprints; LED glass.
- **Silhouette first, bevels always.** No raw boxes in shot: edges bevelled, planes broken by trims, pipes, cables, vents, signs, stickers.
- **Scale**: person 1.81 m; door 2.2 x 1.1; storey 3.6 to 4.2; counter 1.05; low cover 1.05 to 1.15; high cover > 1.9; corridor >= 3 m; combat spaces >= 12 m across so bodies can fly.
- Signs: invented shop names in English, single correct kanji allowed (Noto Sans CJK is installed), plus invented glyph marks. No real brands.

## 3. Technical shape

Vite + TypeScript (strict, `noUncheckedIndexedAccess`), three.js 0.180 `WebGLRenderer` (WebGL 2), Jolt Physics (WASM), Recast nav mesh,
Web Audio, HTML/CSS overlay. Target: iPhone 17 Pro Max in Safari at 60 fps (tier `max`), scaling down to ordinary phones.
Interfaces: **`src/core/contracts.ts`** (read all of it; do not edit it: message the lead if something is missing). Events: `src/core/events.ts`. Maths and seeded RNG: `src/core/math.ts`.

```
src/core      contracts, events, maths            lead
src/game      loop, Runner, weapons, Slowburn, camera, scoring, flow   lead
src/assets    loaders, greybox test arena         lead
src/physics   Jolt world, ragdolls, props, glass  PHYS
src/anim      clips, blending, IK, coat           ANIM
src/render    renderer, materials, light, views   RENDER
src/render/post   volumetrics, bloom, grade, Slowburn look   POST
src/fx        particles, tracers, decals, glass shards, rain  FX
src/ai        nav, enemies, drones, boss, encounters   AI
src/input src/ui   touch, HUD, menus              UI
src/audio     + tools/audio, public/assets/audio  AUDIO
blender/lib   nhkit: build, unwrap, bake, export  KIT
blender/textures  public/assets/textures          TEX
blender/characters, weapons, props, levels        art agents
content/*.json    all tuning numbers; each module owns <module>.json
labs/<module>.html + .ts   each module's test page
```

**Units and axes.** Runtime: metres, +Y up, characters face +Z at yaw 0, left is +X. Blender: Z up, character faces -Y; a Blender point (x, y, z) is (x, z, -y) at runtime.

**Rig.** `content/rig.json`: 22 bones, T-pose, *translation-only bind pose* (bone axes = model axes). Skinning matrix = T(p) R(q) T(-restHead).
Names and order = `BONES` in contracts. Models may add bones after those (coat chains), listed in `characters/<id>.json` as
`{"extraBones":[{"name","parent","head":[x,y,z]}],"chains":[["coat_bl1","coat_bl2","coat_bl3"],...]}`. GLB node transforms are ignored at runtime; only joint *names*, vertex joints and weights matter.
Clips: `public/assets/anim/clips.{json,bin}` (Quaternius Universal Animation Library, CC0, converted by `tools/convert_anims.py`): per clip at byte `off`: `frames`x3 float32 hips position, then `frames`x22x4 int16/32767 parent-relative rotations. FK is in the converter's docstring.
`public/assets/characters/mannequin.glb` is a placeholder body on this rig (CC0 base mesh; also the anatomy reference for the character artists).

### 3.1 Light (the headline feature)

Baked path-traced light carries the look; a few real-time lights make it alive.

1. **Lightmap** (`lightmap.base`): Cycles diffuse direct + indirect of all steady lights, no albedo. Stored `sqrt(E/range)` in 8-bit RGB; decode `E = c*c*range`. Lit diffuse = `albedo * E`.
2. **Group map** (`lightmap.groups`): three *monochrome* baked light groups in R, G, B, same encoding with `groupRange`. At runtime `E += g[i]^2*groupRange * uGroupColors[i]`, so bounced light flickers, pulses to the music and changes colour. This is the club trick.
3. **Probe volume** (`probes.bin`) for everything that moves, and for normal-map direction on static surfaces. Four volumes of `dims` RGBA16F texels one after another (x fastest, then y, then z): R(c0,cx,cy,cz), G, B, then groups(A,B,C,validity). `E(n) = max(0, c0 + cx*n.x + cy*n.y + cz*n.z)` in lightmap units. Static surfaces multiply lightmap by `clamp(E(nDetail)/E(nGeom), .4, 2.5)` so bumps read in baked light.
4. **Key light** (`keyLight`): the one real-time shadowed light. Direct at runtime (static + dynamic casters), only its *bounce* is in the lightmap. Also feeds the volumetric shafts, so silhouettes cut the beams.
5. **Soft grounding**: a top-down depth map of moving things around the camera darkens baked light under and beside them, softer with height. No floating bodies.
6. **Dynamic lights**: pooled point lights (muzzle flash, explosions) in the material loop. No three.js lights anywhere.
7. **Reflections**: planar reflection of the best `floors` plane, blurred by roughness and distance, broken by puddle mask, ripples and fresnel; box-projected prefiltered cubemaps captured at load for everything else.
8. **Emissives** are HDR (core 6 to 20) and feed bloom. Exposure: a white wall in a normally lit spot lands near 0.35 to 0.6 before tone mapping.

**level.glb** node classes (attributes as three loads them, lower case):
- `static_*`: `position normal uv` (tile UVs, already scaled: 1 unit = one texture repeat) `uv1` (lightmap) `color` (rgb tint, a = wetness 0..1) `_mat` (material layer).
- `emit_*`: `position normal uv color` (rgb, a = intensity/32) `_fx` `_grp` (-1..2: also multiplied by that light group) `_neon` (id or -1; goes dark when shot out).
  `_fx`: 0 steady, 1 failing flicker, 2 slow pulse, 3 chase along uv.x, 4 LED floor tiles (uv in tiles, reacts to beat), 5 equaliser bars, 6 screen or advert from the signage atlas (uv), 7 scrolling ticker from the atlas.
- `decal_*`: alpha quads from the signage atlas (`uv`), `color` tint, lit by probes. `gate_<id>`: moving door, lit by probes, attributes as static minus `uv1`. `glass_*`: unbreakable transparent surfaces.

**Material layers** `public/assets/textures/materials.json` + two 1024 px texture arrays (one image per layer): albedo RGB, and NRM (normal.x, normal.y, roughness). Per layer: `name metal metres normal wetness surface`. Names (fixed order):
`asphalt, concrete, concrete_panel, paving, brick, metal_painted, metal_brushed, metal_plate, corrugated, marble_black, marble_white, wood_dark, velvet, tiles, plaster, carpet, rubber, brass, gravel, leather`.
**Signage atlas** `signage.(avif|png)` 2048 + `signage.json` `{name:{u0,v0,u1,v1,kind}}`: posters, shop signs, screens, stickers, grime, stains, arrows.

### 3.2 Slowburn and bodies
- World scale ~0.16, Runner ~0.45, camera and aim real time. Ease in 0.12 s, out 0.25 s. Meter lasts ~5 s real; knock-outs refill it.
- Physics is stepped by `worldDt`, so in Slowburn it takes tiny steps: smooth, no interpolation.
- **Ragdolls are the star.** Jolt bodies with swing-twist limits and motors. Living foes get flinches; the finishing hit (or any big hit) makes a ragdoll that carries on being hittable. Per hit: whole-body push + lift + a whip at the struck bone + spin. Airborne bodies hang (gravity 0.55 in Slowburn) and each new hit pops them up again. Banked hits release on exit: up to ~16 m/s. Bodies smash glass, scatter props, bowl over living foes, fold over rails, slide down walls and leave cracks. Light *tone* keeps them acting (arched back, flailing) rather than a dropped coat.
- Exaggerated, readable, never broken: no stretching joints, no jitter, no bodies through walls or floors, no NaNs, ever.

### 3.3 Controls (phone first)
- Left thumb: floating stick anywhere on the left. Right thumb: drag anywhere to look. **Touch an enemy to shoot them; keep the finger on to keep firing; tap anything to shoot it.** Auto-fire when the reticle rests on a foe (setting). One big button, bottom right: SLOWBURN, with the meter as its ring. A small weapon chip. Pause in the corner. Nothing else on screen.
- Safe areas respected; iPhone landscape 956 x 440 CSS px, DPR 3; works rotated when the phone is locked to portrait (see `packages/ui/src/screen.ts` in the original game).

## 4. Budgets (tier max on the target phone)
Main pass <= 120 draw calls, <= 350k triangles; reflection pass <= 60 calls. Runner <= 16k triangles, foes <= 9k, weapons <= 3k, props <= 1.2k. Level visible <= 200k. GPU memory <= 400 MB.
Downloads: first play <= 16 MB in total; each further level <= 6 MB. Sim + game <= 5 ms per frame on the phone's CPU. No per-frame allocation.

## 5. Working on the shared machine (read this twice)
Everyone shares ONE machine: 2 cores, 7 GB, no GPU, one working tree at `/home/claude/neonheat` (branch `slowburn`).
1. **Only touch files in your own folders.** Never edit `contracts.ts`, another module, `package.json` or the original game. Need something changed? Work round it and say so in your final report.
2. **No git commands that change anything** (no add, commit, checkout, stash, reset, clean). The lead commits.
3. **Heavy work goes through the queue**: `tools/heavy.sh blender python3 x.py`, `tools/shot.sh <url> ...` (captures, already queued), `tools/heavy.sh cpu <anything over 20 s>`. Queue time counts towards a command's timeout: use long timeouts (600000 ms) or run it in the background and carry on writing. Never loop captures blindly: write code first, look when there is something to see. Film strips at 480x220, beauty shots at 956x440.
4. The dev server is already running at http://localhost:5199 (no hot reload). Do not start another, do not kill anything you did not start.
5. **Labs**: `labs/<you>.html` + `.ts` drive only your module (use `greybox()` and the mannequin until real art lands). Expose `window.__lab = { ready, step(sec), render() }`; with `?still` never run your own loop. Import other modules only through contracts, with small local stand-ins.
6. Scratch and review images go in `/tmp/nh/<you>/`, never in the repo. Downloads: only CC0 (ambientCG, Poly Haven, Quaternius) and list every file in `assets-licences/<you>.md` (file, source, licence, URL).
7. Blender is the `bpy` module (5.3) in system Python: `python3 script.py`. EEVEE takes a minute a frame in software: preview with Workbench (0.5 s) or Cycles CPU at low samples with denoising (480x270 at 32 spp: 3 s).
8. `pnpm -s typecheck` from `apps/slowburn` must be clean **for your files**; others' half-written files may complain. ESLint: `cd ../.. && pnpm -s exec eslint apps/slowburn/src/<you>`.
9. Unit tests go in `/home/claude/neonheat/tests/unit/slowburn/<you>.test.ts` (vitest, Node). Fast ones only.

## 6. Quality bar
"Good for something made by a script" is a fail. Look at your own output (Read the PNG), write down the three weakest things, fix them, and do that at least three times before you call it done. Judge at phone size and in motion, not only in close-up. If it would not look or feel at home in a premium 2026 phone game, it is not finished.
Final report to the lead: under 250 words. What exists and where, how to call it, numbers measured, what is still weak, anything you need from others. No pasted code.
