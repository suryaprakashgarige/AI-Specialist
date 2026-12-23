# Antigravity Low-Quota Execution & Polish Protocol

Do NOT redesign, refactor, or rewrite `params.py` or the modular builders.
This package was architected and pre-flight audited in Gemini Web.

## Step 1: Execute Build, GLB Export & Proof Renders (1 Command)
Windows PowerShell:
  ./run_blender.ps1 -Samples 64

WSL / Linux:
  chmod +x run_blender.sh && ./run_blender.sh 64

(Add `-Draco` only if your Three.js app loads `DRACOLoader`.)

## Step 2: Inspect Gate Outputs (`output/`)
1. `glb_audit.json` -> confirm `"pass": true`, `"issues": []`, `"required_movables_found": 14`.
2. `qa_report.json` -> confirm `total_triangles` is within `[60000, 95000]` and envelope matches `11.94 x 8.06 x 1.97 m`.
3. Inspect proof PNGs: `Cam_Hero_Front34.png`, `Cam_Side_Profile.png`, `Cam_Nose_Macro.png`, `Cam_Gear_Wingtip.png`, and `Cam_VR_Cockpit.png`.

## Step 3: Quota Guard
- If only lighting exposure, camera framing, or a single material roughness/color tweak is needed, edit only `studio.py` or `materials.py` and re-render that camera via `--cams Cam_VR_Cockpit`.
- If any geometry, hinge alignment, or cockpit fitment defect appears, STOP and return the failing PNG + `glb_audit.json` / `qa_report.json` to Gemini Web for a surgical module patch.
