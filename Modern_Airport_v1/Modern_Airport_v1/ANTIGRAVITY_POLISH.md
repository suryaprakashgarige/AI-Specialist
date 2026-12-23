# Antigravity Low-Quota Execution & Polish Protocol

Do NOT redesign, refactor, or rewrite `specs.json`, `params.py`, or the modular geometry architecture.
This package was architected and pre-flight verified (60/60 analytical gates + AST/API lint) in Gemini Web.

## Step 1: Execute Full 8-Section Build, GLB Export & Proof Renders (1 Command)
From inside the extracted `Modern_Airport_v1` folder:
```powershell
./run_blender.ps1 -Variant DAYLIGHT -Samples 64
```
*(For Golden Hour dramatic lighting: `./run_blender.ps1 -Variant GOLDEN_HOUR -Samples 64`)*

## Step 2: Inspect Gate Outputs in `output/`
1. `output/glb_audit.json` -> confirm `"pass": true`, `"issues": []`, `"images" > 0`, and zero `Studio_` node leaks.
2. `output/Modern_Airport_v1_DAYLIGHT.blend` -> open in Blender 5.2+ to inspect all 9 collections (`01_Site_Layout` through `09_Studio_Cameras`).
3. Inspect the 7 Cycles proof PNGs (`Studio_Cam_Hero_Overview_*.png`, `Studio_Cam_Runway_Approach09_*.png`, `Studio_Cam_Terminal_Apron34_*.png`, `Studio_Cam_JetBridge_Macro_*.png`, `Studio_Cam_ATC_Tower_Hero_*.png`, `Studio_Cam_Hangar_Cargo_*.png`, `Studio_Cam_Landside_Viaduct_*.png`).

## Step 3: Polish Rule (Quota Guard)
- If only sky sun angle, exposure, camera framing, or a single material roughness/color tweak is needed, patch only `studio.py` or `materials.py` and re-render that single camera via:
  ```powershell
  blender --background --factory-startup --python-exit-code 1 --python build_all.py -- --samples 64 --render --cams Studio_Cam_Terminal_Apron34
  ```
- If any structural geometry, alignment, or clearance defect appears, STOP and send the failing PNG + `glb_audit.json` / traceback back to Gemini Web for a root-cause v2 patch.
