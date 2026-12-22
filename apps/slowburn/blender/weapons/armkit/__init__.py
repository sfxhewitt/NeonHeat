"""armkit: the ARMOURY's own hard-surface kit (geometry, UVs, Cycles bakes, painter, GLB writer).

Everything is authored in *runtime* axes: +X left, +Y up, +Z forward (barrel). Only bake.py and render.py know about
Blender's axes (a runtime point (x, y, z) sits at (x, -z, y) in Blender).
"""
