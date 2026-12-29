# SYNC-PILOT (`ACSD44`) — Master Project Plan

> **Vision:** Dual-Mode VR & Smart-Glove Embodied Flight Testbed with Online Human-in-the-Loop (HITL) Learning and Cognitive Shared Autonomy.
>
> **Last Updated:** `2026-12-27` (Day 5b — **Digital Twin Phases `DT-0` → `DT-6` Complete & Verified!**)  
> **Next Session Start Here:** Fly `40–60+` clean `20 Hz` approaches on the calibrated **`1,310 kg` `DA40NG`** (or **`A320neo` FBW**) in Godot `4.8` → run `ai/build_dataset.py` → `ai/train_bc.py` → validate against `tests/master_validation_suite.py` (replacing legacy `da40_ils_approach_ppo*` trained before `1,310 kg` AFM calibration), plus **Phase 3 (OpenXR VR + Smart Glove / Webcam Fallback)** and CC0 aviation audio!

---

## 0. Digital Twin Completion Checkpoint (`DT-0` → `DT-6`, `2026-12-27`)

| Phase | Deliverables | Verified Result |
| :--- | :--- | :--- |
| **`DT-0` Internal Sim-to-Sim Twin** | `sim_core/env_physics.py`, deterministic **`20.0 Hz` `sim_time`** auto-recorder (`humanCtrl`/`aiCtrl`/`sasDelta`/`appliedCtrl`/`prevAction`/`initTrim`/`outcome`), smooth `SAS` fade (no `alpha=0.80` cliff), Runway `09/27` + weather parity in `jsbsim_env.py`, Godot `REC` button sync | `DT0_EXIT=0` (`0.000000 m / 0.000000°` exact `humanCtrl+SAS` replay; `0.276 m` `20 Hz` ZOH replay) |
| **`DT-1` Physics, FBW & QTG** | Calibrated `DA40NG.xml` (`1,310.0 kg` MTOM), `engAE300.xml` (`121.5 in³`, `bsfc=0.240`), `prop_MTV6_190.xml` (`74.8 in`); added `A320neo.xml` + `LEAP1A26.xml` (`27,120 lbf`, `BPR 11.0`, `TSFC 0.51`) + `sim_core/fbw_a320.py` (`NORMAL`/`FLARE`/`ALTERNATE`/`DIRECT` + protections); `tests/qtg_validator.py` | **`QTG_EXIT=0` (`13/13 PASSED`)** — DA40 `678 fpm` climb, `357.6 m` roll (`380.8 m` in flight checks), `277.0 m` landing, `Vs1=66.8 kt`, `Vs0=59.1 kt`; A320neo `27,114 lbf` SL thrust, `nz0=+0.996 g` |
| **`DT-2` Sensors, Actuators & Faults** | `sim_core/sensors_actuators.py` (`ActuatorDynamics` lag/rate + `hyd_loss` `0.5×`, `SensorSuite` noise + `pitot_block` + `adiru_fail_1/2` drift), `sensor_config` WS handler, PFD `FBW`/`ECAM` banners, `3` new fault/wet scenarios | **`DT2_EXIT=0`** — pitot freezes IAS while true diverges; `adiru_fail_1` → `ALT`/`DIR`; braking `PAVED 35.1 m < WET 53.9 m < ICY 136.4 m` |
| **`DT-3` Airports, METAR & Shadow** | `sim_core/airports_db.py` (OurAirports CSV + offline `VIDP`/`VABB`/`EGLL`/`KJFK`), `sim_core/weather_live.py` (NOAA AWC METAR API + offline parser), `tools/shadow_compare.py` | **`DT3_EXIT=0`** — `VIDP 2,816 m`, `rain→WET/WS`, `snow→ICY`, shadow `rmse_pos=0.000000 m` + plot |
| **`DT-4` Human Data → BC Pilot** | `ai/build_dataset.py` (flight-ID split, train-only scaler, health report/plot) + `ai/train_bc.py` (CUDA BC MLP + jerk penalty → native SB3 export); fixed microsecond log filenames | **`DT4_EXIT=0`** — `12` flights (`7,697` samples) → `val_mse 0.0496 → 0.0003`, `test_mae=0.0079`, `0.68 ms` CPU live flight *(proved covariate shift on small dataset)* |
| **`DT-5` Hybrid Residual Twin** | `sim_core/residual_twin.py` (`kalman_smooth_1d` RTS smoother + `STLSQ` sparse residual equations + Mahalanobis trust-region gate) | **`DT5_EXIT=0`** — RTS `0.1092 → 0.0199`; `qdot 66×`, `udot 2,765×` RMSE drop; OOD `gate=0.00` |
| **`DT-6` Validation & Ablation** | `tests/master_validation_suite.py` (7-condition frozen matrix + promotion gate) + executed `ai/ablation.py --episodes 10` (`logs/validation/`, `logs/ablation/`) | **`MVAL_EXIT=0`, `ABL_EXIT=0`** *(post-audit controlled rerun)* — `DA40` HITL gate `395.3 → 427.8` (`promoted=True`, Cog Shared `60%` on-rwy, `128 fpm`); `A320` HITL gate `521.9 → 476.3` (**blocked** `reward_regressed`, Cog Shared `100%` on-rwy, `0%` unsafe). *Legacy `da40_ils_approach_ppo_cw` scores `0%` on-rwy on calibrated `1,310 kg` twin — retrain/replace via BC or PPO!* |
| **Full Code Audit Fix Pass** | Resolved **10/10 CRITICAL (`C1–C10`), 20/20 HIGH (`H1–H20`), key `MEDIUM` items**, `_load_vecnorm_stats()` indentation return bug in `ai/autonomy_server.py`, and deleted `7` leaked `.zip` files in `ai/policies/hitl_history/` | **All 12 Python suites + `node --check` + targeted invariants `EXIT=0`** (`QTG 13/13`, `32/32` scenarios, `C2` roll symmetry `0.001%–0.021%`, `0` orphan `.zip`s, `0` stray logs; Godot GDScript/shader edits require one manual check in Godot `4.8` since `godot` is not on `PATH`) |

---

---

## 1. Day 1 Baseline & Critical Engineering Findings

### What Is Already Verified
| Asset / Module | Status | Notes |
| --- | --- | --- |
| `DA40NG_Trainer_v4` | Ready | `3.10 MB` GLB, `75,206` tris, `14/14` movable nodes (`qa_report.json` & `glb_audit.json` pass) |
| `Airbus_A320neo_v2` | Ready | `2.97 MB` GLB, `69,463` tris, `28/28` movable nodes, `6` cockpit screens (`pass: true`) |
| `Modern_Airport_v2` | Ready | `9.4 MB` Draco GLB (`20.3 MB` uncompressed copy for Godot 4.8), `221,044` tris, `181` meshes (`qa_report.json` & `glb_audit.json` both **`pass: true`**) |
| **`Intl_Hub_v1`** *(NEW Day 3)* | **Ready** | **`3,000 m × 45 m` runway**, `25.6 km` organic horizon skirt, ALSF-1 + PAPI + ILS LOC/GS + Fuel Farm + ARFF; `22.18 MB` uncompressed GLB (Godot & Three.js compatible), `249,988` tris, `189` meshes (`audit_pass1.py`, `qa_report.json`, `glb_audit.json`, Cycles OptiX visual inspection all **`pass: true`**); A320neo liftoff leaves **`1,815.5 m` runway remaining**! |
| Physics & Frontends | **Upgraded (Day 4b)** | Custom **`DA40NG.xml` + `engAE300.xml` + `prop_MTV6_187.xml`** (verified: takeoff `331.5 m`, `60.3 kt`, climb `816 fpm`, `-3° / 70 kt` trim `PASS`), local `A320.xml` (`PASS`), Protocol v2 `physics_server.py` (`120 Hz`, airport-aware ILS, `PAVED`/`GRASS` friction, wind/gust/turbulence/shear, fault injection, landing grader, JSONL black-box recorder). Godot 4.8 (`sync_pilot_godot`): **live vector PFD + ILS diamonds + scorecard, procedural audio/GPWS/stall horn, Daylight/Golden/Night, Airport switcher, Orbit cam** (`CHECK_EXIT=0`, `LAUNCH_EXIT=0`). |
| Headless RL Core & Policies | **Live & Verified (Day 5)** | Slew-limited `ACTUATOR_SLEW_PER_STEP` + matched `best_vecnorm.pkl` + `ai/autonomy_server.py` (`0.70–0.75 ms` CPU) wired at `20 Hz` into `physics_server.py` & Godot (`AP: OFF` / hotkey `U`). **`da40_ils_approach_ppo`** (`DA40NG.xml`, `30` eps): **`212.86 → 834.16`** (`GS 0.927°`, `LOC 2.592°`, `0%` unsafe, `242.2 fpm` mean / `390.3 max`; `100%` landed / `80%` on-rwy / `202.3 fpm` @ `900` steps). **`a320_ils_approach_ppo`** (`A320.xml`, `30` eps): **`274.73 → 591.79`** (`GS 0.572°`, `LOC 3.61°`, `0%` unsafe, **`100%` landed, `96.7%` on-rwy, `319.9 fpm` mean / `367.2 max`**, `CL 6.74 m`). Honest baseline: calm-trained `da40` drifts under real `2–3 m/s` crosswind (fixed `do_trim()` wind wipe bug!). |

### Day 1 Final Status (as of `2026-12-23`, Clean Checkpoint)
- `sync_pilot_v1/physics_server.py`, `sync_pilot_v1/test_flight_checks.py`, and `sync_pilot_v1/aircraft/A320/A320.xml` are **fixed and passing (`EXIT=0`)**:
  - **DA40 (`c172r`):** Steer `+61.23°`, takeoff `t=16.97 s, dist=250.6 m, vc=56.4 kt`, 10 s hands-off approach `70.0 -> 70.0 kt, gamma -3.00 -> -2.98°, onG=False` (**PASS**).
  - **A320 (local override):** Steer `+5.07°`, takeoff `lifted=True, t=26.81 s, dist=1115.2 m, vc=152.2 kt, max_wheel_pitch=9.10° < 11.5°, touchdown_after_liftoff=False` (**PASS**); 140 kt / −3° / flap-30 approach trim `140.0 -> 140.2 kt, gamma -3.00 -> -2.96°, pitch +2.67 -> +2.69°, ths=-7.51°, elev0=+0.00°, onG=False` (**PASS**).

### Local Environment Check
- **Installed (Verified Day 2):** `jsbsim 1.3.3`, `torch 2.6.0+cu124`, `CUDA: True` (**NVIDIA GeForce RTX 4050 Laptop GPU**), `gymnasium 1.1.1`, `stable-baselines3 2.6.0`, `pyserial 3.5`, `numpy 2.5.5`, `scipy 1.17.1`, `websockets 17.3`, `cv2 5.1.0`, `pandas 3.0.3`, `matplotlib 3.10.9`
- **Optional Later:** `mediapipe` (only if using webcam hand-tracking fallback)

### Resolved on Day 2 (Phase 0 Hygiene)
- **Airport QA:** Verified `PBB_01`–`05_Cab_And_Side_Glazing` have `0` non-boundary non-manifold edges (all 48 edges are intentional single-sheet glass boundaries). Added `"Glazing"` to `single_sheet_keywords` in `Modern_Airport_v2/Modern_Airport_v2/build_all.py`; `qa_report.json` now passes (`non_manifold_solid_meshes: []`, `pass: true`).
- **Godot GLB Size Mystery Solved:** `sync_pilot_godot/assets/Modern_Airport_v2.glb` (`20.3 MB`) is identical (`181` meshes, `31` images) to `output/Modern_Airport_v2.glb` (`9.4 MB`) except without `KHR_draco_mesh_compression` (required for Godot 4.8 import).
- **Frontend Sync:** Fixed `sync_pilot_v1/src/specs.js` (`da40.gearHeightM: 1.02`, `approach` spawn `x: -1570`, per-aircraft `approachMps`), added `epoch` stale-packet filtering to `sync_pilot_v1/src/jsbsimClient.js` + `main.js`, updated `sync_pilot_godot/scripts/main.gd` (`a320.approach_mps: 72.02`, added `slat_L/R`, gear doors, wheel roll, cockpit sticks/sidesticks & throttle/thrust levers).
- **Resolved on Day 4:** Fixed `da40_ils_approach` early-termination **and** off-course loitering reward hacks in `ai/envs/jsbsim_env.py` (corridor-gated non-negative shaping, `unsafe` penalty `-25 → -150`, soft on-runway landing bonus `+20 → +150`, mutually exclusive `landed` vs `unsafe`), clamped `d_spd >= 0` for A320 resets (`0` trim warnings across `50` seeds), retrained `da40_ils_approach_ppo` (`unsafe_rate: 0.85 → 0.0`, `mean_reward: +410.98` vs `+251.65` baseline, `GS: 0.12°`), and integrated `Intl_Hub_v1.glb` as the default A320neo airport in `shared/protocol.py`, `sync_pilot_v1` (Three.js + Airport switcher + `20 km` camera far plane), and `sync_pilot_godot` (Godot 4.8 + `20 km` camera far plane).
- **Next AI Follow-Up:** Tighten `da40_ils_approach` localizer weight + remaining-time flare bonus (push `LOC` down from `7.07°` and `landed_rate` from `0.65 → 1.0`), and retrain `a320_ils_approach_ppo` on the new `+150` soft-landing bonus (current weights touch down unflared at `738–759 fpm`).

---

## 2. Target System Architecture

Every subsystem communicates through **one strict normalized contract** (`ControlFrame` in, `TelemetryFrame` out) so swapping input devices, aircraft, airports, or AI policies never requires rewriting the simulator.

```mermaid
flowchart LR
    subgraph Inputs["Input Layer (Normalized ControlFrame)"]
        KB["Keyboard / Gamepad / HOTAS"]
        SG["Smart Glove (ESP32 IMU + Flex)"]
        CV["Webcam Hand Fallback (Optional)"]
    end

    subgraph Brain["AI & Cognitive Shared Autonomy"]
        RL["RL Policy (PPO / SAC)"]
        HITL["Online HITL Learner (HG-DAgger / Residual)"]
        COG["Cognitive Workload & Risk Estimator"]
        ARB["Shared Autonomy Arbiter (alpha 0..1)"]
    end

    subgraph Sim["6-DOF Core (Single Source of Truth)"]
        JSB["JSBSim Server (120 Hz + Faults + Wind)"]
        LOG["Telemetry Recorder & Replay"]
    end

    subgraph Front["3D Renderer & Dual-Mode VR"]
        ENG["Primary Engine (Godot 4.8 or Three.js)"]
        INST["Live Cockpit PFD / ND / ECAM"]
        VR["Stereo VR + Head Tracking"]
        AUD["Procedural Audio & GPWS"]
    end

    KB --> ARB
    SG --> ARB
    CV --> ARB
    JSB -->|"TelemetryFrame (60 Hz)"| RL
    JSB --> COG
    RL --> ARB
    COG --> ARB
    ARB -->|"Blended ControlFrame"| JSB
    ARB -->|"Overrides + Risk Events"| HITL
    HITL -.->|"Safe Policy Update"| RL
    ARB -.->|"Haptic Warning (Stall / Alpha)"| SG
    JSB --> LOG
    JSB --> ENG
    ENG --> INST
    ENG --> VR
    ENG --> AUD
```

---

## 3. Master Phased Roadmap

### Phase 0 — Foundation Lock & Tech-Debt Cleanup (Days 2–3)
**Goal:** Eliminate split-engine drift and broken baseline tests *before* building more content.

- [x] **Lock Primary Engine:** **Godot 4.8** locked as the primary 3D / live-cockpit / OpenXR VR engine (`sync_pilot_godot/`); `sync_pilot_v1/` (Three.js) frozen as lightweight browser reference only — all Phase 2–3 work targets Godot 4.8.
- [x] **Fix A320 Approach Trim:** Resolved `140 kt / -3° / flap-30` trim (`fcs/flap-pos-deg` initialization + Conf 3/FULL `CLalpha` table in `A320.xml`); `test_flight_checks.py` passes (`EXIT=0`).
- [x] **Define Shared Protocol v2 (`shared/protocol.py` + `shared/protocol_v2.json`):** `ControlFrame`, `TelemetryFrame`, `AutonomyMode`, `AIRCRAFT_SPECS`, `SPAWNS`, coord helpers + `shared/test_protocol.py` passing.
- [x] **Fix Airport QA & Drift:** `Modern_Airport_v2` `qa_report.json` passes (`pass: true`), Godot GLB size explained (uncompressed for Godot import), `specs.js` / `jsbsimClient.js` / `main.js` / `main.gd` synced and green.
- [x] **Python AI Environment & Track B Env:** Installed `gymnasium 1.1.1`, `stable-baselines3 2.6.0` (preserving `torch 2.6.0+cu124` CUDA), `pyserial 3.5`; built & verified `ai/envs/jsbsim_env.py` (`369.8×` DA40, `240.6×` A320 real-time).

**Exit Gate:** `test_flight_checks.py` ✅, `Modern_Airport_v2` `qa_report.json` ✅, Protocol v2 frozen ✅, `JSBSimFlightEnv` ✅, **Primary Engine locked to Godot 4.8** ✅ (**Phase 0 complete**).

---

### Phase 1 — Expanded World & Fleet (Scale Without Stalling AI)
**Goal:** Build the world that 6-DOF aircraft and RL agents genuinely need — realistic runways, distant terrain, diverse airports, and distinct aircraft flight regimes.

#### Airports (3-Airport Target)
| # | Airport | Runway | Purpose |
| --- | --- | --- | --- |
| 1 | **`Modern_Airport_v2`** (done) | `960 m` | Compact **GA / DA40 NG** training airfield, apron/GSE showcase |
| 2 | **`Intl_Hub_v1`** *(DONE Day 3)* | **`3,000 m × 45 m`** | Primary **A320neo** full-scale hub: `1,815.5 m` takeoff margin, ALSF-1 + PAPI + ILS LOC/GS + Fuel Farm + ARFF, `25.6 km` organic horizon skirt |
| 3 | **`Challenge_Strip_v1`** *(Stretch)* | `1,600 m`, elevated / coastal / mountain | **Generalization & Stress-Test Airfield**: terrain hazards, strong crosswind, visual cues for approach upset & shared-autonomy experiments |

#### Aircraft Fleet (Quality + Distinct Physics Regimes)
| # | Aircraft | JSBSim Model | Why It Earns Its Slot |
| --- | --- | --- | --- |
| 1 | **DA40 NG** (3D done) | **Custom `DA40NG.xml` + `engAE300.xml` + `prop_MTV6_187.xml`** *(DONE Day 4b)* | `13.54 m²`, `11.94 m` span, `AR=10.53`, 168 hp turbo-diesel, 3-blade constant-speed prop |
| 2 | **A320neo** (3D done) | Local tuned `A320.xml` | Swept-wing jet transport, retractable gear, slats, heavy inertia, fly-by-wire comparison |
| 3 | **Twin Turboprop / Light Bizjet** *(Optional)* | Dedicated twin XML | Asymmetric **one-engine-inoperative (OEI)** yaw control scenario for cognitive shared autonomy |
| 4 | **High-Agility Trainer / Fighter or eVTOL** *(Stretch)* | Custom / JSBSim XML | High-workload envelope protection showcase |

> **Scope Guardrail:** Build **`Intl_Hub_v1` (`3,000 m`)** right away, but **defer Aircraft #3/#4 and Airport #3** until Phases 3–5 work end-to-end on DA40 + A320. Two deeply simulated, AI-piloted aircraft beat six hollow shells.

#### Dynamic Environment
- Procedural **Day / Golden Hour / Night** cycle (emissive runway edge, centerline, threshold, PAPI 2-red/2-white glide-slope indicator, taxiway blue/green, strobes/beacons).
- **Dynamic Weather & Wind Module** in JSBSim: steady wind, crosswind component, gusts, Dryden turbulence, wind shear, fog/visibility presets.

**Exit Gate:** A320neo executes full takeoff → climb → circuit → ILS landing inside `Intl_Hub_v1` with realistic runway margin left over; PAPI transitions match true `3.0°` glide slope.

---

### Phase 2 — Simulator Core, Live Cockpit & Scenario Engine
**Goal:** Turn a 3D model viewer into a convincing, measurable engineering flight simulator.

- [x] **Core Rig, Camera & World Controls (Godot 4.8):** Airport switcher (`Modern_Airport_v2` / `Intl_Hub_v1`), Orbit camera (mouse drag + wheel), 3-mode Daylight/Golden/Night lighting, surface friction (`PAVED` vs `GRASS`), live wind/gust/turbulence/wind-shear, fault injection (`engine_fail_1/2`, `flap_jam`, `gear_jam`).
- [x] **Live 2D Vector PFD & ILS (`pfd_hud.gd`):** Artificial horizon, pitch ladder, airspeed/altitude/VS tapes, stall strip, localizer/glideslope diamonds, wind, fault/surface annunciators, **Landing Quality Scorecard**.
- [x] **Procedural Aviation Audio (`audio_engine.gd`):** Piston/prop & twin-turbofan synthesis, IAS wind hiss, stall warning horn, touchdown tire chirp, GPWS proximity tones (`500..10 ft`).
- [x] **Black-Box Recorder (`FlightRecorder`):** `10 Hz` JSONL logging to `logs/flight_*.jsonl` (toggleable from Sim Panel).
- [x] **Phase A Visual, Dark-Glass HUD, FX & Live 3D Cockpit (`2026-12-26`):**
  - Dark-glass corner HUD (`TopBar`, `SimPanel`, compact bottom-right `TelemetryBar`, top-right clipped `ApproachMap` minimap, 1-word threat pills: `STALL`/`SINK`/`BANK`/`GRASS`/`ENG1`/`ENG2`/`CRASH`, post-flight Landing Scorecard modal with `FLY AGAIN (R)` / `SETUP`).
  - `Seat Height` (`-0.25..+0.25 m`) & `Seat Tilt` (`-12°..+12°`) sliders in `SimPanel`.
  - Live 3D `SubViewport` cockpit displays replacing baked static textures cleanly (`DA40`: `screen_pfd_glass`, `screen_mfd_glass`; `A320`: `screen_pfd_capt/fo`, `screen_nd_capt/fo`, `screen_ecam_upper/lower`), throttled on-demand / `30 Hz` outside cockpit.
  - Physically gated `FlightFX` (main-gear touchdown smoke, ring-buffered 24 skid decals, `tailstrike` sparks).
  - Built-in GLB runway/threshold/taxiway/terminal/ALSF light emission scaling across Daylight / Golden Hour / Night + live 4-unit geometric `PAPI` lens overlays mounted flush on the airport PAPI housings (`2.5°/2.83°/3.17°/3.5°`).
  - Locked `120 Hz` physics timestep in `project.godot` + asserted `dt == 1/120` in `test_flight_checks.py` (`ALL TARGETS PASSED`).
  - **Verified Frame Budget (`1280×720`, RTX 4050 Forward+):** `compare.py --limit 16.7` **`CMP_EXIT=0` (`all shots within 16.70 ms`)**: `DA40 @ Modern_Airport_v2` `3.03–3.46 ms` median (`6.47–11.88 ms` slow1); `A320 @ Intl_Hub_v1` `2.54–3.50 ms` median (`5.96–11.65 ms` slow1).
- [x] **Phase B Hardening, Input Calib, Scenarios & Replay (`2026-12-26`):**
  - Fixed transparent alpha discard in `weathered_paint.gdshader` (removed dark rectangular backing quad on `"09"`/`"27"` runway numerals at both airports).
  - Fixed `DA40NG` idle creep (`~5.6–6.4 kt → 0.00 kt` at `t=6–10 s`) via `engAE300.xml` (`minmp 8.0`, `idlerpm 560`, `minthrottle 0.00`), `prop_MTV6_187.xml` (`minrpm 520`), and ground-reset brake-settle (`360` steps on DA40, `60` on A320).
  - Added differential left/right toe brakes (`leftBrake`/`rightBrake` in `shared/protocol.py`, `physics_server.py`, `main.gd` via `Z`/`X`/`Space`), verified symmetric calm-air steering (`left=-0.71°`, `right=+0.70°`).
  - Added `InputVisualizer` (`input_visualizer.gd`) with live crosshair, deadzone ring, yaw/throttle/L+R brake bars, `Deadzone` & `Sensitivity` sliders wired to `_shape_axis()`.
  - Added JSON scenario loader (`scenarios/*.json`: `da40_crosswind_15kt.json`, `a320_windshear_hub.json`, `a320_oei_takeoff.json`) and latest-log JSONL flight replay player (`logs/flight_*.jsonl`).
  - Verified **`32/32` scenarios passed** (`sync_pilot_v1/test_32_scenarios.py`, `0` NaN/Inf, `allow_nan=False`), `test_flight_checks.py` (`ALL TARGETS PASSED`), `shared/test_protocol.py` (`PASS`), `compare.py --limit 16.7` **`CMP_B2=0`** (`phase_b2` `4.26–5.20 ms` median / `11.23–15.50 ms` slow1; `phase_b2_hub` `2.75–3.20 ms` median / `6.85–11.05 ms` slow1).
- [ ] **Remaining Phase 2 / Next (Phase C):** Source CC0 aviation audio recordings (replace `AudioStreamGenerator` placeholders), optional wet/rain runway friction preset, retrain DA40NG/A320 PPO policies + wire `ai/autonomy_server.py` live autopilot, then Phase 3 (OpenXR VR + Smart Glove).

**Exit Gate:** Complete a scripted ILS night approach with live PFD needles, audio callouts, PAPI, touchdown score, and saved replay log.

---

### Phase 3 — Dual-Mode VR & Smart-Glove Embodied Interface
**Goal:** Deliver the embodied human interface that gives `SYNC-PILOT` its name.

- [ ] **Dual-Mode Display (Desktop ↔ VR):**
  - Seamless toggle between flat desktop view and stereo head-tracked VR cockpit (OpenXR for Godot 4.8 **or** WebXR / `?mode=vr` stereo gyro fallback for Three.js).
  - Pilot eye-point calibration, recenter hotkey, VR horizon/comfort vignette, readable cockpit scale.
- [ ] **Smart-Glove Hardware Stack (`hardware/glove_bridge.py`):**
  - **Recommended Hardware:** `ESP32` + `BNO055` or `MPU-6050`/`BMI270` IMU (pitch/roll wrist orientation) + flex sensors/FSRs (throttle, flaps, grip **deadman clutch / override button**) + optional coin vibration motor (haptic stall & authority-transfer cue).
  - **Transport:** Serial USB or Wi-Fi UDP at `50–100 Hz` → complementary/Madgwick filter → calibration wizard → deadzone + exponential curve → normalized `ControlFrame`.
  - **Safety Interlock:** Neutral-zone check on startup, clutch-to-engage (releasing grip holds/hands back to AI safely), instant disconnect fallback.
- [ ] **Zero-Hardware Software Fallback:** Optional `cv2` + `mediapipe` webcam hand-pose input *plus* gamepad/HOTAS mapping emitting the exact same `ControlFrame` so the testbed always demos reliably.

**Exit Gate:** Fly a full takeoff-to-landing circuit with the smart glove (or webcam fallback) in VR mode with `< 40 ms` input-to-cockpit-stick latency and haptic stall alert.

---

### Phase 4 — Offline RL Flight Agents (`PyTorch` + `Gymnasium` + `SB3`)
**Goal:** Train reliable, measurable autonomous flight policies directly on JSBSim physics at high speed.

- [x] **Headless JSBSim Gymnasium Wrapper (`ai/envs/jsbsim_env.py`):** Verified with `check_env()` (`369.8×` DA40, `240.6×` A320 real-time, `ai/test_env.py` passes).
  - Runs headless without 3D rendering (`20–50×` real-time).
  - Vectorized parallel rollouts (`SubprocVecEnv`) on CPU + policy updates on **RTX 4050 CUDA**.
  - Observation space (normalized): attitude, rates, IAS, vertical speed, AoA, beta, altitude/AGL, ILS loc/gs error, heading error, gear/flaps, wind/disturbance estimate, previous action.
  - Action space: continuous `[pitch_cmd, roll_cmd, yaw_cmd, throttle_cmd]` with smoothness penalty (minimizes control jerk).
- [ ] **Curriculum Stages:**
  1. **S1 — Attitude, Altitude & Airspeed Hold** (calm → turbulence).
  2. **S2 — Heading / Waypoint Tracking & Coordinated Turns**.
  3. **S3 — Stabilized ILS Final Approach & Flare/Touchdown** (calm → `15 kt` crosswind → wind shear).
  4. **S4 — Upset / Stall / Engine-Out Recovery**.
- [x] **Training Pipeline (`ai/train.py`, `ai/eval.py`, `ai/autonomy_server.py`):** Day 5 slew-limited PPO retrained on custom `DA40NG.xml` (`202–242 fpm`, `0%` unsafe) and `A320.xml` (`319.9 fpm`, `96.7%` on-rwy, `0%` unsafe) with matched `best_vecnorm.pkl`, `< 1 ms` CPU inference wired into `physics_server.py` (`20 Hz`, pilot override + touchdown/reset/ground interlocks) and Godot (`AP: OFF` / hotkey `U` / `AP` pill).
  - Algorithms: `PPO` (and optional `SAC` / Behavioral Cloning later).
  - Remaining AI polish: train crosswind-robust variants (`--crosswind-range 3.5`, after fixing JSBSim `do_trim()` wind-wipe bug) + `heading_hold` (S2) & `attitude_hold` refresh.

**Exit Gate:** Policies beat baseline autopilot across 50 seeded episodes on S1–S3 with documented success rate, glideslope RMSE, touchdown FPM, and control smoothness.

---

### Phase 5 — Online HITL Learning & Cognitive Shared Autonomy
**Goal:** Build the core research contribution of `ACSD44`.

#### A. Online Human-in-the-Loop Learning (`ai/hitl_learner.py`)
- **Intervention-Gated Online Adaptation (HG-DAgger + Residual Policy):**
  - Whenever the human actively overrides the AI (smart-glove clutch/threshold or keyboard input), record `(obs, a_human, a_ai, risk_score)` into a prioritized intervention buffer.
  - Mix fresh human corrections with an offline anchor replay buffer (`~70/30`) during asynchronous background updates (or between runs) with a **KL-divergence / step-size clamp** so the policy improves on failure modes *without* catastrophic forgetting.
  - **Safety Envelope Gate:** Reject/flag unsafe updates by running a quick headless 3-scenario regression check before promoting a new policy version live.

#### B. Cognitive Workload & Risk Estimator (`ai/cognitive_estimator.py`)
Lightweight real-time score `W(t) ∈ [0, 1]` computed from observable signals (pluggable later for EEG/HR/eye-tracker if desired):
- **Control Effort / Entropy:** stick reversal rate, high-frequency oscillation, RMS deflection, jerk.
- **Task / Envelope Risk:** stall margin (`AoA / AoA_stall`), bank/pitch excess, glideslope & localizer deviation, high sink rate near ground (time-to-impact).
- **VR Situational Proxy:** head-rotation rate / cockpit scan imbalance (when VR active).

#### C. Cognitive Shared Autonomy Arbiter (`ai/shared_autonomy.py`)
Blends `a_cmd = (1 - α) * a_human + α * a_ai` with **hysteresis** (prevents pilot–AI tug-of-war):
| Mode | Authority `α` | Behavior |
| --- | --- | --- |
| `MANUAL` | `0.00` | Pure pilot control + passive envelope warnings |
| `ASSIST` | `0.15–0.45` | Gentle damping & virtual safety barrier near stall/bank limits |
| `SHARED` | Adaptive `0.0–0.85` | Rises smoothly with workload + envelope risk; drops rapidly when pilot gives deliberate sustained input |
| `AUTO_RECOVER` | `1.00` | Takes over during extreme upset/stall until stabilized, hands back smoothly |

- **Transparency First:** Diegetic HUD/PFD authority arc + mode color + haptic pulse on the smart glove every time `α` crosses a mode boundary.

**Exit Gate:** Live flight demo showing (1) AI + pilot blend smoothly during wind shear, (2) intentional pilot override immediately captures authority without fighting, (3) online HITL updates reduce repeated pilot interventions on the next trial.

---

### Phase 6 — Evaluation, Benchmarks & Capstone Demo
**Goal:** Produce irrefutable experimental evidence and a polished showcase.

- [ ] **Controlled Ablation Matrix** (same seeded scenarios across all modes):
  - `Manual` vs `AI-Only` vs `Fixed-Alpha Shared` vs `Cognitive Shared` vs `Cognitive Shared + Online HITL`.
- [ ] **Metrics & Auto-Generated Plots (`eval/report.py`):**
  - Glideslope & localizer RMSE, touchdown vertical speed (fpm), envelope violation count, control-effort/reversal workload proxy, human intervention rate across trials (adaptation curve), latency budget breakdown.
- [ ] **Capstone Demo Sequence:** 3–5 minute scripted showcase (DA40 → A320neo at `Intl_Hub_v1`, Desktop → VR, Smart Glove takeoff → crosswind/wind-shear assist → override → HITL adaptation → post-flight scorecard & plots).
- [ ] **Documentation:** Updated `README.md`, architecture diagrams, wiring diagram for smart glove, reproducibility scripts.

---

## 4. Proposed Repository Structure (Clean Modular Layout)

```text
c:/AI_Specialist/
├── assets_src/                # Blender generators (DA40, A320, Modern_Airport_v2, Intl_Hub_v1, ...)
├── shared/                    # Single source of truth: protocol schema, specs, coordinate utils
├── sim_core/                  # JSBSim 120 Hz server, custom aircraft XMLs, weather/faults, recorder
├── frontend/                  # ONE chosen primary frontend (Godot 4.8 OR Three.js) + live cockpit + VR
├── hardware/                  # Smart-glove ESP32 firmware + glove_bridge.py + webcam fallback
├── ai/
│   ├── envs/                  # Headless Gymnasium JSBSim wrapper
│   ├── policies/              # Trained PPO/SAC + BC + online HITL checkpoints
│   ├── train.py               # Offline training & curriculum
│   ├── hitl_learner.py        # HG-DAgger / residual online update loop + safety gate
│   ├── cognitive_estimator.py # Workload & envelope-risk estimator
│   ├── shared_autonomy.py     # Alpha arbiter with hysteresis
│   └── eval.py                # Seeded benchmark suite & plotting
├── scenarios/                 # Repeatable JSON flight/fault/weather scenarios
├── logs/                      # Recorded TelemetryFrames & ablation CSVs (gitignored)
└── docs/                      # Architecture, smart-glove wiring, study protocol
```

---

## 5. High-Level Dependency Order

```mermaid
flowchart TD
    P0["Phase 0: Lock Engine, Protocol v2, Fix A320 Trim & Airport QA"]
    P1["Phase 1: Full-Scale 3 km Airport + Night/Weather + DA40 XML"]
    P2["Phase 2: Live Cockpit, Audio, Scenarios, Grader, Replay"]
    P3["Phase 3: Dual-Mode VR + Smart Glove + Webcam Fallback"]
    P4["Phase 4: Headless JSBSim Gym + Offline PPO/SAC Agents"]
    P5["Phase 5: Online HITL Learning + Cognitive Shared Autonomy"]
    P6["Phase 6: Ablation Study, Plots & Capstone Demo"]

    P0 --> P1
    P0 --> P4
    P1 --> P2
    P2 --> P3
    P2 --> P5
    P3 --> P5
    P4 --> P5
    P5 --> P6
```

> **Parallelism win:** Once **Phase 0** freezes `Protocol v2` and fixes `A320.xml`, **Phase 4 (RL training on headless JSBSim)** can run in parallel with **Phases 1–2 (3 km airport + live cockpit + audio)** because RL training needs zero 3D rendering.

---

## 6. Key Decisions Status

1. **Primary 3D / VR Engine:** ✅ **LOCKED — Godot 4.8** (`sync_pilot_godot/` — native OpenXR VR, SubViewport live glass cockpit, desktop PBR/shadows). `sync_pilot_v1/` (Three.js) remains frozen as reference.
2. **Smart-Glove Hardware Scope:** *(Pending)* Confirm whether physical ESP32 + IMU + flex parts are ready, or build **webcam hand-tracking / gamepad fallback first** behind the same `ControlFrame` interface.
3. **Phase 1 Asset Scope:** ✅ **`Intl_Hub_v1` (`3,000 m` runway + `25.6 km` horizon) built & integrated as default A320neo airport.** *(Pending)* Confirm whether to keep focus on DA40 + A320 (polish LOC/flare) or also track/integrate `F16C_Block50_v4_Blender` (untracked).
