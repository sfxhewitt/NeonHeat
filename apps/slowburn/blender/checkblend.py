"""Open .blend files the way a stranger would (fresh Blender, scripts off), list what is in them and render one small picture of each.
    python3 blender/checkblend.py <out dir> file.blend [...]        levels also get one from another camera and one lit by their own lamps"""
import os
import sys
import time
import bpy


def shoot(path, w, h, spp):
    r = bpy.context.scene.render
    r.engine = 'CYCLES'
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    bpy.context.scene.cycles.samples = spp
    r.image_settings.file_format, r.filepath = 'PNG', path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path)
    px = im.pixels[:]
    return sum(px[0::4]) / (w * h), max(px[0::4])


def check(path, out):
    t = time.time()
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    sc, name = bpy.context.scene, os.path.splitext(os.path.basename(path))[0]
    kinds = {}
    for o in bpy.data.objects:
        kinds[o.type.lower()] = kinds.get(o.type.lower(), 0) + 1
    loose = [i.name for i in bpy.data.images if i.source == 'FILE' and not i.packed_file]
    bad = [f'{o.name}: {d.data_path}' for o in [*bpy.data.objects, *bpy.data.lights, *bpy.data.node_groups] if o.animation_data for d in o.animation_data.drivers if not d.driver.is_valid]
    print(f'{name}: {os.path.getsize(path) / 1e6:.1f} MB, {kinds}, {len(bpy.data.materials)} materials, {len(bpy.data.images)} pictures ({len(loose)} not packed), actions {[a.name for a in bpy.data.actions]}, notes {"READ ME" in bpy.data.texts}, broken drivers {len(bad)}')
    for i in loose + bad:
        print('  !', i)
    arm = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    if arm and bpy.data.actions.get('Jog_Fwd_Loop'):  # prove the skinning, not just the bind pose
        a = bpy.data.actions['Jog_Fwd_Loop']
        arm.animation_data_create().action = a
        if a.slots:
            arm.animation_data.action_slot = a.slots[0]
        sc.frame_set(6)
    level = 'baked_light' in sc
    print('  mean, peak', [round(x, 3) for x in shoot(os.path.join(out, f'{name}.png'), *((480, 220, 16) if level else (420, 420, 24)))], end='')
    if level:
        first, cams = sc.camera, sorted((o for o in bpy.data.objects if o.type == 'CAMERA'), key=lambda o: o.name)
        sc.camera = cams[len(cams) // 2]
        print(f'; from {sc.camera.name}', [round(x, 3) for x in shoot(os.path.join(out, f'{name}_2.png'), 480, 220, 16)], end='')
        sc.camera = first
        sc['baked_light'] = 0.0
        sc.update_tag()
        bpy.context.view_layer.update()
        lamp = next(L for o in bpy.data.objects if o.type == 'LIGHT' and 'KEY' not in o.name for L in [o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data])
        print(f'; switch off: a lamp now has {lamp.energy:.1f} W, bounces {sc.cycles.diffuse_bounces}; mean, peak', [round(x, 3) for x in shoot(os.path.join(out, f'{name}_lamps.png'), 480, 220, 16)], end='')
    print(f'  ({time.time() - t:.0f}s)', flush=True)


if __name__ == '__main__':
    os.makedirs(sys.argv[1], exist_ok=True)
    for f in sys.argv[2:]:
        check(os.path.abspath(f), os.path.abspath(sys.argv[1]))
