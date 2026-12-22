#!/bin/bash
# Plays the built game in Safari on a simulated iPhone (macOS with Xcode only) and collects what happened.
# run.sh <dist> <out> <query> [seconds]
set -u
DIST=$1; OUT=$2; Q=$3; SECS=${4:-75}
NAME=run$(echo "$Q" | tr -c 'a-z0-9\n' '_' | cut -c1-40)
D="$OUT/$NAME"; mkdir -p "$D"
HERE=$(cd "$(dirname "$0")" && pwd)
node "$HERE/serve.mjs" "$DIST" 4300 "$D/page.log" & SRV=$!
( while true; do
    echo "$(date +%H:%M:%S) $(top -l 1 -o mem -n 9 -stats pid,command,mem 2>/dev/null | tail -9 | awk '{m=$NF; $NF=""; printf "%s%s | ", $0, m}') $(top -l 1 -n 0 | grep PhysMem)"
  done > "$D/memory.log" ) & MEM=$!
xcrun simctl openurl booted "http://localhost:4300/$Q"
for i in $(seq 1 6); do
  sleep $((SECS / 6))
  xcrun simctl io booted screenshot "$D/shot$i.png" >/dev/null 2>&1
  for p in $(pgrep -f 'com.apple.WebKit'); do footprint "$p" 2>/dev/null | head -16; done > "$D/footprint$i.txt"
done
kill $SRV $MEM
xcrun simctl terminate booted com.apple.mobilesafari >/dev/null 2>&1
echo "== $Q"; cut -c1-420 "$D/page.log" | awk '/beat/ {n++; if (n % 4) next} {print}' | head -150
echo "-- memory"; awk 'NR % 3 == 1' "$D/memory.log" | cut -c1-330 | head -40
