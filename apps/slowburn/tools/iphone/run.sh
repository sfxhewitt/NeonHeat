#!/bin/bash
# Plays the built game in Safari on a simulated iPhone (macOS with Xcode only) and collects what happened.
# run.sh <dist> <out> <query> [seconds]
set -u
DIST=$1; OUT=$2; Q=$3; SECS=${4:-75}
NAME=$(echo "$Q" | tr -c 'a-z0-9\n' '_' | cut -c1-40)
D="$OUT/$NAME"; mkdir -p "$D"
HERE=$(cd "$(dirname "$0")" && pwd)
node "$HERE/serve.mjs" "$DIST" 4300 "$D/page.log" & SRV=$!
( while true; do
    echo "$(date +%H:%M:%S) $(ps -axo pid,rss,%cpu,comm | grep -E 'WebKit\.(GPU|WebContent)|WebContent|MTLCompiler' | grep -v grep | awk '{n=split($4,a,"/"); printf "%s[%s] %dMB %s%% | ", a[n], $1, $2/1024, $3}')"
    sleep 1
  done > "$D/memory.log" ) & MEM=$!
xcrun simctl openurl booted "http://localhost:4300/$Q"
for i in $(seq 1 6); do
  sleep $((SECS / 6))
  xcrun simctl io booted screenshot "$D/shot$i.png" >/dev/null 2>&1
  for p in $(pgrep -f 'com.apple.WebKit.GPU'); do footprint "$p" 2>/dev/null | head -40 > "$D/gpu_footprint$i.txt"; done
done
kill $SRV $MEM
xcrun simctl terminate booted com.apple.mobilesafari >/dev/null 2>&1
echo "== $Q"; cut -c1-420 "$D/page.log" | awk '/beat/ {n++; if (n % 4) next} {print}' | tail -45
echo "-- memory peaks"; tr '|' '\n' < "$D/memory.log" | grep -oE '[A-Za-z.]+\[[0-9]+\] [0-9]+MB' | sort -t' ' -k2 -n -r | awk '{split($1,a,"["); if ($2+0 > m[$1]) m[$1]=$2+0} END {for (k in m) print k, m[k] "MB"}'
