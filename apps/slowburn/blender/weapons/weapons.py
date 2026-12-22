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
    'pearl': 'coat:#dfe1e4,.30,.42,#7d828c,dirt=.4', 'graphite': 'polymer:#2b2e35,.52', 'graphite2': 'polymer:#3a3e47,.62', 'gunmetal': 'metal:#7d838f,.36,wear=.45', 'steel': 'metal:#b9bec6,.28,wear=.5',
    'cyan': 'glow:#2bf0ff', 'amber': 'glow:#ff9a1f', 'violet': 'glow:#8f6bff', 'ember': 'glow:#ff4a1c', 'ice': 'glow:#a9f3ff', 'white': 'glow:#fff1dc', 'void': 'void', 'rubber': 'rubber:#1f2126,.72', 'copper': 'copper', 'lens': 'lens',
    'honey': 'coat:#e2961b,.38,.5', 'cream': 'coat:#cfc6b2,.44,.62', 'red': 'coat:#b3261c,.40,.6', 'dark': 'coat:#59606d,.40,.62,#b9bec6,dirt=.5', 'black': 'polymer:#2b2f36,.50', 'olive': 'coat:#4a4f3c,.55,.6', 'slate': 'coat:#3b414d,.5,.55',
    'steel_h': 'metal:#a7acb5,.34,wear=.6,heat=.8', 'horn_in': 'metal:#8a8688,.40,wear=.35,dirt=.8,heat=.5', 'winding': 'copper:#c06a34,.28', 'chrome': 'metal:#cdd1d7,.12,wear=.15,dirt=.1,var=.4', 'violet_d': 'glow:#8f6bff,.7', 'ice_d': 'glow:#7fe9ff,.45', 'throat': 'void:#0a0812', 'horn_g': 'glow:#ff4a1c,.5', 'reticle': 'glow:#a9f3ff',
    'foe': 'glow:#ffe6d2,.9', 'lens_r': 'lens:#1a0508,.05,#ff3b30',
    'brass': 'metal:#b98b45,.30,bright=#e6c98a', 'wrap': 'leather:#2a211c,.62,1',
}
QUALITY = dict(albedo=62, nrm=60, mask=56)
BAKE = dict(ao=.05, cav=.0055, edge=.0026, bevel=.0013, spp=16, nspp=8, spacing=3.0)


def main():
    a = pipeline.args(); fs = guns_hero.HERO + FOE
    if a.only:
        fs = [f for f in fs if f.__name__ in a.only.split(',')]
    models = [f() for f in fs]; out = a.out or os.path.abspath(f'{HERE}/../../public/assets/weapons')
    def extra(tmp, builds):
        j = {}
        for m, b in zip(models, builds):
            z = b['P'].reshape(-1, 3); j[m.name] = {k: [x * .001 for x in v] for k, v in m.info.items()}; j[m.name].update(length=float(np.ptp(z[:, 2])), min=z.min(0), max=z.max(0))
        pipeline.dump(f'{tmp}/weapons.json', j); return [f'{tmp}/weapons.json']
    pipeline.build('weapons', models, PRESETS, a, out, QUALITY, BAKE, extra=extra)


if __name__ == '__main__':
    main()
