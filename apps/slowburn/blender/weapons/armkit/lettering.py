"""Lettering and little pictures, drawn once and kept in lettering.npz, so a machine without our fonts paints exactly the same.
After changing or adding any text: python3 blender/weapons/lettering.py (needs the fonts listed in paint.py)."""
import json
import os
import numpy as np

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lettering.npz'); STORE = {}; NEW = {}
if os.path.exists(PATH):
    with np.load(PATH) as z:
        STORE = {k: z[k] for k in z.files}


def drawn(key, fn):
    """The picture saved under this name, else fn() (floats 0..1), which needs the fonts."""
    k = json.dumps(key, ensure_ascii=False)
    if k not in STORE:
        NEW[k] = STORE[k] = np.round(np.clip(fn(), 0, 1) * 255).astype(np.uint8)
    return STORE[k].astype(np.float32) / 255


def save(keys=None):
    np.savez_compressed(PATH, **{k: v for k, v in STORE.items() if keys is None or k in keys}); return os.path.getsize(PATH)
