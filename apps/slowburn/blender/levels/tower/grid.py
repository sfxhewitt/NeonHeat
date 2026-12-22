"""The structural grid everything hangs on, the palette, and the few helpers the modules share.

South (-y) is the street; the visitor walks north (+y). One bay is 7.5 m, the nave is two column axes 13 m apart.
The light obeys the grid too: slots stand every half bay in the east wall, so every other shaft strikes an east column high
up, and the ones between cross the whole nave at head height and end on the foot of a west column. Plan, looking down, north at the top:

        y 44 +---------- lift hall ----------+            z 4.2: six lifts, L6 is the way out
        y 34 +==========[ portal ]===========+            under the red square
             | C (board) | B  | hall |  A |  landing      z 4.2: glass rooms, gallery along the rail
        y 26 +--------- rail ----------+-----+            the desk stands below, in front of its backdrop
             |  water  o     desk      o stairs
             |  wall   o    (nave)     o     |            four pairs of columns, x = +-6.5
        y  0 +======== arches ===============+            13 m of glass towards the street
        y -8      +--- vestibule ---+                     4.2 m high: press, then release
"""
import math
from contextlib import contextmanager
from nhkit import mats

W, D, H = 13.0, 34.0, 13.0          # atrium: half width, depth, clear height
VW, VD, VH = 7.0, 8.0, 4.2          # vestibule: half width, depth, height
CX, CS = 6.5, 1.5                   # column axes at x = +-CX, finished size
CY = (4.0, 11.5, 19.0, 26.5)
BAY = 7.5

MZ, ME = 4.2, 26.0                  # mezzanine floor, its front edge
RY, RH = 29.6, 2.85                 # glass line of the meeting rooms, their clear height
STAIR = (7.7, 12.6)                 # x range of the flight
RISE, RUN, STEPS = 0.168, 0.3, 25
SFOOT = ME - RUN * STEPS            # y of the first riser: 18.5
HALL = 2.4                          # half width of the bay in front of the portal
PW, PH = 3.6, 2.9                   # portal
LX, LY0, LY1, LH = 6.0, 35.0, 44.0, 3.3   # lift hall: half width, south, north, height
LIFTS = (36.8, 39.5, 42.2)          # y of the lift doors on both sides
DESK = (0.0, 21.4)

# The key light: a searchlight on a tower 150 m off. Any nearer and its shafts fan out and miss their columns.
EL, AZ, FAR = 26.0, 17.4, 150.0     # it falls at 26 degrees and drifts 17 degrees northwards
_e, _a = math.radians(EL), math.radians(AZ)
AIM = (W, 9.46, 9.8)                # middle of the lit part of the east wall
LAMP = (AIM[0] + FAR * math.cos(_e) * math.cos(_a), AIM[1] - FAR * math.cos(_e) * math.sin(_a), AIM[2] + FAR * math.sin(_e))


def drift(y, x0, x):
    """y of the light at x, for the ray that passes (x0, y)."""
    return y + (x0 - x) * (y - LAMP[1]) / (LAMP[0] - x0)


# Windows stand where a shaft must start to strike an east column (every other one) or to pass midway between two.
SLOTS = [drift(CY[0] + BAY / 2 * k, CX, W) for k in range(5)]
SLOT_W, SLOT_Z, SLOT_H = 1.2, 7.2, 5.2
SQUARES = (7.25, 9.2, 11.15)        # sills of the three square windows in each slot, SLOT_W each way: the house shape, cast in light

# Paint and stone. Dark paint is dark, not a hole: something has to catch the light.
INK, GRAPH, MID = '#3a3d46', '#565b66', '#7d838e'
SLATE = '#a9b2be'
PALE = '#c4cad6'                    # tint of the grey stone above seven metres: dark marble up there gives no lamp anything to shape
COLD, CITY, WARM, RED = '#e6eeff', '#b9cdff', '#ffc387', 'red'


def ray(p):
    """Unit direction of the key light at a point."""
    d = [p[i] - LAMP[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in d))
    return tuple(c / n for c in d)


def landing_y(slot, x):
    """Where the shaft of a slot is, north to south, by the time it has crossed to x."""
    return drift(slot, W, x)


@contextmanager
def glow(L, name='glow'):
    """Everything that shines shares two draw calls."""
    with L.chunk(name):
        yield


@contextmanager
def panes(L):
    """Fixed glass of the whole level: one draw call."""
    with L.chunk('panes'):
        yield


def inlay(L, a, b, w=0.045, **kw):
    """White marble line let into the floor, a hair proud of it."""
    x0, x1 = min(a[0], b[0]) - w / 2, max(a[0], b[0]) + w / 2
    y0, y1 = min(a[1], b[1]) - w / 2, max(a[1], b[1]) + w / 2
    z = a[2] if len(a) > 2 else 0.0
    return L.span((x0, y0, z - 0.03), (x1, y1, z + 0.004), 0.0015, collide=None, mat='marble_white', lm=0.6, shadow=False, **kw)


def frame(L, c, s, z=0.0, w=0.045):
    """Square of inlay lines round c, s wide."""
    h = s / 2
    for t in (-h, h):
        inlay(L, (c[0] - h, c[1] + t, z), (c[0] + h, c[1] + t, z), w)
        inlay(L, (c[0] + t, c[1] - h + w, z), (c[0] + t, c[1] + h - w, z), w)


def line(L, loc, ln, rot=None, col=COLD, light=0.3, intensity=3.0, w=0.045, tilt=90.0, group=None, haze=False):
    """A slim line of light: tilt 90 shines down, -90 up, 0 straight ahead. light = output per metre."""
    L.glow_panel(loc, ln, w, rot, col=col, intensity=intensity, light=light * ln, group=group, tilt=tilt, glow=haze)


def region(*names):
    """First of these signage pictures that exists (the atlas is made elsewhere and grows)."""
    have = mats.atlas()[0]
    if not have:
        return names[0]
    return next((n for n in names if n in have), (0.0, 0.0, 0.02, 0.02))


def stand(L, name, x, y, z, yaw, pitch=-3.0, hero=True, fov=52, dist=2.75):
    """A view exactly as the game's camera would have it with the Runner standing at x, y, z."""
    a, p = math.radians(yaw), math.radians(pitch)
    f = (math.sin(a) * math.cos(p), -math.cos(a) * math.cos(p), math.sin(p))
    r = (-math.cos(a), -math.sin(a))
    q = (x + r[0] * 0.56, y + r[1] * 0.56, z + 1.52)
    cam = tuple(q[i] - f[i] * dist for i in range(3))
    L.view(name, cam, tuple(cam[i] + f[i] * 10 for i in range(3)), fov=fov, hero=(x, y, z, yaw) if hero else None)
