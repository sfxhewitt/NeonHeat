"""THE CHOIR LOFT. 124 bpm, G minor. Four to the floor, a low end built from one tuned kick, its own echo in a dark
room, and a bass that only speaks between kicks. Over it Mother Lune's choir sings the Runner's motif without words:
G . . D Eb . . A Bb . . F G. The two sighs (D-Eb, A-Bb) are sung as real glides."""
from band import *  # noqa: F401,F403
from mix import *  # noqa: F401,F403
from tracks.kit import shared, soft

# The hook, eighths, two bars each: Gm / Eb / Cm / D. '~' starts a semitone low for one eighth and slides up.
HOOK = ("G4:3! Eb5:4~ Bb4:4~ F4 G4:4", "G4:3! Eb5:4~ Bb4:4~ C5 D5:4!", "Eb5:3! G5 F5:3 D5 Eb5:3 Bb4 C5:4", "D5:3! Bb4:4~ F#4 G4:2 A4:2 F#4:4!")
ALTO = ("D4:3! Bb4 C5:3 F4 G4:3 D4 D4:4", "Eb4:3! Bb4 C5:3 F4 G4:3 G4 Bb4:4!", "C5:3! Eb5 D5:3 Bb4 C5:3 G4 G4:4", "A4:3! F#4 G4:3 D4 Eb4:2 F#4:2 D4:4!")
CHORD = ("G3+D4+Bb4", "G3+Eb4+Bb4", "G3+Eb4+C5", "F#3+D4+A4")
BASS = {
    'g': ". G1? G1 G2! . G1? G1 Bb1! . G1? G1 G2! . F1? G1 D2!", 'g2': ". G1? G1 G2! . G1? G1 D2! . G1? Bb1 G2! . F2? D2 F1!",
    'e': ". Eb2? Eb2 Bb1! . Eb2? Eb2 G2! . Eb2? Eb2 Bb1! . D2? Eb2 F2!", 'c': ". C2? C2 G1! . C2? C2 Eb2! . C2? C2 G2! . Bb1? C2 D2!",
    'd': ". D2? D2 A1! . D2? D2 F#2! . D2? D2 C2! . A1? Bb1 F#1!",
}


def rumble(r, k, beat):
    """The kick, sung back by a concrete room: low-passed, saturated, shaped so it swells on the last two sixteenths."""
    n = N(beat * 1.02)
    ir = room([1.1, 1.0, .8, .6, .4, .3, .2, .2, .2], tone=[0, 1, -2, -9, -18, -30, -40, -50, -60], length=1.0, build=0.02, seed=81)
    x = np.zeros(N(beat * 3))
    for i in range(3):
        add(x, k, i * beat)
    y = lp(mono(conv(x, ir, 1.0, 0.0)), 120, 3)[N(2 * beat):N(2 * beat) + n]
    y = sat(norm(y), 2.2)
    e = pts(n, [(0, 0), (beat * 0.22, 0.0), (beat * 0.42, 0.75), (beat * 0.72, 1.0), (beat * 0.97, 0.75), (beat * 1.02, 0)], 'cos')
    return norm(hp(y, 34, 2) * e)


def acid(n, text, step, lo, hi, res):
    seq = phrase(text)
    hz = midi(glide(n, seq, step, 0.004, 0.06))
    e, acc = gates(n, seq, step, 0.002, 0.16, 0.35, 0.02, 0.7)
    f = fenv(n, seq, step, 0.085, accent=2.0)
    y = ladder(osc('saw', hz, n) * 0.7, lo + (hi - lo) * f, res, 2.2) * e
    y = sat(norm(hp(y, 150, 2)), 2.0)
    return peq(y, 1800, 3, 0.8)


def build():
    tr = Track('choir', 124, 56, swing=0.06)
    tr.release = 0.19
    r = rng('choir', 4)
    S = tr.sec
    beat = 4 * S
    shared(tr)
    # ---- drums
    kk = kick(r, 49.0, 290, 0.014, 0.040, 0.016, 0.115, 0.80, 2.2, 0.40, 0.95)
    tr.clip('kick', kk)
    tr.clip('rum', rumble(r, kk, beat))
    tr.clip('clap', clap(r, 0.46, 0.42, 44, 1500))
    tr.clip('sn', mono(snare(r, 196, 0.6, 1.0, 0.09, 1.0, 0.36, 0.25, 45, 0.7)))
    tr.clip('hh', soft(hat(r, 0.017, 0.95, 0.09, hpf=6000)))
    tr.clip('h2', soft(hat(r, 0.024, 1.03, 0.11, hpf=5800)))
    tr.clip('oh', soft(hat(r, 0.105, 0.92, 0.34, hpf=5200)))
    tr.clip('rd', soft(ride(r, 0.62, 0.22)))
    tr.clip('shk', soft(shaker(r, 0.09, 0.85)))
    tr.clip('rim', rim(r, 1560))
    tr.clip('tom', mono(tom(r, 98, 0.42, 0.10, 0.2)))
    tr.clip('bar', clank(r, 783.99, 0.34, 0.26))
    # ---- bass: short, round, a little nasty on top
    bs = tr.inst('bs', ('G1', 'C2', 'F2'), lambda m: limit(norm(bass(N(0.26), phrase('A1:2!', shift=m - 33), S, 'saw', (190, 2300), 0.42, 0.075, 2.2, 0.55, 0.002, 0.10, 0.45, 0.02, growl=0.25, legato=0.85)), -1.0, gain=3, rel=0.03))
    n = N(16 * S + 0.12)
    A = "G2! . G2? D3 Eb3! . G2? A2 Bb2!~ . G2? F2 G2! . G3? G2"
    for i, (lo, hi, q) in enumerate(((150, 900, 0.78), (190, 2100, 0.86), (240, 4600, 0.90))):
        tr.clip(f'ac{i}', acid(n, A, S, lo, hi, q))

    # ---- the choir. Women at pitch, men an octave under, twelve people a note, in a big dark room
    def voice(m, slide=False, vowel=(('ah', 0), ('ah', 0.5), ('oh', 2.2)), dur=9, sec=2.1):
        n = N(sec)
        e8 = 2 * S
        seq = [(0, 1, m - 1, 0.95, False), (1, dur, m, 1.0, True)] if slide else [(0, dur, m, 1.0, False)]
        low = [(a, b, c - 12, v, s) for a, b, c, v, s in seq]
        y = choir(n, [(seq, 1.12, 1.0, 0.0), (low, 0.86, 0.62, 0.0)], e8, [(t, v) for v, t in vowel], 8 if not slide else 8, 7 + m, 0.09, 0.20, 0.055, 0.030, 0.12)
        y = sat(y / np.abs(y).max(), 1.5)
        y = wet(y, 'hall', 0.22)
        return fade(y / np.abs(y).max(), 0, 0.35)
    ah = tr.inst('ah', ('F4', 'A4', 'C5', 'Eb5'), voice, slide=(('Bb4', 'Eb5'), lambda m: voice(m, True)), legato=0.1)
    oo = tr.inst('oo', ('G3', 'D4', 'Bb4'), lambda m: voice(m, False, (('oo', 0), ('oh', 1.0), ('oo', 2.1)), 9, 2.35), legato=0.35, dark=True)

    # ---- dub chord
    def stab(m):
        n = N(0.62)
        x = sum(uni('saw', midi(m + k), n, 5, 13, 0.9, 2, m + k) for k in (0, 7, 10, 14, 15))
        y = ladder(x * 0.32, 300 + 3400 * dec(n, 0.075, 0.002), 0.35, 1.8) * dec(n, 0.13, 0.002, 0.02)
        y = wet(sat(y / np.abs(y).max(), 1.7), 'club', 0.35)
        return fade(hp(y / np.abs(y).max(), 160, 2), 0, 0.2)
    sb = tr.inst('sb', ('G3',), stab)

    # ================================================= arrangement
    for nme, b in (('in', 0), ('groove', 8), ('drop', 16), ('ride', 24), ('break', 32), ('build', 36), ('drop two', 40), ('top', 48)):
        tr.section(nme, b)
    IN, GR, D1, BK, D2 = range(0, 8), range(8, 16), range(16, 32), range(32, 40), range(40, 56)
    body = [*IN, *GR, *D1, *D2]
    fills = (15, 31, 47, 55)

    k = tr.layer('drive', 'kick', -15.0)
    k.pat('kick', [b for b in body if b not in fills], "X...X...X...X...", swing=0, human=0)
    k.pat('kick', [15, 47], "X...X...X.......", swing=0, human=0)
    k.pat('kick', [31, 55], "X...X...X...X.x.", swing=0, human=0)
    ru = tr.layer('drive', 'rumble', -19.5)
    ru.pat('rum', [b for b in body if b not in (15, 47)], "X...X...X...X...", swing=0, human=0)
    ru.pat('rum', [15, 47], "X...X...........", swing=0, human=0)
    c = tr.layer('drive', 'clap', -21.0)
    c.pat('clap', [*GR, *D1, *D2], "....X.......X...", swing=0, human=0.02)
    c.pat('clap', [23, 39 + 8, 55], ".......o......o.", 0.6)
    c.pat('sn', [36, 37], "x...x...x...x...", 0.55, swing=0)
    c.pat('sn', [38], "x.x.x.x.x.x.x.x.", 0.65, swing=0)
    c.pat('sn', [39], "xxxxxxxxXXXX....", 0.8, swing=0)
    h = tr.layer('drive', 'hats', -25.5, duck=0.25)
    h.pat('oh', [b for b in body if b >= 4], "..x...x...x...x.", swing=0)
    h.pat(['hh', 'h2'], body, "o-.oo-.xo-.oo-.x", 0.72, pan=0.2)
    h.pat('rd', [*range(24, 32), *D2], "x.o.x.o.x.o.x.o.", 0.50, pan=-0.22)
    b_ = tr.layer('drive', 'bass', -18.0, duck=0.55, rel=0.02, lp=[(0, 500), (8, 700), (15.5, 2500), (16, 5200), (31, 4200), (40, 7000), (56, 5000)])
    for q in [*range(4, 8), *GR, *D1]:
        b_.play(bs, BASS['g' if q % 4 != 3 else 'g2'], q, leg=0.95, human=0.03)
    for i, q in enumerate(D2):
        b_.play(bs, BASS[('g', 'g2', 'e', 'e', 'c', 'c', 'd', 'd')[i % 8]], q, leg=0.95, human=0.03)

    pd = tr.layer('bed', 'choir pad', -23.0, duck=0.35, rel=0.5, lp=[(0, 700), (8, 1100), (16, 2600), (32, 3200), (36, 1600), (39.7, 7000), (40, 3400), (56, 900)])
    for q in range(0, 56, 2):
        ch = CHORD[(q // 2) % 4]
        for half in (0, 1):  # one breath a bar, overlapping
            pd.play(oo, ch + ':17', q + half, g=1.0, human=0.03, strum=0.10)
    sbl = tr.layer('bed', 'stab', -24.0, duck=0.30, rel=0.1, lp=[(0, 900), (8, 1800), (16, 3800), (32, 1200), (39, 5200), (40, 5200), (56, 1200)])
    ec = ((3, 0.55, -0.6), (6, 0.34, 0.6), (9, 0.2, -0.4), (12, 0.12, 0.4))
    for q in range(0, 56):
        root = ('G3', 'Eb3', 'C3', 'D3')[(q // 2) % 4] if q >= 40 or 32 <= q < 40 else 'G3'
        sbl.play(sb, f'.:3 {root}:2 .:5 {root}:2? .:4' if q % 2 == 0 else f'.:6 {root}:2 .:8', q, echo=ec)
    tk = tr.layer('bed', 'ticks', -31, duck=0.2)
    tk.pat('rim', range(0, 56), "...o..-...o..-.o" "...o..-..o....o-", pan=lambda q: (-0.5, 0.4, 0.15)[q % 3])
    mo = tr.layer('bed', 'far choir', -25.0, duck=0.2, rel=0.4, lp=[(0, 900), (8, 1300), (16, 1500), (31, 1500), (32, 6000), (39, 9000), (40, 2200), (56, 900)])
    for i in range(4):  # break: the hook on its own, close enough to touch
        mo.play(ah, HOOK[i], 32 + 2 * i, 2, g=1.0, leg=1.02).play(ah, ALTO[i], 32 + 2 * i, 2, g=0.55, leg=1.02, pan=0.25)
    for q in (4, 12):
        mo.play(ah, HOOK[0], q, 2, g=0.5, echo=((6, 0.5, -0.5), (12, 0.25, 0.5)))

    hk = tr.layer('peak', 'choir hook', -16.8, duck=0.42, rel=0.10)
    ec = ((3, 0.20, -0.6), (6, 0.12, 0.6))
    for base in (16, 24, 40, 48):
        for i in range(4):
            hk.play(ah, HOOK[i], base + 2 * i, 2, g=1.0, leg=0.92, echo=ec)
            hk.play(ah, ALTO[i], base + 2 * i, 2, g=0.50, leg=0.92, pan=0.3)
            if base == 48:
                hk.play(ah, HOOK[i], base + 2 * i, 2, g=0.30, leg=0.85, shift=12, pan=-0.3)
    hk.play(ah, HOOK[0], 8, 2, g=0.42, leg=0.6, echo=ec).play(ah, HOOK[0], 12, 2, g=0.55, leg=0.6, echo=ec)
    ac = tr.layer('peak', 'acid', -22.5, duck=0.35)
    for q in range(8, 56):
        if 32 <= q < 36:
            continue
        v = 0 if q < 14 else 1 if q < 24 else 2 if q < 32 else (0 if q < 38 else 1) if q < 40 else (1 if q % 8 < 4 else 2)
        ac.at(f'ac{v}', q, 0, 0.8 if q < 16 or 36 <= q < 40 else 1.0, pan=0.12)
    p = tr.layer('peak', 'perc', -25.5, duck=0.2)
    p.pat('shk', [*GR, *D1, *D2], "-ox--ox--ox--oxo", 0.8, pan=-0.35)
    for i, (pt, sm) in enumerate((("...x..x...x....x", 5), ("......o..x....x.", 0), (".x....x....o....", 12))):
        p.pat('tom', [b for b in body if b >= (0, 8, 20)[i]], pt, 0.8, pan=(-0.4, 0.35, 0.0)[i], semi=sm)
    p.pat('bar', [*range(20, 32), *D2], "...........x...." "..x.............", 0.6, pan=0.5)
    f = tr.layer('peak', 'fx', -25)
    for q, v in ((8, 0.6), (16, 1.0), (24, 0.8), (32, 0.9), (40, 1.2), (48, 0.9)):
        f.at('crash', q, 0, v)
    f.at('rise', 16, -3.6 / S, 0.7, semi=0).at('rise', 40, -3.6 / S - 4, 1.2, semi=0).at('down', 32, 0, 1.0).at('low', 16, 0, 1.0).at('low', 40, 0, 1.3).at('down', 47, 12, 0.5)
    tr.equalise((('pk', 98, 3.5, 0.9), ('pk', 1150, -2.5, 1.0), ('pk', 2800, 3, 0.7), ('hi', 9500, -2), ('lp', 15500, 2)))
    tr.duck_from(k)
    tr.pulse_from(k)
    tr.pulse_from(c, 0.35, 0.3)
    return tr
