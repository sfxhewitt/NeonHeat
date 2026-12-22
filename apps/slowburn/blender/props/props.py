"""ARMOURY, part B: everything worth throwing somebody through -> public/assets/props/props.glb + props.json + props_{albedo,nrm,mask}.avif"""
import os
import sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..', 'weapons')]
import pipeline  # noqa: E402
import market, club, lobby, roof, pieces  # noqa: E402,E401

PRESETS = {
    'pine': 'wood:#a8794a,#654224,auto', 'pine2': 'wood:#8f653c,#4c3019,y,boards=.1035,off=.0518', 'pine_x': 'wood:#a8794a,#5a3a20,x', 'oak_x': 'wood:#7a4c29,#2f1c10,x,.40,wear=.4', 'teak_x': 'wood:#8a5a34,#40240f,x,.5,wear=.6', 'enamel_t': 'coat:#1d6b69,.34,.6,k=2.5', 'char': 'wood:#2a201b,#0c0a09,z',
    'crate_y': 'plastic:#1c8c86,.42', 'stool_red': 'plastic:#c8281e,.32', 'seat_o': 'plastic:#d6d0c4,.40', 'cone_o': 'plastic:#ea5216,.40,sun=.2', 'shell_t': 'plastic:#dba51e,.28', 'handle': 'plastic:#1d1f25,.4',
    'card': 'card:#c29762', 'drum': 'coat:#cf4f17,.38,.55,k=3', 'gas_o': 'coat:#e2761b,.34,.6,k=3', 'ext_red': 'coat:#c01f18,.2,.4,k=2.5', 'tool_red': 'coat:#b3201a,.3,.65,k=2.5', 'cap_red': 'coat:#b3261c,.35,.4,k=2', 'safety': 'coat:#e8a512,.38,.6,k=3', 'frost': 'coat:#cdd8e2,.42,.5,k=3', 'paint_w': 'coat:#b4b7b3,.5,.5,k=3,dirt=.75', 'vend_red': 'coat:#c21f6a,.28,.45,k=3', 'enamel_g': 'coat:#2f6a55,.32,.6,k=2.5', 'enamel_b': 'coat:#14405e,.24,.4,k=2', 'frame_g': 'coat:#2b5a49,.5,.62,under=#8a6038,um=0,k=3',
    'gl_amber': 'glassy:#6b3208,.07', 'gl_amber2': 'glassy:#9a5214,.07', 'gl_violet': 'glassy:#3f1670,.06', 'gl_green': 'glassy:#0f4a2c,.07', 'gl_clear': 'glassy:#9fb4bd,.05', 'drink': 'glassy:#c8641c,.05', 'broth': 'glassy:#a8641e,.06', 'ice': 'glassy:#cfe6ee,.12',
    'ceramic': 'coat:#e4e0d7,.12,.05,under=#b9b2a5,um=0,k=2,dirt=.15', 'celadon': 'coat:#8fb8a6,.10,.05,under=#e8e2d8,um=0,k=2', 'lac': 'coat:#17120f,.22,.35,k=2', 'black_l': 'coat:#14151a,.20,.35,k=3', 'paper': 'glow:#ffb066', 'tassel': 'cloth:#b3261c',
    'binbag': 'rubber:#2a3140,.26,k=3', 'chalk': 'rubber:#26302d,.7,k=3', 'tolex': 'rubber:#26262f,.6,k=3', 'rubber': 'rubber:#17181b,.76,k=3', 'flight': 'plastic:#3d5072,.40', 'baffle': 'polymer:#111216,.7,k=3', 'cone_p': 'polymer:#2e3037,.55,k=2', 'cone_d': 'polymer:#42454e,.4,k=2', 'black_m': 'metal:#454a54,.42,k=3',
    'brick': 'concrete:#93422c', 'mortar': 'concrete:#a5a097', 'soil': 'concrete:#2a1d14', 'brolly': 'glassy:#6f93a8,.14', 'brolly_in': 'glassy:#3c5262,.3', 'leaf': 'cloth:#2f7040,.42', 'velvet': 'cloth:#5a1446,.78', 'velvet_m': 'cloth:#6b1045,.74', 'velvet_d': 'cloth:#1b1018,.8',
    'steel_d': 'metal:#5a5f69,.40,k=3', 'steel': 'metal:#9aa0a8,.32,k=3', 'chrome': 'metal:#c6cad1,.13,wear=.1,dirt=.08,k=3,var=.35', 'gold': 'metal:#d0a254,.19,wear=.25,dirt=.12,bright=#f2dba6,k=3,var=.4', 'copper': 'copper:#c4713d,.3,k=3', 'alu': 'metal:#b4b9c0,.34,z,k=2', 'alu2': 'metal:#a9aeb6,.32,k=3', 'galv': 'galv', 'mesh': 'metal:#9aa0a8,.5,k=2',
    'top_b': 'stone:#16151b,#5d5570,.11', 'pot': 'stone:#1d1d23,#4d4c58,.24', 'marble': 'stone:#e9e6e3,#8b8a96,.18', 'plinth': 'stone:#19191e,#6a6875,.13', 'marble_b': 'stone:#dedbd7,#85848f,.5,rough_out=.68',
    'rusty': 'rust:#74452b', 'burnt': 'rust:#2a1d18,bare=#3a3634,amount=.8', 'embers': 'embers', 'fanhole': 'void:#0b0c10', 'void': 'void',
    'hot': 'glow:#ff7a1f', 'cryo': 'glow:#4fb0ff', 'screen': 'glow:#0a1a24,.3', 'white': 'glow:#ffffff', 'flood': 'glow:#fff0d0', 'bulb': 'glow:#ffe2b0', 'shade_in': 'glow:#ffb066,.35', 'white_l': 'coat:#e8e8e8', 'tag_y': 'coat:#e0b02a,.4,.3,k=3',
}
QUALITY = dict(albedo=68, nrm=72, mask=64)
BAKE = dict(ao=.22, cav=.022, edge=.009, bevel=.0045, spp=16, nspp=8, spacing=4.0)


def recentre(m):
    """Origin at the centre of the bounding box (= centre of the physics shape)."""
    from armkit.geo import T
    b = m.build(); P = b['P'].reshape(-1, 3) / m.unit; c = (P.min(0) + P.max(0)) / 2; m.items = [(p, T(*-c) @ M, s) for p, M, s in m.items]
    m.origin = c.astype(np.float32)                      # stamps stay in floor coordinates
    return m


def main():
    a = pipeline.args(); fs = market.MARKET + club.CLUB + lobby.LOBBY + roof.ROOF + pieces.PIECES
    if a.only:
        o = a.only.split(','); fs = [f for f in fs if f.__name__ in o]
    models = [recentre(f()) for f in fs]
    out = a.out or os.path.abspath(f'{HERE}/../../public/assets/props')
    def table(builds):
        defs = {}
        for m, b in zip(models, builds):
            if not m.defn:
                continue
            P = b['P'].reshape(-1, 3); h = (P.max(0) - P.min(0)) / 2; d = dict(m.defn)
            if d['shape'] == 'cylinder':
                r = max(h[0], h[2]); h = np.array([r, h[1], r])
            d['half'] = h; defs[m.type] = d
        return defs
    def extra(tmp, builds):
        pipeline.dump(f'{tmp}/props.json', table(builds)); return [f'{tmp}/props.json']
    builds, _ = pipeline.build('props', models, PRESETS, a, out, QUALITY, BAKE, extra=extra, table=table)
    if a.geo:
        for k, d in table(builds).items():
            print(f'{k:16s} {d["shape"]:9s} {np.round(d["half"], 3)} {d["mass"]} kg')


if __name__ == '__main__':
    main()
