# MASTER SYNTHESIS — Lessons From All 13 Reference Videos Mapped to SYNC-PILOT

All **13 videos** in `C:\Users\Surya\Downloads\Videos` have been analyzed and saved individually in `video_01.md` through `video_13.md` (indexed in `INDEX.md`).

## Core Philosophy Across Every Episode
1. **Physics First, Art Second (`#12`, `#03`, `#13`):** Lock real aerodynamics/handling on a simple proxy first; never build "detailed paperweights" detached from verified physics.
2. **One Complete Slice → Iterative Surgical Upgrades (`#03`, `#08`, `#09`, `#04`):** Measure frame times (`slow1_ms <= 16.7 ms` / 60 fps) and take fixed-camera before/after screenshots after every pass. Never guess from code alone.
3. **"Worse, On Purpose" Realism (`#09`, `#08`):** Dry grass spots, bare dirt, worn stone aggregate, scuffed paint, weathered curbs, and dark underside bounce beat sterile glossy CG every time.
4. **Verify Every Assumption With Tests (`#05`, `#06`, `#11`, `#02`, `#07`):** Check normals (`inside out`), steering/control-surface polarity, actual runtime settings (`menu: High` vs `really: never on`), fixed timestep (`dt`), takeoff speed (`V_LOF`), and automated multi-scenario sweeps (`32 tests → 0 spins`).

---

## Status Against SYNC-PILOT Today (`Godot 4.8` + `JSBSim` + `DA40NG` / `A320neo` / `F-16C`)

| Principle / Upgrade (Video Source) | SYNC-PILOT Status | Notes / Evidence |
| --- | --- | --- |
| Custom physics matching vehicle class (`#01`, `#06`, `#07`) | **DONE** | `DA40NG.xml` + `engAE300.xml` + `prop_MTV6_187.xml` + `A320.xml`; `Modern_Airport_v2 (960 m)` & `Intl_Hub_v1 (3,000 m)`. |
| Locked fixed timestep `dt` (`#11`) | **PARTIAL** | `120 Hz` set in `physics_server.py` & `jsbsim_env.py`; still need `assert dt == 1/120` in tests + `physics_ticks_per_second=120` in `project.godot`. |
| Dense forest, 3-layer mountains, worn grass, weathered asphalt, clouds (`#09`) | **DONE (`world_v3`)** | Verified `CMP_V3_EXIT=0` (`3.66–4.80 ms` median, `9.12–15.01 ms` slow1) at `1280×720` on RTX 4050. Not yet captured for `Intl_Hub_v1` / A320 / Night. |
| Inside-out normal & rig QA (`#02`) | **DONE** | Enforced in `qa_report.json` & `glb_audit.json`; still need visual stick/control-surface polarity sweep in Godot. |
| Live **3D `SubViewport` cockpit screens** (no baked wallpaper underneath!) (`#04`, `#10`, `#08`) | **TODO** | Currently only 2D `PfdHud` overlay; static PNGs still sit on the 3D DA40/A320 cockpit screens. |
| **Seat Height & Tilt calibration sliders** + POV sightline audit (`#04`) | **TODO** | Easy quick win inside Godot `SimPanel`, doubles as VR calibration. |
| **Modern dark-glass corner HUD + Runway/ILS Minimap + 1-word threat pills + Results Modal** (`#10`) | **TODO** | Current Godot `TopBar` + bottom `TelemetryBar` are still default grey boxes. |
| **Touchdown tire smoke & gated tailstrike sparks** (`#07`, `#08`) | **TODO** | Trigger strictly on WOW transition / real `tailstrike` flag (`< 1%`). |
| **Pilot figure w/ look-into-turn + G-load head tilt** (`#07`) | **TODO** | Helmeted visor (no uncanny face) for DA40 / A320 / F-16C. |
| **Interactive Input Calibration / Visualizer UI** (`#12`) | **TODO** | Shows live stick dot, yaw bar, throttle bar, deadman clutch/override (Keyboard / Gamepad / HOTAS / ESP32 Smart Glove). |
| **Emissive Night runway/threshold/PAPI lights** (`#12`) | **TODO** | Green threshold, white/amber edge, red/white 3° PAPI lights. |
| **Underside shadow bounce lift** + blank-wall audit (`#08`) | **TODO** | Verify wheel wells, struts, gear bays, hangar/cargo walls. |
| **32-scenario flight envelope stability matrix** + UI setting readback tests (`#05`) | **PARTIAL** | 11-scenario `fuzz_nan.py` + `test_flight_checks.py` exist; expand to 32 maneuvers + differential toe brakes (`#06`). |
| **Real CC0 aircraft sound recordings** (`Serion89/gamedev`) | **TODO** | Replace `AudioStreamGenerator` placeholders once CC0 recordings are downloaded/sourced. |
| **Wet/Rain runway physics & shader** (`#13`) | **TODO** | Darker glossy tarmac + lowered `static_friction_coeff` + rain streaks. |
| **F-16C Block 50 integration** (`#07`, `#12`, `#13`) | **DEFERRED** | `F16C_Block50_v4_Blender` is a passing high-LOD mesh (`530` meshes), waiting on JSBSim `f16` wiring so it isn't a "paperweight". |

---

## Prioritized Next Execution Roadmap (Recommended Order)

### Phase A — Cockpit, HUD & Immersion Polish (Highest Immediate Impact)
1. **HUD Overhaul (`#10`):** Dark-glass corner theme, **top-right Runway/ILS Approach Minimap**, **1-word threat pills** (`STALL`, `SINK`, `BANK`, `GRASS`, `ENG1`, `ENG2`), and a polished **Post-Flight Landing Scorecard Modal** (`FLY AGAIN`, `SETUP`).
2. **Cockpit POV & Live 3D Screens (`#04`, `#08`):** Blank static screen PNGs and bind **100% live `SubViewport`** instruments onto DA40 G1000 & A320 PFD/ND/ECAM; add **Seat Height & Tilt sliders**; audit from inside the pilot seat.
3. **Physically Gated FX (`#07`, `#08`):** Main-gear **touchdown tire smoke** (`GPUParticles3D`), **runway tire skid marks** (`#05`), and **tailstrike sparks** (only on real `tailstrike`).
4. **Night Lighting & Underside Bounce (`#08`, `#12`):** Real emissive **green threshold / edge / 3° PAPI lights** + slightly lifted ground bounce in `airport_sky.gdshader` for readable gear bays + **A320neo @ `Intl_Hub_v1` + Golden/Night capture** (`compare.py --limit 16.7`).

### Phase B — Physics Hardening, Input UI & Verification
5. **Lock `120 Hz` & 32-Scenario Envelope Sweep (`#05`, `#11`):** Assert `dt = 1/120` in tests + `project.godot`; fix DA40 idle creep (`5.6 kt → ~0–1 kt`); add **differential left/right toe brakes** (`#06`); run 32-maneuver automated matrix asserting `0` NaNs/spins.
6. **Live Input Visualizer / Calibration Modal (`#12`):** Single UI visualizing pitch/roll dot, yaw/throttle bars, clutch/override badge — ready for Keyboard, Gamepad/HOTAS, and ESP32 Smart Glove.
7. **Wet/Rain Preset (`#13`) & Real CC0 Audio (`Serion89/gamedev`).**

### Phase C — AI & Research Capstone (`SYNC-PILOT`)
8. **Retrain PPO on `DA40NG.xml`** (+ A320 soft-landing flare retraining) & wire live `AUTOPILOT` inference into `physics_server.py`.
9. **OpenXR VR + Smart Glove / Webcam Fallback + `cognitive_estimator.py` + `shared_autonomy.py` + `hitl_learner.py`**.
10. **Optional 3rd Aircraft:** Wire `F16C_Block50_v4` (`#07`, `#12`) to JSBSim `f16` (with pilot head physics, afterburner plume, green combiner HUD, and a `3,600+ m` airbase!).
