# Antigravity Low-Quota Execution Protocol — DA40NG_Trainer_v3 (True 4-Seat Diamond DA40 NG)

Do NOT redesign or rewrite `params.py` or the modular geometry builders.
`v3` was rebuilt from first principles in Gemini Web as a true 4-seat Austro AE300 Diamond DA40 NG with:
- Structural composite B-pillar roll arch + rear 2-seat bench + glazed teardrop rear side windows
- 100% dark upholstered `Cockpit_Interior_Liner` separated from exterior `Fuselage_Monocoque`
- Orthographic side-profile livery UVs (laser-straight stripes, zero sill sawtooth)
- True topological recessed AE300 chin radiator mouth, port turbo scoop & left-wing LED landing light cutout
- Flush 6 mm spinner gap, glider-derived constant-inboard wing + tall swept winglets, 14-deg raked trailing-link nose gear, torpedo wheel pants, crystal-clear acrylic glass, and full G1000 NXi + backlit ASI/AI/ALT + rocker switch VR cockpit.

## Step 1: Run Build, GLB Export & Proof Renders (1 Command)
Windows PowerShell:
  ./run_blender.ps1 -Samples 64

WSL / Linux:
  chmod +x run_blender.sh && ./run_blender.sh 64

## Step 2: Verify Gate Outputs (`output/`)
1. `glb_audit.json` -> confirm `"pass": true`, `"issues": []`, `"required_movables_found": 14`, `12` embedded images.
2. `qa_report.json` -> confirm `total_triangles` is inside `[60000, 95000]` and envelope matches `11.94 x 8.06 x 1.97 m`.
3. Inspect `Cam_Hero_Front34.png`, `Cam_Side_Profile.png`, `Cam_Top_Plan.png`, `Cam_Nose_Macro.png`, `Cam_Gear_Wingtip.png`, and `Cam_VR_Cockpit.png`.
