"""Material library. Names look like 'coat:#d9dbdc,.34,.5' -> function plus arguments. k = feature scale (1 guns, ~3 props)."""
import numpy as np
from .paint import lin, ss, lerp

WHITE = np.float32([1, 1, 1])


def _dirt(t, amount, col='#14120f', k=1.0, rough=.85):
    m = (1 - t.cav) * 1.25 + .45 * (1 - t.ao) + .28 * t.fbm(70 / k, 4, 61) - .12
    m = ss(.12, .75, m) * amount; t.mix(m, col=col, rough=rough, metal=t.metal * .4)


def _scratch(t, a, col=None, k=1.0):
    s = t.pt.scr[t.s] * ss(-.2, .5, t.fbm(22 / k, 3, 77)); t.rough += s * a * .35; t.h -= s * .02
    t.col *= (1 + s * a * .6)[:, None] if col is None else 1
    if col is not None:
        t.mix(s * a, col=col)


def coat(t, col='#d9dbdc', rough=.36, wear=.5, under='#6d7078', k=1.0, dirt=.45, primer='#2a2c31', grain=0.0, um=1.0):
    """Paint or moulded shell: tonal drift, smudges, rubbed then chipped edges, dirt where a cloth never reaches."""
    t.base(col, rough); lo = t.fbm(13 / k, 3, 1); mid = t.fbm(60 / k, 4, 2); hi = t.fbm(430 / k, 3, 3)
    t.col *= (1 + .08 * lo + .05 * mid + .02 * hi)[:, None]
    t.rough += .12 * ss(.0, .6, t.fbm(34 / k, 5, 4)) - .05 * lo + .025 * hi
    t.h += .012 * hi * k + grain * t.fbm(900 / k, 2, 9)
    rub = ss(.05, .42, t.edge + .10 * mid); base = lin(col); t.mix(rub * .45, col=np.clip(base * 1.35 + .02, 0, .86), rough=np.clip(rough - .06, .1, 1))
    _scratch(t, .35, k=k)
    _dirt(t, dirt, k=k)
    e = t.edge * 1.95 + .46 * t.fbm(105 / k, 5, 5, gain=.62) + .10 * hi; th = lerp(1.62, .60, wear); ch = ss(th, th + .06, e); rim = ss(th - .13, th - .03, e) * (1 - ch)
    t.mix(rim * .8, col=primer, rough=.6, metal=0.0)
    t.mix(ch, col=under, rough=(.36 if um else .75) + .12 * mid, metal=um); t.h -= .10 * (ch + .5 * rim) * min(k, 2.5); t.chip[:] = np.maximum(ch, rim * .8)


def polymer(t, col='#26282d', rough=.58, k=1.0, grain=.05, wear=.35, dirt=.3, shine=.5):
    """Moulded polymer: fine spark-eroded grain, edges polished by hands and holsters."""
    t.base(col, rough); lo = t.fbm(12 / k, 3, 1); mid = t.fbm(55 / k, 4, 2); g = t.fbm(1000 / k, 2, 3); t.col *= (1 + .12 * lo + .08 * mid + .06 * g)[:, None]; t.h += grain * g
    t.rough += .05 * mid + .04 * g; rub = ss(.06, .4, t.edge + .13 * mid); b = lin(col)
    t.mix(rub * shine, col=np.clip(b * 2.1 + .012, 0, .8), rough=np.clip(rough - .2, .15, 1)); _scratch(t, .5, k=k); _dirt(t, dirt, col='#171512', k=k)
    e = t.edge * 1.8 + .45 * t.fbm(120 / k, 5, 5, gain=.6); th = lerp(1.7, .75, wear); ch = ss(th, th + .1, e); t.mix(ch * .6, col=np.clip(b * 3.2 + .02, 0, .8), rough=.45); t.h -= .05 * ch


def metal(t, col='#8d929b', rough=.34, brush='', wear=.4, k=1.0, dirt=.4, heat=0.0, bright='#c4c8cf', dark='#2a2c33', var=1.0):
    """Bare or blackened metal. brush: axis the finish runs along ('x', 'y', 'z', or '' for bead-blasted)."""
    t.base(col, rough, 1.0); lo = t.fbm(12 / k, 3, 1); mid = t.fbm(70 / k, 4, 2); b = lin(col)
    if brush:
        f = np.full(3, 520.0 / k, np.float32); f['xyz'.index(brush)] = 9 / k; br = t.fbm(f, 3, 3, gain=.7); t.h += .016 * br; t.rough += .07 * br; t.col *= (1 + .10 * br)[:, None]
    else:
        g = t.fbm(900 / k, 2, 3); t.h += .02 * g; t.rough += .05 * g; t.col *= (1 + .05 * g)[:, None]
    t.col *= (1 + var * (.12 * lo + .08 * mid))[:, None]; t.rough += var * (.10 * ss(.05, .6, t.fbm(30 / k, 5, 4)) - .03 * lo)
    if heat:
        h = np.clip(heat, 0, 1); t.mix(h * ss(-.3, .4, lo), col=b * np.float32([1.25, .92, .62]))
    _scratch(t, .5 * var, k=k); _dirt(t, dirt, k=k)
    e = t.edge * 1.8 + .40 * t.fbm(95 / k, 5, 5, gain=.6); th = lerp(1.35, .38, wear); w = ss(th, th + .22, e); t.mix(w * .92, col=bright, rough=np.clip(rough - .08, .16, 1), metal=1.0); t.chip[:] = w * .7


def rubber(t, col='#17181b', rough=.78, k=1.0, dirt=.35):
    t.base(col, rough); g = t.fbm(700 / k, 3, 2); mid = t.fbm(50 / k, 4, 1); t.h += .05 * g; t.col *= (1 + .15 * mid + .1 * g)[:, None]
    t.mix(ss(.08, .4, t.edge + .1 * mid) * .5, col=np.clip(lin(col) * 2.2 + .008, 0, 1), rough=rough - .12); _dirt(t, dirt, col='#3a352e', k=k)


def glow(t, col='#2bf0ff', power=1.0, rough=.3):
    """Light-emitting: albedo carries the hue, the mask carries the strength."""
    t.base(col, rough); t.emis[:] = power


def lens(t, col='#0a0f1a', rough=.06, tint='#3b7bff'):
    t.base(col, rough); f = ss(-.2, .8, t.fbm(60, 2, 4)); t.mix(f * .25, col=tint)


def copper(t, col='#c4713d', rough=.3, k=1.0):
    metal(t, col, rough, '', .35, k, .5, bright='#f0b183')


def void(t, col='#050608'):
    t.base(col, .9)


_AXES = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1), 'd': (.7071, .7071, 0)}


def wood(t, col='#7a5231', dark='#3f2817', axis='z', rough=.62, k=3.0, wear=.5, dirt=.45, ring=1.0, boards=0.0, off=0.0):
    """Sawn timber: long rings bent by noise, fibres, end-grain rings where the face looks along the grain.
    axis 'auto' = frame boards: rails run sideways, stiles run up. boards: plank width in metres (each its own tone)."""
    if axis == 'auto':
        side = np.where(np.abs(t.N[:, 0]) > np.abs(t.N[:, 2]), t.P[:, 2], t.P[:, 0]); y = t.P[:, 1]; rail = np.abs(y) > .255
        for q, m in (('h', rail), ('y', ~rail)):
            if m.any():
                part(t, m, lambda s, q=q: wood(s, col, dark, ('z' if np.abs(s.N[:, 0]).mean() > .5 else 'x') if q == 'h' else 'y', rough, k, wear, dirt, ring), 5 if q == 'h' else 9)
        return
    a = np.array(_AXES[axis], np.float32); u = np.array([0, 1, 0], np.float32) if abs(a[1]) < .8 else np.array([1, 0, 0], np.float32); b = np.cross(a, u); b /= np.linalg.norm(b); c = np.cross(a, b); P = t.P + t._off
    Q = np.stack([P @ a, P @ b, P @ c], 1); tone = 0
    if boards:
        across = Q[:, 1] if np.abs(b[1]) < .5 else Q[:, 2]; across = across - (t._off @ (b if np.abs(b[1]) < .5 else c)) ; i = np.floor((across + off) / boards); r = np.modf(np.abs(np.sin(i * 12.9898 + 4.1) * 43758.5453))[0].astype(np.float32); Q[:, 0] += r * 7.3; Q[:, 1] += r * 1.7; tone = (r - .5) * .55
    n = lambda f, o, sd, mode=0, gain=.5: t.fbm(f, o, sd, mode, gain, P=Q); s = 3 / k; warp = n((1.1 * s, 10 * s, 10 * s), 3, 1)
    r = np.hypot(Q[:, 1] % .4 - .2 + .05 * warp, (Q[:, 2] % .4 - .2) * .55 + .04 * warp + .017) * 95 * s * ring + 1.4 * warp; band = r - np.floor(r); rings = ss(.0, .75, band) * (1 - ss(.82, 1.0, band)); fib = .6 * n((4 * s, 90 * s, 90 * s), 4, 2, 0, .7) + .4 * n((9 * s, 260 * s, 260 * s), 2, 12, 0, .6); c0, c1 = lin(col), lin(dark); t.base(col, rough)
    m = np.clip(.52 * rings + .30 * fib + .22 * warp + .12, 0, 1); t.col[:] = c0 + (c1 - c0) * (m * .85)[:, None]; t.rough += .08 * fib; t.h += .10 * fib * (k / 3) - .10 * rings * (k / 3); lo = t.fbm(5 * s, 3, 8); t.col *= (1 + .16 * lo + tone)[:, None] if boards else (1 + .16 * lo)[:, None]; _dirt(t, dirt, col='#1c140d', k=k)
    e = t.edge * 1.7 + .5 * t.fbm(40 * s, 4, 5); th = lerp(1.4, .5, wear); w = ss(th, th + .25, e); t.mix(w * .7, col=np.clip(c0 * 1.7 + .02, 0, .8), rough=.7); t.h -= .3 * w * (k / 3); t.chip[:] = w * .8; _scratch(t, .5, k=k)


def part(t, mask, fn, seed=0):
    """Run a material on just some texels of a selection."""
    from .paint import Sub
    i = np.nonzero(mask)[0]; q = Sub(t.pt, t.s[i], t.seed + seed); fn(q)
    for a in ('col', 'rough', 'metal', 'emis', 'h', 'occ', 'chip'):
        getattr(t, a)[i] = getattr(q, a)


def cloth(t, col='#4b2036', rough=.86, k=3.0, weave=1.0, fuzz=.3):
    t.base(col, rough); lo = t.fbm(8 / k * 3, 4, 1); g = t.fbm(300 * 3 / k, 2, 2); t.col *= (1 + .18 * lo + .14 * g)[:, None]; t.h += .10 * g * weave
    t.mix(ss(.1, .45, t.edge) * fuzz, col=np.clip(lin(col) * 1.8 + .02, 0, 1)); _dirt(t, .3, k=k)


def leather(t, col='#3a2219', rough=.46, k=3.0, wear=.5):
    t.base(col, rough); a, b, _ = t.cells(260 * 3 / k, 1); cr = ss(.02, .22, b - a); lo = t.fbm(9 * 3 / k, 4, 1); t.h += .12 * cr; t.col *= (.78 + .24 * cr + .16 * lo)[:, None]; t.rough += .10 * (1 - cr) + .06 * lo
    e = t.edge * 1.7 + .4 * t.fbm(60 * 3 / k, 4, 5); w = ss(lerp(1.2, .4, wear), lerp(1.5, .8, wear), e); t.mix(w * .7, col=np.clip(lin(col) * 2.4 + .03, 0, 1), rough=.6); _dirt(t, .35, k=k); t.chip[:] = w * .4


def plastic(t, col='#c8432b', rough=.38, k=3.0, wear=.4, dirt=.4, sun=.15):
    """Injection-moulded plastic: bleached tops, whitened stress marks on edges, scuffs."""
    t.base(col, rough); lo = t.fbm(7 * 3 / k, 4, 1); mid = t.fbm(40 * 3 / k, 4, 2); g = t.fbm(500 * 3 / k, 2, 3); t.col *= (1 + .10 * lo + .05 * mid)[:, None]; t.h += .04 * g; t.rough += .08 * mid + .05 * lo
    b = lin(col); t.mix(sun * ss(.2, 1, t.N[:, 1]) * (.6 + .4 * lo), col=np.clip(b * 1.4 + .06, 0, .9)); _scratch(t, .9, k=k)
    w = ss(.10, .5, t.edge * 1.2 + .30 * mid) * wear; t.mix(w, col=np.clip(b * 1.5 + .10, 0, .9), rough=rough + .15); _dirt(t, dirt, k=k); t.chip[:] = w * .5


def card(t, col='#a67c4d', rough=.88, k=3.0, wear=.5):
    """Corrugated board: faint flutes, soft crushed edges, damp stains."""
    t.base(col, rough); lo = t.fbm(8 * 3 / k, 4, 1); g = t.fbm(330 * 3 / k, 3, 2); t.col *= (1 + .10 * lo + .09 * g)[:, None]; t.h += .05 * g
    e = ss(.08, .5, t.edge * 1.2 + .22 * t.fbm(50 * 3 / k, 4, 3)); t.mix(e * wear, col=np.clip(lin(col) * 1.45 + .02, 0, .85)); t.h -= .25 * e * wear; st = ss(.25, .32, t.fbm(6 * 3 / k, 3, 9)); t.col *= (1 - .16 * st)[:, None]; _dirt(t, .35, col='#241a10', k=k)


def stone(t, col='#e6e3e0', vein='#7d7c86', rough=.22, k=3.0, rough_out=None, veins=1.0):
    """Marble: soft clouds plus two sets of thin branching veins. rough_out: broken faces."""
    t.base(col, rough); w = t.fbm(4.0 * 3 / k, 4, 1); P0 = t.P.copy(); t.P = P0 + .06 * k / 3 * np.stack([w, t.fbm(4 * 3 / k, 4, 11), t.fbm(4 * 3 / k, 4, 12)], 1)
    v = t.fbm(5.5 * 3 / k, 4, 2, mode=1, gain=.55); v2 = t.fbm(14 * 3 / k, 3, 3, mode=1, gain=.5); t.P = P0; m = ss(.72, .96, v) * .85 + ss(.8, .98, v2) * .35; t.mix(np.clip(m * veins, 0, 1), col=vein)
    t.col *= (1 + .10 * w)[:, None]; t.rough += .05 * t.fbm(40 * 3 / k, 4, 6); _dirt(t, .25, k=k); e = ss(.75, 1.0, t.edge * 1.8 + .4 * t.fbm(70 * 3 / k, 4, 5)); t.mix(e * .7, col=np.clip(lin(col) * .92, 0, .85), rough=.6); t.h -= .3 * e; t.chip[:] = e * .6
    if rough_out:
        g = t.fbm(60 * 3 / k, 5, 7); t.h += 1.2 * g; t.rough[:] = rough_out; t.col *= (1 + .14 * g)[:, None]


def concrete(t, col='#8b8a88', rough=.85, k=3.0):
    t.base(col, rough); g = t.fbm(60 * 3 / k, 6, 1); lo = t.fbm(7 * 3 / k, 4, 2); a, b, i = t.cells(120 * 3 / k, 4); ag = (1 - ss(.18, .3, a)) * (i > .55); t.col *= (1 + .22 * g + .14 * lo)[:, None]; t.mix(ag * .5, col=lin(col) * .55); t.h += .8 * g * k / 3 + .3 * ag; _dirt(t, .4, k=k)


def glassy(t, col='#2f6b46', rough=.08, k=3.0, power=0.0):
    """Coloured glass drawn as an opaque, glossy, slightly inner-lit body (props have no transparency pass)."""
    t.base(col, rough); lo = t.fbm(10 * 3 / k, 3, 1); rim = np.abs(t.N[:, 1]); t.col *= (.75 + .5 * ss(-.4, .8, lo + rim * .4))[:, None]; t.rough += .05 * ss(.1, .6, t.fbm(24 * 3 / k, 4, 2)); t.mix(ss(.1, .5, t.edge) * .6, col=np.clip(lin(col) * 2.5 + .05, 0, 1)); t.emis[:] = power


def rust(t, col='#6b4a33', k=3.0, rough=.8, bare='#7e7a76', amount=.6):
    """Weathered steel: patchy scale over dull metal."""
    t.base(bare, .5, 1.0); a = t.fbm(16 * 3 / k, 5, 1, gain=.6); b = t.fbm(90 * 3 / k, 4, 2); m = ss(.55 - amount, .75 - amount, a * .8 + .25 * b + .5 * (1 - t.cav)); t.mix(m, col=lin(col) * (1 + .5 * b)[:, None], rough=rough, metal=.1); t.h += .3 * m * (1 + b); _dirt(t, .4, k=k)


def embers(t, col='#ff6a1a'):
    """Bed of coals: hot cracks between dark ash cakes."""
    a, b, i = t.cells(26, 3); w = b - a; hot = 1 - ss(.05, .42, w + .10 * t.fbm(40, 3, 2)); t.base('#1a1210', .9); t.mix(hot, col=lin('#ff4a10') + (lin('#ffb648') - lin('#ff4a10')) * (hot ** 2)[:, None]); t.emis[:] = np.clip(hot * 1.1, 0, 1) * (.55 + .45 * ss(-.4, .5, t.fbm(9, 3, 5))); t.h += 12 * ss(.0, .5, w)


def galv(t, col='#959ca4', rough=.40, k=3.0):
    """Hot-dip galvanised sheet with its frozen crystal pattern."""
    metal(t, col, rough, '', .3, k, .5); a, b, i = t.cells(70 * 3 / k, 6); t.col *= (.88 + .24 * i)[:, None]; t.rough += .14 * (i - .5)


REG = dict(embers=embers, galv=galv, coat=coat, polymer=polymer, metal=metal, rubber=rubber, glow=glow, lens=lens, copper=copper, void=void, wood=wood, cloth=cloth, leather=leather, plastic=plastic, card=card, stone=stone, concrete=concrete, glassy=glassy, rust=rust)


def lib(presets):
    """Resolver: preset name, or 'fn:arg,arg,key=arg'."""
    def val(x):
        try:
            return float(x)
        except ValueError:
            return x
    def get(name):
        spec = presets.get(name, name); fn, _, rest = spec.partition(':'); args = [a for a in rest.split(',') if a]; pos = [val(a) for a in args if '=' not in a]; kw = {a.split('=')[0]: val(a.split('=')[1]) for a in args if '=' in a}
        f = REG[fn]; return (lambda t: f(t, *pos, **kw)), ()
    return get
