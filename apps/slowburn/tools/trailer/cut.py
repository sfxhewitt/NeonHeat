#!/usr/bin/env python3
"""Cuts the trailer: joins the filmed slices, lays the titles over them, mixes the sound and encodes.
usage: cut.py <folder of film slices> <titles folder> <stems folder> <out.mp4>"""
import json, re, subprocess, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent
film, titles, stems, out = map(Path, sys.argv[1:5])
edit = json.loads((HERE / 'edit.json').read_text())
FPS, SR = 60, 48000
work = out.parent / 'work'
work.mkdir(parents=True, exist_ok=True)


def run(*a):
    subprocess.run([str(x) for x in a], check=True)


def count(p):
    return int(subprocess.check_output(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', str(p)]).split(b',')[0])


# ---- picture: for every shot, which file holds which frames
starts, n = {}, 0
inputs, graph, labels = [], [], []
for s in edit['shots']:
    starts[s['shot']] = n
    parts = sorted((int(re.search(r'-(\d+)\.mp4$', p.name).group(1)), p) for p in film.rglob(f"{s['shot']}-*.mp4"))
    at = s['in']
    for a, p in parts:
        b = a + count(p)
        if b <= at or a >= s['out']:
            continue
        assert a <= at, f"{s['shot']}: frames {at}..{a} are missing"
        end = min(b, s['out'])
        k = len(inputs)
        inputs.append(p)
        graph.append(f"[{k}:v]trim=start_frame={at - a}:end_frame={end - a},setpts=N/{FPS}/TB[p{k}]")
        labels.append(f'[p{k}]')
        at = end
    assert at == s['out'], f"{s['shot']}: ends at {at}, not {s['out']}"
    n += s['out'] - s['in']
seconds = n / FPS
print(f'{n} frames, {seconds:.2f} s', starts)
# Titles as one transparent film with a picture for every frame.
seq = work / 'titles'
seq.mkdir(exist_ok=True)
blank = work / 'blank.png'
run('ffmpeg', '-y', '-loglevel', 'error', '-f', 'lavfi', '-i', 'color=black@0:s=1920x1080,format=rgba', '-frames:v', 1, blank)
for f in range(n):
    link = seq / f'{f:05d}.png'
    link.unlink(missing_ok=True)
    src = titles / f'{f:05d}.png'
    link.symlink_to((src if src.exists() else blank).resolve())
k = len(inputs)
graph.append(''.join(labels) + f'concat=n={len(labels)}:v=1:a=0,format=gbrp[film]')
graph.append(f'[film][{k}:v]overlay=format=gbrp:shortest=1,fade=t=in:st=0:d=0.7,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[v]')


# ---- sound
def rd(name):
    b = (stems / f'{name}.wav').read_bytes()[44:]
    return np.frombuffer(b, np.float32).reshape(-1, 2).astype(np.float64)


def env(points, length):
    """Gain over time from (second, dB) points, straight lines in dB."""
    t = np.arange(length) / SR
    x, y = zip(*points)
    return (10 ** (np.interp(t, x, y) / 20))[:, None]


L = int(round(seconds * SR))
mix = np.zeros((L, 2))
t_still, t_end = starts['still'] / FPS, starts['end'] / FPS
snap = t_still + 267 / FPS
sfx, music, title = rd('sfx'), rd('music'), rd('title')


def lay(x, at, gain):
    a = int(round(at * SR))
    m = min(len(x), L - a)
    mix[a:a + m] += x[:m] * gain[:m]


t_row = starts['row'] / FPS
dive, land = t_row + 34 / FPS, t_row + 168 / FPS
quiet = -80
# The fights: guns in front, band right behind them. The dive: everything steps back, so that landing hits.
lay(sfx, 0, env([(0, -60), (0.4, 4), (4.2, 4), (t_row, -2.5), (dive, -2.5), (dive + 0.5, -5.5), (land - 0.08, -5.5), (land, -1.5), (land + 0.8, -2.5), (t_still + 0.25, -2.5), (t_still + 0.95, -13), (snap - 0.05, -13), (snap, -0.5), (t_end - 0.05, -1.5), (t_end + 0.3, 3), (seconds - 0.7, 3), (seconds, -40)], len(sfx)))
lay(music, 0, env([(0, 2), (4.4, 4), (t_row, 4.5), (dive, 4.5), (dive + 0.4, 3), (land - 0.05, 3), (land, 6), (land + 2, 5), (t_still - 0.02, 5), (t_still + 0.5, -16), (snap - 0.05, -16), (snap - 0.005, 6.5), (t_end - 0.01, 6.5), (t_end + 0.05, -8), (t_end + 0.9, quiet), (99, quiet)], len(music)))
# One heart, one pair of lungs, and nobody else in the building.
heart = rd('heart')
lay(heart, 0, env([(0, quiet), (t_still + 0.2, quiet), (t_still + 0.7, 1), (t_still + 1.8, -2), (snap - 0.04, -2), (snap, quiet), (99, quiet)], len(heart)))
lay(title, t_end, env([(0, 5), (3.6, 5), (seconds - t_end, -30)], len(title)))
# Glue: a gentle compressor on the sum, then a look-ahead limiter; loudness is set afterwards.
raw = work / 'mix.f32'
mix.astype(np.float32).tofile(raw)
chain = 'acompressor=threshold=-18dB:ratio=2:attack=12:release=160:makeup=1'
probe = subprocess.run(['ffmpeg', '-hide_banner', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', str(raw), '-af', chain + ',loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
m = json.loads(probe[probe.rindex('{'):])
gain = -14 - float(m['input_i'])
print('before mastering', m['input_i'], 'LUFS; gain', round(gain, 1), 'dB')
wav = work / 'mix.wav'
run('ffmpeg', '-y', '-loglevel', 'error', '-f', 'f32le', '-ar', SR, '-ac', 2, '-i', raw, '-af', f'{chain},volume={gain + 0.6}dB,alimiter=limit=0.80:attack=4:release=60:level=0,afade=t=out:st={seconds - 0.35}:d=0.35', '-c:a', 'pcm_s24le', wav)

cmd = ['ffmpeg', '-y', '-loglevel', 'error']
for p in inputs:
    cmd += ['-i', p]
cmd += ['-framerate', FPS, '-i', seq / '%05d.png', '-i', wav, '-filter_complex', ';'.join(graph), '-map', '[v]', '-map', f'{k + 1}:a', '-r', FPS, '-c:v', 'libx264', '-profile:v', 'high', '-level', '4.2', '-preset', 'slow', '-crf', '16', '-maxrate', '14M', '-bufsize', '24M', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-color_range', 'tv', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', '-t', f'{seconds:.4f}', out]
run(*cmd)
print(out, round(out.stat().st_size / 1e6, 1), 'MB')
