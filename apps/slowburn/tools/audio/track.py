"""python3 track.py lantern [-b]: build one track, print its report, draw it, write wavs to the scratch folder."""
import importlib
import sys
import time

from mix import OUT, STEMS, picture, report, wav


def make(name):
    return importlib.import_module('tracks.' + name).build()


if __name__ == '__main__':
    for nm in sys.argv[1:]:
        if nm.startswith('-'):
            continue
        t0 = time.time()
        tr = make(nm)
        t1 = time.time()
        tr.balance()
        report(tr, '-b' in sys.argv)
        picture(tr, f'{OUT}/{nm}.png')
        wav(f'{OUT}/{nm}.wav', tr.full)
        for k in STEMS:
            wav(f'{OUT}/{nm}.{k}.wav', tr.stems[k])
        print(f'   clips {t1 - t0:.1f} s, mix {time.time() - t1:.1f} s')
