# Antigravity Low-Quota Execution & Polish Protocol — F-16C Block 50 v4

Do NOT redesign, refactor, or rewrite the parametric architecture or `params.py`.
This package was architected and pre-flight audited in Gemini Web.

## Step 1: Execute Build, GLB Export & Proof Renders (1 Command)
Windows PowerShell:
  ./run_blender.ps1 -Samples 64

WSL / Linux / Colab:
  ./run_blender.sh USAF_BLOCK50 64

## Step 2: Inspect Gate Outputs
Check `output/`:
1. `glb_audit.json` -> confirm `"pass": true`, `"issues": []`, `Mat_Airframe_Upper` non-grey, `Mat_Glass_Canopy_Gold` = `BLEND`, zero `Studio_` nodes.
2. `qa_report.json` -> verify triangle count (target ~25k–45k) and Cycles OptiX backend.
3. Inspect the 7 proof PNGs (`Cam_Hero_Front34`, `Cam_Rear34`, `Cam_Side_Profile`, `Cam_Top_Planform`, `Cam_Front_Intake_Macro`, `Cam_Nozzle_Tail_Macro`, `Cam_Cockpit_Interior`).

## Step 3: Polish Rule (Quota Guard)
- If only exposure, camera framing, or a single material roughness/color tweak is needed, patch only `studio.py` or `materials.py` and re-render that single camera via `--cams Cam_Hero_Front34`.
- If any structural geometry, alignment, hinge axis, or clearance defect appears, STOP and send the failing PNG + `glb_audit.json` / traceback back to Gemini Web for a root-cause v2 module patch.
