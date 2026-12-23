#!/usr/bin/env bash
# Builds and runs the animation parity test: the browser game's animator against the C++ port, pose by pose.
#   run.sh            generate, build with sanitisers, compare; build optimised, compare again and time it
# TSX points at any tsx (default: the one on the path, then the main checkout's).
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
core="$here/../../Source/SlowburnCore"
app="$here/../../../apps/slowburn"
out="$here/build"
mkdir -p "$out"

tsx="${TSX:-$(command -v tsx || echo "$here/../../../../neonheat/node_modules/.bin/tsx")}"
"$tsx" "$here/generate.ts" "$out/reference.bin"

sources=("$here/parity.cpp" "$core"/Private/Json.cpp "$core"/Private/SlowburnCoreModule.cpp "$core"/Private/anim/*.cpp)
flags=(-std=c++17 -fno-exceptions -fno-rtti -Wall -Wextra -Wshadow -Wconversion -Werror -I"$core/Public" -I"$core/Private")
cxx="${CXX:-g++}"

echo; echo "== sanitisers"
"$cxx" "${flags[@]}" -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all "${sources[@]}" -o "$out/parity-checked"
"$out/parity-checked" "$out/reference.bin" "$app" | tail -6

echo; echo "== optimised"
"$cxx" "${flags[@]}" -O2 "${sources[@]}" -o "$out/parity"
"$out/parity" "$out/reference.bin" "$app"

echo; echo "== speed"
"$out/parity" "$out/reference.bin" "$app" --bench
