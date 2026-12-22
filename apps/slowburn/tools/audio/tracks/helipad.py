"""HELIPAD. 140 bpm in half time, D minor: home key, worst weather. Drums the size of the roof, a bass that beats against
itself, horns carrying the motif at walking pace, and strings galloping it four times as fast."""
from band import *  # noqa: F401,F403
from mix import *  # noqa: F401,F403
from tracks.kit import shared, soft

HORN = "D3:6! A3:2 Bb3:8!  E3:6 F3:10  .:6 C3:2 D3:8!  .:16"
HORN2 = "D3:6! A3:2 Bb3:8!  E3:6 F3:10  G3:6! F3:2 E3:8  C#3:16!"
HORN3 = "D4:6! A4:2 Bb4:8!  E4:6 F4:10  C4:6 D4:2 F4:8  E4:8! C#4:8  D4:6! A4:2 Bb4:8!  F4:6 G4:10  G4:6! F4:2 E4:8  C#4:8 A3:8!"
ROOT = ['d', 'd', 'b', 'b', 'g', 'g', 'a', 'a']
STR = {
    'd': "D4! D4? D4? A4! Bb4! A4? D4? E4! F4! E4? D4? C4! D4! C4? A3? C4?", 'b': "D4! Bb3? D4? A4! Bb4! A4? F4? E4! F4! D4? Bb3? A3! Bb3! D4? F4? A4?",
    'g': "D4! G3? D4? A4! Bb4! A4? G4? F4! G4! D4? Bb3? A3! G3! Bb3? D4? G4?", 'a': "E4! A3? E4? Bb4! A4! G4? E4? D4! C#4! E4? A3? Bb3! C#4! E4? G4? Bb4?",
}
SUB = {'d': "D1:6! .:2 D1:3 F1 .:2 D1:2", 'b': "Bb1:6! .:2 Bb1:3 A1 .:2 F1:2", 'g': "G1:6! .:2 G1:3 Bb1 .:2 D1:2", 'a': "A1:6! .:2 A1:3 C#2 .:2 E1:2"}
PAD = {'d': 'D3+A3+F4', 'b': 'D3+Bb3+F4', 'g': 'D3+Bb3+G4', 'a': 'E3+A3+G4'}
BR = {'d': 'D2+A2+D3+F3', 'b': 'Bb1+F2+D3+F3', 'g': 'G1+D2+Bb2+D3', 'a': 'A1+E2+Bb2+C#3'}


def build():
    tr = Track('helipad', 140, 56, swing=0.0)
    tr.release = 0.30
    r = rng('helipad', 5)
    S = tr.sec
    shared(tr)
    # ---- drums
    tr.clip('kick', kick(r, 41, 280, 0.018, 0.07, 0.020, 0.17, 0.8, 2.4, 0.55, 1.0))
    s = snare(r, 172, 1.0, 1.0, 0.20, 0.9, 0.95, 0.75, 48, 0.9)
    s = s + clap(r, 0.95, 0.5, 49, 1300)[:, :s.shape[1]] * 0.45
    tr.clip('sn', fade(limit(s / np.abs(s).max(), -1, gain=4, rel=0.05), 0, 0.35))
    tr.clip('gh', mono(snare(r, 200, 0.4, 0.6, 0.05, 0.4, 0.2, 0.2, 42, 0.5)))
    tr.clip('hh', soft(hat(r, 0.014, 0.95, 0.08, hpf=6000)))
    tr.clip('h2', soft(hat(r, 0.026, 1.02, 0.12, hpf=5600)))
    tr.clip('oh', soft(hat(r, 0.12, 0.9, 0.40, hpf=5200)))
    x = mono(tom(r, 61, 0.95, 0.24, 0.6))
    tr.clip('taiko', limit(norm(x), -1, gain=3, rel=0.05))
    tr.clip('stk', norm(rim(r, 980) + 0.5 * mono(clap(r, 0.12, 0.1, 50, 2200))))
    tr.clip('anv', clank(r, 440, 0.7, 0.6))
    # ---- bass: a bar of growl at three speeds, and a plain sub
    bar = 16 * S

    def growl(rate, shape):
        n = N(bar * 0.97)
        t = tt(n)
        ph = (t / (S * rate)) % 1
        lfo = (0.5 - 0.5 * np.cos(2 * np.pi * ph)) ** shape
        y = reese(n, phrase('D1:16!'), S, 260 + 2600 * lfo, 0.45, 21, 24, 3.0, sub=0.75, r=0.03)
        y = y + bp(fold(norm(mono(y)), 1.8), 500, 3800, 1) * lfo * 0.35
        return fade(limit(y / np.abs(y).max(), -1, gain=4, rel=0.05), 0.002, 0.03)
    tr.clip('gr4', growl(4, 1.0))
    tr.clip('gr3', growl(8 / 3, 1.2))
    tr.clip('gr2', growl(2, 1.4))

    def subn(m):
        n = N(S * 7)
        f = midi(m) * (1 + 0.5 * np.exp(-tt(n) / 0.02))
        e = dec(n, 0.42, 0.004, 0.10)
        return fade(limit(norm(lift(sat(sine(f, n) * e, 1.8, 0.1), 1.1, 110, 160, 800)), -1, gain=2, rel=0.06), 0, 0.08)
    sb = tr.inst('sub', ('D1', 'A1'), subn, dark=True)
    # ---- horns: long notes and swells, one stab

    def horn(m, long_=True):
        n = N(1.75 if long_ else 0.75)
        y = brass(n, [(0, (13.5 if long_ else 3), m, 1.0, False)], S, r, 0.07 if long_ else 0.018, (260, 6200), 0.42 if long_ else 0.0, 0.14, 7, 13, 2.0, m)
        return fade(norm(wet(y / np.abs(y).max(), 'hall', 0.30)), 0, 0.35)
    hr = tr.inst('hr', ('D3', 'A3', 'E4'), horn, legato=0.10)
    n = N(2.5)
    y = np.zeros((2, n))
    for m, g in ((26, 1.0), (33, 0.8), (38, 0.9), (45, 0.55), (50, 0.4)):
        y += brass(n, [(0, 17, m, 1.0, False)], S, r, 0.05, (200, 4200), 0.0, 0.20, 7, 16, 2.6, m) * g
    y = y / np.abs(y).max() * np.exp(-tt(n) / 1.0) ** 0.7
    y = sat(y + st(thump(n, 140, 36.7, 0.05, 0.4, 2.0)) * 0.6, 1.8)
    tr.clip('braam', fade(limit(norm(wet(y, 'big', 0.40)), -1, gain=3, rel=0.08), 0, 0.8))
    st_ = tr.inst('st', ('C4', 'G4'), lambda m: fade(norm(wet(strings(N(0.40), phrase('A4:1.6!', shift=m - 69), S * 1.1, r, 0.10, 5600, 7), 'hall', 0.16)), 0, 0.15))

    def cloudpad(m):
        n = N(2.1)
        y = uni('saw', midi(m), n, 7, 17, 1.0, 5, m) * 0.5
        y = np.stack([svf(y[i], 900 + 350 * np.sin(2 * np.pi * 0.48 * tt(n) + 2 * i), 0.9, 'lp') for i in (0, 1)]) * np.clip(tt(n) / 0.3, 0, 1)
        return fade(norm(wet(y, 'hall', 0.5)), 0, 0.45)
    pd = tr.inst('pd', ('D3', 'A3', 'F4'), cloudpad, legato=0.35, dark=True)
    gl = tr.inst('gl', ('A4', 'E5'), lambda m: fade(norm(wet(glass(N(1.1), midi(m), r, 0.28, 0.9), 'ice', 0.25)), 0, 0.4))
    # ---- the warning: two bars of a siren that belongs to the building
    n = N(bar)
    t = tt(n)
    f = midi(74 + 1.0 * (0.5 - 0.5 * np.cos(2 * np.pi * t / bar * 2)))
    y = ladder(osc('pulse32', f, n) + osc('saw', f * 1.005, n), 900 + 2600 * (0.5 - 0.5 * np.cos(2 * np.pi * t / bar * 2)), 0.4, 1.6)
    tr.clip('siren', fade(norm(mono(wet(norm(y), 'hall', 0.3))), 0.02, 0.05))

    # ================================================= arrangement
    for nme, b in (('stalk', 0), ('storm', 8), ('horns', 16), ('eye', 24), ('climb', 28), ('all', 32), ('high', 40), ('last', 48)):
        tr.section(nme, b)
    ch = [ROOT[q % 8] for q in range(56)]
    k = tr.layer('drive', 'kick', -16.8)
    k.pat('kick', range(0, 8), "X.........x....." "X.....x.........", human=0.02)
    k.pat('kick', [*range(8, 24), *range(32, 48)], "X.....x...x....." "X..x......x..x..", human=0.02)
    k.pat('kick', range(28, 31), "X...X...X...X...", human=0)
    k.pat('kick', [31], "X...X...X.X.....", human=0)
    k.pat('kick', range(48, 56), "X.....x...x..x.." "X..x..x...x...x.", human=0.02)
    s = tr.layer('drive', 'snare', -17.8, rel=0.2)
    s.pat('sn', [*range(4, 24), *range(32, 56)], "........X.......", human=0.02)
    s.pat('gh', [*range(8, 24), *range(32, 56)], "...o......-..o.-", 0.6)
    s.pat('gh', [29, 30], "x.x.x.x.x.x.x.x.", 0.9)
    s.pat('gh', [31], "xxxxxxxxXXXXXX..", 1.0)
    h = tr.layer('drive', 'hats', -28.5)
    h.pat(['hh', 'h2'], [*range(4, 24), *range(32, 56)], "x.o.x.oox.o.xoo.", pan=0.2)
    h.pat('hh', range(40, 56), ".-.-.-...-.-...-", 0.8, pan=-0.2)
    h.pat('oh', [*range(9, 24, 2), *range(33, 56, 2)], "..............x.", 0.7, pan=-0.25)
    for b in (7, 11, 15, 19, 23, 35, 39, 43, 47, 51, 55):  # triplet rolls
        for q in range(6):
            h.at('hh', b, 4 + q * 2 / 3, 0.45 + 0.09 * q, pan=0.5 - 0.2 * q)
    b_ = tr.layer('drive', 'growl', -17.5, duck=0.45, rel=0.04, lp=[(0, 500), (8, 1800), (16, 5000), (31, 5000), (32, 9000), (56, 7000)])
    semi = {'d': 0, 'b': -4, 'g': 5, 'a': 7}
    for q in [*range(8, 24), *range(32, 56)]:
        v = ('gr4', 'gr3', 'gr4', 'gr2')[q % 4]
        b_.at(v, q, 0, 1.0, 0, 15, semi[ch[q]] if ch[q] != 'b' else -4)
    u = tr.layer('bed', 'sub', -23.5, duck=0.3, rel=0.06)
    for q in [*range(0, 8), *range(24, 32)]:
        u.play(sb, SUB[ch[q]], q, human=0)
    pl = tr.layer('bed', 'cloud', -24.0, duck=0.25, rel=0.5, lp=[(0, 1400), (8, 2600), (24, 5000), (31, 1200), (32, 4000), (56, 1400)])
    for q in range(0, 56):
        pl.play(pd, PAD[ch[q]] + ':17', q, human=0.02)
    g = tr.layer('bed', 'glass', -26.0, rel=0.4)
    ec = ((3, 0.4, 0.6), (6, 0.25, -0.6), (9, 0.15, 0.5), (12, 0.1, -0.4))
    for q in (0, 4, 24, 48):
        g.play(gl, "D5:3 A5 Bb5:3! E5 F5:3 C5 D5:4!", q, 2, echo=ec, g=1.0 if q == 24 else 0.7)
    g.play(gl, "D5:3 G5 A5:3! D5 Bb4:3 A4 G4:4  E5:3 Bb5 A5:3 G5 E5:3 Bb4 C#5:4", 28, 2, echo=ec)
    w = tr.layer('bed', 'wood', -34)
    w.pat(['stk'], range(0, 56), "x..o..x....o..-." "x..o..x...o..o..", pan=lambda q: (-0.5, 0.5)[q % 2])

    hn = tr.layer('peak', 'horns', -17.2, duck=0.12, rel=0.12)
    ec = ((4, 0.14, 0.6), (8, 0.08, -0.6))
    hn.play(hr, HORN, 8, echo=ec, leg=1.0, g=0.85).play(hr, HORN2, 12, echo=ec, leg=1.0, g=0.9)
    hn.play(hr, HORN, 16, echo=ec, leg=1.0).play(hr, HORN2, 20, echo=ec, leg=1.0)
    hn.play(hr, HORN3, 32, echo=ec, leg=1.0).play(hr, HORN + ' ' + HORN2, 32, leg=1.0, g=0.6, pan=-0.3)
    hn.play(hr, HORN3, 40, echo=ec, leg=1.0).play(hr, HORN + ' ' + HORN2, 40, leg=1.0, g=0.7, pan=-0.3)
    for q in range(48, 56):
        hn.play(hr, f'{BR[ch[q]]}:5! .:3 .:2 {BR[ch[q]]}:3 .:3' if q % 2 == 0 else f'{BR[ch[q]]}:4! .:12', q, g=0.42, leg=1.0)
    bm = tr.layer('peak', 'braam', -20.5, duck=0.1)
    for q in (0, 8, 16, 24, 32, 36, 40, 44, 48, 52):
        bm.at('braam', q, 0, 1.0 if q % 8 == 0 else 0.7, semi=0 if q % 8 == 0 else 5 if q % 8 == 4 else 0)
    ss = tr.layer('peak', 'strings', -20.0, duck=0.15, rel=0.06, lp=[(0, 1200), (16, 1800), (24, 6000), (28, 800), (32, 5000), (40, 9000), (56, 9000)])
    for q in [*range(16, 24), *range(28, 56)]:
        ss.play(st_, STR[ch[q]], q, leg=0.92, pan=0.2, human=0.05)
        if q >= 40:
            ss.play(st_, STR[ch[q]], q, leg=0.92, pan=-0.35, shift=12, g=0.5, human=0.05)
    p = tr.layer('peak', 'taiko', -21.0)
    p.pat('taiko', [*range(16, 24), *range(32, 56)], "X..x..x.o..x..x." "X..x..x.o.x.x.xx", pan=lambda q: (-0.3, 0.3, 0.0)[q % 3])
    p.pat('taiko', [7, 15, 27, 31, 39, 47, 55], "........x.xxx.xX", 1.0, semi=4)
    p.pat('anv', [*range(32, 56)], "......x........." "..........x...x.", 0.5, pan=0.4)
    si = tr.layer('peak', 'siren', -29, duck=0.2, lp=[(0, 900), (28, 900), (32, 5000), (56, 2500)])
    for q in [*range(28, 40), *range(48, 56)]:
        si.at('siren', q, 0, 1.0, pan=-0.4 if q % 2 else 0.4)
    f = tr.layer('peak', 'fx', -25)
    for q, v in ((8, 1.0), (16, 0.8), (32, 1.3), (40, 1.0), (48, 1.0)):
        f.at('crash', q, 0, v)
    f.at('rise', 8, -3.6 / S, 0.7).at('rise', 32, -3.6 / S - 2, 1.2).at('down', 24, 0, 1.0).at('low', 32, 0, 1.2).at('low', 24, 0, 1.0)
    tr.equalise((('pk', 98, 3.5, 0.9), ('pk', 340, -2.5, 0.8), ('pk', 3000, 1.5, 0.7), ('hi', 9500, -4), ('lp', 15500, 2)))
    tr.duck_from(k)
    tr.pulse_from(k, 0.9)
    tr.pulse_from(s, 1.0, 0.6)
    return tr
