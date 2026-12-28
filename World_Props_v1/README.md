# SYNC-PILOT World Props Kit v1 (`World_Props_v1`)

Standalone deterministic Blender 5.3.1+ build pipeline generating 16 modular real-world-scale world props (+ separate hub-pivoted `Prop_Wind_Turbine_Rotor`) for Godot 4.8 Forward+ `MultiMeshInstance3D` instancing.

## Quick Start (Windows `C:\AI_Specialist\World_Props_v1\`)

1. Extract this archive into `C:\AI_Specialist\World_Props_v1\`.
2. Run headless Blender:
   ```cmd
   blender -b --python-exit-code 1 -P build_world_props.py
   ```
   Or double-click `run_build.bat`.
3. Optional Cycles CPU preview sheet (`output/preview.png`):
   ```cmd
   blender -b --python-exit-code 1 -P build_world_props.py -- --render-preview
   ```

## Generated Outputs
- `textures/world_props_atlas.png` — 512×512 sRGB 8×8 padded PBR albedo/emissive atlas (4 px mip-bleed clamp)
- `textures/world_props_normal.png` — 512×512 Non-Color OpenGL tangent-space RGB normal map (`ShaderNodeNormalMap`, zero `ShaderNodeBump`)
- `output/World_Props_v1.glb` — Uncompressed glTF 2.0 (`export_draco_mesh_compression_enable=False`, `export_yup=True`, `export_apply=True`), all 16 roots at `(0,0,0)` with `min_z = 0.0`
- `output/props_manifest.json` — Exact prop names, metric footprints `[W, D, H]`, pivot descriptions, triangle counts, and material list
- `output/World_Props_v1.blend` — Two scenes: `Export_Origin` (all props at origin) and `Preview_Grid` (linked 4×4 showcase)

## Budget & Safety Summary
- **Top-level props:** 16 (+ 1 hub-pivoted `Prop_Wind_Turbine_Rotor` mounted at Blender `(0, -3.55, 80.0)` / Godot `(0, 80.0, 3.55)`)
- **Total triangles:** ~13,070 tris (cap: `<= 18,000`; every prop within `300–2,000` tris)
- **Shared materials:** 8 (`Mat_Atlas_Matte`, `Mat_Atlas_Metal`, `Mat_Glass_Dark` [Alpha-only], `Lights_Highway_LEDs`, `Lights_Aviation_Red`, `Lights_House_Win`, `Lights_Apt_Win`, `Lights_Vehicle_Head`)
- **Coordinate note (`export_yup=True`):** Blender `(X, Y, Z)` maps to Godot `(X, Z, -Y)`. Blender `-Y` fronts map to Godot `+Z`; spin `Prop_Wind_Turbine_Rotor` around Godot's local **Z-axis**.
