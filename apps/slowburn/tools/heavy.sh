#!/bin/bash
# Serialises heavy jobs on the shared 2-core machine. usage: tools/heavy.sh <blender|chrome|cpu> <command...>
# One job per lane at a time; waits its turn (up to 50 minutes).
lane="$1"; shift
mkdir -p /tmp/nh
n=5; [ "$lane" = blender ] && n=12
exec flock -w 3000 "/tmp/nh/$lane.lock" nice -n "$n" "$@"
