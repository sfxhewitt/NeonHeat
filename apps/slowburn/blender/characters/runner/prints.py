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
