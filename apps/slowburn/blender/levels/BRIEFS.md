# Level briefs

Read `SPEC.md` (2, 3.1, 4, 5, 6) and `blender/lib/README.md` first. One script per level: `blender/levels/<id>.py`, split into helper modules under `blender/levels/<id>/` if it grows.

**What makes a good SLOWBURN level**
- It is a playground for thrown bodies. Every fight space needs, in every direction a body could fly: something to smash through (glass, stalls, shelves of bottles), something to fold over (rails, counters), something to splat on (a wall with character), something to fall off. Leave clear flight lanes of 8 to 14 m between them. No clutter at ankle height in the lanes.
- The camera sits 2.8 m behind and 0.6 m right of the player at 1.6 m, 52 degree vertical field of view, very wide (2.17:1). Compose for that: verticals at the edges, a strong vanishing point, a landmark glowing at the far end of every view, reflections in the floor. Ceilings and cables matter little below 3 m; keep them higher so the camera never clips.
- Readable: foes stand against lighter or glowing backgrounds. No pitch-black corners, no flat even light either: pools of light with gaps between.
- Dressing density: from any standing point the player should see at least three storeys of detail (near prop, mid sign or stall, far architecture). Break every long straight edge. Vary, layer, make it lived in. Rain-streaked, sticker-covered, cabled, patched.
- Low cover every 5 to 7 m for foes, but always with a gap the player can flank or dive through.
- Colliders are simple boxes and hulls; decorative bits have none. Doors and arches at least 1.4 m wide for play.
- Budget: 200k triangles visible, 260k in total; lightmap 2048; download 6 MB; at most 70 props placed, 14 glass panes, 16 volumetric lights.
- Encounter ids below are fixed (the story lines hang on them). Waves use `delay`/`whenLeft` so pressure rolls; keep 3 to 8 foes alive. Every encounter's trigger is reached naturally, its checkpoint is just before it. Put `health` near each checkpoint from the second on, `burn` before the biggest fight.

## 1. `lantern`: Lantern Row (outdoor, rain 0.8)
Route about 75 m: **service alley** (3.6 m wide, 12 m; dripping pipes, steam, one failing sign: teaches moving) -> **Lantern Row**, a market street 11 m wide and 34 m long, stalls and awnings down both sides, strings of paper lanterns, shops with lit windows, a parked delivery trike, upper floors with balconies and laundry -> on its left the **noodle bar** (interior 9 x 7 m, glass front, steaming counter with stools, bottle shelves, open to the street at both ends) -> **Shrine Square** (22 x 19 m; a small rain shrine with a lantern tree in the middle, wet steps, shuttered shops) crossed by a **footbridge** 3.5 m up with low rails, reached by stairs -> **tram gate** (tall neon arch, turnstiles, exit).
Light: magenta (group 0, one big failing sign), cyan (group 1), warm lanterns (steady, base), key light = a cold floodlight on the footbridge raking the wet square, with shafts.
Encounters (all `rustmouth`): `row` 3 gunners then 2 rushers + 1 gunner; `noodles` 2 shotgunners + 2 gunners bursting out through the glass, then 3 gunners from the far end; `square` 3 gunners on the bridge + 2 rushers, then 2 shotgunners + 3 gunners, then 4 rushers; `gate` 1 heavy + 3 gunners, then 3 gunners.
Pickups: `hornet` on a crate after `row`; `loudhailer` on the noodle bar counter.

## 2. `choir`: The Choir Loft (indoor, club)
**Mirrored lobby** (11 x 9 m; cloakroom counter, velvet rope, mirror panes that shatter) -> **neon throat** (a corridor of light arches, 3.6 m wide, 10 m) -> **the Loft** (26 x 24 m, 8 m high): sunken LED dance floor 11 x 11 m, 40 m of light tube overhead in geometric rings, long bar with a wall of lit bottles, stage with a huge screen and organ-pipe light columns, booths, gallery on three sides at 3.7 m with glass rails, two staircases -> up to the **VIP gallery** (velvet lounge behind glass overlooking the floor, tank of glowing water) -> back down behind the **stage** to the loading door (exit).
Light: group 0 magenta `beat`, group 1 violet-blue `sweep`, group 2 gold `pulse`; low steady base so the club never goes fully dark; key light = a white-violet spot from the rig on the dance floor with heavy shafts. Floor under everything is polished black or LED glass: reflections are the show.
Encounters: `door` (choir) 2 gunners + 1 shotgunner; `floor` (choir) 4 gunners, then 3 rushers + 2 gunners, then 2 shotgunners + 4 gunners with 2 of them on the gallery; `gallery` (kurogane) 2 snipers across the void + 3 gunners + 1 shotgunner; `stage` (kurogane) 2 heavies, then 4 gunners + 2 rushers.
Pickups: `longshot` in the VIP gallery.

## 3. `tower`: Kurogane Tower (indoor, monumental)
**Entrance** (glass facade with revolving door, rain outside, 14 x 7 m vestibule, security arches) -> **the Atrium** (34 x 26 m, 13 m high): eight marble columns with panels, a 9 m reception desk under the red square mark, a **water wall** down one side, black mirror floor with white inlay lines, planters, benches, a marble sculpture, freestanding glass partitions, gates -> wide stairs to the **mezzanine** (4.2 m up; three glass meeting rooms with tables, chairs and screens; low glass rail over the atrium) -> **lift hall** (12 x 9 m, six brushed-metal lifts, two of them open during the fight; exit is the last lift).
Light: cool white shafts through tall slots (key light, strong volumetrics), red accents (group 0 `steady`, goes to `strobe`-like pulse in `lifts`), group 1 cold blue city light through the facade, group 2 warm desk and meeting-room light. Restraint: few colours, huge contrast, everything reflects.
Encounters (all `kurogane`): `doors` 3 gunners behind the arches; `atrium` 4 gunners, then 2 shotgunners + 3 gunners + 1 sniper on the mezzanine, then 1 heavy + 4 gunners; `mezz` 4 gunners in the meeting rooms + 2 rushers, then 3 shotgunners; `lifts` 2 heavies from one lift, then 5 gunners from two more.
Pickups: `shunt` on the reception desk after `atrium`.

## 4. `helipad`: the roof (outdoor, storm, rain 1, strong wind)
**Stair head** -> **plant deck** (22 x 14 m; AC units, ducts, tanks, aerial mast with red beacons, puddles) -> up a wide ramp to the **helipad** (octagonal deck 28 m across, raised 1.6 m, edge lights, painted markings, safety net, low rails, a grounded aircraft of our own design at the far edge with its cabin lit, stacks of cases, light towers) against a giant back-lit red KUROGANE sign and, below and beyond, the city: a painted-with-geometry skyline of lit towers in fog.
Light: group 0 lightning (`strobe`, used sparingly by the game), group 1 red beacons `pulse`, group 2 pad edge lights cyan-white `beat`; key light = a floodlight tower across the pad with long shafts through the rain.
Encounters (`kurogane`): `plant` 4 drones, then 3 gunners + 2 drones, then 1 sniper on the tower + 3 gunners; `auditor` 1 boss, then (whenLeft 1, delay 25) 3 drones, then 3 gunners.
