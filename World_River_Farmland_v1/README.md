# World_River_Farmland_v1 — SYNC-PILOT South Countryside, River & Bridges

Drop-in package for `C:\AI_Specialist\World_River_Farmland_v1\` (Godot 4.8 Forward+ & Blender 5.2+/5.3.1+).

## Included Deliverables
- `build_river_farmland.py` — Standalone deterministic Blender 5.2+ `bmesh` script (`SEED = 20260412`, headless-safe, zero `ShaderNodeBump`, zero Draco).
- `output/World_River_Farmland_v1.glb` — Pre-built **uncompressed glTF 2.0** (`2.478 MB`, Draco OFF, `Y-up`, `11,854` tris, `9` mesh nodes, `6` shared materials).
- `output/water_metadata.json` — Full `209`-point Godot `(X, Y_up, Z = -Y_Blender)` river spline (width, arc length, tangent, normal), 3 curved irrigation ponds, and 3 bridge spans.
- `output/audit_report.json` — Machine-readable clearance & budget verification report.
- `textures/*.png` — 5 procedural `512x512` PNGs (Furrow Normal, Riverbank Albedo + Normal, Water Ripple Normal, Bridge Concrete Normal).
- `godot/river_water_forward_plus.gdshader` — Drop-in Godot 4.8 Forward+ dual-flow Fresnel water shader for `Mat_Water_River`.
- `godot/river_farmland_post_import.gd` — Godot 4.8 Forward+ `EditorScenePostImport` fixup script (enables `vertex_color_use_as_albedo`, disables ground decal shadow acne).
- `run_build_blender.ps1` — One-click Windows headless Blender rebuild runner.

## Verified Clearances
- **Airport Pad** `[-1750, +1750] × [-450, +450]`: **0 vertices**.
- **River Clearance across `|X| < 2000`:** `max Y = -1235.81 m` (`< -900 m`, `> 785 m` clear of `Y = -450` fence).
- **West Cable-Stayed Bridge (`X = -3200`, `48 m` pylons):** `min |Y + 240| = 1554.68 m` (`> 1000 m`, strictly clear of ICAO funnel).
- **Farmland Patchwork:** `51` irregular rotated-furrow crop parcels + `3` curved irrigation ponds (`Water_Pond_01..03`), zero overlap with river, ponds, bridges, or `World_Approaches_EW_v1` landmarks.
