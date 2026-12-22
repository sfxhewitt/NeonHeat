# The Runner

Everything you see on the Runner is modelled, simulated and painted by our own scripts in `blender/characters/runner` and
`blender/characters/common`. No downloaded meshes, textures or photographs are in the files below.

| File | Source | Licence | URL |
| ---- | ------ | ------- | --- |
| `public/assets/characters/runner.glb`, `runner.json` | Original, built by `blender/characters/runner/build.py` | Ours | |
| `public/assets/characters/runner_albedo.avif`, `runner_nrm.avif`, `runner_mask.avif` | Original, painted by `blender/characters/runner/paint.py` | Ours | |
| Joint positions (`content/rig.json`) and the clips used to pose and test the model | Universal Animation Library by Quaternius | CC0 1.0 | https://opengameart.org/content/universal-animation-library |
| Lettering printed on coat, pack and parcel tag (drawn into the albedo map, no font file is shipped) | Inter by Rasmus Andersson | SIL OFL 1.1 | https://rsms.me/inter |
| Small print and code lines, same use | DejaVu Sans Mono | Bitstream Vera licence (free) | https://dejavu-fonts.github.io |

The proportions were checked against the CC0 mannequin (`mannequin.glb`); none of its geometry is in the Runner.
