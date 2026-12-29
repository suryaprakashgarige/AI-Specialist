# F-16C Block 50 Fighting Falcon — 3D Asset & Blender Build Package

## Package Manifest
- `model/F16C_Block50.glb` — Binary glTF 2.0 (1:1 meters, Y-up, 91 named sub-assemblies, 18 PBR materials). Ready for direct import into **Blender 4.2+/5.x**, **Unity 6**, **Three.js**, **Unreal Engine**, or **Windows 3D Viewer**.
- `model/F16C_Block50.obj` + `model/F16C_Block50.mtl` — Wavefront OBJ/MTL in native Blender coordinates (`-Y` Forward, `+Z` Up, `+X` Port).
- `blender_scripts/build_f16c_scene.py` — Native Blender 4.2+/5.x script that imports the GLB, organizes Collections (`01_Airframe` through `06_Studio_Rig`), upgrades materials to Cycles procedural Have Glass V metallic-flake PBR + Fresnel gold ITO canopy glass + anisotropic titanium nozzle, configures AgX + Nishita sky + 5 cameras, and writes `F16C_Block50_Master.blend`.
- `blender_scripts/generate_f16c_mesh.py` — Zero-dependency (NumPy-only) parametric aerospace geometry generator. Edit station profiles, airfoil thickness, sweep angle, or ordnance hardpoints and regenerate `.glb`/`.obj` locally in < 1 second.
- `blender_scripts/qa_verify.py` — Binary glTF 2.0 + OBJ/MTL + dimensional tolerance verifier.
- `qa/qa_report.json` — Automated numerical verification report for every sub-assembly.

## Dimensional Conformance (Real USAF F-16C Block 50 vs. Generated Mesh)
| Metric | Real USAF Spec | Exported Mesh | Error |
| :--- | :---: | :---: | :---: |
| Overall Length (Pitot to Nozzle) | 15.060 m | 15.060 m | 0.000% |
| Wingspan (incl. Wingtip AIM-120C) | 9.960 m | 9.960 m | 0.000% |
| Overall Height (Ground to Fin Tip) | 4.880 m | 4.880 m | 0.000% |
| Ground Contact (`Z_min` tires) | 0.000 m | 0.000 m | 0.000 m |

## Quickstart Commands (Blender 4.2+ / 5.x)
```bash
# 1. Build F16C_Block50_Master.blend with upgraded Cycles PBR shaders & studio cameras:
blender --background --python blender_scripts/build_f16c_scene.py

# 2. Build + render 4 verification views (Hero 3Q Front, Hero 3Q Rear, Ortho Top, Ortho Side):
blender --background --python blender_scripts/build_f16c_scene.py -- --render

# 3. Build in-flight clean configuration (retracted gear + clean wings):
blender --background --python blender_scripts/build_f16c_scene.py -- --gear-up --clean

# 4. Regenerate meshes from parametric kernel & run QA audit:
python3 blender_scripts/generate_f16c_mesh.py
python3 blender_scripts/qa_verify.py
```

## Sub-Assembly Hierarchy (91 Parts, 19,022 Verts, 27,852 Tris)
- **01_Airframe**: Blended wing-body fuselage + sweeping LERX strakes, tangent-ogive AN/APG-68 radome, pitot & AoA probes, M61A1 Vulcan gun fairing, dorsal spine & refueling slipway, NACA 64A204 40°-swept wings + flaperon actuator canoes + LAU-129 wingtip rails, twin aft tail booms, 47.2°-swept vertical stabilizer + ECM/parabrake base fairing + RWR tip cap, all-moving horizontal stabilators, twin 18°-canted ventral fins.
- **02_Cockpit**: Frameless gold-tinted ITO bubble canopy, canopy sill rails + aft transparency bow, cockpit tub, glare shield, WAR HUD (projector + green combiner), 30°-reclined ACES II ejection seat + ejection pull handle, dual side consoles, right-hand force-sensing sidestick.
- **03_Propulsion**: Block 50 MCID ("Big Mouth") hollow ventral intake + boundary-layer diverter splitter + internal compressor fan spinner & 18 blades, GE F110-GE-129 shroud collar, 12 outer carbon-composite petals, 12 interleaved titanium inner petals, recessed afterburner liner + turbine exhaust cone + twin flameholder rings.
- **04_LandingGear**: Tricycle landing gear resting cleanly on `Z = 0.000 m` (nose strut/oleo/drag-brace/tire/hub/door + canted twin main struts/axles/shock-braces/tires/hubs/doors).
- **05_Ordnance**: 2× Wingtip AIM-120C AMRAAM (Sta 1/9), 2× Outer Underwing AIM-9X Sidewinder (Sta 2/8), 2× Inboard 370-gal External Fuel Tanks (Sta 4/6), 1× Centerline AN/ALQ-184 ECM Pod (Sta 5), 1× Chin Starboard AN/AAQ-28 Litening Targeting Pod with optical FLIR turret (Sta 5R).
