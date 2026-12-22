#!/bin/bash
# Serialises heavy jobs on the shared 2-core, 8 GB machine. usage: tools/heavy.sh <bake|chrome|blender|cpu> <command...>
# One job per lane at a time; waits its turn (up to 50 minutes). The kernel shares the CPU per session (autogroup), so the
# lane sets its session's weight: light bakes first, captures next, everything else behind.
lane="$1"; shift
mkdir -p /tmp/nh
case "$lane" in bake) n=-15 ;; chrome) n=-8 ;; cpu) n=5 ;; *) n=10 ;; esac
exec setsid -w flock -w 3000 "/tmp/nh/$lane.lock" bash -c "echo $n > /proc/self/autogroup 2>/dev/null; exec \"\$@\"" _ "$@"
