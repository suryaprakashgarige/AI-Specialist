# Antigravity Low-Quota Execution & Polish Protocol — Modern_Airport_v2

Do NOT rewrite `specs.json`, `params.py`, or the modular geometry builders.
All 9 sections + surroundings + Blender 5.2 `MULTIPLE_SCATTERING` sky/exposure + high-LOD GSE were architected and pre-flight verified in Gemini Web.

## Step 1: Execute Full v2 Build, QA, GLB Export & 4 Core Cycles Renders (1 Command)
```powershell
./run_blender.ps1 -Variant DAYLIGHT -Samples 64
```
*(Optional Golden Hour showcase: `./run_blender.ps1 -Variant GOLDEN_HOUR -Samples 64`)*
*(Render all 7 cameras: `./run_blender.ps1 -Variant DAYLIGHT -Samples 64 -AllCams`)*

## Step 2: Inspect Gate Outputs in `output/`
1. `output/qa_report.json` -> confirm `"pass": true`, `"empty_meshes": []`, `"non_manifold_solid_meshes": []`.
2. `output/glb_audit.json` -> confirm `"pass": true`, `"issues": []`, `"images" > 0`, zero `Studio_` node leaks.
3. Inspect the 4 core Cycles PNGs:
   - `Studio_Cam_Hero_Overview_DAYLIGHT.png` (confirm 6.4km rolling horizon skirt, no floating slab, rich blue sky)
   - `Studio_Cam_Terminal_Apron34_DAYLIGHT.png` (confirm balanced AgX exposure, zero concrete whiteout, tar joints, GSE fleet)
   - `Studio_Cam_Runway_Approach09_DAYLIGHT.png` (confirm feathered touchdown rubber skids, glowing signs, blast deflectors, windsock)
   - `Studio_Cam_JetBridge_Macro_DAYLIGHT.png` (confirm 14-step external steel staircase, bogie wheel rims/yellow bumpers, corrugated bellows, pushback tug)

## Step 3: Quota Guard
- Tweak only `studio.py` exposure/sun angle if desired (`--cams Studio_Cam_Terminal_Apron34`).
- Return any structural defect PNG + `qa_report.json` / `glb_audit.json` to Gemini Web for a v3 surgical patch.
