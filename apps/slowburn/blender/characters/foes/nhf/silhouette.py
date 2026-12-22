"""90 px test: every foe at the size it has across a room, as a black cut-out and lit against a busy neon street. python3 -m nhf.silhouette out.png [dir]"""
import sys
import numpy as np
from PIL import Image
from nhf import view
from nhf.quick import shipped
import build as Bd

IDS = [('scrapper', '@scrapper_smg'), ('scrapper', '@scrapper_run'), ('chorister', '@chorister_smg'), ('chorister', '@chorister_run'), ('guard', '@guard_smg'), ('guard', '@guard_run'), ('heavy', '@heavy_cannon'), ('heavy', '@heavy_walk'), ('boss', '@boss_cannon'), ('drone', 'T')]


def main():
    out = sys.argv[1]; d = sys.argv[2] if len(sys.argv) > 2 else '/tmp/nh/foes/out'; ppm = 90 / 1.85; W, H = 110, 130; rows = [[], []]; rs = np.random.RandomState(4); cache = {}
    for i, (id, pose) in enumerate(IDS):
        m = cache.setdefault(id, shipped(id, d)); s = view.Scene(); kit = 1 + i % 4; yaw = (-25, 60, -15, 40)[i % 4]; m.put(s, pose, 0, kit, Bd.GLOW[id], 6, (0, 1.0 if id == 'drone' else 0, 0), yaw); cam = view.camera([0, 1.75, 12], [0, H / ppm / 2 - .12, 0], np.degrees(2 * np.arctan(H / ppm / 2 / 12))); h, ids = s.render(cam, W, H, 9, 'neon', raw=True); a = h[..., 3:]
        bg = np.zeros((H, W, 3)) + [.02, .018, .045]
        for _ in range(9): x, y, r = rs.rand() * W, rs.rand() * H * .7, 3 + rs.rand() * 9; yy, xx = np.mgrid[:H, :W]; c = np.array([(1, .06, .6), (.05, .7, 1), (1, .5, .15), (.3, .1, 1)][rs.randint(4)]); bg += (np.clip(r - np.hypot(xx - x, yy - y), 0, 1)[..., None]) * c * .35
        col = h[..., :3] - np.clip(1 - a, 0, 1) * h[..., :3]; lit = view.tonemap(np.concatenate([bg * (1 - a) + h[..., :3] * a, a], -1), 1.0, .12); cut = np.repeat(((1 - a) * 150 + 12).astype(np.uint8), 3, -1); rows[0].append(cut); rows[1].append(lit)
    im = np.concatenate([np.concatenate(r, 1) for r in rows], 0); Image.fromarray(im).resize((im.shape[1] * 17 // 10, im.shape[0] * 17 // 10), Image.LANCZOS).save(out)


if __name__ == '__main__': main()
