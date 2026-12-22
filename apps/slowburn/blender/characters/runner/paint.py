"""The Runner's materials. Order matters: cloth and kit first, then seams, prints, wear, and the rain last."""
import numpy as np
from scipy.ndimage import gaussian_filter

from common import mesh as M
from common.paint import Canvas, lin, smooth01
from . import body as bd, coat as ct, lines as LN, pack as pk, prints, tails as tl, hood as hd, gear, limbs
from .zones import Z

PEARL = lin(209, 211, 217)      # about .64, so the coat body lands near .60 after panel blocking; shading lives in the occlusion map
ICE = lin(148, 152, 164)
SILICONE = (.50, .74, .80)
INK = lin(58, 60, 70)
CHAR = lin(40, 41, 47)
TAPE = np.array(PEARL) * np.array([.70, .73, .78])      # heat tape: a shade cooler and glassier than the cloth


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
    shell = z(Z.SHELL, Z.BRIM, Z.COLLAR, Z.CUFF, Z.FLAP, Z.EDGE, Z.CAPE, Z.WAIST) & ~c.on('sole*', 'pack*')
    c.fill(shell, PEARL, .42)
    sail = c.on('tail*', 'peplum') & shell
    c.fill(sail, None, .30)                                 # the sails are the glossy side of the cloth
    ice = z(Z.SHELL2)
    c.fill(ice, ICE, .58)
    cloth = shell | ice
    rip = grid(.0052, .00022)
    c.h += np.where(shell, rip * .00007, 0)
    c.albedo[shell] *= (1 + .014 * big + .008 * mid)[shell][:, None] * (1 - .035 * rip[shell])[:, None]
    # pearl: cool in one place, faintly warm in another
    t = np.clip(big * .5 + .5, 0, 1)[:, None]
    c.albedo[shell] *= (np.array([1.012, .998, .985]) * t + np.array([.984, 1.0, 1.016]) * (1 - t))[shell]
    c.rough += np.where(shell, .030 * mid + .020 * fine - .05 * rip, 0)
    # cut from three bolts of cloth: yoke and sail fronts lightest, body and sleeves a shade down, trims and side panels lower still
    def shade(sel, k):
        c.albedo[sel] *= np.asarray(k, np.float32)
    shade(c.on('coat') & shell, .93)
    shade(c.on('hood') & shell & (np.abs(tag['u']) < hd.GUSSET / (hd.NU // 2)), (.80, .82, .86))
    shade(z(Z.BRIM, Z.COLLAR), (.80, .82, .86))
    shade(z(Z.CUFF), .86)
    shade(z(Z.WAIST), .84)
    shade(c.on('tail_side*') & shell & (tag['u'] > .56), (.78, .80, .85))
    shade(c.on('tail_back*') & shell & (tag['u'] < .56), (.90, .91, .94))
    # stretch gusset: fine vertical rib
    rib = np.cos(gx * 2 * np.pi / .0042)
    c.h += np.where(ice, rib * .00010, 0)
    c.albedo[ice] *= (1 + .05 * rib + .03 * mid)[ice][:, None]
    # small crinkles that a dense shell keeps between its big folds
    crk = np.abs(nz(Q, .050, 3, .55, (1, 1.7, 1)))
    c.h += np.where(shell, np.minimum(crk, .5) * .00055, 0)

    lining = z(Z.LINING)
    c.fill(lining, lin(37, 38, 50), .46)
    c.rough += np.where(lining, .05 * mid, 0)
    im, hot = prints.route_map()
    i = np.nonzero(lining & c.on('tail*', 'peplum'))[0]
    for A, col, k in ((np.asarray(im, np.float32) / 255, lin(98, 104, 124), .85), (np.asarray(hot, np.float32) / 255, lin(46, 146, 166), .85)):
        A = gaussian_filter(A, 1.6, mode='wrap')
        n = A.shape[0]
        per = .40
        from scipy.ndimage import map_coordinates
        q = map_coordinates(A, [(gy[i] / per % 1) * n, (gx[i] / per % 1) * n], order=1, mode='grid-wrap')
        w = np.zeros(c.n, np.float32)
        w[i] = q
        c.fill(w, col, .34, k=k)

    # ------------------------------------------------------------ dark kit
    web = z(Z.WEB)
    c.fill(web, lin(41, 42, 48), .72)
    r = np.cos(gy * 2 * np.pi / .0044) * np.where((gx / .0052) % 1 > .5, 1, -1)
    c.h += np.where(web, r * .00016, 0)
    c.albedo[web] *= (1 + .16 * r + .06 * fine)[web][:, None]
    c.rough += np.where(web, .05 * r, 0)
    pla = z(Z.PLASTIC)
    c.fill(pla, lin(39, 40, 47), .40)
    grain = nz(Q, .0046, 1)
    c.h += np.where(pla, grain * .000035, 0)
    c.rough += np.where(pla, .035 * grain + .05 * mid, 0)
    c.fill(z(Z.METAL), lin(168, 170, 180), .30, 1.0)
    c.fill(z(Z.POUCH), lin(50, 51, 59), .74)
    w2 = np.cos(gx * 2 * np.pi / .0024) * np.cos(gy * 2 * np.pi / .0024)
    po = z(Z.POUCH)
    c.h += np.where(po, w2 * .00012, 0)
    c.albedo[po] *= (1 + .10 * w2 + .05 * mid)[po][:, None]
    cord = z(Z.CORD)
    c.fill(cord, lin(198, 200, 207), .70)                   # pale: a dark cord on a white hood looks like a scratch
    c.fill(c.on('hoodkit') & z(Z.PLASTIC), lin(150, 154, 166), .38)
    c.albedo[cord] *= (1 + .12 * np.sign(np.sin(gy * 2 * np.pi / .006 + gx * 700)))[cord][:, None]
    c.fill(c.on('string'), lin(186, 160, 116), .85)

    # ------------------------------------------------------------ legs
    tr = z(Z.TROUSER, Z.KNEE)
    c.fill(tr, lin(57, 58, 72), .40)
    tw = np.cos((gx + gy) * 2 * np.pi / .0062)
    c.h += np.where(tr, tw * .00005, 0)
    c.albedo[tr] *= (1 + .05 * tw + .10 * big + .05 * mid)[tr][:, None]
    c.rough += np.where(tr, .04 * tw + .05 * mid, 0)
    legs(c, tr, Q, mid, fine)
    boots(c, Q, mid, fine, big)
    gloves(c, geo, mid, fine)
    visor(c, Q, N, mid, fine)
    ga = z(Z.GAITER)
    c.fill(ga, lin(33, 33, 40), .88)
    c.h += np.where(ga, np.cos(gx * 2 * np.pi / .012) * .0004, 0)

    pack(c, geo, mid, fine, big)
    peak(c, mid)
    me = z(Z.MESH)
    c.fill(me, lin(30, 31, 36), .85)
    wa = z(Z.WAIST)
    c.fill(wa, np.array(PEARL) * .90, .50)
    for at in (.18, .50, .80):
        c.stitch(np.where(wa, np.abs(tag['u'] - at) * .044, 9).astype(np.float32), tag['v'], .0)
    c.h += np.where(wa, nz(np.stack([tag['v'], tag['u'] * .01, tag['v'] * 0], 1), .011, 2) * .0011, 0)

    # ------------------------------------------------------------ coat seams
    L = geo['coat']
    coat = c.on('coat')
    trunk = coat & (tag['arm'] == 0)
    kx = LN._kx(Q[:, 1])
    inside = trunk & (Q[:, 2] < -.02) & (Q[:, 1] < 1.53)
    k = np.where(inside, c.aa(np.abs(Q[:, 0]) - kx + .5, .5), 0)       # the back panel lies on top of the back
    c.h += (k * .0011).astype(np.float32)
    c.fill(k, np.array(PEARL) * 1.035, .40, k=.8)

    def tape(d, half=.0092, k=1.0):
        """Heat tape: glassy, crisp edged, with a faint pressed seam down the middle."""
        c.tape(d, half, .00045, .23, TAPE, k)
        e = np.exp(-(np.abs(d - half + .0010) / .0006) ** 2) * (d < .03)
        c.h -= (e * .00016 * k).astype(np.float32)
        c.groove(d, .0002, .00035 * k, .0009)
    for s in 'lr':
        d, u = c.line(coat, L['kite_' + s], .03)
        c.pucker(d, u, .020, .00045, .019, 1)
        c.piping(d)
        c.stitch(d, u, .0088)
        d, u = c.line(coat, L['top_' + s], .03)
        c.pucker(d, u, .016, .00040, .017, 2)
        c.piping(d, .0019, .0012)
        d, u = c.line(coat, L['armhole_' + s], .03, closed=True)
        c.pucker(d, u, .020, .0007, .021, 3)
        tape(d)
        for q in ('gus_f_', 'gus_b_'):
            d, u = c.line(coat, L[q + s], .03)
            c.pucker(d, u, .014, .00045, .016, 4)
            tape(d, .0062)
        for j, dl in enumerate(L['darts_' + s]):
            d, u = c.line(coat, dl, .03)
            c.pucker(d, u, .013, .0008, .013, 5 + j)
            tape(d, .0052)
        d, u = c.line(coat, L['wrist_' + s], .03, closed=True)
        c.pucker(d, u, .018, .0006, .02, 6)
        tape(d, .0070)
    for n in ('chest_zip',):
        zipper(c, coat, L[n])

    # storm yoke: lit free edge, taped shoulder seam, and a strip of mesh that breathes underneath
    yo = c.on('yoke') & z(Z.CAPE)
    ed = geo['yoke_edge']
    d, u = c.line(yo, ed, .06)
    c.h += (np.where(yo, c.aa(d, .0165), 0) * .0005).astype(np.float32)
    c.stitch(d, u, .0150)
    c.stitch(d, u, .0128)
    lit = np.where(tag['edge'] < .5, 1, 0)
    c.piping(np.where(yo & (tag['edge'] < 1.2), np.abs(d - .0052 * lit), 9).astype(np.float32), .0020, .0012)
    for s in 'lr':
        d, u = c.line(yo, L['ridge_' + s], .03)
        c.pucker(d, u, .018, .0006, .020, 15)
        tape(d, .0105)
    d, u = c.line(coat, ed, .05)
    side = np.where(coat, np.maximum(LN.below_edge(Q, ed), 0), 9)
    vent = np.where(coat & (d < .05) & (side < 9), c.aa(np.abs(side - .007), .0085), 0)
    c.fill(vent, lin(43, 45, 53), .80)
    ph = np.abs((u / .0042 + (np.round(side / .0036) % 2) * .5) % 1 - .5) * .0042
    pore = vent * np.clip((.0011 - np.hypot(ph, np.abs(side / .0036 % 1 - .5) * .0036)) * 1200 + .5, 0, 1)
    c.h -= (pore * .0010).astype(np.float32)
    c.cav += (pore * .6).astype(np.float32)

    # sails
    for key, T in geo['tails'].items():
        kind, side = key[:-1], key[-1]
        on = c.on(f'tail_{kind}_{side}')
        out_, lin_ = on & z(Z.SHELL), on & z(Z.LINING)
        lit = 'back' if kind == 'back' else 'front'
        for e in ('front', 'back', 'hem'):
            d, u = c.line(on, T[e], .05)
            o = np.where(out_, d, 9).astype(np.float32)
            c.tape(o, .0245 if e == 'hem' else .0125, .00045)
            for at in ((.0225, .0205) if e == 'hem' else (.0105,)):
                c.stitch(o, u, at)
            c.pucker(o, u, .022, .0006, .024, 9)
            c.tape(np.where(lin_, d, 9).astype(np.float32), .016, .0004, .30, lin(30, 31, 40))
            if e == lit:
                v = tag['v']
                run = np.clip((v - .06) / .012, 0, 1) * np.clip((.972 - v) / .015, 0, 1)
                g = np.where(on & z(Z.EDGE) & (d < .006), c.aa(np.abs(tag['edge'] - 1.0) * .0036, .0024), 0) * run
                c.fill(g, SILICONE, .28)
                c.glow = np.maximum(c.glow, g.astype(np.float32))
        d, u = c.line(out_, T['seam'], .03)
        c.pucker(d, u, .018, .0006, .02, 11)
        tape(d, .0092 if kind == 'side' else .0075)
    pe = c.on('peplum') & z(Z.SHELL)
    d, u = c.line(pe, geo['hem'], .03)
    c.tape(d, .012, .00045)
    c.stitch(d, u, .0100)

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
        tape(d, .0080)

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
        uc = np.abs((tag['u'] % 1) - .70)                               # closing tab with a snap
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
    o = geo['sleeve_mark']
    k = c.decal(coat & (tag['arm'] > 0), prints.sleeve_mark(), *o[:4], .06)
    c.fill(k, INK, .30, k=.92)
    o = geo['tail_mark']
    k = c.decal(c.on('tail_back_l') & z(Z.SHELL), prints.tail_mark(), *o[:4], .08)
    c.fill(k, lin(134, 137, 150), .20, k=.92)                          # reflective ink, tone on tone
    c.h += k * .00006
    k = c.decal(c.on('tail_side_l') & z(Z.LINING), prints.care_label(), *geo['care'][:4], .06)
    c.fill(k, lin(150, 152, 165), .5, k=.8)

    straps(c, geo)
    tag_card(c, geo, fine)
    diamond(c)
    c.fill(c.aa(np.where(c.on('strapkit'), np.linalg.norm(P - geo['led'], axis=1), 9), .0040), SILICONE, .3)
    c.glow = np.maximum(c.glow, c.aa(np.where(c.on('strapkit'), np.linalg.norm(P - geo['led'], axis=1), 9), .0034))
    wear(c, cloth, big, mid, fine, geo)
    rain(c, cloth, up, big, mid)
    # contact shading belongs to the occlusion channel; the kit keeps some in its colour, the cloth next to none
    c.ao = np.where(z(Z.CORD) | c.on('hoodkit'), np.maximum(c.ao, .88), c.ao).astype(np.float32)
    near = c.on('hood') & (np.abs(tag['u']) < .33) & (np.abs(tag['v'] - .69) < .22)      # small kit, small shadow
    c.ao = np.where(near, np.maximum(c.ao, .82), c.ao).astype(np.float32)
    o = np.clip(c.ao, 0, 1)[:, None]
    k = np.where((c.glow < .1)[:, None], (1 - o) ** 1.15, 0)
    c.albedo *= 1 - k * np.where(cloth[:, None], .22, 1) * np.array([.62, .58, .50], np.float32)
    c.ao = np.clip(o[:, 0], 0, 1) ** 1.35 * c.fold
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
    c.fill(w, TAPE * .92, .24)                              # water-tight tape in the coat's own colour
    c.fill(c.aa(d, .0011) * end, lin(70, 72, 82), .4)
    g = np.exp(-(d / .0008) ** 2) * end
    c.h -= (g * .0009).astype(np.float32)
    c.cav += (.6 * g).astype(np.float32)
    # puller
    q = np.hypot(d, np.maximum(np.abs(s - .010) - .005, 0))
    k = c.aa(np.where(sel, q, 9), .0030)
    c.fill(k, lin(120, 122, 132), .3, .6)
    c.h += (k * .0014).astype(np.float32)


def pack(c, geo, mid, fine, big):
    q = c.P - ct.PACK['o']
    x, y, h = q @ ct.PACK['right'], q @ ct.PACK['up'], q @ ct.PACK['n']
    lid, tray = c.z(Z.PACKW), c.z(Z.PACKG)
    white, graph = lin(207, 209, 216), lin(43, 44, 51)
    c.fill(lid, white, .17)
    c.albedo[lid] *= (1 + .016 * big + .010 * mid)[lid][:, None]
    c.rough += np.where(lid, .035 * np.clip(mid, -1, 1) + .010 * fine, 0)
    c.fill(tray, graph, .46)
    g = c.noise(c.Q, .0050, 1)
    c.h += np.where(tray, g * .00004, 0)
    c.rough += np.where(tray, .05 * g, 0)
    ax, ay = np.abs(x), np.abs(y)
    # distance in from the outline of the rounded square
    qx, qy = ax - pk.HX + pk.RC, ay - pk.HY + pk.RC
    rim = -(np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - pk.RC)
    # corner guards: rubber caps with two ribs
    cg = (ax - pk.HX) + (ay - pk.HY) + .064
    k = np.where(lid, c.aa(-cg + .5, .5), 0)
    c.fill(k, lin(38, 39, 45), .62)
    c.h += (k * .0016).astype(np.float32)
    c.cav += np.where(lid & (np.abs(cg) < .0011), .45, 0).astype(np.float32)
    for o in (.012, .021):
        c.groove(np.where(lid, np.abs(cg - o), 9).astype(np.float32), .0010, .0011, .0009)
    # panel break a finger in from the edge, and a fine second line round the stone cut
    c.groove(np.where(lid & (cg < -.001), np.abs(rim - .0205), 9).astype(np.float32), .0006, .0009, .0008)
    # bolts by the guards
    for sx in (-1, 1):
        for sy in (-1, 1):
            d = np.where(lid, np.hypot(x - sx * .101, y - sy * .147), 9)
            k = c.aa(d, .0036)
            c.fill(k, lin(120, 122, 132), .28, .9)
            c.h -= (k * .0005 + np.exp(-(d / .0011) ** 2) * .0008).astype(np.float32)
            c.cav += np.where((d > .0036) & (d < .0050), .5, 0).astype(np.float32)
    # latches: a shallow scoop on each side of the lid wall
    for sy in (-1, 1):
        d = np.hypot(np.maximum(ax - .022, 0), y - sy * (pk.HY - .012))
        c.h -= np.where(lid, np.exp(-(d / .0055) ** 2) * .0011, 0).astype(np.float32)
    # print
    o, r, u = ct.PACK['o'] + ct.PACK['n'] * .09, ct.PACK['right'], ct.PACK['up']
    A, B = prints.pack_marks()
    k = c.decal(lid, A, o + r * -.0500 + u * .1300, r, u, .100, .05, 'P')
    c.fill(k, lin(52, 54, 63), .34, k=.95)
    k = c.decal(lid, B, o + r * .0430 + u * -.1310, r, u, .108, .05, 'P')
    c.fill(k, lin(52, 54, 63), .34, k=.92)
    # side light: a stretch of the seal glows on either flank
    ed = c.on('pack_tray') & c.z(Z.EDGE)
    c.fill(ed, lin(30, 31, 36), .6)
    run = np.clip((.074 - ay) / .004, 0, 1) * (ax > pk.HX - .02)
    k = np.where(ed, run, 0)
    c.fill(k, SILICONE, .3)
    c.glow = np.maximum(c.glow, k.astype(np.float32))
    # tray: long ribs, and a badge plate edge
    s = c.on('pack_tray') & tray
    d = np.abs((h / .0060) % 1 - .5) * .0060
    c.h -= np.where(s & (h > .010) & (h < .034), np.exp(-(d / .0007) ** 2) * .0006, 0).astype(np.float32)
    be = c.on('pack_bezel')
    c.fill(be, lin(60, 62, 71), .28, .7)


def peak(c, mid):
    """Smoked acrylic lit from its rim: a little light bleeds back into the sheet."""
    p, e = c.z(Z.PEAK), c.z(Z.PEAKE)
    v = c.tag['v']
    c.fill(p, lin(118, 142, 152), .09)
    c.rough += np.where(p, .02 * np.clip(mid, 0, 1), 0)
    c.fill(e, (.55, .80, .86), .2)
    c.glow = np.maximum(c.glow, np.where(e, 1.0, 0).astype(np.float32))
    g = np.where(p, .020 + .150 * np.clip((v - .30) / .66, 0, 1) ** 3.2, 0)
    c.glow = np.maximum(c.glow, g.astype(np.float32))
    # frosted band where it is bonded to the hood
    k = np.where(p, smooth01(.30, .22, v), 0)
    c.fill(k, lin(66, 70, 80), .5)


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
    leather = c.noise(Q, .0085, 2)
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
    # creases where the ankle bends
    for yy, w in ((.150, .024), (.166, .030), (.181, .022)):
        e = np.where(bo & (zz > -.03), np.abs(y - yy - .10 * np.abs(x) + .10 * (zz - .02)), 9)
        c.h -= (np.exp(-(e / .0042) ** 2) * np.exp(-(x / w) ** 2) * .0022).astype(np.float32)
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
    c.fill(ed, lin(26, 26, 31), .5)
    k = np.where(ed, c.aa(np.abs(v - .5) * .0455, .0017), 0)               # a thread of light in the groove
    c.fill(k, SILICONE, .3)
    c.glow = np.maximum(c.glow, k.astype(np.float32))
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
    knit = np.cos(c.tag['gx'] * 2 * np.pi / .0036) * np.cos(c.tag['gy'] * 2 * np.pi / .0036)
    c.h += np.where(ha & (lab == 0), knit * .00010, 0)
    c.fill(ha & (lab == 1), lin(44, 45, 52), .52)
    c.h += np.where(ha & (lab == 1), np.abs(c.noise(c.Q, .007, 2)) * .00016, 0)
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
    u, v = c.tag['u'], c.tag['v']
    thread = lin(140, 145, 158)
    for names, w, at in ((('web_l', 'web_r', 'hipweb', 'riserl', 'riserr'), .023, .0034), (('pack_strap0', 'pack_strap1'), .0235, .0036), (('sternum',), .017, .0028)):
        on = c.on(*names)
        e = np.minimum(u, 1 - u) * w
        c.stitch(np.where(on, np.abs(e - at), 9).astype(np.float32), v, .0, .0050, .0036, .00045, .0003, thread)
    # shoulder pads: spacer mesh field, quilted channels, bound edge
    pad = c.on('pad_l', 'pad_r')
    w = .049
    e = np.minimum(u, 1 - u) * w
    c.fill(pad, lin(50, 51, 59), .74)
    ph = np.hypot((((u - .5) * w / .0058) % 1 - .5), ((v / .0058 + (np.floor((u - .5) * w / .0058) % 2) * .5) % 1 - .5)) * .0058
    f = np.where(pad & (e > .0085), 1, 0)
    c.h -= (f * np.exp(-(ph / .0014) ** 2) * .0009).astype(np.float32)
    c.albedo *= (1 - .35 * f * np.exp(-(ph / .0016) ** 2))[:, None]
    c.groove(np.where(pad, np.abs(e - .0085), 9).astype(np.float32), .0004, .0008, .0012)
    c.fill(np.where(pad & (e < .0080), 1, 0), lin(37, 38, 44), .55)
    c.stitch(np.where(pad, np.abs(e - .0060), 9).astype(np.float32), v, .0, color=thread)
    for q in (.33, .66):
        d = np.where(pad, np.abs(v - q * .44) , 9).astype(np.float32)
        c.groove(d, .0016, .0016, .0030)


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
    rho = r.image(c.rho.astype(np.float32))
    H = np.zeros((size, size), np.float32)
    for k in range(3):                                      # mean curvature, 1/m, + = ridge
        A, B = gaussian_filter(r.image(c.N[:, k]), 3), r.image(c.P[:, k])
        for ax in (0, 1):
            H += (np.roll(A, -4, ax) - np.roll(A, 4, ax)) * (np.roll(B, -4, ax) - np.roll(B, 4, ax))
    del A, B
    H = np.clip(H / (8 / rho) ** 2, -160, 160) * .5
    H = r.take(gaussian_filter(H, 1.2))
    c.curv = H
    val, rid = np.clip(-H / 40, 0, 1), np.clip(H / 60, 0, 1)
    c.rough += np.where(cloth, .10 * val - .03 * rid, 0)
    # the same for whole folds, at a scale that survives the mip levels a phone uses at three metres
    B = np.zeros((size, size), np.float32)
    for k in range(3):
        A, P_ = gaussian_filter(r.image(c.N[:, k]), size / 230), r.image(c.P[:, k])
        q = max(size // 170, 2)
        for ax in (0, 1):
            B += (np.roll(A, -q, ax) - np.roll(A, q, ax)) * (np.roll(P_, -q, ax) - np.roll(P_, q, ax))
    B = r.take(gaussian_filter(np.clip(B / (2 * q / rho) ** 2, -60, 60) * .5, size / 500))
    del A, P_
    dip, crest = np.clip(-B / 13, 0, 1), np.clip((B - 5) / 22, 0, 1)
    # the dips go to the occlusion channel, where the game's light uses them once; only a little grime stays in the colour
    c.fold = np.where(cloth, 1 - .36 * dip - .16 * val, 1).astype(np.float32)
    k = (1 - .08 * dip - .05 * val) * (1 + .05 * crest + .03 * rid)
    c.albedo[cloth] *= k[cloth][:, None]
    # kit: edges rubbed pale and smooth
    kit = c.z(Z.PLASTIC, Z.PACKG)
    e = np.clip((H - 45) / 70, 0, 1) * np.clip(.75 + .6 * mid, 0, 1)
    c.fill(np.where(kit, e, 0), lin(104, 106, 118), .30, k=.75)
    sc = smooth01(1.45, 1.75, np.abs(c.noise2(c.Q, .030, 2, .6, (1, .10, 1)))) * smooth01(-.2, .8, big)
    c.fill(np.where(kit, sc, 0), lin(92, 94, 104), .45, k=.5)
    bo = c.z(Z.BOOT) | (c.on('sole*') & ~c.z(Z.EDGE))
    low = smooth01(.16, .03, y)
    sc = smooth01(.9, 1.5, np.abs(c.noise(c.Q, .045, 3, .65, (1, .35, .5)))) * low
    c.fill(np.where(bo, sc, 0), lin(98, 97, 104), .68, k=.45)
    # the lid: hairline scratches, and dirt washed down into the lower edge
    pl = c.z(Z.PACKW)
    sc = smooth01(2.0, 2.3, np.abs(c.noise2(c.Q @ np.array([[.8, .6, 0], [-.6, .8, 0], [0, 0, 1.0]]), .050, 2, .7, (1, .05, 1)))) * smooth01(-.3, .9, big)
    c.fill(np.where(pl, sc, 0), lin(170, 172, 182), .42, k=.6)
    lowp = smooth01(-.02, -.17, (c.P - ct.PACK['o']) @ ct.PACK['up']) * smooth01(.0, 1.6, c.noise(c.Q, .040, 3, .6, (1, 2.4, 1)))
    c.fill(np.where(pl, lowp, 0), lin(168, 166, 176), .40, k=.45)
    # street splash climbing the tails
    ta = c.on('tail*') & c.z(Z.SHELL, Z.EDGE) & (c.glow < .1)
    v = c.tag['v']
    n = c.noise(c.Q, .050, 4, .7)
    spl = smooth01(.62, 1.02, v + .10 * n) * .55 + smooth01(1.0, 1.7, c.noise2(c.Q, .010, 2) + 1.1 * (v - .55)) * smooth01(.45, .8, v) * .55
    c.fill(np.where(ta, np.clip(spl, 0, .8), 0), lin(134, 131, 140), .50, k=.50)
    # hands and cuffs, elbows, shoulder under the strap
    cu = c.on('cuff*') & c.z(Z.CUFF)
    c.fill(np.where(cu, smooth01(.36, .16, v) * (.55 + .3 * n), 0), lin(164, 162, 170), .48, k=.32)
    gr = np.where(cloth, smooth01(.55, 1.6, big + .5 * n), 0)
    c.fill(gr, lin(188, 188, 196), .46, k=.12)
    for d in geo['strap_shadow'](c):
        c.fill(np.where(cloth, d, 0), lin(182, 181, 190), .46, k=.22)


def rain(c, cloth, up, big, mid):
    """Beads on whatever sheds water. They gather on shoulders, hood and forearms, thin out on hanging cloth."""
    shed = c.z(Z.SHELL, Z.BRIM, Z.COLLAR, Z.CUFF, Z.FLAP, Z.CAPE, Z.PACKW, Z.WAIST) & (c.glow < .1)
    patch = smooth01(-.9, .8, c.noise(c.Q, .055, 2) + .3 * big)
    d = np.where(shed, (.18 + .82 * smooth01(-.15, .75, up)) * (.25 + .75 * patch), 0)
    d = np.where(c.z(Z.PLASTIC, Z.BOOT, Z.VISOR, Z.PACKG, Z.PEAK), .30 * patch * (.4 + .6 * smooth01(-.1, .6, up)), d)
    d = np.where(c.on('hand*') | c.on('sole*'), 0, d)
    cov = c.beads(d.astype(np.float32), .0010, .0032, 4, 4200, .26)
    cov += c.beads((d * smooth01(.2, .9, up)).astype(np.float32), .0022, .0048, 5, 700, .26)
    cov = np.clip(cov, 0, 1)
    c.albedo *= (1 - .06 * cov)[:, None]
    c.rough += cov * (.07 - c.rough)
    # dampness between the beads, where water sits
    damp = np.where(shed, smooth01(.35, .95, up) * patch, 0)
    c.rough -= .10 * damp
    c.albedo *= (1 - .035 * damp)[:, None]
    c.rough = np.clip(c.rough, .05, .97).astype(np.float32)
