"""KUROGANE TOWER. 110 bpm, E minor. Marble, glass and somebody else's money: clicks instead of drums until it matters, a
sine that goes under the floor, and the Runner's motif cut into sixteenths of crystal: E . . B C . . F# G . . D E.
Then the strings start running."""
from band import *  # noqa: F401,F403
from mix import *  # noqa: F401,F403
from tracks.kit import shared, soft

ARP = {  # sixteen steps; every bar keeps the limp of the motif and fills the gaps differently
    'e1': "E5! . B4? B5! C6! . E5? F#5! G5! . B4? D5! E5! . G5? B5?", 'e2': "E5! . B4? B5! C6! . E5? F#5! G5! . B4? D5! E6! D6? B5 G5?",
    'c1': "E5! . C5? B5! C6! . G5? F#5! G5! . C5? B4! C5! . E5? G5?", 'c2': "E5! . C5? B5! D6! . B5? F#5! G5! . E5? B4! C5! E5? G5 B5?",
    'a1': "E5! . A4? B5! C6! . E5? G5! A5! . C5? B4! C5! . E5? A5?", 'a2': "C6! . A5? E5! B5! . G5? E5! A5! . E5? C5! B4! C5? E5 G5?",
    'b1': "F#5! . B4? A5! B5! . F#5? E5! F#5! . B4? C5! B4! . E5? F#5?", 'b2': "F#5! . B4? A5! C6! . A5? F#5! D#5! . B4? A4! B4! D#5? F#5 A5?",
}
CH = {'e': 'E3+B3+D4+F#4', 'c': 'E3+B3+D4+F#4', 'a': 'E3+A3+C4+G4', 'b': 'F#3+A3+C4+E4', 'f': 'F3+A3+C4+E4'}
LOW = {'e': "E1:14! .:2", 'c': "C2:14! .:2", 'a': "A1:14! .:2", 'b': "B1:14! .:2", 'f': "F1:14! .:2"}
RUN = {'e': "E2! E2? E2 E2? E2! E2? G2 E2? E2! E2? E2 D2? E2! E2? F#2 G2?", 'c': "C2! C2? C2 C2? C2! C2? E2 C2? C2! C2? C2 B1? C2! C2? D2 E2?",
       'a': "A1! A1? A1 A1? A1! A1? C2 A1? A1! A1? A1 G1? A1! A1? B1 C2?", 'b': "B1! B1? B1 B1? B1! B1? D#2 B1? B1! B1? B1 A1? B1! B1? C2 D#2?",
       'f': "F1! F1? F1 F1? F1! F1? A1 F1? F1! F1? F1 E1? F1! F1? G1 A1?"}
STR = {'e': "E4! B3? E4 B4! C5! B4? E4 F#4! G4! F#4? E4 D4! E4! D4? B3 D4?", 'c': "E4! C4? E4 B4! C5! B4? G4 F#4! G4! F#4? E4 B3! C4! E4? G4 F#4?",
       'a': "E4! A3? E4 B4! C5! B4? A4 G4! A4! G4? E4 B3! C4! E4? A4 G4?", 'b': "F#4! B3? F#4 A4! B4! A4? F#4 E4! F#4! E4? D#4 C4! B3! D#4? F#4 A4?",
       'f': "F4! C4? F4 B4! C5! B4? A4 G4! A4! G4? F4 B3! C4! F4? A4 G4?"}
MOT = "E4:6! B4:2~ C5:8!  F#4:6 G4:2~ G4:8  D4:6 E4:2 E4:8!  .:8 B3:4 D#4:4"
MOT2 = "E5:6! B5:2~ C6:8!  F#5:6 G5:2~ G5:8  A5:6 G5:2 E5:8!  F#5:4 D#5:4 B4:8"


def build():
    tr = Track('tower', 110, 48, swing=0.0)
    tr.release = 0.20
    r = rng('tower', 3)
    S = tr.sec
    shared(tr)
    # ---- clicks: relays, glass, static
    n = N(0.05)
    tr.clip('t1', norm(click(n, r, 5200, 0.0007) + sine(2637, n) * dec(n, 0.004) * 0.5))
    tr.clip('t2', norm(click(n, r, 2600, 0.0012) + ring(n, r, 1318.5, GLASS, 0.02, 0.4, 0.5, 0.01) * 0.5))
    tr.clip('t3', norm(hp(white(n, r), 7000) * dec(n, 0.006, 0.0002) * 0.5 + click(n, r, 9000, 0.0005)))
    tr.clip('t4', norm(ring(n, r, 659.3, WOOD, 0.03, 0.4, 0.5, 0.01) + click(n, r, 1500, 0.001) * 0.4))
    m = N(0.09)
    tr.clip('zap', norm(sine(400 + 6000 * np.exp(-tt(m) / 0.009), m) * dec(m, 0.018, 0.0004) + click(m, r, 6000, 0.0008) * 0.4))
    m = N(0.12)
    tr.clip('stat', norm(crush(bp(white(m, r), 2000, 9000), 4, 5) * np.repeat(r.random(24) > 0.4, 240)[:m] * dec(m, 0.05)))
    tr.clip('kick', kick(r, 46, 260, 0.013, 0.045, 0.010, 0.095, 0.95, 2.0, 0.36, 1.0))
    s = snare(r, 210, 0.45, 1.0, 0.07, 1.2, 0.34, 0.18, 46, 0.9)
    c = clap(r, 0.34, 0.22, 47, 1900, 0.7)
    tr.clip('sn', mono(fit(s, N(0.34)) * 0.7 + c * 0.6))
    tr.clip('hh', soft(hat(r, 0.012, 1.0, 0.07, hpf=6200)))
    tr.clip('oh', soft(hat(r, 0.07, 0.95, 0.24, hpf=5600)))
    tr.clip('tom', mono(tom(r, 82.4, 0.5, 0.13, 0.35)))
    tr.clip('gong', clank(r, 329.6, 0.9, 0.9))
    # ---- players

    def subn(m):
        n = N(16 * S * 0.96)
        f = midi(m) * (1 + 0.35 * np.exp(-tt(n) / 0.018))
        e = np.clip(tt(n) / 0.006, 0, 1) * np.exp(-tt(n) / 1.5)
        y = sat(sine(f, n) * e, 1.5, 0.1) + ladder(osc('saw', f, n), 130 + 520 * np.exp(-tt(n) / 0.30), 0.3, 1.5) * e * 0.4
        return fade(limit(norm(lift(y, 0.8, 100, 170, 700)), -1, gain=2, rel=0.08), 0, 0.12)
    sb = tr.inst('sub', ('E1', 'A1'), subn, dark=True)
    run = tr.inst('run', ('E2', 'B1'), lambda m: limit(norm(mono(reese(N(0.24), phrase('A1:2!', shift=m - 33), S, 1500, 0.3, 11, 16, 2.6, sub=0.7, r=0.02) * dec(N(0.24), 0.11, 0.001, 0.02))), -1, gain=3, rel=0.03))
    gl = tr.inst('gl', ('B4', 'E5', 'A5'), lambda m: fade(norm(wet(glass(N(0.95), midi(m), r, 0.15, 1.15), 'ice', 0.10)), 0, 0.35))

    def bowed(m, slide=False):
        """A wet finger on the rim: slow, pure, a little beating."""
        n = N(2.3)
        t = tt(n)
        mm = m - 1.0 * np.clip(1 - t / (2 * S), 0, 1) ** 0.5 * (1 if slide else 0)
        e = np.clip(t / 0.11, 0, 1) ** 1.6
        y = np.zeros((2, n))
        for k, a in ((1, 1.0), (2.002, 0.5), (3.004, 0.32), (4.18, 0.20), (5.4, 0.12), (8.2, 0.05)):
            for ch in range(2):
                y[ch] += sine(midi(mm) * k * (1 + 0.0011 * (ch * 2 - 1)), n, r.random()) * a * e ** (1 + 0.3 * k)
        y += np.stack([svf(white(n, r), midi(mm) * 3, 12, 'bp') * e * 0.5 for _ in range(2)])
        y *= 1 + 0.10 * np.sin(2 * np.pi * 5.0 * t) * np.clip((t - 0.4) / 0.5, 0, 1)
        return fade(norm(wet(sat(norm(y), 1.6), 'ice', 0.45)), 0, 0.4)
    bw = tr.inst('bw', ('D4', 'G4', 'C5'), bowed, slide=(('B4',), lambda m: bowed(m, True)), legato=0.16)

    def ice(m):
        n = N(2.45)
        y = uni('saw', midi(m), n, 7, 10, 1.0, 4, m) * 0.5 + uni('pulse22', midi(m + 12), n, 3, 7, 1.0, 3, m + 1) * 0.2
        y = np.stack([svf(y[i], 1500 + 500 * np.sin(2 * np.pi * 0.41 * tt(n) + i * 2), 0.9, 'lp') for i in (0, 1)])
        y = hp(y, 180, 2) * np.clip(tt(n) / 0.25, 0, 1)
        return fade(norm(wet(y, 'ice', 0.5)), 0, 0.5)
    pdn = tr.inst('ice', ('F#3', 'D4'), ice, legato=0.4, dark=True)
    st_ = tr.inst('st', ('E4', 'B4'), lambda m: fade(norm(wet(strings(N(0.42), phrase('A4:1.6!', shift=m - 69), S, r, 0.10, 5200), 'plate', 0.20)), 0, 0.15))

    # ================================================= arrangement
    for nme, b in (('lobby', 0), ('floor', 8), ('strings', 16), ('glass', 24), ('climb', 28), ('all', 32), ('bII', 40)):
        tr.section(nme, b)
    prog = (['e'] * 4 + ['c'] * 2 + ['a', 'b']) * 3 + ['e', 'e', 'c', 'c', 'a', 'a', 'b', 'b'] + ['e'] * 4 + ['c'] * 2 + ['a', 'b'] + ['f', 'f', 'e', 'e', 'f', 'f', 'b', 'b']
    prog = prog[:48]
    LB, FL, SR_, GLS, CL, ALL, FLT = range(0, 8), range(8, 16), range(16, 24), range(24, 28), range(28, 32), range(32, 40), range(40, 48)

    k = tr.layer('drive', 'kick', -17.0)
    k.pat('kick', [*LB], "X...............", human=0)
    k.pat('kick', [*FL, *SR_], "X.....x..x......" "X.....x...x...x.", human=0.02)
    k.pat('kick', CL, "X...X...X...X...", human=0)
    k.pat('kick', [*ALL, *FLT], "X...X...X...X..x" "X...X..x..x.X...", human=0.02)
    s = tr.layer('drive', 'snare', -20.5)
    s.pat('sn', [*FL, *SR_, *ALL, *FLT], "....X.......X...", human=0.02)
    s.pat('sn', [30], "X...X...X...X...", 0.6)
    s.pat('sn', [31], "x.x.x.x.xxxxXX..", 0.75)
    s.pat('sn', [15, 23, 39, 47], ".............x.X", 0.7)
    c = tr.layer('drive', 'clicks', -27.5)
    pn = lambda q: (-0.7, 0.55, -0.25, 0.75, 0.1)[q % 5]  # noqa: E731
    c.pat(['t1', 't2', 't1', 't3', 't4'], [*LB, *FL, *SR_, *ALL, *FLT], "x-o.x-.oxo-.x.oo" "x.-ox.o-x-.ox-oX", pan=pn)
    c.pat('hh', [*FL, *SR_, *CL, *ALL, *FLT], "o.x.o.x.o.x.o.xo", 0.8, pan=0.15)
    c.pat('oh', [*ALL, *FLT], "..x...x...x...x.", 0.55, pan=-0.15)
    for b in (3, 7, 11, 15, 19, 23, 35, 39, 43, 47):  # thirty-second stutters
        for q in range(8):
            c.at(('t1', 't3')[q % 2], b, 12 + q * 0.5, 0.35 + 0.08 * q, pan=-0.8 + 0.22 * q)
    b_ = tr.layer('drive', 'run', -19.5, duck=0.45, rel=0.02, lp=[(0, 300), (16, 500), (23.9, 1600), (28, 400), (32, 3200), (48, 4200)])
    for q in [*SR_, *CL, *ALL, *FLT]:
        b_.play(run, RUN[prog[q]], q, leg=0.92, human=0.02)

    lo = tr.layer('bed', 'sub', -22.5, duck=0.25, rel=0.15)
    for q in range(0, 48):
        if q in GLS and q % 2:
            continue
        lo.play(sb, LOW[prog[q]], q, human=0)
    ar = tr.layer('bed', 'arp', -22.5, duck=0.12, rel=0.25, lp=[(0, 2200), (8, 5000), (16, 9000), (24, 1500), (31, 6000), (32, 14000), (48, 6000)])
    for q in [*range(0, 24), *range(28, 48)]:
        c_ = prog[q]
        key = {'f': 'a'}.get(c_, c_) + ('1' if q % 2 == 0 else '2')
        ar.play(gl, ARP[key], q, leg=5, pan=-0.35, echo=((3, 0.36, 0.55), (6, 0.18, -0.6), (9, 0.09, 0.6)), human=0.03)
    pd = tr.layer('bed', 'ice', -26, duck=0.2, rel=0.6)
    for q in range(0, 48):
        pd.play(pdn, CH[prog[q]] + ':17', q, human=0.02)
    tick = tr.layer('bed', 'clock', -36)
    tick.pat(['t2', 't4'], range(0, 48), "x...o...x...o...", human=0.02, pan=0.3)

    bwd = tr.layer('peak', 'bowed glass', -19.5, duck=0.08, rel=0.35)
    ec = ((6, 0.22, 0.6), (12, 0.12, -0.6))
    bwd.play(bw, MOT, 8, g=0.6, echo=ec, leg=1.05).play(bw, MOT, 24, g=1.0, echo=ec, leg=1.05).play(bw, MOT, 16, g=0.9, echo=ec, leg=1.05).play(bw, MOT2, 20, g=0.8, echo=ec, leg=1.05, shift=-12)
    bwd.play(bw, MOT, 32, g=1.0, echo=ec, leg=1.05).play(bw, MOT2, 36, g=0.9, echo=ec, leg=1.05, shift=-12)
    bwd.play(bw, "F4:6! B4:2~ C5:8!  A4:6 G4:2 F4:8  E4:6! B4:2~ C5:8  B4:6 G4:2 E4:8   F4:6! B4:2~ C5:8!  E5:6 D5:2 C5:8  B4:12! A4:4  F#4:8 D#4:8!", 40, g=1.0, echo=ec, leg=1.05)
    ss = tr.layer('peak', 'strings', -20.5, duck=0.18, rel=0.06, lp=[(0, 1200), (16, 1800), (24, 5000), (28, 900), (32, 7000), (48, 9000)])
    for q in [*SR_, *CL, *ALL, *FLT]:
        ss.play(st_, STR[prog[q]], q, leg=0.9, pan=0.25, human=0.05)
        if q >= 32:
            ss.play(st_, STR[prog[q]], q, leg=0.9, shift=-12, g=0.7, pan=-0.3, human=0.05)
    p = tr.layer('peak', 'perc', -26)
    p.pat(['zap', 'stat'], [*FL, *SR_, *ALL, *FLT], "......x........." "..........o..x..", pan=lambda q: (0.6, -0.6)[q % 2])
    p.pat('tom', [*ALL, *FLT], "...x..x....x..x.", 0.9, pan=0.3, semi=0)
    p.pat('tom', [*ALL, *FLT], "x....o..x....o..", 0.7, pan=-0.3, semi=-5)
    p.pat('gong', [0, 8, 16, 24, 32, 40], "X...............", 0.9, pan=0.0)
    f = tr.layer('peak', 'fx', -26)
    for q, v in ((16, 0.7), (32, 1.2), (40, 0.9)):
        f.at('crash', q, 0, v)
    f.at('rise', 16, -3.6 / S, 0.5, semi=2).at('rise', 32, -3.6 / S, 1.0, semi=2).at('down', 24, 0, 0.9, semi=2).at('low', 32, 0, 1.2, semi=2).at('low', 0, 0, 0.8, semi=2).at('low', 24, 0, 1, semi=2)
    tr.equalise((('pk', 98, 4, 0.9), ('pk', 480, -3, 0.7), ('pk', 950, -2, 1.2), ('pk', 3000, 2.5, 0.6), ('lp', 16000, 2)))
    tr.duck_from(k)
    tr.pulse_from(k)
    tr.pulse_from(s, 0.7, 0.5)
    for q in range(24, 28):  # the break still breathes on the beat
        for z in range(4):
            tr.pulses.append((int(tr.pos(q, z * 4)), 0.35))
    return tr
