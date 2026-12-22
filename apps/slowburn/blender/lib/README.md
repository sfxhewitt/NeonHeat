# nhkit: scripting SLOWBURN levels

A level is one readable Python script. It places bevelled geometry, lights and gameplay markers; nhkit previews it, bakes the light and exports what the game loads.

**Axes:** Blender's. Metres, degrees, Z up. *Fronts face -y at rot 0.* `rot` is degrees about Z, `(x, y, z)`, or the side a thing should face: `'+x' '-x' '+y' '-y'`.
**Loc:** things stand on `loc` (middle of the underside); wall things hang at `loc` on the wall surface and stick out towards -y.

```python
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'lib'))
from nhkit import Level

L = Level('lantern', 'Lantern Row', 'Rain, noodles, trouble', bounds=((-8, -14, 0), (8, 10, 8)), ambience='street')
L.group(0, 'magenta', 'flicker', min=0.3)        # up to three animated groups: steady flicker pulse beat strobe sweep
L.group(1, 'cyan')
L.sky('#141a38', 0.35)                           # light from the open sky, baked
L.fog('#141830', density=0.02)
L.weather(rain=1.0, wind=(0.6, 0.2))
L.key_light((5, -6, 15), (-1, 0, 0), 'moon', light=220, angle=36)     # the one real-time shadowed light

with L.chunk('street'):                          # one chunk = one draw call per class; use 4 to 10 per level
    L.floor((-8, -14), (8, 10), mat='asphalt')   # slab + collider + mirror plane, wet = 1
    L.trim([(5, -14, 0), (5, 10, 0)], 'kerb', mat='concrete')
    L.grate((0, -3, 0), glow='cyan', group=1)

with L.chunk('shops'), L.style(mat='brick', wet=0.4, grime=0.5):      # style = defaults for everything inside
    w = L.wall((-8, 6), (8, 6), 7, t=0.3, openings=[(4, 1.1, 2.2), (10, 2.6, 1.6, 0.9)])   # (at, width, height, sill)
    with L.at(w.hole(0)):                        # origin: foot of the hole, middle of the wall
        L.door((0, -0.1, 0), lamp='red')
    with L.at(w.hole(1)):
        L.window((0, -0.05, 0), 2.6, 1.6, glass='lit', cols=3)
    with L.at((2, 5.85, 0)):                     # on the wall face
        L.awning((0, 0, 2.75), 3.2)
        L.neon_text('NOODLES', (0, 0, 3.2), 0.55, 'magenta', group=0, plate='metal_painted')
        L.ac_unit((3.6, 0, 3.6))
    L.shutter((-1.4, 5.85, 0), 1.8, 2.5, open=0.2)

with L.kit() as stall:                           # record once...
    L.counter((0, 0, 0), 2.2, light='warm')      # counters and barriers bring their own cover points
    L.lamp('lantern', (0, -0.4, 3.2), drop=0.6)
L.place(stall, (-3, 0, 0), '+x')                 # ...place often
L.place(stall, (3, 2, 0), '-x')
L.barrier((0, -4, 0), 2.6, stripe='amber')
L.glass((4, 0, 0), 2.4, 2.4)                     # breakable
for i in L.array(3, (0.8, 0, 0), start=(-6, -6, 0)):
    L.prop('crate', (0, 0, 0), i * 15)
L.cables((-8, 2, 5.5), (8, 3, 5.8), 5)

L.start((0, -12, 0), yaw=180)                    # yaw 0 looks along -y; or face=(x, y)
L.exit((-4, 5, 0))                               # in front of the door: doors are solid, so the exit goes before them
L.spawn('a1', (-4, 4, 0), face=(0, -8))
L.spawn('a2', (4, 4, 0), face=(0, -8))
L.encounter('e1', 'Clear the row', ((-8, -8), (8, 5)), [(0, 0, 'gunner@a1 a2'), (12, 1, 'rusher@a1, shotgunner@a2')])
L.view('street', (1, -13, 2.2), (0, 4, 2), hero=(0, -9.5, 0, 180))    # hero = a stand-in Runner for scale
if __name__ == '__main__':
    L.main()
```

## Commands (from `apps/slowburn`; always through the queue)
| | | estimate, idle machine |
|---|---|---|
| `python3 blender/levels/x.py plan` | annotated floor plan in `/tmp/nh/<id>/plan.png` (light: no queue needed) | 2 s |
| `python3 blender/levels/x.py clay street` | shapes only, flat colours, no light (no queue needed) | about 6 s |
| `tools/heavy.sh blender python3 blender/levels/x.py look street` | 480 x 220, for iterating | about 5 s |
| `... view street` | 960 x 440, for judging | 15 to 25 s |
| `... walk` | contact sheet of every `L.view` | about 8 s a view |
| `python3 blender/levels/x.py none` | exports without light, for walking through the layout in the game | about 30 s |
| `... draft` / `mid` / `final` | 512 / 1024 / 2048 px lightmap: **KIT runs these**, one level at a time in the bake lane | see "Status" |
| `python3 blender/levels/x.py blend` | the whole level as an editable Blender file, `/tmp/nh/blend/<id>.blend`: named objects, materials, lamps, cameras, the installed bake. Run it after a bake | 20 s to 2 min |
| `python3 blender/levels/x.py light street` | after a bake: only the baked light, on grey surfaces (no queue needed) | about 3 s |
| `tools/heavy.sh blender python3 blender/levels/x.py game street` | after a bake: baked light, materials, reflections, live key light and air. The closest to the game | about 20 s |

Times are worked out from CPU time on a small test scene; with everyone working, expect several times that plus the queue. Previews are path traced with the game's textures; fog, halos, shafts and bloom are painted on and only approximate POST's. They render steady lights and groups at full brightness.

## Shapes: all take `mat tint wet collide shadow chunk lm uv uvrot vary grime divide`
`box(loc, size)` `span(lo, hi)` `slab(lo, hi, z)` `floor` `wall(a, b, h, t, openings, align)` `room(lo, hi, h, doors=[(side, at, w, h, sill)])` `prism(outline, depth)` `cylinder(loc, r, h)` `sphere` `lathe([(r, z)...])` `sweep(shape, path)` `tube(path, r, elbow)` `sheet(fn, nu, nv)` `mesh(verts, faces)` `text(text, loc, height, font)`
- `mat`: the 20 names in SPEC 3.1. `tint` multiplies the texture: `'#rrggbb'`, a palette name, linear rgb, or a function of (x, y, z) together with `divide=1.5`.
- `collide`: boxes, slabs and walls collide by default, other shapes need `'box'` or `'hull'`. Fixtures bring their own.
- `lm`: lightmap density. 1 normal, 0.5 high up, 0.25 clutter, 1.5 only where the camera lingers.
- `with L.at(loc, rot)`, `L.style(...)`, `L.chunk(name)`, `L.mirror(x=0)` (lettering stays readable), `L.array(n, step)`, `L.kit()` / `L.place` / `L.place_many`.

## Fixtures
**Structure** `column(style=square round fluted octagon steel)` `stairs(style=solid metal, rails='lr')` `ramp` `railing(style=bars cables glass mesh plain)` `beam` `truss` `trim(kind=skirting step cornice dado coping angle kerb channel)` `tiled_roof` `shrine_gate`
**Openings** `door(style=steel panel wood slats)` `window(glass=dark lit break fixed None)` `shutter(open=0..1)` `awning` `curtain`
**Walls** `pipe` `conduit` `duct` `cable` `cables` `vent` `fan` `ac_unit` `fuse_box` `ladder` `panels` `greeble(seed)` `bolts`
**Ground** `barrier` `counter` `shelf(bottles=0..1)` `bench` `planter` `bollard` `grate`

## Light
`light=` is the brightness of a white wall 1 m away, straight ahead (falls with distance squared). A normally lit wall should land at 0.35 to 0.6. For tubes it is *per metre*. `intensity=` is only how bright the thing itself looks (tubes 8 to 14, screens 2 to 4).
`neon_tube` `neon_text(font=None | 'kanji' | 'sans')` `glow_text(font='black' | 'kanji_black')` (solid letters with a lit face: best from afar) `neon_shape(circle triangle square diamond ...)` `lamp(kind)` with pendant, lantern, tube, strip, bulkhead, flood, spot, beacon, street, bulb; `lantern_string` `glow_panel` `screen(region)` `sign_box(region)` `led_floor` `equaliser` `decal(region)` `point_light` `spot_light` `area_light`
Every one registers its own fog halo, glint and shootable neon. `group=0..2` puts it in an animated group. `region` = a name in `signage.json`.

## Gameplay
`start` `exit` `spawn` `cover(loc, threat)` `pickup` `prop(type)` `encounter(id, title, trigger, waves, gates, checkpoint)` `gate` `story` `reflection_probe(loc, lo, hi)` `collider` `hull`
Waves are `(delay, when_left, 'kind@spawn spawn, faction/kind@spawn')`. A gate: `with L.gate('g1', loc, size, move): L.shutter(...)`; `move` is how it opens.

## Do
- Block out with `plan` first, then light with `look`, and only then add detail.
- One dominant neon, one opposing accent, one warm practical per view. Leave darkness between them.
- Give every room a `reflection_probe`. Close the shell: light leaks in through gaps between slabs and walls.
- Break big planes: pilasters, trims, pipes, a grime band. Use `vary=0.08` on repeated pieces.

## Don't
- No raw `bevel=0` in shot, no faces lying in the same plane (sink one by 5 mm), no walls thinner than 0.1 m.
- Not more than about 150k triangles, 256 neons, 10 chunks. `shelf(bottles=1)`, `greeble` and `lantern_string` are the heavy ones (4k to 6k each).
- Don't put lettering in a `kit` you scale, and don't tint above 1: pick a lighter material.
- Don't light with `sky` alone; it flattens everything.

## Status
API frozen. Finals run in the cloud from a clean checkout (.github/workflows/slowburn-bake.yml): commit your scripts first, and commit `nhkit/glyphs.json` if you used new letters. Measured here: testroom `mid` 387 CPU-seconds, `final` 1,608, Lantern Row (237k triangles) `mid` 492; peak memory under 1.5 GB.
Bakes save after every 32-sample batch in `/tmp/nh/<id>/bake`: an interrupted one carries on, and one with unchanged geometry and lights only takes the export time (under a minute). Changing the key light re-bakes the steady pass, changing a group's lights only the group pass; moving props, spawns or colliders re-bakes nothing.
A bake refuses to start on: unknown props or signage regions, missing spawns or gates, light groups without `L.group`, no start or exit. `node tools/level_check.mjs <id>` runs at the end of every build; errors must be fixed, warnings read.
