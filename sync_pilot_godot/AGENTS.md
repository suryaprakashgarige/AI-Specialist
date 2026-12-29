# SYNC-PILOT Master Rules

Project: `SYNC-PILOT`, Godot `4.8` Forward+, RTX 4050 Laptop `6 GB`.
Units: metres, `1:1` real-world scale, `VEX = 1.0`. Flight model: JSBSim (don't modify).
World: `220.0 × 370.0 km` (`X -112800..+107200`, `Z -200000..+170000`), `Camera3D.far = 300000`.
Locked: `FrostspineWorld_v1/`, `valencroft_blender.py`, `Valencroft_Alps_150km_3D_map.html`.
Blender target (when exporting): `5.3.1` (zero PIL, stdlib PNG packing).
Target: `60 FPS` at `1080p`, VRAM under `5 GB`.

## Workflow Rules
- **One system per task:** lighting/sky/tonemap → terrain & runway materials → haze & distance → scale objects → model detail & VFX.
- **Commit before and after** every task on the working branch (never push unless requested).
- **Never claim it looks better** without exact same-camera before/after screenshots inspected via `read_file`.
- **Verification gate per task:** `test_5maps.gd` (`25/25`), `0` shader/script errors in live Vulkan log, steady-state FPS (no `save_png` hitch), and `RENDER_VIDEO_MEM_USED`.
