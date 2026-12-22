"""TITLE. 72 bpm, D minor. The motif, once, properly: slow, wide, a horn that sounds like it is made of glass, over four
chords that take their time. Under it a heart, because the Runner's is the only one that will be beating at normal speed."""
from band import *  # noqa: F401,F403
from mix import *  # noqa: F401,F403
from tracks.kit import shared, soft

LINE = ("D4:3! A4 Bb4:3!~ E4  F4:3~ C4 D4:4   D4:3! A4 Bb4:3!~ E4  F4:3~ C4 A3:4  "
        "G4:3! D5 E5:3!~ A4  Bb4:3~ F4 G4:4   A4:3! E5 F5:3!~ C#5  D5:3~ G4 A4:4!")
LINE2 = ("D5:3! A5 Bb5:3!~ E5  F5:3~ C5 D5:4   D5:3! A5 Bb5:3!~ E5  F5:3~ G5 A5:4!  "
         "Bb5:3! A5 G5:3 D5  E5:3 F5 G5:4   F5:3! E5 C#5:3 Bb4  A4:3 C#4 E4:4")
CH = ('D3+A3+E4+F4', 'D3+Bb3+D4+A4', 'D3+Bb3+F4+A4', 'E3+A3+D4+G4')
CH2 = ('D3+A3+E4+F4', 'D3+Bb3+D4+A4', 'D3+Bb3+F4+A4', 'E3+A3+C#4+G4')
SUB = ('D1:14', 'Bb1:14', 'G1:14', 'A1:14')


def build():
    tr = Track('title', 72, 16, swing=0.0)
    r = rng('title', 6)
    S = tr.sec
    shared(tr)

    def pad_(m):
        n = N(4.1)
        t = tt(n)
        y = uni('saw', midi(m), n, 9, 15, 1.0, 5, m) * 0.5 + uni('tri', midi(m), n, 3, 6, 0.8, 3, m + 1) * 0.3
        c = 520 + 620 * np.sin(np.pi * np.clip(t / 4.1, 0, 1)) ** 2
        y = np.stack([svf(y[i], c * (1 + 0.12 * np.sin(2 * np.pi * 0.31 * t + 2.2 * i)), 0.85, 'lp') for i in (0, 1)])
        y *= np.sin(np.pi * np.clip(t / 1.6, 0, 0.5)) ** 1.5
        return fade(norm(wet(y, 'big', 0.55)), 0, 1.1)
    pdn = tr.inst('pad', ('D3', 'A3', 'E4', 'A4'), pad_, dark=True)

    def ghost(m, slide=False):
        """Half horn, half bowed glass."""
        n = N(2.9)
        t = tt(n)
        b = m + (-1.0 * (0.5 + 0.5 * np.cos(np.pi * np.clip((t - 0.10) / 0.24, 0, 1))) if slide else -0.25 * np.exp(-t / 0.05))
        b = b + 0.13 * np.clip((t - 0.5) / 0.6, 0, 1) * np.sin(2 * np.pi * 4.7 * t)
        e = np.clip(t / 0.10, 0, 1) ** 1.3 * (0.72 + 0.28 * np.exp(-t / 0.9))
        x = uni('saw', midi(b), n, 5, 9, 0.7, 3, m + 60)
        y = ladder(x * 0.6, 340 + 2100 * e ** 2 * (0.6 + 0.4 * np.exp(-t / 0.6)), 0.22, 1.4) * e
        for k, a in ((1, 0.45), (2.002, 0.30), (3.0, 0.16), (4.18, 0.10), (6.1, 0.05)):
            y += st(sine(midi(b) * k, n, r.random()) * a * e ** 1.4 * 0.5)
        y += st(glass(n, midi(m + 12), r, 0.5, 0.8) * (0.0 if slide else 0.10))
        y = peq(y / np.abs(y).max(), 2300, 4, 0.9)
        return fade(norm(wet(sat(y, 1.3), 'big', 0.42)), 0, 0.9)
    gh = tr.inst('gh', ('D4', 'A4', 'E5', 'A5'), ghost, slide=(('F4', 'Bb4'), lambda m: ghost(m, True)), legato=0.15)

    def subn(m):
        n = N(2.9)
        e = np.sin(np.pi * np.clip(tt(n) / 0.5, 0, 0.5)) * np.exp(-tt(n) / 2.2)
        return fade(norm(lift(sat(sine(midi(m), n) * e, 1.4, 0.1), 0.7, 110, 150, 500)), 0, 0.5)
    sb = tr.inst('sub', ('D1', 'A1'), subn, dark=True)
    n = N(0.62)
    y = np.zeros(n)
    for t0, g, p in ((0.0, 1.0, 1.0), (0.26, 0.72, 1.14)):
        y += thump(n, 120 * p, 40 * p, 0.034, 0.075, 2.2, 0.006, t0) * g + thump(n, 250 * p, 120 * p, 0.03, 0.045, 1.8, 0.005, t0) * g * 0.45
    tr.clip('heart', fade(norm(mono(wet(y, 'hall', 0.18))), 0, 0.1))
    tr.clip('tick', norm(mono(wet(glass(N(0.6), midi(98), r, 0.05, 1.2), 'ice', 0.25))))
    tr.clip('hh', soft(shaker(r, 0.12, 0.7)))

    tr.section('statement', 0)
    tr.section('answer', 8)
    p = tr.layer('bed', 'pad', -18.5, rel=1.2, lp=[(0, 1500), (7, 2600), (8, 3200), (14, 5000), (16, 1500)])
    for i in range(8):
        c = (CH if i < 4 else CH2)[i % 4]
        for h in (0, 1):
            p.play(pdn, c + ':17', i * 2 + h, human=0.03, strum=0.5)
    u = tr.layer('bed', 'sub', -20.5, rel=0.6)
    for i in range(8):
        u.play(sb, SUB[i % 4], i * 2, human=0).play(sb, SUB[i % 4], i * 2 + 1, human=0, g=0.7)
    hb = tr.layer('bed', 'heart', -22.0)
    hb.pat('heart', range(16), "X.......x.......", human=0.02)
    g = tr.layer('bed', 'motif', -16.0, rel=0.8)
    ec = ((6, 0.30, -0.7), (12, 0.17, 0.7), (18, 0.09, -0.5))
    g.play(gh, LINE, 0, 2, echo=ec, leg=1.08, human=0.03).play(gh, LINE2, 8, 2, echo=ec, leg=1.08, human=0.03, g=0.8)
    g.play(gh, LINE, 8, 2, leg=1.08, human=0.03, g=0.45, pan=-0.3)
    t = tr.layer('drive', 'air', -29.0)
    t.pat('hh', range(0, 16), "..o...o...o...oo", 0.7, pan=0.3)
    t.pat('tick', range(0, 16), "......x........." "...x..........x.", 0.8, pan=lambda q: (-0.7, 0.6, 0.2)[q % 3])
    f = tr.layer('bed', 'fx', -25)
    f.at('low', 0, 0, 1.0).at('low', 8, 0, 1.2).at('rise', 8, -3.6 / S, 0.35).at('crash', 8, 0, 0.5).at('down', 0, 0, 0.4)
    tr.equalise((('pk', 100, 3, 0.8), ('pk', 560, -4.5, 0.6), ('hi', 3300, 5), ('lp', 15500, 2)))
    for q in range(16):
        for z, v in ((0, 1.0), (1.25, 0.6), (8, 0.7), (9.25, 0.45)):
            tr.pulses.append((int(tr.pos(q, z)), v))
    return tr
