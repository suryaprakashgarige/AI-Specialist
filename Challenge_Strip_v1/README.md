# Challenge_Strip_v1 — SYNC-PILOT Airport #3 (Coastal-Cliff & Mountain-Valley Strip)

Drop-in package for `C:\AI_Specialist\Challenge_Strip_v1\` (Godot 4.8 Forward+ & Blender 5.2+/5.3.1+).

## Included Deliverables
- `build_challenge_strip.py` — Standalone deterministic Blender 5.2+ `bmesh` script (`SEED = 20260414`, headless-safe, zero `ShaderNodeBump`, Alpha-only glass, zero Draco).
- `specs.json` — Authoritative runway coordinates, `Z_top = +0.105 m` plateau datum, `-48.0 m` ocean datum, DA40NG spawn poses, PAPI, lighthouse, and harbor coordinates.
- `output/Challenge_Strip_v1.glb` — Pre-built **uncompressed glTF 2.0** (`5.605 MB`, Draco OFF, `Y-up`, `20,859` tris, `11` mesh nodes, `10` shared materials).
- `output/challenge_strip_colliders.json` — `18` Godot `(X, Z = -Y_Blender)` colliders covering buildings, hangars, ATC tower, lighthouse, fishing harbor, cliff wall, sea stacks, and valley flanks.
- `textures/*.png` — 8 procedural `512×1024 px` PNGs (Runway ICAO 09/27 markings & normal, Cliff strata normal, Concrete apron albedo/normal, 2×4 Structures atlas, Ocean wave normal, Signal emissives).
- `godot/ocean_coastal_forward_plus.gdshader` — Ready-to-drop Godot 4.8 Forward+ animated coastal ocean shader for `Mat_Water_Ocean`.
- `godot/challenge_strip_post_import.gd` — Godot 4.8 Forward+ `EditorScenePostImport` fixup script.
- `docs/challenge_strip_audit.png` — Top-down contour + longitudinal cliff/valley clearance plot.
- `run_build_blender.ps1` — One-click Windows headless Blender rebuild runner.

## Verified Self-Audit
- **Runway 09/27 Elevation:** strictly flat at **`Z = +0.105 m`** (`max error = 0.000000 m`).
- **Ocean Plane (`Water_Ocean_Coastal`):** `24 km × 24 km` strictly flat at **`Z = -48.0 m`** (`max error = 0.000000 m`).
- **Approach & Climb-Out Funnels:** `0` violations on Rwy 09 West (`worst_margin = +0.323 m`) and `0` violations on Rwy 27 East (`worst_margin = +1.500 m`).
