"""Everything printed, sprayed, spilt or stuck on: the company's notices, other people's replies, forty years of rain."""
from .base import L, PAD, notice
from .cover import on_pad


def stairhead():
    with L.chunk('stairhead'):
        with L.at((-7.0, -19.2, 0), '+y'):
            notice('lift_r', (1.52, -0.02, 1.95), 0.3)
            notice('directory', (-1.75, -0.02, 1.62), 0.86)
        with L.at((-9.4, -16.6, 0), '+x'):
            notice('notice_visitors', (0.95, -0.02, 1.72), 0.62)
            notice('poster_drone', (-0.95, -0.02, 1.86), 0.42, plate=False, spin=-3)
            L.decal('sticker_smile', (0.32, -0.03, 1.42), 0.2, 0.1, spin=8)
        with L.at((-4.6, -16.3, 0), '-x'):
            notice('notice_wind', (1.55, -0.02, 1.80), 0.6)
            L.decal('sticker_hounds', (1.24, -0.03, 1.36), 0.12, 0.12, spin=-12)
            L.decal('grime_foot', (-0.2, -0.03, 0.42), 2.4, 0.68)
        with L.at((-7.0, -14.25, 0), None):  # over the way out, seen from inside
            L.sign_box('way_out', (0, 0, 2.76), 0.95, 0.40, depth=0.09, intensity=2.6, light=0.7, col='white', tint_light='green')
        L.decal('grime_puddle', (-7.4, -14.9, 0), 1.7, 1.3, floor=True)
        L.decal('grime_gum', (-6.2, -16.9, 0), 0.9, 0.9, floor=True)
        L.decal('grime_stain', (-7.9, -17.9, 0), 1.5, 1.4, floor=True, alpha=0.6)
        # outside, both sides of the door
        with L.at((-7.0, -14.0, 0), '+y'):
            L.decal('graf_vesper', (-2.02, -0.002, 1.06), 1.05, 0.45, spin=4)
            L.decal('grime_run', (2.25, -0.002, 2.1), 0.5, 1.4)
            L.decal('grime_rust', (-2.35, -0.002, 2.4), 0.6, 0.96)
        with L.at((-4.35, -16.4, 0), '+x'):
            L.decal('grime_drips', (-1.3, -0.002, 2.3), 1.4, 1.4)


def deck():
    with L.chunk('deck'):
        # the cooler, front and back
        with L.at((-5.6, -8.2, 0), None):
            notice('notice_wind', (-2.0, -0.10, 2.3), 0.72)
            L.decal('grime_run', (-0.4, -0.1, 1.9), 0.55, 1.5)
            L.decal('sticker_sheet', (0.72, -0.045, 0.92), 0.62, 0.35, spin=-4)
        # roof edges: polite, then less so
        for x, y, r in ((10.72, -5.0, '-x'), (10.72, -10.4, '-x'), (1.6, -13.72, '+y'), (-10.72, -11.9, '+x')):
            with L.at((x, y, 0), r):
                notice('notice_edge', (0, -0.008, 0.29), 0.62)
        # switchgear and cabinets
        with L.at((5.9, -6.6, 0), 90):
            for r in (None, '+y'):
                with L.at((0, 0, 0), r):
                    notice('label_voltage', (-0.6, -0.325, 1.28), 0.30, plate=False)
                    notice('label_panel', (0.0, -0.325, 1.26), 0.34, plate=False)
                    notice('label_fingers', (0.6, -0.325, 1.26), 0.30, plate=False)
                    L.decal('grime_rust', (0.3, -0.33, 0.5), 0.4, 0.64)
        with L.at((-7.985, -2.45, 0), '+x'):
            notice('label_voltage', (0.0, -0.005, 1.28), 0.36, plate=False)
            L.decal('sticker_static', (-0.66, -0.005, 1.0), 0.13, 0.13, spin=10)
        with L.at((3.9, -10.21, 0), None):
            L.decal('sticker_inspected', (1.65, -0.0, 0.72), 0.3, 0.14, spin=-3)
        with L.at((3.9, -9.19, 0), '+y'):
            L.decal('graf_rust', (0.4, 0.0, 0.66), 0.75, 0.68, spin=6)
        # night shift's wall
        with L.at((8.2, -11.3, 0), '+y'):
            notice('poster_kurogane', (-2.1, -0.002, 1.05), 0.6, plate=False, spin=2)
            notice('poster_rent', (-1.4, -0.002, 1.12), 0.6, plate=False, spin=-3)
            L.decal('stencil_nobills', (2.35, -0.002, 1.55), 0.8, 0.68)
            L.decal('grime_drips', (0.9, -0.002, 2.2), 1.3, 1.3)
        with L.at((5.2, -12.7, 0), '-x'):
            L.decal('graf_saints', (0.0, -0.002, 0.72), 1.15, 1.15, spin=-4)
        # pad control
        with L.at((8.5, -3.75, 0), None):
            notice('notice_rotor', (-1.75, -0.002, 0.46), 0.5)
            L.decal('grime_scuffs', (0.6, -0.002, 0.42), 1.6, 0.7)
        # floor: tyre rubber, rust, old puddles
        F = lambda n, x, y, w, h, s=0, a=1.0: L.decal(n, (x, y, 0.002), w, h, spin=s, floor=True, alpha=a)
        F('stencil_keepclear', 0, -2.35, 2.6, 0.86)
        F('grime_stain', -2.9, -8.6, 2.6, 2.3, 30, 0.8)
        F('grime_stain', 8.0, -7.7, 2.4, 2.2, 120, 0.8)
        F('grime_moss', 10.3, -9.0, 0.6, 1.6, 90)
        F('grime_moss', -9.2, -13.6, 1.8, 0.6)
        F('grime_puddle', 2.6, -6.6, 2.4, 2.0, 20)
        F('grime_puddle', -8.6, -10.6, 2.2, 2.2, 70)
        F('grime_crack', 4.6, -12.6, 1.9, 1.1, 15)
        F('grime_rust', 1.0, -4.1, 0.8, 1.3, 90, 0.8)
        F('floor_hazard', -7.0, -13.55, 1.5, 0.14)


def pad():
    with L.chunk('pad'):
        F = lambda n, x, y, w, h, s=0, a=1.0: L.decal(n, (x, y, PAD + 0.004), w, h, spin=s, floor=True, alpha=a)
        for x, y, w, h, s in ((-2.6, 16.2, 3.4, 1.5, 22), (3.2, 23.6, 3.6, 1.5, -35), (0.8, 26.2, 3.0, 1.3, 8)):  # skids
            F('grime_scuffs', x, y, w, h, s)
        for x, y, k, s in ((-6.4, 21.8, 2.6, 10), (6.8, 16.6, 3.0, 80), (1.9, 12.2, 2.4, 150), (-3.4, 27.0, 2.6, 40)):
            F('grime_puddle', x, y, k, k * 0.9, s)
        for x, y, k, s in ((8.6, 21.4, 2.4, 0), (-9.0, 17.6, 2.2, 60), (4.4, 30.0, 2.0, 20)):
            F('grime_stain', x, y, k, k, s, 0.8)
        for x, y in ((-1.8, 9.2), (5.0, 26.4)):
            F('grime_gum', x, y, 0.9, 0.9, 30)
    with L.chunk('cover'):
        for deg, r in ((-28, 11.2), (40, 11.4), (208, 11.2)):
            with L.at(on_pad(deg, r), deg - 90):
                L.decal('sticker_fragile', (-0.3, -0.335, 0.86), 0.34, 0.15, spin=4)
                L.decal('sticker_sheet', (0.95, -0.42, 0.55), 0.5, 0.29, spin=-6)
        for deg, r in ((3, 10.6), (172, 10.6)):
            with L.at(on_pad(deg, r), deg - 90):
                for t in (None, '+y'):
                    with L.at((0, 0, 0), t):
                        notice('label_gas', (0.74, -0.494, 0.44), 0.18, plate=False)
    with L.chunk('tower'):
        with L.at((-13.9, 28.5, PAD), 45):
            notice('notice_rotor', (0, -0.80, 1.35), 0.55)


def build():
    stairhead()
    deck()
    pad()

