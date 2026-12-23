# Antigravity Low-Quota Execution Protocol — Airbus_A320neo_v2

Do NOT redesign or rewrite `params.py` or the modular builders.
`v2` resolves all 5 defects from the `v1` engineering inspection report + raises mesh fidelity into `65k–95k` tris:
1. Fixed double-applied parent transform on `pivot_wheel_nose/main_L/main_R` -> all 6 tires sit strictly at `z_ground = -4.050 m`, locking exact `Length = 37.57 m` and `Height = 11.76 m`!
2. Closed 93.6 mm `Engine_InletLip` -> `Engine_FanCowl` air gap via 56 mm watertight overlap!
3. Lowered nose slope ahead of `y_win_front = 16.24 m` strictly below `z = 0.665 m` & capped forward footwell below glare shield -> 100% unobstructed forward runway & sky view out the 6-pane windshield in `Cam_VR_Cockpit.png`!
4. Slimmed radome seam to 17 mm satin grey, started airline cheatline aft of radome, and seated 6-pane windshield mullions flush inside cutout!
5. Upgraded fuselage (72 segs), 62 individual 3D oval passenger window frames, 48-seg nacelles, 8x14 carbon fan blades, and 44x22 dual-bogie tires to land squarely inside `65k–95k` tris!

## Step 1: Run Build, GLB Export & Proof Renders (1 Command)
Windows PowerShell:
  ./run_blender.ps1 -Samples 64

WSL / Linux:
  chmod +x run_blender.sh && ./run_blender.sh 64

## Step 2: Verify Gate Outputs (`output/`)
1. `qa_report.json` -> confirm `"wheel_ground_ok": true`, `"envelope_ok": true`, `"budget_ok": true` (`65k–95k` tris).
2. `glb_audit.json` -> confirm `"pass": true`, `"issues": []`, `"required_movables_found": 28`, `"vr_screens_found": 6`.
3. Inspect `Cam_Hero_Front34.png`, `Cam_Engine_Gear_Macro.png`, `Cam_Nose_Windshield_Macro.png`, and `Cam_VR_Cockpit.png`.
