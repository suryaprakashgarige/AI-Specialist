#!/usr/bin/env bash
set -euo pipefail
BLENDER_BIN="${BLENDER_EXECUTABLE:-blender}"
SAMPLES="${1:-64}"
"$BLENDER_BIN" --background --factory-startup --python-exit-code 1 \
  --python build_all.py -- --samples "$SAMPLES" --qa --export-glb --render
