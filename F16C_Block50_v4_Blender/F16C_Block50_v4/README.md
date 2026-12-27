# Lockheed Martin F-16C Block 50 Fighting Falcon — High-LOD Blender 5.2+ & Flight-Sim Package

- **Version:** v4
- **Target Runtime:** Blender 5.2+ LTS / 5.3+ (Cycles OptiX + AgX) & Draco glTF 2.0 / GLB (Three.js / Unity 6 + JSBSim)
- **Metric Stance:** Length `15.030 m` (with pitot), Wingspan `9.450 m` (with LAU-129 rails), Height `5.090 m`, `Z_ground = 0.000 m`
- **Articulated Rig Pivots (22 Nodes):** `Flaperon_L/R`, `LEF_L/R`, `Stabilator_L/R`, `Rudder`, `Speedbrake_UL/LL/UR/LR`, `Gear_Nose_Pivot`, `Gear_Nose_Steer`, `Wheel_Nose`, `Gear_Main_L/R_Pivot`, `Wheel_Main_L/R`, `Canopy_Pivot`, `Nozzle_Iris_Pivot`, `Afterburner_Plume`, `Tailhook_Pivot`
- **Flight-Sim Companion Manifest:** `aircraft_f16c.json` (NASA TP-1538 6-DoF reference + synchronized ground contact points & control-surface pivot bindings)

## Quick Start
1. Optional pre-flight check (no Blender required):
   `python audit_pass1.py && python verify_build.py`
2. Build `.blend`, Draco `.glb`, `glb_audit.json`, `qa_report.json`, and 7 Cycles renders:
   `./run_blender.ps1 -Variant USAF_BLOCK50 -Samples 96`
   (Variants: `USAF_BLOCK50`, `HAVE_GLASS_V`, `AGGRESSOR`; add `-Clean` to omit underwing pylons/CATM-120C stores.)
