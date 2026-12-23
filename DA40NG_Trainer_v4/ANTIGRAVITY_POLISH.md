# Antigravity Low-Quota Execution Protocol — DA40NG_Trainer_v4 (Production Photoreal)

Do NOT redesign or rewrite `params.py` or the modular geometry builders.
`v4` surgically resolved every single visual defect spotted in the 34-view `v3` audit pack:
1. Boundary-conformal fuselage & liner edge loops -> razor-smooth rear teardrop windows & front windshield sill (zero stair-stepping!)
2. Wing root & Karman fillets strictly outboard of `Cockpit_Interior_Liner` -> zero white wing triangles in VR cockpit!
3. Nose gear strut moved strictly aft of lower chin radiator intake (`+130 mm` clearance) + fork yoke kept strictly inboard of nose wheel pant!
4. CNC-smooth 24-station torpedo wheel pants + 3 recessed asymmetric nose intakes (chin + starboard + port)!
5. Fixed `-Y` normals on backlit standby ASI/AI/ALT dials + OML-bounded rear baggage shelf + ultra-matte 3D `Wing_Walk_GripPads` + flush wingtip nav/strobe light pods + clean tail cone termination + 18-station smooth 4 seats!

## Step 1: Run Build, GLB Export & Proof Renders (1 Command)
Windows PowerShell:
  ./run_blender.ps1 -Samples 64

WSL / Linux:
  chmod +x run_blender.sh && ./run_blender.sh 64

## Step 2: Verify Gate Outputs (`output/`)
1. `glb_audit.json` -> confirm `"pass": true`, `"issues": []`, `"required_movables_found": 14`.
2. `qa_report.json` -> confirm `total_triangles` inside `[60000, 95000]` (~74k-86k expected).
3. Spot-check the fixed views: Rear teardrop window (View 31), VR cockpit & standby dials (Views 32-34), Nose chin intake & nose gear fork (Views 14 & 16), Wing-walk pads & belly (Views 21-22), and T-tail (View 28).
