# Photoreal rules (override any skill that says otherwise)
- Engine: Godot 4.8 Forward+. Target 1920x1080, 16.7 ms median, VRAM under 5 GB.
- Frozen: JSBSim, flight model, controls, runway position and elevation.
- Pre-approved: Terrain3D, Blender MCP, USGS 3DEP elevation, NAIP imagery,
  Poly Haven and ambientCG (CC0) textures, models and HDRIs.
  Ask before anything else. Log every asset, URL and licence in ASSETS.md.
- Ground, vegetation and rock use real data or scanned textures.
  No flat colours, no noise-only textures.
- One stage per task. Plan first and wait for approval.
- After each stage: run the capture script, show before/after beside refs/,
  list what still looks fake. Never mark a shot "no defects" without that comparison.
- A stage that fails its acceptance test is redone, not patched over.
