"""Redraw every word and picture on the guns and props into armkit/lettering.npz. Run it where the fonts are installed."""
import os
import sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '..', 'props')]
from armkit import lettering, paint  # noqa: E402

lettering.STORE.clear()
import guns_hero, guns_foe, market, club, lobby, roof, pieces  # noqa: E402,E401

n = 0
for f in guns_hero.HERO + guns_foe.FOE + market.MARKET + club.CLUB + lobby.LOBBY + roof.ROOF + pieces.PIECES:
    for st in f().stamps:
        if st['kind'] == 'text':
            paint.text_mask(st['s'], st.get('font', 'anton'), spacing=st.get('sp', 0)); n += 1
print(f'{n} texts, {len(lettering.STORE)} drawings, {lettering.save() / 1024:.0f} KB')
