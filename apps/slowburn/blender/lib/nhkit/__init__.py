"""nhkit: build, light, bake and export SLOWBURN levels from a readable script. Start with ../README.md."""
import bpy  # noqa: F401  (mathutils only exists once bpy is loaded)

from . import geo
from .geo import Geo, arch_shape, circle, fillet, hang, matrix, rect, spline
from . import blendfile, build, export, oidn, plan, preview, scene  # noqa: F401  (all at once: a long job must not pick up later edits half-way)
from .level import Level
from .mats import NAMED as COLOURS, NAMES as MATERIALS, color

__all__ = ['Level', 'Geo', 'geo', 'arch_shape', 'circle', 'fillet', 'hang', 'matrix', 'rect', 'spline', 'color', 'COLOURS', 'MATERIALS']
