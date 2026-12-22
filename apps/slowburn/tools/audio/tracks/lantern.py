"""LANTERN ROW. 96 bpm, D minor. Electro noir: a baritone guitar in a wet alley, a round bass that limps in the motif's
rhythm (long-short, long-short), electric piano through a tremolo, drums with their collar up.
Harmony: Dm9 / Gm9 / Bbmaj7 / Em7b5 A7b9, then a bridge through Eb. The guitar carries the Runner's motif."""
from band import *  # noqa: F401,F403
from mix import *  # noqa: F401,F403
from tracks.kit import shared, soft

CH = {
    'dm': 'F3+A3+C4+E4', 'gm': 'F3+A3+Bb3+D4', 'bb': 'F3+A3+C4+D4', 'em': 'E3+G3+Bb3+D4', 'a7': 'E3+G3+Bb3+C#4', 'eb': 'G3+Bb3+D4+F4', 'as': 'E3+G3+B3+D4',
}
# ---- the bass walks in the motif's limp
B = {
    'd1': "D2:3! D2 .:2 A1 C2 D2:3! . D2 F2 . C2", 'd2': "D2:3! D2 .:2 C2 A1 D2:3! . A1:2 C2:2",
    'd3': "D2:3! D3? .:2 C2 D2 F2:3! . D2 A1 C2:2", 'g1': "G1:3! G1 .:2 D2 F2 G2:3! . G1 Bb1 . D2", 'g2': "G1:3! G2? .:2 F2 D2 G1:3! . Bb1:2 A1:2",
    'b1': "Bb1:3! Bb1 .:2 F2 A2 Bb2:3! . Bb1 D2 . F2", 'b2': "Bb1:3! F2 .:2 D2 C2 Bb1:3! . C2:2 D2:2",
    'e1': "E2:3! E2 .:2 Bb1 D2 E2:3! . G2 E2 . D2", 'a1': "A1:3! A1 .:2 E2 G2 A2:3! C#2 E2 G2 A2 Bb2",
    'a2': "A1:3! A1 .:2 C#2 E2 G2:3! E2 C#2 Bb1 A1 C#2", 'eb': "Eb2:3! Eb2 .:2 Bb1 D2 Eb2:3! . G2 Eb2 . Bb1", 'eb2': "Eb2:3! Bb2? .:2 G2 F2 Eb2:3! . D2:2 Bb1:2",
}
# ---- guitar: eighths. First verse states the motif, second answers it higher and later, last one says both.
G1 = ("D3:3! A3 Bb3:3! E3  F3:3 C3 D3:4!   .:2 D3 G3 A3:3! Bb3~  A3:3 G3? D3:4 "
      "D3:3! A3 Bb3:3! E3  F3:3 G3 A3:4!   . G3 Bb3 A3:3! G3 E3  C#3:3! Bb3~ A3:2 E3 C#3")
G2 = ("D3:3! A3 Bb3:3! D4~  C4:3 A3 F3:4!   .:3 G3 D4:3! Bb3  A3:2 G3 F3 G3:4 "
      ".:2 F3 A3 D4:3! C4  Bb3:3! A3 F3:4   . E3 G3 Bb3:3! D4 Bb3  A3:3! G3~ E3:2 C#3:2!")
G4 = ("D3+D4:3! A3 Bb3:3! E3  F3:3 C3 D3:4!   . D3 G3 Bb3 D4:3! Bb3  A3:3 G3? D3:4 "
      "D3+D4:3! A3 Bb3:3! E3  F3:3 G3 A3:4!   . G3 Bb3 D4:3! Bb3 G3  A3:3! Bb3~ A3:2 E3 C#3!")
FAR = "D3:3 A3 Bb3:10?  .:2 D3:3? G3 A3:10?  D3:3 A3 Bb3:3 E3 F3:8?  .:4 A3:3? G3 E3:4? C#3:4?"
SLOWG = "D3:6! A3:2 Bb3:8!  E3:6 F3:2~ F3:8  .:8 C3:6 D3:2  D3:16!"
# ---- the bridge belongs to a horn
L1 = "D5:4! C5:2 Bb4:2  A4:3! Bb4~ G4:4  A4:3! F4 D4:4  .:4 E4:2 F4:2"
L2 = "G4:4! Bb4:3 D5~  Eb5:4! D5:2 Bb4:2  A4:6! G4:2  A4:3! C#5~ E5:4!"
L3 = "D5:3! A5 Bb5:3! E5  F5:3 C5 D5:4!  .:2 Bb4 D5 G5:3! F5  D5:4 Bb4:2 C5:2  D5:3! A5 Bb5:3! E5  F5:3 G5 A5:4!  G5:3! E5 Bb4:2 D5:2  C#5:3! Bb4 A4:4!"
# ---- rain on a fire escape: the motif four times as fast, over each chord
ARP = {
    'dm': "D5! . . A4 Bb4! . . E5 F5! . . C5 D5! . A4 .", 'gm': "G4! . . D5 E5! . . A4 Bb4! . . F5 G5! . D5 .",
    'bb': "Bb4! . . F5 G5! . . C5 D5! . . A4 Bb4! . F4 .", 'em': "E5! . . Bb4 C5! . . G4 A4! . . D5 E5! . Bb4 .",
    'a7': "A4! . . E5 F5! . . C#5 D5! . . G4 A4! . C#5 E5", 'eb': "Eb5! . . Bb4 C5! . . F5 G5! . . D5 Eb5! . Bb4 .",
}


def horn(n, m, r):
    """Muted cornet that never existed: reedy pulse, tight formant, late vibrato."""
    t = tt(n)
    e = np.clip(t / 0.035, 0, 1) ** 1.3 * (0.82 + 0.18 * np.exp(-t / 0.25))
    hz = midi(m - 0.5 * np.exp(-t / 0.022) + 0.20 * np.clip((t - 0.25) / 0.35, 0, 1) * np.sin(2 * np.pi * 5.4 * t))
    x = osc('pulse22', hz, n) + 0.6 * osc('saw', hz * 1.003, n)
    y = ladder(x * 0.6, 500 + 3600 * e ** 1.4 * (0.75 + 0.25 * np.exp(-t / 0.12)), 0.25, 1.5) * e
    y = peq(peq(y, 1150, 7, 2.2), 2700, 6, 1.6) + svf(white(n, r), 2300, 1.2, 'bp') * e * 0.06
    return fade(norm(sat(norm(y), 1.4)), 0, 0.1)


def build():
    tr = Track('lantern', 96, 40, swing=0.16)
    r = rng('lantern', 2)
    S = tr.sec
    bar = 16 * S
    shared(tr)
    # ---- drums
    tr.clip('kick', kick(r, 48, 250, 0.018, 0.06, 0.010, 0.120, 0.65, 2.0, 0.44, 0.85))
    tr.clip('sn', mono(snare(r, 182, 0.85, 0.9, 0.12, 0.7, 0.50, 0.35, 41, 0.8)))
    tr.clip('ghost', mono(snare(r, 205, 0.4, 0.55, 0.05, 0.3, 0.2, 0.2, 42, 0.5)))
    tr.clip('rim', rim(r))
    tr.clip('h1', soft(hat(r, 0.016, 0.85, 0.09, hpf=5600)))
    tr.clip('h2', soft(hat(r, 0.022, 0.92, 0.11, hpf=5200)))
    tr.clip('oh', soft(hat(r, 0.10, 0.88, 0.36, hpf=5400)))
    tr.clip('shk', soft(shaker(r, 0.10, 0.8)))
    tr.clip('tom', mono(tom(r, 82, 0.5, 0.13)))
    tr.clip('tin', clank(r, 587.3, 0.35, 0.28))
    tr.clip('clap', clap(r, 0.42))
    # ---- players
    bs = tr.inst('bs', ('G1', 'Bb1', 'D2', 'F2', 'A2'), lambda m: limit(norm(bass(N(0.62), phrase('A1:3!', shift=m - 33), S * 1.25, 'saw', (170, 2100), 0.34, 0.15, 1.8, 0.85, 0.003, 0.24, 0.5, 0.04, growl=0.12)), -1.0, gain=2.5, rel=0.05))
    gt = tr.inst('gt', ('C3', 'E3', 'G3', 'Bb3', 'D4'), lambda m: fade(limit(norm(guitar(N(2.1), phrase('A3:7!', 2, m - 57), S, r, 0.84, 3.6, (4.8, 0.36), 0.55, 1.8, 0.11, 0.10)), -1, gain=2, rel=0.08), 0, 0.5),
                 slide=(('Bb3', 'D4'), lambda m: fade(limit(norm(guitar(N(1.5), phrase('A3:4!~', 2, m - 57), S, r, 0.86, 3.6, (4.8, 0.36), 0.55, 1.8, 0.11, 0.12)), -1, gain=2, rel=0.08), 0, 0.4)))

    def epn(m):
        n = N(1.7)
        t = tt(n)
        x = sat(norm(ep(n, [m], 1.55, r, 0.9, 1.4)), 1.5)
        x = x * np.stack([0.74 + 0.26 * np.sin(2 * np.pi * 4.8 * t), 0.74 - 0.26 * np.sin(2 * np.pi * 4.8 * t)])
        return fade(fit(wet(peq(chorus(x, 0.003, 0.7, 0.010, 0.5), 2000, 4, 0.8), 'plate', 0.20), n), 0, 0.15)
    ep_ = tr.inst('ep', ('F3', 'A3', 'C4', 'E4'), epn, dark=True)
    hn = tr.inst('hn', ('E4', 'A4', 'D5', 'G5'), lambda m: horn(N(1.9), m, r), legato=0.09)
    gl = tr.inst('gl', ('A4', 'E5'), lambda m: fade(norm(glass(N(0.75), midi(m), r, 0.13, 1.1)), 0, 0.2))
    # ---- the drone under the alley: D and A, breathing, two bars
    n2 = N(2 * bar)
    x = N(0.5)
    d = pad(n2 * 2, ['D2', 'A2', 'D3', 'E3', 'A3'], 99, 700, 0.9, 5, 14, 'saw', 0.01, 1, 3, 0.45, 1 / (2 * bar))
    d = norm(wet(norm(d), 'hall', 0.5)[:, n2 - x // 2:2 * n2 + x // 2])
    d[:, :x] *= np.sin(np.linspace(0, np.pi / 2, x))
    d[:, -x:] *= np.cos(np.linspace(0, np.pi / 2, x))
    tr.clip('drone', d, dark=True)

    # ================================================= arrangement
    A1, A2, BR, D = range(0, 8), range(8, 16), range(16, 24), range(32, 40)
    for nme, b in (('A', 0), ('A2', 8), ('bridge', 16), ('break', 24), ('build', 28), ('full', 32)):
        tr.section(nme, b)
    chords = ['dm', 'dm', 'gm', 'gm', 'bb', 'bb', 'em', 'a7'] * 2 + ['gm', 'gm', 'dm', 'dm', 'eb', 'eb', 'em', 'a7'] + ['dm'] * 4 + ['bb', 'bb', 'em', 'a7'] + ['dm', 'dm', 'gm', 'gm', 'bb', 'bb', 'em', 'a7']

    k = tr.layer('drive', 'kick', -16.2)
    k.pat('kick', [*A1, *A2], "X..x......X....x" "X..x..x...X..x..", swing=0.1)
    k.pat('kick', BR, "X.....x...X..x.." "X..x......X..xo.", swing=0.1)
    k.pat('kick', range(24, 28), "X..o............", swing=0)  # the heartbeat, alone
    k.pat('kick', range(28, 31), "X..x....X..x....", swing=0)
    k.pat('kick', [31], "X..xX..xX.X.....", swing=0)
    k.pat('kick', D, "X..x..x...X..x.x" "X..x..x.x.X..x..", swing=0.1)
    s = tr.layer('drive', 'snare', -19.6)
    s.pat('sn', [*A1, *A2, *BR, *D], "....X.......X...", human=0.03)
    s.pat('ghost', [*A2, *BR, *D], ".......-.o.....o" ".......o.-......", 0.8)
    s.pat('sn', [28, 29], "....X.......X...", 0.8)
    s.pat('sn', [30], "X...X...X...X...", 0.75)
    s.pat('sn', [31], "x.x.x.x.xxxxXXXX", 0.8, swing=0)
    s.pat('sn', [15, 39], "..............xX", 0.9)
    h = tr.layer('drive', 'hats', -31)
    h.pat(['h1', 'h2', 'h1'], A1, "x.o.x.oox.o.x.o.", pan=0.18)
    h.pat(['h1', 'h2', 'h1'], [*A2, *BR, *D], "x-o-x-ooxoo-x-oo", pan=0.18)
    h.pat('oh', [1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 33, 35, 37], "..............x.", 0.62, pan=-0.2)
    h.pat('h1', range(28, 32), "x.o.x.o.x.o.x.o.", pan=0.18)
    b = tr.layer('drive', 'bass', -16.8, duck=0.30, rel=0.03)
    walk = ['d1', 'd2', 'g1', 'g2', 'b1', 'b2', 'e1', 'a1', 'd3', 'd2', 'g1', 'g2', 'b1', 'b2', 'e1', 'a2', 'g1', 'g2', 'd1', 'd3', 'eb', 'eb2', 'e1', 'a1']
    for i, c in enumerate(walk):
        b.play(bs, B[c], i, leg=0.9)
    for i, c in enumerate(['b1', 'b2', 'e1', 'a2', 'd1', 'd3', 'g1', 'g2', 'b1', 'b2', 'e1', 'a2']):
        b.play(bs, B[c], 28 + i, leg=0.9, g=0.8 if i < 4 else 1)

    dr = tr.layer('bed', 'drone', -27, duck=0.15, lp=[(0, 900), (8, 1500), (16, 2600), (24, 700), (28, 900), (32, 3500), (39, 1200), (40, 900)])
    for q in range(0, 40, 2):
        dr.at('drone', q, -N(0.25) / tr.step)
    e = tr.layer('bed', 'ep', -23.0, duck=0.12, rel=0.16)
    for i, c in enumerate(chords):
        if 24 <= i < 28:
            if i % 2 == 0:
                e.play(ep_, CH[c] + ':10', i, strum=0.18, g=0.85)
            continue
        e.play(ep_, (f'{CH[c]}:3 .:3 {CH[c]}:2? .:3 {CH[c]}:4' if i % 2 == 0 else f'.:3 {CH[c]}:3 .:4 {CH[c]}:5'), i, strum=0.05, pan=lambda q: 0.0)
    tk = tr.layer('bed', 'ticks', -34)
    tk.pat(['rim', 'tin'], range(0, 40), ".......o......-." "...-......o.....", pan=lambda q: (-0.6, 0.5, 0.2, -0.3)[q % 4])
    lowk = tr.layer('bed', 'pulse', -27.5)  # a soft heartbeat, so the calm version still walks
    lowk.pat('low', [0, 4, 8, 12, 16, 20, 24, 26, 32, 36], "X...............", human=0)
    gf = tr.layer('bed', 'far guitar', -28, lp=[(0, 1500), (23, 1700), (24, 2400), (28, 1500), (40, 1500)], rel=0.4)
    ec = ((3, 0.5, -0.8), (6, 0.32, 0.8), (9, 0.2, -0.5), (12, 0.12, 0.5))
    gf.play(gt, FAR, 8, 2, echo=ec).play(gt, FAR, 32, 2, echo=ec)
    gf.play(gt, SLOWG, 24, 1, echo=ec, g=1.5)

    g = tr.layer('peak', 'guitar', -18.6, duck=0.08, rel=0.12)
    ec = ((3, 0.26, -0.7), (6, 0.14, 0.7))
    g.play(gt, G1, 0, 2, echo=ec).play(gt, G2, 8, 2, echo=ec).play(gt, G4, 32, 2, echo=ec)
    ld = tr.layer('peak', 'lead', -20.0, duck=0.08, rel=0.09)
    ec = ((3, 0.24, 0.6), (6, 0.15, -0.6), (12, 0.08, 0.3))
    ld.play(hn, L1, 16, 2, echo=ec, leg=1.0).play(hn, L2, 20, 2, echo=ec, leg=1.0).play(hn, L3, 32, 2, echo=ec, leg=1.0, g=0.62)
    ar = tr.layer('peak', 'arp', -26, duck=0.25, rel=0.2, lp=[(0, 2500), (8, 6000), (16, 9000), (28, 1500), (32, 12000), (40, 5000)])
    for q in [*range(8, 24), *range(28, 40)]:
        ar.play(gl, ARP[chords[q]], q, leg=4, pan=0.45, echo=((3, 0.42, -0.6), (6, 0.22, 0.75)))
    p = tr.layer('peak', 'perc', -28)
    p.pat('shk', [*A2, *BR, *D], "o.x-o.x-o.x-o.x-", pan=-0.35)
    p.pat('clap', [*A2, *BR, *D], "............X...", 1.1)
    for bars, pt in (([7, 23], "..........x..x.x"), ([15, 31, 39], "........x..x.xxx")):
        p.pat('tom', bars, pt, 1.2, pan=0.2, semi=3)
        p.pat('tom', bars, pt[1:] + '.', 0.9, pan=-0.2, semi=-2)
    f = tr.layer('peak', 'fx', -26)
    for q, v in ((8, 0.6), (16, 1), (32, 1.1)):
        f.at('crash', q, 0, v)
    f.at('rise', 16, -3.6 / S, 0.6).at('rise', 32, -3.6 / S, 1.0).at('down', 24, 0, 0.8)
    tr.equalise((('lo', 75, 2.5), ('pk', 210, -2.5, 0.9), ('pk', 640, -1.5, 1.2), ('pk', 2600, 2.5, 0.6), ('hi', 11000, -4), ('lp', 15500, 2)))
    tr.duck_from(k)
    tr.pulse_from(k)
    tr.pulse_from(s, 0.75, 0.5)
    return tr
