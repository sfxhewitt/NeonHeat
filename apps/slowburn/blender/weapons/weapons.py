"""ARMOURY, part A: ten guns -> public/assets/weapons/weapons.glb + weapons.json + weapons_{albedo,nrm,mask}.avif"""
import os
import sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pipeline  # noqa: E402
import guns_hero  # noqa: E402
try:
    import guns_foe  # noqa: E402
    FOE = guns_foe.FOE
except ImportError:
    FOE = []

PRESETS = {
    'pearl': 'coat:#dfe1e4,.30,.42,#7d828c,dirt=.4', 'graphite': 'polymer:#2b2e35,.52', 'graphite2': 'polymer:#3a3e47,.62', 'gunmetal': 'metal:#50545d,.38,wear=.42', 'steel': 'metal:#a3a8b0,.30,wear=.5',
    'cyan': 'glow:#2bf0ff', 'amber': 'glow:#ff9a1f', 'violet': 'glow:#8f6bff', 'ember': 'glow:#ff4a1c', 'ice': 'glow:#a9f3ff', 'white': 'glow:#fff1dc', 'void': 'void', 'rubber': 'rubber', 'copper': 'copper', 'lens': 'lens',
    'honey': 'coat:#e2961b,.38,.5', 'cream': 'coat:#cfc6b2,.44,.62', 'red': 'coat:#b3261c,.40,.6', 'dark': 'metal:#2d3037,.42,wear=.5', 'black': 'polymer:#17191d,.6', 'olive': 'coat:#4a4f3c,.55,.6', 'slate': 'coat:#3b414d,.5,.55',
    'steel_h': 'metal:#8b9099,.36,wear=.6,heat=.8', 'horn_in': 'metal:#6d6a6c,.42,wear=.35,dirt=.8,heat=.5', 'winding': 'copper:#c06a34,.28', 'chrome': 'metal:#c3c7cd,.12,wear=.2,dirt=.25', 'violet_d': 'glow:#8f6bff,.7', 'reticle': 'glow:#a9f3ff',
    'foe': 'glow:#ffe6d2,.9', 'lens_r': 'lens:#1a0508,.05,#ff3b30',
    'brass': 'metal:#b98b45,.30,bright=#e6c98a', 'wrap': 'leather:#2a211c,.62,1',
}
QUALITY = dict(albedo=62, nrm=66, mask=58)
BAKE = dict(ao=.05, cav=.0055, edge=.0026, bevel=.0013, spp=32, nspp=24, spacing=3.0)


def main():
    a = pipeline.args(); fs = guns_hero.HERO + FOE
    if a.only:
        fs = [f for f in fs if f.__name__ in a.only.split(',')]
    models = [f() for f in fs]; out = a.out or os.path.abspath(f'{HERE}/../../public/assets/weapons')
    builds, st = pipeline.build('weapons', models, PRESETS, a, out, QUALITY, BAKE)
    j = {}
    for m, b in zip(models, builds):
        z = b['P'].reshape(-1, 3); j[m.name] = {k: [x * .001 for x in v] for k, v in m.info.items()}; j[m.name]['length'] = float(np.ptp(z[:, 2]))
        j[m.name]['min'] = z.min(0); j[m.name]['max'] = z.max(0)
    if not a.geo:
        pipeline.dump(f'{out}/weapons.json', j)


if __name__ == '__main__':
    main()
