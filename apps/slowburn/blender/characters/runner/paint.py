"""The Runner's materials. Order matters: cloth and kit first, then seams, prints, wear, and the rain last."""
import numpy as np
from scipy.ndimage import gaussian_filter

from common import mesh as M
from common.paint import Canvas, lin, smooth01
from . import body as bd, coat as ct, lines as LN, prints, tails as tl, hood as hd, gear, limbs
from .zones import Z

PEARL = lin(221, 222, 227)
ICE = lin(171, 174, 184)
SILICONE = (.50, .74, .80)
INK = lin(58, 60, 70)
CHAR = lin(40, 41, 47)


def paint(cv: Canvas, geo):
    c, Q, P, N, z = cv, cv.Q, cv.P, cv.N, cv.z
    nz, nz2, tag = c.noise, c.noise2, c.tag
    gx, gy = tag['gx'], tag['gy']
    big = nz(Q, .30, 3)
    mid = nz2(Q, .07, 3)
    fine = nz(Q, .012, 2)
    up = N[:, 1]

    def grid(cell, half, a=0.0):
        """Woven grid lines along the grain."""
        ca, sa = np.cos(np.radians(a)), np.sin(np.radians(a))
        x, y = gx * ca + gy * sa, gy * ca - gx * sa
        d = np.minimum(np.abs((x / cell) % 1 - .5), np.abs((y / cell) % 1 - .5)) * cell
        return c.aa(d, half)

    # ------------------------------------------------------------ cloth
    shell = z(Z.SHELL, Z.BRIM, Z.COLLAR, Z.CUFF, Z.FLAP, Z.EDGE) & ~c.on('sole*')
    c.fill(shell, PEARL, .44)
    ice = z(Z.SHELL2)
    c.fill(ice, ICE, .58)
    cloth = shell | ice
    rip = grid(.0052, .00022)
    c.h += np.where(shell, rip * .00007, 0)
    c.albedo[shell] *= (1 + .030 * big + .012 * mid)[shell][:, None] * (1 - .035 * rip[shell])[:, None]
    # pearl: cool in one place, faintly warm in another
    t = np.clip(big * .5 + .5, 0, 1)[:, None]
    c.albedo[shell] *= (np.array([1.012, .998, .985]) * t + np.array([.984, 1.0, 1.016]) * (1 - t))[shell]
    c.rough += np.where(shell, .030 * mid + .020 * fine - .05 * rip, 0)
    # stretch gusset: fine vertical rib
    rib = np.cos(gx * 2 * np.pi / .0026)
    c.h += np.where(ice, rib * .00010, 0)
    c.albedo[ice] *= (1 + .05 * rib + .03 * mid)[ice][:, None]
    # small crinkles that a dense shell keeps between its big folds
    crk = np.abs(nz(Q, .050, 3, .55, (1, 1.7, 1)))
    c.h += np.where(shell, np.minimum(crk, .5) * .00085, 0)

    lining = z(Z.LINING)
    c.fill(lining, lin(50, 49, 62), .50)
    a, b = (gx + gy) / .0140, (gx - gy) / .0140
    dia = np.maximum(np.abs(a % 1 - .5), np.abs(b % 1 - .5))
    k = np.clip((.17 - dia) * .014 * 1000 / 1.0 + .5, 0, 1)
    c.fill(lining * k, lin(74, 74, 92), .36, k=.8)
    c.rough += np.where(lining, .05 * mid, 0)

    # ------------------------------------------------------------ dark kit
    web = z(Z.WEB)
    c.fill(web, lin(41, 42, 48), .72)
    r = np.cos(gy * 2 * np.pi / .0030) * np.where((gx / .0030) % 1 > .5, 1, -1)
    c.h += np.where(web, r * .00016, 0)
    c.albedo[web] *= (1 + .16 * r + .06 * fine)[web][:, None]
    c.rough += np.where(web, .05 * r, 0)
    pla = z(Z.PLASTIC)
    c.fill(pla, lin(39, 40, 47), .40)
    grain = nz(Q, .0026, 1)
    c.h += np.where(pla, grain * .000035, 0)
    c.rough += np.where(pla, .035 * grain + .05 * mid, 0)
    c.fill(z(Z.METAL), lin(168, 170, 180), .30, 1.0)
    c.fill(z(Z.POUCH), lin(50, 51, 59), .74)
    w2 = np.cos(gx * 2 * np.pi / .0024) * np.cos(gy * 2 * np.pi / .0024)
    po = z(Z.POUCH)
    c.h += np.where(po, w2 * .00012, 0)
    c.albedo[po] *= (1 + .10 * w2 + .05 * mid)[po][:, None]
    cord = z(Z.CORD)
    c.fill(cord, lin(86, 88, 98), .75)
    c.albedo[cord] *= (1 + .3 * np.sign(np.sin(gy * 2 * np.pi / .004 + gx * 900)))[cord][:, None]
    c.fill(c.on('string'), lin(186, 160, 116), .85)

    # ------------------------------------------------------------ legs
    tr = z(Z.TROUSER, Z.KNEE)
    c.fill(tr, lin(57, 58, 72), .40)
    tw = np.cos((gx + gy) * 2 * np.pi / .0022)
    c.h += np.where(tr, tw * .00005, 0)
    c.albedo[tr] *= (1 + .05 * tw + .10 * big + .05 * mid)[tr][:, None]
    c.rough += np.where(tr, .04 * tw + .05 * mid, 0)
    legs(c, tr, Q, mid, fine)
    boots(c, Q, mid, fine, big)
    gloves(c, geo, mid, fine)
    visor(c, Q, N, mid, fine)
    ga = z(Z.GAITER)
    c.fill(ga, lin(33, 33, 40), .88)
    c.h += np.where(ga, np.cos(gx * 2 * np.pi / .003) * .0002, 0)

    # ------------------------------------------------------------ coat seams
    L = geo['coat']
    coat = c.on('coat')
    back = coat & (Q[:, 2] < -.02)
    trunk = coat & (tag['arm'] == 0)
    kx = LN._kx(Q[:, 1])
    inside = back & trunk & (Q[:, 1] < 1.53)
    k = np.where(inside, c.aa(np.abs(Q[:, 0]) - kx + .5, .5), 0)       # the kite panel lies on top of the back
    c.h += (k * .0011).astype(np.float32)
    c.fill(k, np.array(PEARL) * 1.035, .40, k=.8)
    for s in 'lr':
        d, u = c.line(coat, L['kite_' + s], .03)
        c.pucker(d, u, .020, .00045, .019, 1)
        c.piping(d)
        for at in (.0088,):
            c.stitch(d, u, at)
        d, u = c.line(coat, L['top_' + s], .03)
        c.pucker(d, u, .016, .00040, .017, 2)
        c.piping(d, .0019, .0012)
        d, u = c.line(coat, L['armhole_' + s], .03, closed=True)
        c.pucker(d, u, .020, .0007, .021, 3)
        c.tape(d, .0072, .00055, .38)
        c.groove(d, .0003, .0005, .0009)
        c.stitch(d, u, .0052)
        for q in ('gus_f_', 'gus_b_'):
            d, u = c.line(coat, L[q + s], .03)
            c.pucker(d, u, .014, .00045, .016, 4)
            c.tape(d, .0042, .0005, .42, np.array(PEARL) * .86)
            c.stitch(d, u, .0024, color=np.array(ICE) * .8)
        for j, dl in enumerate(L['darts_' + s]):
            d, u = c.line(coat, dl, .03)
            e = smooth01(.075, .035, u) if False else 1
            c.pucker(d, u, .013, .0008, .013, 5 + j)
            c.groove(d, .0003, .0007, .0011)
            c.stitch(d, u, .0036)
    for n in ('chest_zip', 'hand_zip'):
        zipper(c, coat, L[n])
    # hem casing above the belt, collar seam
    d = np.abs(Q[:, 1] - 1.047)
    c.stitch(np.where(trunk, d, 9.0).astype(np.float32), np.arctan2(Q[:, 0], Q[:, 2]) * .14, .0)

    # tails
    for key, T in geo['tails'].items():
        kind, side = key[:-1], key[-1]
        name = f'tail_{kind}_{side}'
        on = c.on(name)
        out_ = on & z(Z.SHELL)
        lin_ = on & z(Z.LINING)
        lit = 'back' if kind == 'back' else 'front'
        for e in ('front', 'back', 'hem'):
            d, u = c.line(on, T[e], .05)
            c.tape(np.where(out_, d, 9), .0245 if e == 'hem' else .0125, .00045)
            for at in ((.0225, .0205) if e == 'hem' else (.0105,)):
                c.stitch(np.where(out_, d, 9), u, at)
            c.pucker(np.where(out_, d, 9), u, .022, .0006, .024, 9)
            c.tape(np.where(lin_, d, 9), .018, .0004, .42, lin(38, 38, 48))
            if e == lit:
                ed = on & z(Z.EDGE)
                v = tag['v']
                run = np.clip((v - .045) / .01, 0, 1) * np.clip((.978 - v) / .012, 0, 1)
                near = d < .006
                g = np.where(ed & near, c.aa(np.abs(tag['edge'] - 1.0) * .0036, .0024), 0) * run
                c.fill(g, SILICONE, .28)
                c.glow = np.maximum(c.glow, g.astype(np.float32))
        if kind == 'side':
            d, u = c.line(out_, T['seam'], .03)
            c.pucker(d, u, .018, .0006, .02, 11)
            c.tape(d, .0060, .0005, .38)
            c.groove(d, .0003, .0005, .0009)

    # hood
    H = geo['hood']
    ho = c.on('hood') & z(Z.SHELL, Z.BRIM)
    for n in ('gus_l', 'gus_r'):
        d, u = c.line(ho, H[n], .03)
        c.pucker(d, u, .018, .00045, .018, 12)
        c.piping(d)
        c.stitch(d, u, .0085)
    d, u = c.line(ho, H['band'], .03)
    band = np.where(ho, smooth01(.074, .068, tag['v']), 0)
    c.h += (band * .0008).astype(np.float32)
    c.groove(d, .0004, .0005, .0010)
    c.stitch(d, u, .0030)
    d, u = c.line(ho, H['band2'], .02)
    c.stitch(d, u, .0)
    for n in ('cheek_l', 'cheek_r'):
        d, u = c.line(ho, H[n], .03)
        c.pucker(d, u, .014, .0005, .017, 13)
        c.tape(d, .0050, .00045, .38)
        c.stitch(d, u, .0034)

    # collar, cuffs, flap
    co = c.on('collar') & z(Z.COLLAR)
    v = tag['v']
    vv = np.where(co, np.abs(v - .30) * .075, 9).astype(np.float32)
    c.stitch(vv, tag['u'] * .80, .0)
    c.stitch(vv, tag['u'] * .80, .0045)
    c.h += np.where(co, nz(np.stack([tag['u'] * .8, v * .02, v * 0], 1), .030, 2) * .0010 * smooth01(.95, .3, v), 0)
    for s in 'lr':
        cu = c.on('cuff_' + s) & z(Z.CUFF)
        vv = np.where(cu, np.abs(v - .245) * .090, 9).astype(np.float32)
        uu = tag['u'] * .37
        c.stitch(vv, uu, .0)
        c.stitch(vv, uu, .0075)
        c.pucker(np.where(cu, np.abs(v - .30) * .09, 9), uu, .020, .0010, .022, 14)
        # closing tab with a snap
        uc = np.abs((tag['u'] % 1) - .70)
        tab = np.where(cu & (v > .20) & (v < .62), c.aa(uc * .37, .0115), 0) * c.aa(np.abs(v - .40) * .09, .0165)
        c.fill(tab, lin(46, 47, 54), .62)
        c.h += (tab * .0012).astype(np.float32)
        snap(c, tab > .5, np.hypot(uc * .37, (v - .375) * .09))
    fl = c.on('flap')
    F = geo['flap']
    d, u = c.line(fl, F['light'], .03)
    c.piping(d, .0021, .0013)
    for n in ('left', 'right'):
        d, u = c.line(fl, F[n], .02)
        c.stitch(d, u, .0045)
    for p in F['snaps']:
        snap(c, fl, np.linalg.norm(Q - p, axis=1), .0072)

    # ------------------------------------------------------------ prints
    A = prints.sleeve_mark()
    for img, sel, o in ((A, coat & (tag['arm'] > 0), geo['sleeve_mark']), (prints.tail_mark(), c.on('tail_back_r') & z(Z.SHELL), geo['tail_mark'])):
        k = c.decal(sel, img, o[0], o[1], o[2], o[3], .06)
        c.fill(k, INK if o[4] else lin(150, 153, 165), .30, k=.92)
        c.h += k * .00006
    k = c.decal(c.on('tail_side_l') & z(Z.LINING), prints.care_label(), *geo['care'][:4], .05)
    c.fill(k, lin(150, 152, 165), .5, k=.8)

    straps(c, geo)
    tag_card(c, geo, fine)
    diamond(c)
    wear(c, cloth, big, mid, fine, geo)
    rain(c, cloth, up, big, mid)
    return c


# ---------------------------------------------------------------- pieces
def snap(c, sel, d, r=.0060):
    k = c.aa(np.where(sel, d, 9), r)
    c.fill(k, lin(60, 61, 70), .30, 0)
    e = np.clip(d / r, 0, 1.6)
    c.h += np.where(sel, k * (.0009 - .0006 * np.exp(-((e - .55) / .14) ** 2)), 0).astype(np.float32)
    c.cav += np.where(sel & (d > r) & (d < r + .0016), .55, 0).astype(np.float32)


def zipper(c, sel, line):
    d, s = c.line(sel, line, .025)
    n = s.max()
    end = smooth01(-.002, .001, s) * (s > .0005) * (s < n - .0005)
    c.pucker(d, s, .016, .0006, .018, 20)
    w = c.aa(d, .0062) * end
    c.h += (w * .0007).astype(np.float32)
    c.fill(w, lin(52, 53, 61), .34)                         # water-tight tape
    g = np.exp(-(d / .0008) ** 2) * end
    c.h -= (g * .0009).astype(np.float32)
    c.cav += (.6 * g).astype(np.float32)
    # puller
    q = np.hypot(d, np.maximum(np.abs(s - .010) - .005, 0))
    k = c.aa(np.where(sel, q, 9), .0030)
    c.fill(k, lin(120, 122, 132), .3, .6)
    c.h += (k * .0014).astype(np.float32)


def legs(c, tr, Q, mid, fine):
    x, y, zz = np.abs(Q[:, 0]), Q[:, 1], Q[:, 2]
    a = np.degrees(np.arctan2(Q[:, 0] * np.sign(Q[:, 0]) - .089, zz + .004))      # 0 front, 90 outside, 180 back
    r = .058
    # articulated knee panel
    dx, dy = np.abs(a) * np.pi / 180 * r, np.abs(y - .520)
    q = np.maximum(dx - (.034 + .10 * np.clip(y - .52, -.1, .1)), dy - .078)
    kn = np.where(tr & (np.abs(a) < 95), c.aa(q + .5, .5), 0)
    c.fill(kn, lin(66, 68, 80), .60)
    c.h += (kn * .0011).astype(np.float32)
    e = np.where(tr & (np.abs(a) < 95), np.abs(q), 9).astype(np.float32)
    c.groove(e, .0004, .0006, .0011)
    c.stitch(np.where(q < 0, e, 9).astype(np.float32), y + dx, .0040, color=lin(96, 98, 112))
    for yy in (.552, .520, .488):
        d = np.where((kn > .5) & (dx < .030), np.abs(y - yy + .10 * dx * np.sign(yy - .52)), 9).astype(np.float32)
        c.groove(d, .0008, .0011, .0050)
    # outseam: flat fell with a dark welt
    d = np.where(tr & (np.abs(a - 90) < 50), np.abs(a - 90) * np.pi / 180 * np.maximum(np.hypot(x - .089, zz), .03), 9).astype(np.float32)
    d = np.where(y > .82, np.where(tr, np.abs(zz + .008), 9), d).astype(np.float32)
    c.tape(d, .0055, .0006, .34, lin(44, 45, 56))
    c.stitch(d, y, .0040, color=lin(90, 92, 106))
    # slanted front pocket, fly, thigh pocket
    d = np.where(tr & (zz > 0) & (y > .84) & (y < .965), np.abs((x - .070) - (.965 - y) * .55), 9).astype(np.float32)
    c.groove(d, .0005, .0008, .0012)
    c.stitch(d, y, .0045, color=lin(90, 92, 106))
    d = np.where(tr & (zz > 0) & (y > .84), np.abs(x), 9).astype(np.float32)
    c.groove(d, .0004, .0006, .0012)
    dy, da = np.abs(y - .715) - .062, np.abs(a - 78) * np.pi / 180 * .076 - .043
    q = np.maximum(dy, da)
    k = np.where(tr, c.aa(q + .5, .5), 0)
    c.h += (k * .0012).astype(np.float32)
    c.groove(np.where(tr, np.abs(q), 9).astype(np.float32), .0004, .0006, .0012)
    c.stitch(np.where(tr & (q < 0), np.abs(q), 9).astype(np.float32), y + a * .001, .0040, color=lin(90, 92, 106))
    d = np.where(k > .5, np.abs(y - .752), 9).astype(np.float32)
    c.groove(d, .0008, .0010, .0014)


def boots(c, Q, mid, fine, big):
    bo = c.z(Z.BOOT)
    c.fill(bo, lin(48, 49, 57), .46)
    leather = c.noise(Q, .0045, 2)
    c.h += np.where(bo, np.abs(leather) * .00012, 0)
    c.rough += np.where(bo, .05 * mid + .03 * leather, 0)
    y, zz = Q[:, 1], Q[:, 2]
    x = np.abs(Q[:, 0]) - .089
    sel = bo & (Q[:, 0] > 0)
    t2 = lin(66, 68, 78)
    # toe cap and heel counter: rubber rand
    toe = zz - .128 - .25 * (y - .05)
    heel = -zz - .062 - .55 * (y - .045)
    for d0, lim in ((toe, y < .13), (heel, y < .16)):
        k = np.where(bo & lim, c.aa(-d0 + .5, .5), 0)
        c.fill(k, lin(37, 38, 44), .62)
        c.h += (k * .0011).astype(np.float32)
        d = np.where(bo & lim, np.abs(d0), 9).astype(np.float32)
        c.groove(d, .0004, .0006, .0010)
        c.stitch(np.where(d0 < 0, d, 9).astype(np.float32), x + y, .0036, color=t2)
    rand = np.where(bo, c.aa(y - .050 - .10 * np.maximum(zz - .12, 0) + .5, .5), 0)
    c.fill(rand, lin(37, 38, 44), .62)
    c.h += (rand * .0009).astype(np.float32)
    # tongue with five webbing rungs up the front
    front = bo & (zz > -.02)
    wd = np.abs(x) - (.0200 + .010 * smooth01(.10, .30, y))
    tg = np.where(front & (y > .092), c.aa(wd + .5, .5), 0)
    c.fill(tg, lin(58, 60, 70), .70)
    d = np.where(front & (y > .092), np.abs(wd), 9).astype(np.float32)
    c.groove(d, .0006, .0012, .0014)
    c.stitch(np.where(wd > 0, d, 9).astype(np.float32), y, .0040, color=t2)
    for j in range(7):
        yy = .112 + .034 * j + .0004 * j * j
        dy = y - yy - .22 * (np.abs(x)) * (1 if j < 2 else .3)
        k = np.where(front, c.aa(np.abs(dy), .0050) * c.aa(np.abs(x) - .029 + .5, .5), 0)
        c.fill(k, lin(36, 37, 43), .66)
        c.h += (k * .0016).astype(np.float32)
        ey = np.where(front, np.hypot(np.abs(x) - .0290, dy), 9)
        snap(c, front, ey, .0036)
    # side zip on the inside, padded ankle ridges behind
    d = np.where(sel & (x < 0) & (np.abs(zz + .040) < .03) & (y > .085), np.abs(zz + .040 + .10 * (y - .2)), 9).astype(np.float32)
    c.tape(d, .0055, .0006, .5, lin(37, 38, 44))
    c.groove(d, .0006, .0010, .0010)
    for yy in (.215, .235, .255):
        d = np.where(bo & (zz < -.045), np.abs(y - yy), 9).astype(np.float32)
        c.groove(d, .0014, .0022, .0060)
    d = np.where(bo, np.abs(y - .355), 9).astype(np.float32)
    c.stitch(d, np.arctan2(x, zz + .03) * .06, .0, color=t2)
    c.stitch(d, np.arctan2(x, zz + .03) * .06, .0045, color=t2)

    # ---- soles
    so = c.on('sole*')
    c.fill(so, lin(33, 33, 38), .74)
    v = c.tag['v']
    side = so & (N_abs(c, 1) < .75)
    u = c.tag['u'] * .60
    wall = side & (v > .70)
    lug = np.abs((u / .0165) % 1 - .5)
    k = np.where(wall, np.clip((lug - .33) * .0165 * 1000 + .5, 0, 1), 0)
    c.h -= (k * .0030).astype(np.float32)
    c.cav += (.6 * k).astype(np.float32)
    ed = so & c.z(Z.EDGE)
    c.fill(ed, SILICONE, .3)
    c.glow = np.maximum(c.glow, np.where(ed, 1.0, 0).astype(np.float32))
    up = side & (v < .42)
    c.h += np.where(up, .0004 * np.cos(u * 2 * np.pi / .0040) * smooth01(.10, .2, v), 0).astype(np.float32)
    # tread: diamond lugs under the ball and heel, channels out to the edge
    bt = so & (c.N[:, 1] < -.6)
    p, q = (x + (zz * .62)) / .0190, (x - (zz * .62)) / .0190
    m = np.maximum(np.abs(p % 1 - .5), np.abs(q % 1 - .5))
    g = np.where(bt, np.clip((m - .36) * 19, 0, 1), 0)
    ch = np.where(bt, np.clip((.0034 - np.abs(x)) * 900, 0, 1), 0)
    arch = np.where(bt, smooth01(-.055, -.045, zz) * smooth01(.025, .012, zz), 0)
    g = np.maximum(g * (1 - arch), ch * (1 - arch))
    c.h -= (g * .0045 + arch * .003).astype(np.float32)
    c.cav += (.75 * g + .3 * arch).astype(np.float32)
    c.fill(bt * (1 - np.maximum(g, arch)), lin(52, 52, 58), .80, k=.8)


def N_abs(c, k):
    return np.abs(c.N[:, k])


def gloves(c, geo, mid, fine):
    ha = c.on('hand_l')
    lab = geo['hand_label']
    c.fill(ha & (lab == 0), lin(84, 87, 100), .74)
    knit = np.cos(c.tag['gx'] * 2 * np.pi / .0021) * np.cos(c.tag['gy'] * 2 * np.pi / .0021)
    c.h += np.where(ha & (lab == 0), knit * .00010, 0)
    c.fill(ha & (lab == 1), lin(44, 45, 52), .52)
    c.h += np.where(ha & (lab == 1), np.abs(c.noise(c.Q, .004, 2)) * .00014, 0)
    c.fill(ha & (lab == 2), lin(34, 35, 41), .36)
    c.fill(ha & (lab == 3), np.array(PEARL) * .94, .42)
    c.fill(ha & (lab == 4), lin(38, 39, 45), .70)
    c.rough += np.where(ha, .05 * mid + .03 * fine, 0)


def visor(c, Q, N, mid, fine):
    vi = c.z(Z.VISOR)
    x, y = Q[:, 0], Q[:, 1]
    c.fill(vi, (.0085, .0090, .0120), .085)
    c.rough += np.where(vi, .030 * np.clip(mid, 0, 1) + .012 * fine, 0)
    # jaw guard: matt, joined along a shallow curve, three slots a side
    j = y - (1.648 - 1.9 * x * x)
    k = np.where(vi, c.aa(j + .5, .5), 0)
    c.fill(k, lin(27, 28, 34), .48)
    c.h += (k * .0009).astype(np.float32)
    c.groove(np.where(vi, np.abs(j), 9).astype(np.float32), .0006, .0010, .0010)
    for i in range(3):
        d = np.maximum(np.abs((y - (1.625 - .0085 * i)) - .35 * (np.abs(x) - .03)) - .0011, np.abs(np.abs(x) - (.031 - .002 * i)) - .0115)
        d = np.where(vi, np.maximum(d, 0), 9).astype(np.float32)
        g = np.exp(-(d / .0009) ** 2)
        c.h -= (g * .0016).astype(np.float32)
        c.cav += (.8 * g * (d < .01)).astype(np.float32)
    # brow gasket
    g = np.where(vi, smooth01(1.786, 1.792, y), 0)
    c.fill(g, lin(30, 31, 37), .55)
    # the light: one narrow line
    yl = 1.7135 - .55 * x * x
    taper = np.clip((.0535 - np.abs(x)) / .010, 0, 1) ** .5
    d = np.where(vi, np.abs(y - yl), 9)
    hw = .0019 * taper + 1e-5
    slot = c.aa(d, hw + .0016) * (np.abs(x) < .0555)
    c.fill(slot, (.004, .004, .006), .25)
    c.h -= (slot * .0007).astype(np.float32)
    k = np.where(np.abs(x) < .0535, c.aa(d, hw), 0)
    c.fill(k, SILICONE, .2)
    c.glow = np.maximum(c.glow, k.astype(np.float32))


def straps(c, geo):
    st = c.on('strap', 'belt')
    u, v = c.tag['u'], c.tag['v']
    w = np.where(c.on('strap'), .041, .046)
    e = np.minimum(u, 1 - u) * w
    # tracer thread along both edges
    c.stitch(np.where(st, np.abs(e - .0052), 9).astype(np.float32), v, .0, .0056, .0040, .0005, .0003, lin(140, 145, 158))
    pad = np.where(c.on('strap'), c.tag.get('pad', 0), 0)
    k = smooth01(.45, .55, pad)
    c.fill(k * (e > .003), lin(52, 53, 61), .66)
    q = np.maximum(np.abs(((v + (u - .5) * w) / .016) % 1 - .5), np.abs(((v - (u - .5) * w) / .016) % 1 - .5))
    c.h += np.where(k > .5, (np.clip(q, 0, .5) * -.0045), 0).astype(np.float32)


def tag_card(c, geo, fine):
    ta = c.on('tag')
    fib = c.noise2(c.Q, .006, 3, .6, (1, 1, 1))
    c.fill(ta, lin(203, 172, 124), .82)
    c.albedo[ta] *= (1 + .07 * fib + .05 * fine)[ta][:, None]
    ink, stamp = prints.parcel_tag()
    o, r, u, w = geo['tag']
    k = c.decal(ta, stamp, o, r, u, w, .03, 'P')
    c.fill(k, lin(18, 150, 178), .7, k=.75)
    k = c.decal(ta, ink, o, r, u, w, .03, 'P')
    c.fill(k, lin(38, 32, 34), .7, k=.9)
    # eyelet and handled edges
    p = c.P - o
    x, y = p @ r, p @ u
    d = np.where(ta, np.hypot(x, y - .0335), 9)
    c.fill(c.aa(d, .0062), lin(178, 60, 48), .6)
    c.fill(c.aa(d, .0024), lin(30, 26, 26), .8)
    b = np.where(ta, np.minimum(.0265 - np.abs(x), .044 - np.abs(y)), 9)
    c.fill(smooth01(.0022, .0002, b) * (b < 1), lin(150, 120, 80), .85, k=.6)
    c.fill(smooth01(.35, 1.2, c.noise(c.Q, .03, 2)) * ta, lin(150, 122, 86), .5, k=.35)


def diamond(c):
    di = c.z(Z.LIGHT)
    c.fill(di, (.55, .82, .88), .16)
    f = np.abs(np.sum(c.N * c.Nl, 1))
    c.glow = np.maximum(c.glow, np.where(di, 1.0, 0).astype(np.float32))


# ---------------------------------------------------------------- age and weather
def wear(c, cloth, big, mid, fine, geo):
    r, size = c.r, c.size
    y = c.Q[:, 1]
    # folds: a shade rougher in the valleys, a touch polished on the ridges
    Ni = r.image(c.N)
    rho = r.image(c.rho)
    sm = gaussian_filter(Ni, (3, 3, 0))
    Pi = r.image(c.P)
    dNx, dNy = np.roll(sm, -4, 1) - np.roll(sm, 4, 1), np.roll(sm, -4, 0) - np.roll(sm, 4, 0)
    dPx, dPy = np.roll(Pi, -4, 1) - np.roll(Pi, 4, 1), np.roll(Pi, -4, 0) - np.roll(Pi, 4, 0)
    s2 = (8 / rho) ** 2
    H = np.clip((np.sum(dNx * dPx, 2) + np.sum(dNy * dPy, 2)) / s2, -160, 160) * .5      # mean curvature, 1/m, + = ridge
    H = r.take(gaussian_filter(H.astype(np.float32), 1.2))
    c.curv = H
    val, rid = np.clip(-H / 40, 0, 1), np.clip(H / 60, 0, 1)
    c.rough += np.where(cloth, .10 * val - .03 * rid, 0)
    c.albedo[cloth] *= (1 - .07 * val)[cloth][:, None]
    # kit: edges rubbed pale and smooth
    kit = c.z(Z.PLASTIC)
    e = np.clip((H - 45) / 70, 0, 1) * np.clip(.75 + .6 * mid, 0, 1)
    c.fill(np.where(kit, e, 0), lin(104, 106, 118), .30, k=.75)
    sc = smooth01(1.45, 1.75, np.abs(c.noise2(c.Q, .030, 2, .6, (1, .10, 1)))) * smooth01(-.2, .8, big)
    c.fill(np.where(kit, sc, 0), lin(92, 94, 104), .45, k=.5)
    bo = c.z(Z.BOOT) | (c.on('sole*') & ~c.z(Z.EDGE))
    low = smooth01(.16, .03, y)
    sc = smooth01(.9, 1.5, np.abs(c.noise(c.Q, .045, 3, .65, (1, .35, .5)))) * low
    c.fill(np.where(bo, sc, 0), lin(98, 97, 104), .68, k=.45)
    # street splash climbing the tails
    ta = c.on('tail*') & c.z(Z.SHELL, Z.EDGE) & (c.glow < .1)
    v = c.tag['v']
    n = c.noise(c.Q, .050, 4, .7)
    spl = smooth01(.62, 1.02, v + .10 * n) * .55 + smooth01(1.0, 1.7, c.noise2(c.Q, .010, 2) + 1.1 * (v - .55)) * smooth01(.45, .8, v) * .55
    c.fill(np.where(ta, np.clip(spl, 0, .8), 0), lin(124, 121, 130), .55, k=.62)
    # hands and cuffs, elbows, shoulder under the strap
    cu = c.on('cuff*') & c.z(Z.CUFF)
    c.fill(np.where(cu, smooth01(.36, .16, v) * (.55 + .3 * n), 0), lin(150, 148, 156), .5, k=.45)
    gr = np.where(cloth, smooth01(.55, 1.6, big + .5 * n), 0)
    c.fill(gr, lin(176, 175, 184), .5, k=.22)
    for d in geo['strap_shadow'](c):
        c.fill(np.where(cloth, d, 0), lin(168, 167, 176), .5, k=.35)


def rain(c, cloth, up, big, mid):
    """Beads on whatever sheds water. They gather on shoulders, hood and forearms, thin out on hanging cloth."""
    shed = c.z(Z.SHELL, Z.BRIM, Z.COLLAR, Z.CUFF, Z.FLAP) & (c.glow < .1)
    patch = smooth01(-.9, .8, c.noise(c.Q, .055, 2) + .3 * big)
    d = np.where(shed, (.18 + .82 * smooth01(-.15, .75, up)) * (.25 + .75 * patch), 0)
    d = np.where(c.z(Z.PLASTIC, Z.BOOT, Z.VISOR), .30 * patch * (.4 + .6 * smooth01(-.1, .6, up)), d)
    d = np.where(c.on('hand*') | c.on('sole*'), 0, d)
    cov = c.beads(d.astype(np.float32), .0008, .0030, 4, 11000, .34)
    cov += c.beads((d * smooth01(.2, .9, up)).astype(np.float32), .0020, .0046, 5, 900, .30)
    cov = np.clip(cov, 0, 1)
    c.albedo *= (1 - .06 * cov)[:, None]
    c.rough += cov * (.07 - c.rough)
    # dampness between the beads, where water sits
    damp = np.where(shed, smooth01(.35, .95, up) * patch, 0)
    c.rough -= .10 * damp
    c.albedo *= (1 - .035 * damp)[:, None]
    c.rough = np.clip(c.rough, .05, .97).astype(np.float32)
