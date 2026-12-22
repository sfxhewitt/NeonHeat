"""armkit: the ARMOURY's own hard-surface kit (geometry, UVs, Cycles bakes, painter, GLB writer).

Shapes, UVs, packing and painting are plain Python and C; Blender (bpy) is only used by bake.py and render.py, for Cycles.

Everything is authored in *runtime* axes: +X left, +Y up, +Z forward (barrel). Only bake.py and render.py know about
Blender's axes (a runtime point (x, y, z) sits at (x, -z, y) in Blender).
"""
