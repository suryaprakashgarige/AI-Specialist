# World_City_North_v1 — SYNC-PILOT Urban Corridor Package

Drop-in package for `C:\AI_Specialist\World_City_North_v1\` (Godot 4.8 Forward+ & Blender 5.2+/5.3.1+).

## Included Deliverables
- `build_city_north.py` — Standalone deterministic Blender 5.3.1+ Python script (`SEED = 20260410`, headless-safe via `bmesh`, zero `ShaderNodeBump`, Alpha-only glass, zero Draco).
- `output/World_City_North_v1.glb` — Pre-built **uncompressed glTF 2.0** (`2.53 MB`, Draco OFF, `Y-up`, `23,252` tris, `35` mesh nodes, `10` shared materials, `0` vertices with `Y_Blender < 450 m`).
- `output/city_north_colliders.json` — `68` sorted Godot `(X, Y_up, Z = -Y_Blender)` AABBs `[name, x_min, z_min, x_max, z_max, height]`.
- `output/audit_report.json` — Machine-readable build verification metrics.
- `textures/*.png` — 5 procedural `512x512` RGBA & OpenGL tangent-space Normal maps.
- `godot/city_north_post_import.gd` — Godot 4.8 Forward+ `EditorScenePostImport` script (disables shadow acne on ground slabs, sets `ALPHA_DEPTH_PRE_PASS` on glass & `ALPHA_SCISSOR` on lit windows).
- `run_build_blender.ps1` — One-click Windows PowerShell headless rebuild runner.

## Critical Coordinate & Clearance Notes
- Every vertex & collider is strictly clamped to **`Y_Blender >= 450.0 m`** (`Z_Godot <= -450.0 m`), leaving the airport pad `X ∈ [-1750, +1750], Y ∈ [-450, +450]` 100% empty.
- Interchange at `(0, 920)` uses an asymmetric Parclo/Trumpet geometry so East slip ramps stay `X <= 128 m` and clear the `X = +160 m, Z = 9.0 m` Metro Viaduct with zero vertical collision.
- In Godot's `.glb` Import Dock, set **`meshes/generate_lods = false`** on `Lights_*` nodes so `Lights_Aviation_Red` obstruction beacons do not decimate at 2.6+ km runway approach distance.
