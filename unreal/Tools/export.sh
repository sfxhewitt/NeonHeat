#!/usr/bin/env bash
# Everything Unreal imports, made fresh from the browser game. Needs node, python3 (numpy, pillow) and ffmpeg.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); root=$(cd "$here/../.." && pwd); app="$root/apps/slowburn"; dump=$(mktemp -d)
node "$here/dump.mjs" "$app/public/assets" "$dump" levels/lantern/level characters/runner characters/scrapper weapons/weapons props/props
python3 "$here/export.py" "$app" "$dump" "$root/unreal" lantern
rm -rf "$dump"
# The solid parts again, with real curves: Nanite can take it, a phone could not. Needs Blender's Python module (bpy).
if python3 -c 'import bpy' 2>/dev/null; then python3 "$here/dense.py" "$app" "$root/unreal" lantern | tail -1; fi
