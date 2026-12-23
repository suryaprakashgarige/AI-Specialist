# Antigravity Low-Quota Execution Protocol — DA40NG_Trainer_v2 (Photoreal)

Do NOT redesign or rewrite `params.py` or the modular geometry builders.
All 7 v1 visual defects (black packed textures, tire-through-wheel-pant clipping, cockpit hull bleed-through, cube stick, blocky throttle/glare shield, jagged wing fillets, and cropped proof cameras) were fixed and pre-flight audited in Gemini Web.

## Step 1: Run Build, GLB Export & Proof Renders (1 Command)
Windows PowerShell:
  ./run_blender.ps1 -Samples 64

WSL / Linux:
  chmod +x run_blender.sh && ./run_blender.sh 64

## Step 2: Verify Outputs (`output/`)
1. `glb_audit.json` -> confirm `"pass": true`, `"issues": []`, `"required_movables_found": 14`.
2. `qa_report.json` -> confirm triangle count (~65k-85k tris) and envelope `11.94 x 8.06 x 1.97 m`.
3. Inspect `Cam_Hero_Front34.png`, `Cam_Nose_Macro.png`, `Cam_Gear_Wingtip.png`, and `Cam_VR_Cockpit.png` to confirm pearl-white + cobalt livery, crisp PFD/MFD screens, cleared wheel pants, and sculpted VR cockpit.
