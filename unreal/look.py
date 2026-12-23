"""Builds Lantern Row in Unreal and photographs it, without the game's code: no C++ compiler needed, nothing on screen.

  python look.py            unpack, build every asset and the map, take pictures
  python look.py shots      only the pictures
  python look.py unpack content:meshes,map shots:03,05,dive
  python look.py film:0-211            the recorded dive, frame by frame, into Shots/film

Everything it does is written to Saved/Look/look.log. It starts Unreal once per step, waits for it, and leaves nothing running.
"""
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
UE = Path(os.environ.get('SB_UE', r'C:\Program Files\Epic Games\UE_5.6')) / 'Engine/Binaries/Win64'
LOGS = ROOT / 'Saved/Look'
LOGS.mkdir(parents=True, exist_ok=True)
PROJECT = ROOT / 'Look.uproject'


def say(*a):
    line = time.strftime('%H:%M:%S ') + ' '.join(str(x) for x in a)
    print(line, flush=True)
    with open(LOGS / 'look.log', 'a', encoding='utf-8') as f:
        f.write(line + '\n')


def unpack():
    if (ROOT / 'Source.zip').exists():
        with zipfile.ZipFile(ROOT / 'Source.zip') as z:
            z.extractall(ROOT)
    parts = sorted(ROOT.glob('Import.zip.*'))
    if parts and not (ROOT / 'Import/Level').exists():
        whole = LOGS / 'Import.zip'
        with open(whole, 'wb') as out:
            for p in parts:
                out.write(p.read_bytes())
        with zipfile.ZipFile(whole) as z:
            z.extractall(ROOT)
        whole.unlink()
    say('unpacked')


def run(name, exe, args, minutes, env=None):
    t = time.time()
    with open(LOGS / f'{name}.log', 'wb') as log:
        p = subprocess.Popen([str(UE / exe), str(PROJECT), *args], stdout=log, stderr=subprocess.STDOUT, env={**os.environ, **(env or {})}, creationflags=getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0))
        try:
            code = p.wait(minutes * 60)
        except subprocess.TimeoutExpired:
            p.kill()
            code = 'too slow, stopped'
    say(name, 'ended with', code, f'after {(time.time() - t) / 60:.1f} minutes')


def content(only=''):
    # One step at a time, each in its own process: if one falls over the others still get their turn.
    for step in only.split(',') if only else ('textures', 'materials', 'meshes', 'people', 'sounds', 'map'):
        run(f'content_{step}', 'UnrealEditor-Cmd.exe', ['-run=pythonscript', f'-script={(ROOT / "Scripts/build_content.py").as_posix()}', '-unattended', '-nosplash', '-nop4', '-stdout', '-FullStdOutLogOutput'], 40, {'SB_STEPS': step})


def shots(views='', film=''):
    env = {'SB_VIEWS': views} if views else {}
    if film:
        env['SB_FILM'] = film
    run('film' if film else 'shots', 'UnrealEditor-Cmd.exe', ['/Game/Maps/LanternRow', f'-ExecutePythonScript={(ROOT / "Scripts/shots.py").as_posix()}', '-RenderOffscreen', '-ResX=2560', '-ResY=1440', '-unattended', '-nosplash', '-nop4', '-nosound', '-stdout', '-FullStdOutLogOutput'], 60 if film else 30, env)


def probe(_=''):
    run('probe', 'UnrealEditor-Cmd.exe', ['-run=pythonscript', f'-script={(ROOT / "Scripts/probe.py").as_posix()}', '-unattended', '-nosplash', '-nop4', '-stdout', '-FullStdOutLogOutput'], 10)


def trailer(shots=''):
    # The browser game's trailer, drawn by this PC's graphics card: one node script, one windowless browser, then done.
    parts = sorted(ROOT.glob('Kit.zip.*'))
    kit = ROOT / 'kit'
    if parts and not (kit / 'dist').exists():
        whole = LOGS / 'Kit.zip'
        whole.write_bytes(b''.join(p.read_bytes() for p in parts))
        with zipfile.ZipFile(whole) as z:
            z.extractall(ROOT)
        whole.unlink()
    t = time.time()
    with open(LOGS / 'trailer.log', 'wb') as log:
        try:
            code = subprocess.run(['node', str(kit / 'film.mjs'), *([shots] if shots else [])], cwd=kit, stdout=log, stderr=subprocess.STDOUT, timeout=5400).returncode
        except subprocess.TimeoutExpired:
            code = 'too slow, stopped'
    say('trailer ended with', code, f'after {(time.time() - t) / 60:.1f} minutes')


def build(steps='compile'):
    # The real game, through build.ps1: compile, test, package.
    t = time.time()
    with open(LOGS / 'build.log', 'wb') as log:
        code = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ROOT / 'build.ps1'), '-Steps', f'check,{steps}', '-Now'], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, timeout=7200).returncode
    say(f'build {steps} ended with', code, f'after {(time.time() - t) / 60:.1f} minutes')
    return code


def exe(_=''):
    # The finished game, exactly as it will be double-clicked, playing itself with nothing on screen.
    t = time.time()
    game = ROOT / 'Build/Windows/Slowburn.exe'
    with open(LOGS / 'exe.log', 'wb') as log:
        try:
            code = subprocess.run([str(game), '-SbShots', '-RenderOffscreen', '-ResX=2560', '-ResY=1440', '-ForceRes', '-unattended', '-nosound', '-stdout', '-FullStdOutLogOutput'], cwd=game.parent, stdout=log, stderr=subprocess.STDOUT, timeout=600).returncode
        except subprocess.TimeoutExpired:
            code = 'too slow, stopped'
    say('exe ended with', code, f'after {(time.time() - t) / 60:.1f} minutes')


def shortcut(_=''):
    # One icon on the desktop that starts the finished game.
    game = ROOT / 'Build/Windows/Slowburn.exe'
    ps = f"$d=[Environment]::GetFolderPath('Desktop'); $l=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'SLOWBURN Unreal.lnk')); $l.TargetPath='{game}'; $l.WorkingDirectory='{game.parent}'; $l.Description='NEON HEAT: SLOWBURN, the Unreal version'; $l.Save(); $d"
    r = subprocess.run(['powershell', '-NoProfile', '-Command', ps], capture_output=True, text=True)
    say('shortcut', r.returncode, r.stdout.strip(), r.stderr.strip()[:200])


def film(frames='0-211'):
    shots(film=frames)


if __name__ == '__main__':
    todo = sys.argv[1:] or ['unpack', 'content', 'shots']
    say('begin', *todo)
    for s in todo:
        name, _, rest = s.partition(':')
        code = {'unpack': unpack, 'content': content, 'shots': shots, 'film': film, 'probe': probe, 'trailer': trailer, 'build': build, 'exe': exe, 'shortcut': shortcut}[name](*([rest] if rest else []))
        if name == 'build' and code:
            say('stopped there: the build needs fixing first')
            break
    say('finished; pictures:', len(list((ROOT / 'Shots').rglob('*.png'))) if (ROOT / 'Shots').exists() else 0)
