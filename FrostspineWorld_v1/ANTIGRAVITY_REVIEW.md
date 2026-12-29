# ANTIGRAVITY REVIEW HANDOFF — FrostspineWorld_v1

> **Status:** `UNREVIEWED DRAFT` — Code-verified (`verify_build.py` + `audit_pass1.py`), not yet rendered in Blender 5.2+.

## 1. Build, QA, and GLB Export (Headless Blender 5.2+)

Run from the extracted `FrostspineWorld_v1/` directory:

```bash
# 1. Pre-flight Python checks
python3 scripts/verify_build.py
python3 audit_pass1.py

# 2. Build Cycles .blend + Mesh QA + Unity 6 GLB (uncompressed for glTFast)
blender --background --python build_all.py -- --qa --export-glb --compression none

# Optional Game-LOD build (256x256 terrain + 1800 trees for lighter Unity scenes)
blender --background --python build_all.py -- --qa --export-glb --compression none --terrain-step 2 --tree-count 1800
```

## 2. Render Multi-Angle Review Sheet & Landmark Close-Ups

```bash
# Render orthographic + 3/4 turnaround review sheet
blender --background output/asset.blend --python scripts/review_render.py -- --out output/review_sheet.png

# Render hero 3/4 Cycles shot (96 samples, AgX, OpenImageDenoise)
blender --background --python build_all.py -- --render-hero --samples 96
```

## 3. Visual Inspection Checklist (6-Stage Gates)

Compare `output/review_sheet.png` and `output/hero_front34.png` against `refs/top_map.png`:

1. **Terrain & Biome Parity**: Verify `colormap_2048.jpg` aligns pixel-for-pixel with Frostspine Range peaks, Salt Lake (NE), Ember Desert (SE), Elderwood (center-south), and Fjords (NW).
2. **Ground Contact & Plinth**: Confirm `qa_report.json` reports `Z_min == 0.000` (±5 mm) and solid basalt plinth walls around all 4 sides with no ocean Z-fighting on outer edges.
3. **Hero Landmarks (inspect individual cameras `Cam_GreatBridge`, `Cam_FloatingIsles`, `Cam_SkyTemple`, `Cam_Lighthouse`, `Cam_PortAurora`)**:
   - **Great Bridge**: Twin art-deco towers seated on concrete caissons, parabolic main cables + vertical suspenders connected cleanly to deck, zero floating piers.
   - **Floating Isles (3)**: Craggy rock undersides + cyan levitation crystals + waterfalls plunging cleanly without clipping terrain below.
   - **Sky Temple**: Stepped crepidoma seated into alpine ridge (zero floating corner), fluted columns, pediment roof, glowing braziers.
   - **Lighthouse**: Basalt sea stack emerging from ocean, banded red/white tower, Fresnel lantern glow & light cone, keeper's cottage.
   - **Airfields (5)**: Graded embankments seated into terrain slopes, visible piano keys, centerline dashes, hangars, ATC tower, parked A320/DA40.
4. **GLB / Unity 6 Verification**: Open `output/glb_audit.json` and confirm `status == "PASS"`, zero missing textures, and zero `KHR_draco_mesh_compression` when exporting for Unity 6 glTFast.
