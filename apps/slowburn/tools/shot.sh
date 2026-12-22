#!/bin/bash
# Queued headless capture: see tools/shot.mjs. Needs the shared dev server on :5199 (already running).
cd "$(dirname "$0")/.." && exec tools/heavy.sh chrome node tools/shot.mjs "$@"
