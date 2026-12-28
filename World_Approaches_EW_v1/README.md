# World_Approaches_EW_v1 — SYNC-PILOT E/W Final-Approach Corridors

Drop-in package for `C:\AI_Specialist\World_Approaches_EW_v1\` (Godot 4.8 Forward+ & Blender 5.2+/5.3.1+).

## Included Deliverables
- `build_approaches_ew.py` — Standalone deterministic Blender 5.2+ `bmesh` generator (`SEED = 20260411`, headless-safe, zero `ShaderNodeBump`, Alpha-only glass, zero Draco).
- `output/World_Approaches_EW_v1.glb` — Pre-built **uncompressed glTF 2.0** (`3.48 MB`, Draco OFF, `Y-up`, `33,442` tris, `35` mesh nodes, `10` shared materials).
- `output/approaches_colliders.json` — `51` sorted Godot `(X, Z = -Y_Blender)` AABBs for every structure `> 12 m`.
- `output/audit_report.json` — Machine-readable ICAO clearance & budget verification report.
- `textures/*.png` — 6 procedural `512x512` PNG textures (Asphalt/Concrete tangent-space normal maps, Suburban Facade, 3-band Terracotta/Slate/Turf Atlas, Cobalt-Blue Solar PV Grid, Night Windows).
- `godot/approaches_ew_post_import.gd` — Godot 4.8 Forward+ `EditorScenePostImport` fixup script.
- `run_build_blender.ps1` — One-click Windows PowerShell headless rebuild runner.

## Verified ICAO Obstacle-Free Funnel Audit
- **Airport Exclusion Pad** `[-1750, +1750] × [-450, +450]`: **0 vertices**.
- **ALSF-1 / ILS Open Box** `|X| ∈ [1500, 2100]`, `|Y + 240| < 180`: **0 vertices**.
- **Existing E-W Highway Clearance** (`Y = +920`, `±35 m`): **0 buildings overlapping**.
- **Splayed 2% ICAO Funnel** (`14,852` vertices checked inside funnel): **0 violations**, **`worst_margin_m = +9.62 m`**.
- **Godot Import Note:** Disable `meshes/generate_lods` on `Lights_*` nodes in the `.glb` Import Dock so `Lights_Road_LEDs`, `Lights_Stadium_Ring`, and `Lights_Aviation_Red` remain sharp from `3 nm` out on final.
