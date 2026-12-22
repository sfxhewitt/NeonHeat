"""The register of atlas pieces: @piece(name, kind, width px, height px, width in metres)."""
PIECES = {}


def piece(name, kind, w, h, metres, alpha=False, wrap=False):
    """alpha: cut-out picture (clear gutter). wrap: its left edge meets its right edge."""
    def deco(fn):
        PIECES[name] = {"fn": fn, "kind": kind, "w": w, "h": h, "mw": metres, "mh": metres * h / w, "alpha": alpha, "wrap": wrap}
        return fn
    return deco
