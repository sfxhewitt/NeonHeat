"""Asks the engine a few questions about the people and writes the answers to Saved/probe.txt."""
import json
import sys
import traceback
from pathlib import Path

import unreal as ue
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'Scripts'))
out = []


def say(*a):
    out.append(' '.join(str(x) for x in a))
    (ROOT / 'Saved/probe.txt').write_text('\n'.join(out), encoding='utf-8')


try:
    import sbset
    ue.get_editor_subsystem(ue.LevelEditorSubsystem).new_level('/Temp/Probe')
    d = json.loads((ROOT / 'Import/dive.json').read_text())
    for who in ('runner', 'scrapper'):
        m = ue.load_asset(f'/Game/Slowburn/Characters/SK_{who}')
        b = m.get_bounds()
        say(who, m, 'bounds', b.origin, b.box_extent, 'mats', [str(x.get_editor_property('material_slot_name')) + '=' + str(x.get_editor_property('material_interface')) for x in m.get_editor_property('materials')])
    extra = json.loads((sbset.DATA / 'bodies.json').read_text())
    body = sbset.Body('runner', d['bones'] + [x['name'] for x in extra['runner']['extraBones']])
    c = body.c
    say('component', c, 'asset', c.get_skinned_asset() if hasattr(c, 'get_skinned_asset') else c.get_editor_property('skinned_asset'), 'visible', c.is_visible(), 'bones', c.get_num_bones())
    say('names', [str(c.get_bone_name(i)) for i in range(c.get_num_bones())])

    def show(tag):
        for n in ('hips', 'head', 'hand_r'):
            say(tag, n, c.get_bone_transform_by_name(n, ue.BoneSpaces.COMPONENT_SPACE), '|| socket', c.get_socket_transform(n, ue.RelativeTransformSpace.RTS_COMPONENT))
    show('rest')
    h = d['frames'][46]['hero']
    body.pose(h['p'], h['q'])
    show('posed')
    say('nudge', sbset.Body.how, 'failed' if getattr(sbset.Body, 'failed', False) else 'works')
    say('want hips', sbset.P(h['p'][0:3]), 'head', sbset.P(h['p'][15:18]))
    say('actor', body.a.get_actor_location(), 'comp', c.get_world_transform(), 'root', body.a.root_component)
    many = sbset.Many('/Engine/BasicShapes/Sphere', '/Game/Slowburn/Materials/M_Hot', 5, 4)
    many.show([(ue.Transform(ue.Vector(1, 2, 3), ue.Rotator(0, 0, 0), ue.Vector(1, 1, 1)), (1, 1, 1, 5))])
    say('pool', many.c, many.c.get_instance_count(), many.c.get_instance_transform(0, True))
    if 0: say('methods', [x for x in dir(c) if any(k in x for k in ('pose', 'bone', 'refresh', 'tick', 'skinned', 'asset', 'dirty', 'update'))])
except Exception:                                       # noqa: BLE001
    say(traceback.format_exc())
