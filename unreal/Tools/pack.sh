#!/bin/bash
# Packs the project (without the big model files) for the PC. usage: pack.sh <out folder>
cd "$(dirname "$0")/.." && rm -f "$1/Source.zip" && zip -qr "$1/Source.zip" CLAUDE.md README.md Config Content/Data Content/Slate Look.uproject Slowburn.uproject Scripts Source Import/dive.json -x '*__pycache__*' && cp look.py "$1/" && ls -la "$1"
