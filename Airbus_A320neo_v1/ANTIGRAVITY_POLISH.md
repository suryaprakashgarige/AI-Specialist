# Antigravity Low-Quota Execution Protocol — Airbus_A320neo_v1

Do NOT redesign, refactor, or rewrite `params.py` or the modular geometry builders.
This package was architected and pre-flight audited in Gemini Web.

## Step 1: Run Build, Uncompressed GLB Export & Proof Renders (1 Command)
Windows PowerShell:
  ./run_blender.ps1 -Samples 64

WSL / Linux:
  chmod +x run_blender.sh && ./run_blender.sh 64

(Add `-SkipRender` on PowerShell if you want `Airbus_A320neo_v1.glb` + JSON audits immediately.)

## Step 2: Verify Gate Outputs (`output/`)
1. `glb_audit.json` -> confirm `"pass": true`, `"issues": []`, `"required_movables_found": 28`, `"vr_screens_found": 6`, `"images": 12`.
2. `qa_report.json` -> confirm `total_triangles` inside `[65000, 95000]` and envelope `35.80 x 37.57 x 11.76 m`.
3. Inspect all 7 Cycles renders: `Cam_Hero_Front34.png`, `Cam_Rear34.png`, `Cam_Side_Profile.png`, `Cam_Top_Plan.png`, `Cam_Engine_Gear_Macro.png`, `Cam_Nose_Windshield_Macro.png`, and `Cam_VR_Cockpit.png`.

## Step 3: Quota Guard
- For exposure/camera/roughness tweaks, patch only `studio.py` or `materials.py` and re-render that single camera via `--cams Cam_VR_Cockpit`.
- For any geometry, alignment, or visual defect, STOP and return the failing PNG + `qa_report.json` / `glb_audit.json` to Gemini Web for a surgical `v2` patch.
