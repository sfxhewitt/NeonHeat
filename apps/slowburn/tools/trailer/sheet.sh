#!/bin/bash
# Quick look at a shot: every 6th frame, small and cheap, as one contact sheet. usage: sheet.sh shot [every] [cols]
cd "$(dirname "$0")/../.."
n=$1; e=${2:-8}; c=${3:-6}
rm -rf /tmp/film/$n; node tools/trailer/film.mjs $n --size ${SIZE:-512x288} --tier ${TIER:-low} --every $e --out /tmp/film/$n || exit 1
f=$(ls /tmp/film/$n/*.mp4 | head -1)
ffmpeg -y -loglevel error -i $f -vf "drawtext=text='%{eif\:n*$e\:d}':x=6:y=6:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.6,tile=${c}x$(( ( $(ffprobe -v error -count_frames -select_streams v -show_entries stream=nb_read_frames -of csv=p=0 $f) + c - 1 ) / c )):padding=2" -frames:v 1 -q:v 3 /tmp/film/$n.jpg
