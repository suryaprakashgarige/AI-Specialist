#!/usr/bin/env bash
set -euo pipefail
BLENDER_BIN="${BLENDER_EXECUTABLE:-blender}"
VARIANT="${1:-USAF_BLOCK50}"
SAMPLES="${2:-96}"
"$BLENDER_BIN" --background --factory-startup --python-exit-code 1 \
  --python build_all.py -- --variant "$VARIANT" --samples "$SAMPLES" --qa --export-glb --render
