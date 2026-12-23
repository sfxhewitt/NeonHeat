#!/usr/bin/env bash
# Builds and runs the animation parity test: the browser game's animator against the C++ port, pose by pose. Four passes:
#   1. sanitisers, against the original with Math.hypot as a plain square root (what the port computes)
#   2. optimised, the same: every bone of every scene should agree to the last bit
#   3. optimised, against the original untouched. V8's hypot differs in the last of 53 bits now and then, and a coat that
#      folds against the legs makes centimetres of that in the end; so here coat bones are reported, not judged.
#   4. fast maths, as Unreal compiles modules by default
# then the time update() takes. TSX points at any tsx (default: the one on the path, then the main checkout's).
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
core="$here/../../Source/SlowburnCore"
app="$here/../../../apps/slowburn"
out="$here/build"
mkdir -p "$out"

tsx="${TSX:-$(command -v tsx || echo "$here/../../../../neonheat/node_modules/.bin/tsx")}"
"$tsx" "$here/generate.ts" "$out/original.bin"
"$tsx" "$here/generate.ts" "$out/reference.bin" --plain-roots

sources=("$here/parity.cpp" "$core"/Private/Json.cpp "$core"/Private/SlowburnCoreModule.cpp "$core"/Private/anim/*.cpp)
flags=(-std=c++17 -fno-exceptions -fno-rtti -Wall -Wextra -Wshadow -Wconversion -Werror -I"$core/Public" -I"$core/Private")
cxx="${CXX:-g++}"

echo; echo "== sanitisers"
"$cxx" "${flags[@]}" -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all "${sources[@]}" -o "$out/parity-checked"
"$out/parity-checked" "$out/reference.bin" "$app" | tail -7

echo; echo "== optimised"
"$cxx" "${flags[@]}" -O2 "${sources[@]}" -o "$out/parity"
"$out/parity" "$out/reference.bin" "$app"

echo; echo "== against the untouched original"
"$out/parity" "$out/original.bin" "$app" --core | tail -7

echo; echo "== fast maths, C++20"
"$cxx" "${flags[@]}" -std=c++20 -O2 -ffast-math "${sources[@]}" -o "$out/parity-fast"
"$out/parity-fast" "$out/reference.bin" "$app" --core | tail -7

echo; echo "== speed"
"$out/parity" "$out/reference.bin" "$app" --bench
