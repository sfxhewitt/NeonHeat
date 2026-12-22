"""Flat artwork for the Runner: courier marks and the parcel tag. Inter and DejaVu Sans Mono are both open licences.
All names are from Vey City."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

INTER = '/usr/share/fonts/opentype/inter/InterDisplay-{}.otf'
MONO = '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf'


def _f(w, s):
    return ImageFont.truetype(MONO if w == 'mono' else INTER.format(w), s)


def _text(d, xy, t, font, fill=255, track=0):
    x, y = xy
    for ch in t:
        d.text((x, y), ch, font=font, fill=fill)
        x += d.textlength(ch, font=font) + track
    return x


def _diamond(d, cx, cy, h, w, fill=255, hole=None):
    p = lambda k: [(cx, cy - h * k), (cx + w * k, cy), (cx, cy + h * k), (cx - w * k, cy)]
    d.polygon(p(1), fill=fill)
    if hole:
        d.polygon(p(hole), fill=0)


def sleeve_mark():
    im = Image.new('L', (640, 300), 0)
    d = ImageDraw.Draw(im)
    _diamond(d, 70, 92, 66, 48, 255, .62)
    _diamond(d, 70, 92, 22, 16)
    _text(d, (146, 26), 'VEY CITY', _f('ExtraBold', 72), track=5)
    _text(d, (148, 104), 'COURIERS', _f('Medium', 54), track=9)
    d.rectangle((20, 190, 620, 194), fill=200)
    _text(d, (20, 212), 'UNIT 31  /  NIGHT DESK', _f('mono', 38), 230)
    return im


def tail_mark():
    """Tall stencil number for the back blade."""
    im = Image.new('L', (560, 900), 0)
    d = ImageDraw.Draw(im)
    f = _f('Black', 560)
    d.text((-6, -110), '31', font=f, fill=255)
    for y in (232, 246):                                   # stencil bridges
        d.rectangle((0, y, 560, y + 6), fill=0)
    d.rectangle((6, 520, 554, 530), fill=255)
    _text(d, (6, 556), 'SAME NIGHT.', _f('Bold', 78), track=3)
    _text(d, (6, 640), 'ANY DOOR.', _f('Bold', 78), track=3)
    _text(d, (8, 742), 'VCC / RAIN SHELL / DO NOT FOLD', _f('mono', 28), 230)
    x = 8
    r = np.random.default_rng(31)
    while x < 540:                                         # bar code
        w = int(r.integers(3, 12))
        d.rectangle((x, 800, x + w, 880), fill=255)
        x += w + int(r.integers(4, 11))
    return im


def care_label():
    im = Image.new('L', (300, 200), 0)
    d = ImageDraw.Draw(im)
    _text(d, (14, 14), 'RUN WET', _f('Bold', 50))
    _text(d, (14, 76), 'NEVER IRON', _f('mono', 34))
    _text(d, (14, 116), 'NEVER STOP', _f('mono', 34))
    return im


def parcel_tag():
    """RGB-ish pair: dark ink and cyan stamp, 530 x 880 for a 53 x 88 mm card."""
    ink, stamp = Image.new('L', (530, 880), 0), Image.new('L', (530, 880), 0)
    d = ImageDraw.Draw(ink)
    d.rectangle((26, 236, 504, 850), outline=235, width=5)
    _text(d, (44, 252), 'DELIVER TO', _f('mono', 34), 230)
    _text(d, (44, 294), 'VESPER', _f('Black', 104), 255, 2)
    _text(d, (46, 412), 'ROOF, KUROGANE TOWER', _f('mono', 32), 230)
    d.line((26, 466, 504, 466), fill=235, width=4)
    _text(d, (44, 480), 'FROM', _f('mono', 30), 230)
    _text(d, (150, 474), 'V.C.C. NIGHT DESK', _f('SemiBold', 38), 240)
    d.line((26, 532, 504, 532), fill=235, width=4)
    _text(d, (44, 548), 'FRAGILE', _f('Black', 82), 255, 2)
    _text(d, (46, 640), 'the recipient, not the contents', _f('Medium', 29), 220)
    r = np.random.default_rng(5)
    x = 44
    while x < 480:
        w = int(r.integers(3, 11))
        d.rectangle((x, 700, x + w, 800), fill=255)
        x += w + int(r.integers(4, 10))
    _text(d, (44, 808), '31 00 07 VC', _f('mono', 32), 230)
    s = ImageDraw.Draw(stamp)
    _diamond(s, 410, 392 + 200, 120, 88, 255, .80)
    _diamond(s, 410, 392 + 200, 66, 48)
    stamp = stamp.rotate(-11, center=(410, 592), resample=Image.BICUBIC)
    return ink, stamp


def route_map(n=1200):
    """Tiling courier map for the lining: tram-map geometry, one live route. Returns (all lines and names, the live route)."""
    from math import hypot
    r = np.random.default_rng(44)
    im, hot = Image.new('L', (n, n), 0), Image.new('L', (n, n), 0)
    g = n // 8
    dirs = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]

    def walk(x, y, d, steps, turn):
        pts = [(x, y)]
        for _ in range(steps):
            if r.random() < turn:
                d = (d + r.choice([-1, 1])) % 8
            L = int(r.integers(1, 3))
            x, y = x + dirs[d][0] * L, y + dirs[d][1] * L
            pts.append((x, y))
        return pts

    def draw(img, pts, w, v, stops=True):
        d = ImageDraw.Draw(img)
        P = [(a * g + g // 2, b * g + g // 2) for a, b in pts]
        for ox in range(-3, 4):
            for oy in range(-3, 4):
                Q = [(a + ox * n, b + oy * n) for a, b in P]
                if max(q[0] for q in Q) < -60 or min(q[0] for q in Q) > n + 60 or max(q[1] for q in Q) < -60 or min(q[1] for q in Q) > n + 60:
                    continue
                d.line(Q, fill=v, width=w, joint='curve')
                if stops:
                    for a, b in Q:
                        R = w * 1.35
                        d.ellipse((a - R, b - R, a + R, b + R), fill=v)
                        d.ellipse((a - R * .55, b - R * .55, a + R * .55, b + R * .55), fill=0)
    for k in range(7):
        draw(im, walk(int(r.integers(8)), int(r.integers(8)), int(r.integers(8)), 6, .55), int(r.choice([7, 9, 9])), int(r.choice([110, 135, 160])))
    live = walk(1, 6, 7, 7, .6)
    draw(im, live, 15, 0, False)
    draw(hot, live, 12, 255)
    d = ImageDraw.Draw(im)
    names = ['LANTERN ROW', 'CHOIR LOFT', 'KUROGANE', 'NIGHT DESK', 'CANAL 9', 'RUSTMOUTH', 'COLD STORE', 'SAINTS STEPS', 'FOOTBRIDGE', 'PAPER YARD']
    f = _f('SemiBold', 34)
    for i, t in enumerate(names):
        x, y = int(r.integers(8)) * g + g // 2 + 26, int(i * 8 / 10) * g + g // 2 - 46
        if x + d.textlength(t, font=f) > n - 6:
            x = n - 10 - int(d.textlength(t, font=f))
        d.text((x, y), t, font=f, fill=185)
    return im, hot


def pack_marks():
    """Lid artwork: maker's wordmark (upper left) and a spec block (lower right)."""
    a = Image.new('L', (760, 220), 0)
    d = ImageDraw.Draw(a)
    _diamond(d, 62, 108, 78, 58, 255, .60)
    _diamond(d, 62, 108, 24, 18)
    _text(d, (150, 14), 'VEY CITY', _f('Black', 98), track=4)
    _text(d, (154, 122), 'COURIERS', _f('Medium', 68), track=14)
    b = Image.new('L', (820, 330), 0)
    d = ImageDraw.Draw(b)
    _text(d, (6, -34), '31', _f('Black', 210), track=-4)
    x0 = 300
    _text(d, (x0, 8), 'HARD CASE  9 KG MAX', _f('mono', 34), 235)
    _text(d, (x0, 54), 'DROP TESTED: REPEATEDLY', _f('mono', 34), 235)
    _text(d, (x0, 100), 'IF FOUND, KEEP RUNNING', _f('mono', 34), 235)
    d.rectangle((6, 206, 814, 212), fill=255)
    r = np.random.default_rng(9)
    x = 8
    while x < 540:
        w = int(r.integers(3, 12))
        d.rectangle((x, 232, x + w, 318), fill=255)
        x += w + int(r.integers(4, 11))
    _text(d, (572, 238), 'V/C-31-07', _f('mono', 40), 235)
    return a, b
