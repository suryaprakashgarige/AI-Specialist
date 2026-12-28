# World_GSE_Kit_v1 — SYNC-PILOT 8-Vehicle Airport GSE Fleet

Drop-in kit for `C:\AI_Specialist\World_GSE_Kit_v1\` (Godot 4.8 Forward+ & Blender 5.2+/5.3.1+).

## Included Deliverables
- `build_gse_kit.py` — Standalone deterministic Blender 5.3.1+ `bmesh` generator (`SEED = 20260413`, headless-safe, zero `ShaderNodeBump`, Alpha-only glass, zero Draco).
- `output/World_GSE_Kit_v1.glb` — Pre-built **uncompressed glTF 2.0** (`3.264 MB`, Draco OFF, `Y-up`, `25,952` tris across all 8 vehicles, `8` shared materials, `min_z = 0.0000 m`).
- `output/gse_manifest.json` — Exact `[L, W, H]` m dimensions, bboxes, triangle counts, and child `Wheel_*` node names for all 8 vehicles.
- `output/audit_report.json` — Machine-readable verification metrics.
- `textures/*.png` — 6 procedural `512x512` PNGs (4×4 GSE Livery Atlas, Panel Normal, Brushed Metal Albedo/Normal, Tire Tread Albedo/Normal).
- `godot/gse_kit_post_import.gd` — Godot 4.8 Forward+ `EditorScenePostImport` fixup script.
- `godot/gse_vehicle_animator.gd` — Ready-to-attach Godot 4.8 wheel-spin script (`rotate_x` around local axle origins).
- `docs/gse_fleet_sheet.png` — Verified 3/4 isometric fleet inspection sheet.
- `run_build_blender.ps1` — One-click Windows headless Blender rebuild runner.

## Spawn & Animation Convention
- Every vehicle is a separate top-level root node centered at `(0, 0, 0)`, resting flush at `Y_up = 0.0000 m` (`Z_Blender = 0.0`), facing **`+Z` in Godot (`-Y` in Blender)**.
- All 46 circular wheels (`segs = 20` large / `16` cart) are child nodes (`Wheel_*`) centered at their local axle origin for wobble-free `rotate_x()` rolling animation.
- All 8 vehicles share 4 dedicated emissive light materials (`Lights_Vehicle_Head`, `Lights_Vehicle_Tail`, `Lights_Amber_Beacon`, `Lights_Red_Strobe`) for fleet-wide day/night & strobe pulse control.
