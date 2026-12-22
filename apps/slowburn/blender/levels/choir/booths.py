"""West side: four velvet booths, each under a magenta halo; the loos in the corner; leaning rails and plinths round the floor."""
from dims import *
from parts import *

YS = (5.3, 8.0, 10.7, 13.4)
PITCH = 2.7


def build(L):
    with L.chunk('booths'):
        for i, y in enumerate(YS):
            with L.at((-LX, y, 0), '+x'):
                # backdrop: ribbed plaster shell with a halo
                L.box((0, -0.05, 0), (PITCH - 0.16, 0.1, UNDER), **VELVET, bevel=0.012, collide=None)
                for k in range(9):
                    L.box((-1.08 + k * 0.27, -0.12, 1.1), (0.05, 0.05, UNDER - 1.22), **VELVET, bevel=0.018, collide=None, lm=0.5)
                L.lathe([(0.74, 0), (0.74, 0.03), (0.7, 0.045), (0.36, 0.045), (0.34, 0.02), (0, 0.02)], (0, -0.13, 2.16), (90, 0, 0), seg=26, bevel=0, mat='brass', lm=0.6)
                tube(L, [(a, -0.24, 2.16 + b) for a, b, _ in ring(0.52, 28)], MAG, 0.9, 0, 11, 0.018, closed=True, bend=0)
            with L.at((-LX + 0.12, y, 0), '+x'):
                banquette(L, PITCH - 0.06, 2.45)
            L.prop('table_round', (-LX + 1.62, y, 0), i * 40)
            L.lamp('pendant', (-LX + 1.62, y, UNDER), WARM, light=0.9, intensity=8, drop=1.05, size=0.8, glow=False)
        for y in [YS[0] - PITCH / 2 + 0.02] + [q + PITCH / 2 for q in YS]:  # brass posts at the open ends
            L.lathe([(0.05, 0), (0.05, 0.03), (0.026, 0.05), (0.026, 1.3), (0.06, 1.34), (0.05, 1.42), (0, 1.45)], (-LX + 2.72, y, 0), seg=10, mat='brass', lm=0.3)
        for x, y, r in ((-11.55, 5.3, 0), (-11.5, 13.5, 0)):
            L.prop('glass_tumbler', (x + 0.12, y + 0.1, 0.75), 0)
        L.prop('bottle_tall', (-11.32, 5.25, 0.75), 20)
        
        # ---------------- the loos
        with L.at((-LX, 0, 0), '+x'):
            for y, name in ((0.95, 'SOPRANOS'), (2.6, 'BARITONES')):
                L.door((y, 0, 0), 0.95, 2.2, style='panel', tint='#6d2c4a', frame_tint=INK)
                L.neon_text(name, (y, -0.05, 2.52), 0.17, GOLD if y < 2 else MAG, group=2 if y < 2 else 0, light=0.3, intensity=8)
            L.sign_box(region(L, 'sign_loos'), (1.78, 0, 1.75), 0.6, 0.37, depth=0.08, intensity=2.4, light=0.3, tint_light=GOLD)
        # south wall either side of the throat: timber, posters, the pocket the portcullis slides into
        for s in (-1, 1):
            with L.at((s * 7.4, 0, 0), '+y'):
                L.box((0, -0.23, 0), (11.1, 0.06, 1.0), mat='wood_dark', tint='#ffd9c0', bevel=0.01, collide=None)
                L.box((0, -0.22, 1.0), (11.1, 0.05, UNDER - 1.0), **VELVET, bevel=0.01, collide=None)
                L.box((0, -0.25, 1.0), (11.1, 0.08, 0.04), mat='brass', bevel=0.01, collide=None, lm=0.4)
                L.box((0, -0.24, UNDER - 0.16), (11.1, 0.08, 0.05), mat='brass', bevel=0.01, collide=None, lm=0.4)
                L.box((0, -0.26, 0), (11.1, 0.08, 0.14), mat='metal_painted', tint=INK, bevel=0.01, collide=None, lm=0.4)
                L.collider((0, -0.13, 0), (11.1, 0.26, UNDER), surface='wood')
                for k in range(8):
                    L.box((-4.9 + k * 1.4, -0.255, 1.06), (0.05, 0.04, UNDER - 1.24), mat='brass', bevel=0.008, collide=None, lm=0.3)
                for k, n in ((-2.1, ('poster_mercy',)), (0.7, ('poster_lantern',)), (3.5, ('poster_seraphine',))):
                    L.screen(region(L, *n), (k * -s, -0.27, 1.98), 0.86, 1.25, intensity=1.5, light=0.5, frame=0.04)
        path = [(x, 0.27, z) for x, z in arch_path(TW + 0.12, TH + 0.06)]
        L.sweep([(-0.07, -0.05), (0.09, -0.05), (0.09, 0.05), (-0.07, 0.05)], path[::-1], 0.012, mat='brass', smooth=30, up=(0, 1, 0), lm=0.5)

    with L.chunk('floor'):
        # leaning rails west and east of the light floor, and two that part the crowd at the south
        for s in (-1, 1):
            for y in (8.2, 14.0):
                ledge(L, (s * 6.58, y, 0), 2.6, 90, col=MAG if s < 0 else GOLD, group=0 if s < 0 else 2, cover=False)
                for d in (-0.65, 0.65):
                    L.cover((s * 7.12, y + d, 0), (0, y + d))
                    L.cover((s * 6.0, y + d, -0.17), (s * 12, y + d))
            ledge(L, (s * 3.75, 4.42, 0), 2.3, 0, col=VIO, group=1, cover=False)
            L.cover((s * 3.75, 3.85, 0), (s * 3.75, 12))
            L.cover((s * 3.75, 5.0, -0.17), (s * 3.75, -3))
            podium(L, (s * 6.75, 4.35, 0), col=VIO, group=1)
            for dx, dy in ((0, -0.95), (0, 0.95)):
                L.cover((s * 6.75, 4.35 + dy, 0), (s * 6.75, 4.35 - dy * 9))
