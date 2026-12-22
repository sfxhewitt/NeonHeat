"""Letters: a single-stroke neon alphabet of our own, and outlines or solids from any installed font."""
import json
import os
import subprocess
import numpy as np
from . import geo as G

# Strokes on a grid 1 high: "x,y x,y ..." separated by "|". Corners are rounded unless marked "!"; "*" closes the loop.
_S = {
    'A': '0,0 0,1 .6,1 .6,0|0,.42 .6,.42', 'B': '0,.54! 0,1! .52,1 .52,.54! 0,.54! 0,0! .6,0 .6,.54 .3,.54',
    'C': '.6,.78 .6,1 0,1 0,0 .6,0 .6,.22', 'D': '0,0! 0,1! .6,1 .6,0 0,0!', 'E': '.56,1 0,1 0,0 .56,0|0,.52 .46,.52',
    'F': '.56,1 0,1 0,0|0,.5 .46,.5', 'G': '.6,.8 .6,1 0,1 0,0 .6,0 .6,.48! .34,.48', 'H': '0,0 0,1|.6,0 .6,1|0,.5 .6,.5',
    'I': '0,0 0,1', 'J': '.5,1 .5,0 0,0 0,.26', 'K': '0,0 0,1|.56,1 .06,.5! .6,0', 'L': '0,1 0,0 .52,0',
    'M': '0,0 0,1 .8,1 .8,0|.4,1 .4,.3', 'N': '0,0 0,1! .6,0! .6,1', 'O': '0,0 0,1 .6,1 .6,0*', 'P': '0,0 0,1! .6,1 .6,.44 0,.44',
    'Q': '0,0 0,1 .6,1 .6,0*|.36,.26 .68,-.08', 'R': '0,0 0,1! .6,1 .6,.48 0,.48|.3,.48 .6,0',
    'S': '.6,.82 .6,1 0,1 0,.53 .6,.53 .6,0 0,0 0,.18', 'T': '0,1 .64,1|.32,1 .32,0', 'U': '0,1 0,0 .6,0 .6,1', 'V': '0,1 .3,0! .6,1',
    'W': '0,1 0,0 .8,0 .8,1|.4,0 .4,.7', 'X': '0,0 .6,1|0,1 .6,0', 'Y': '0,1 0,.48 .6,.48 .6,1|.3,.48 .3,0', 'Z': '0,1 .6,1! 0,0! .6,0',
    '0': '0,0 0,1 .6,1 .6,0*|.24,.38 .36,.62', '1': '0,.8 .2,1! .2,0', '2': '0,.82 0,1 .6,1 .6,.53 0,.53 0,0! .6,0',
    '3': '0,1 .6,1 .6,0 0,0|.14,.53 .6,.53', '4': '0,1 0,.4! .6,.4|.6,1 .6,0', '5': '.6,1 0,1! 0,.56! .6,.56 .6,0 0,0',
    '6': '.56,1 0,1 0,0 .6,0 .6,.54 0,.54', '7': '0,1 .6,1! .2,0', '8': '.04,.54 .04,1 .56,1 .56,.54*|0,.54 0,0 .6,0 .6,.54*',
    '9': '0,0 .6,0 .6,1 0,1 0,.46 .6,.46', '&': '.6,0 .1,.64 .1,1 .46,1 .46,.6 0,.34 0,0 .44,0 .6,.34', '-': '.06,.5 .44,.5', '.': '0,0 0,.05',
    ':': '0,.2 0,.26|0,.7 0,.76', "'": '0,1 0,.78', '!': '0,1 0,.32|0,.05 0,0', '?': '0,.8 0,1 .56,1 .56,.55 .28,.5! .28,.28|.28,.05 .28,0',
    '/': '0,-.05 .4,1.05', '+': '.25,.25 .25,.75|0,.5 .5,.5', '>': '0,.82 .36,.5! 0,.18', '<': '.36,.82 0,.5! .36,.18', '=': '0,.36 .5,.36|0,.64 .5,.64',
    '@': '.42,.34 .2,.34 .2,.66 .42,.66 .42,.3 .66,.3 .66,1 0,1 0,0 .6,0', '#': '.16,.1 .16,.9|.44,.1 .44,.9|0,.34 .6,.34|0,.66 .6,.66', '_': '0,0 .5,0',
}


def stroke_text(text, height=0.4, spacing=0.2, radius=0.2, smooth=4):
    """List of 3D polylines (x along the line, z up) centred on x = 0 with the baseline at z = 0, plus the total width."""
    x, out = 0.0, []
    for ch in text.upper():
        if ch == ' ':
            x += 0.45
            continue
        spec = _S.get(ch)
        if spec is None:
            raise ValueError(f'neon text has no stroke for {ch!r}: use font=... for other scripts')
        w = 0.0
        for st in spec.split('|'):
            closed = st.endswith('*')
            pts, sharp = [], []
            for tok in st.rstrip('*').split():
                sharp.append(tok.endswith('!'))
                a, b = tok.rstrip('!').split(',')
                pts.append((float(a), 0.0, float(b)))
                w = max(w, float(a))
            p = np.array(pts)
            q = []
            for i in range(len(p)):
                if (not closed and i in (0, len(p) - 1)) or sharp[i]:
                    q.append(p[i:i + 1])
                else:
                    q.append(G.fillet([p[i - 1], p[i], p[(i + 1) % len(p)]], radius, smooth)[1:-1])
            q = np.concatenate(q)
            if closed:
                q = np.concatenate([q, q[:1]])
            out.append((q + (x, 0, 0)) * height)
        x += w + spacing
    width = max(x - spacing, 0) * height
    return [q - (width / 2, 0, 0) for q in out], width


FONTS = {'sans': 'Anton', 'black': 'Archivo Black', 'kanji': 'Noto Sans CJK JP:style=Bold', 'kanji_black': 'Noto Sans CJK JP:style=Black',
         'serif': 'Noto Serif CJK JP:style=Bold', 'mono': 'DejaVu Sans Mono:style=Bold', 'round': 'Montserrat:style=Bold'}
STORE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'glyphs.json')
_store = None


def _load():
    global _store
    if _store is None:
        try:
            with open(STORE, encoding='utf8') as f:
                _store = json.load(f)
        except (OSError, ValueError):
            _store = {}
    return _store


def _open_font(name):
    """The installed font, or a clear refusal: fontconfig itself would silently hand over some other typeface."""
    from fontTools.ttLib import TTFont
    want = FONTS.get(name, name)
    if os.path.exists(want):
        return TTFont(want, fontNumber=0, lazy=True)
    family, _, style = want.partition(':style=')
    try:
        out = subprocess.run(['fc-match', '-f', '%{family}|%{style}|%{file}|%{index}', want], capture_output=True, text=True).stdout
    except OSError:
        out = '|||0'
    fam, sty, path, idx = (out.split('|') + ['', '', '', '0'])[:4]
    if family not in fam.split(',') or (style and style not in sty.split(',')):
        return None
    return TTFont(path, fontNumber=int(idx or 0) & 0xFFFF, lazy=True)


def _glyphs(text, name):
    """Outlines as they are in the font: {'upm', 'cap', 'g': {char: [advance, [[op, x, y, ...], ...]]}}. Everything a level ever used is
    kept in glyphs.json next to this file, so a machine without our fonts (the cloud) builds exactly the same letters."""
    st = _load()
    have = st.get(name)
    missing = sorted({c for c in text if have is None or c not in have['g']})
    if not missing:
        return have
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    f = _open_font(name)
    if f is None:
        raise SystemExit(f"The letters {''.join(missing)!r} in font {name!r} ({FONTS.get(name, name)}) are not in {STORE}, and that font is not installed here. "
                         'Run the level script once on a machine that has the font, then commit glyphs.json.')
    gs, cmap = f.getGlyphSet(), f.getBestCmap()
    have = have or {'upm': f['head'].unitsPerEm, 'cap': getattr(f['OS/2'], 'sCapHeight', 0) or 0, 'g': {}}
    for c in missing:
        gn = cmap.get(ord(c))
        if gn is None:
            raise ValueError(f'font {name!r} has no {c!r}')
        pen = DecomposingRecordingPen(gs)
        gs[gn].draw(pen)
        ops = [[{'moveTo': 'M', 'lineTo': 'L', 'qCurveTo': 'Q', 'curveTo': 'C'}.get(op, 'Z'), *(None if p is None else [round(p[0], 1), round(p[1], 1)] for p in a)] for op, a in pen.value]
        have['g'][c] = [gs[gn].width, ops]
    st[name] = have
    try:  # merge with what another script may have added meanwhile
        with open(STORE, encoding='utf8') as h:
            disk = json.load(h)
    except (OSError, ValueError):
        disk = {}
    for k, v in st.items():
        disk.setdefault(k, {**v, 'g': {}})['g'].update(v['g'])
    try:
        tmp = f'{STORE}.{os.getpid()}'
        with open(tmp, 'w', encoding='utf8') as h:
            h.write('{\n' + ',\n'.join(f'{json.dumps(k)}: {{"upm": {v["upm"]}, "cap": {v["cap"]}, "g": {{\n' + ',\n'.join(f' {json.dumps(c, ensure_ascii=False)}: {json.dumps(g, separators=(",", ":"))}' for c, g in sorted(v['g'].items())) + '\n}}' for k, v in sorted(disk.items())) + '\n}\n')
        os.replace(tmp, STORE)
    except OSError:
        pass
    return have


def outlines(text, font='sans', height=0.4, spacing=0.02, steps=6):
    """Glyph outlines from a font as [(outer, [holes]), ...] in 2D, centred on x = 0, capital height = `height`, plus the width."""
    font_ = _glyphs(text, font)
    upm = font_['upm']
    cap = font_['cap'] or upm * 0.72
    if any(ord(c) > 0x2E80 for c in text):
        cap = upm * 0.88
    k = height / cap
    x, glyphs = 0.0, []
    for ch in text:
        advance, ops = font_['g'][ch]
        loops, cur = [], []
        for op, *a in ops:
            if op == 'M':
                cur = [a[0]]
            elif op == 'L':
                cur.append(a[0])
            elif op == 'Q':
                pts = list(a)
                if pts[-1] is None:  # TrueType loop without an on-curve point
                    pts = pts[:-1]
                    s = ((pts[-1][0] + pts[0][0]) / 2, (pts[-1][1] + pts[0][1]) / 2)
                    cur, pts = [s], pts + [s]
                p0 = cur[-1]
                for i in range(len(pts) - 1):
                    c = pts[i]
                    e = pts[i + 1] if i == len(pts) - 2 else ((pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2)
                    for t in np.linspace(0, 1, max(3, steps // 2) + 1)[1:]:
                        cur.append(tuple((1 - t) ** 2 * np.array(p0) + 2 * t * (1 - t) * np.array(c) + t * t * np.array(e)))
                    p0 = e
            elif op == 'C':
                p0, (c1, c2, e) = np.array(cur[-1], float), (np.array(q, float) for q in a)
                for t in np.linspace(0, 1, steps + 1)[1:]:
                    cur.append(tuple((1 - t) ** 3 * p0 + 3 * t * (1 - t) ** 2 * c1 + 3 * t * t * (1 - t) * c2 + t ** 3 * e))
            elif op == 'Z' and len(cur) > 2:
                lp = np.array(cur, float)
                lp = lp[np.linalg.norm(lp - np.roll(lp, 1, 0), axis=1) > upm * 1e-3]
                loops.append(lp * k + (x, 0))
        glyphs.append(loops)
        x += advance * k + spacing * height
    width = x - spacing * height
    out = []
    for loops in glyphs:
        if not loops:
            continue
        big = max(loops, key=lambda q: abs(G._area(q)))
        sg = np.sign(G._area(big))
        outer = [q for q in loops if np.sign(G._area(q)) == sg]
        holes = [q for q in loops if np.sign(G._area(q)) != sg]
        own = [[] for _ in outer]
        for h in holes:
            inside = [i for i, o in enumerate(outer) if _contains(o, h[0])]
            if inside:
                own[min(inside, key=lambda i: abs(G._area(outer[i])))].append(h - (width / 2, 0))
        out += [(o - (width / 2, 0), own[i]) for i, o in enumerate(outer)]
    return out, width


def _contains(poly, p):
    x, y = p
    q = np.roll(poly, -1, 0)
    c = (poly[:, 1] > y) != (q[:, 1] > y)
    with np.errstate(divide='ignore', invalid='ignore'):
        xi = (q[:, 0] - poly[:, 0]) * (y - poly[:, 1]) / (q[:, 1] - poly[:, 1]) + poly[:, 0]
    return bool((c & (x < xi)).sum() % 2)


def solid_text(text, font='sans', height=0.4, depth=0.05, bevel=0.004, spacing=0.02):
    """Extruded letters standing up: x along the line, z up, front face towards -y at y = 0."""
    loops, width = outlines(text, font, height, spacing)
    g = G.Geo.join([G.prism(o, depth, h, bevel, 30) for o, h in loops])
    m = np.eye(4)
    m[:3, :3] = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)
    m[1, 3] = depth
    return g.transformed(m), width
