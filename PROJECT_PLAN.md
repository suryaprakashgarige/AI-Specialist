# SYNC-PILOT (`ACSD44`) — Master Project Plan

> **Vision:** Dual-Mode VR & Smart-Glove Embodied Flight Testbed with Online Human-in-the-Loop (HITL) Learning and Cognitive Shared Autonomy.
>
> **Last Updated:** `2026-12-23` (End of Day 3 — `Intl_Hub_v1` 3 km Hub Built + First PPO Policies Trained & Evaluated)  
> **Next Session Start Here:** Lock primary engine (Godot 4.8 vs Three.js) for Phase 2 live cockpit/audio/VR, **AND** fix the `da40_ils_approach` reward-hacking issue + integrate `Intl_Hub_v1.glb` as the default A320neo airport!

---

## 1. Day 1 Baseline & Critical Engineering Findings

### What Is Already Verified
| Asset / Module | Status | Notes |
| --- | --- | --- |
| `DA40NG_Trainer_v4` | Ready | `3.10 MB` GLB, `75,206` tris, `14/14` movable nodes (`qa_report.json` & `glb_audit.json` pass) |
| `Airbus_A320neo_v2` | Ready | `2.97 MB` GLB, `69,463` tris, `28/28` movable nodes, `6` cockpit screens (`pass: true`) |
| `Modern_Airport_v2` | Ready | `9.4 MB` Draco GLB (`20.3 MB` uncompressed copy for Godot 4.8), `221,044` tris, `181` meshes (`qa_report.json` & `glb_audit.json` both **`pass: true`**) |
| **`Intl_Hub_v1`** *(NEW Day 3)* | **Ready** | **`3,000 m × 45 m` runway**, `25.6 km` organic horizon skirt, ALSF-1 + PAPI + ILS LOC/GS + Fuel Farm + ARFF; `22.18 MB` uncompressed GLB (Godot & Three.js compatible), `249,988` tris, `189` meshes (`audit_pass1.py`, `qa_report.json`, `glb_audit.json`, Cycles OptiX visual inspection all **`pass: true`**); A320neo liftoff leaves **`1,815.5 m` runway remaining**! |
| Physics & Frontends | Synced & Passing | JSBSim WebSocket server (`120 Hz`), Three.js (`sync_pilot_v1`, Vite build green), Godot 4.8 (`sync_pilot_godot`, check-only green), `shared/protocol.py` v2 frozen (with `AIRPORTS` registry) |
| Headless RL Core & Policies | **Trained (Day 3)** | `ai/train.py` + `ai/eval.py` verified. `da40_attitude_hold_ppo`: **`-31.44 → +410.18`** (`φ: 12.91° → 0.88°`, `0%` unsafe). `a320_ils_approach_ppo`: **`-3910.02 → +210.99`** (`GS: 25.49° → 0.264°`, `LOC: 11.21° → 0.963°`, **`100%` landed, `0%` unsafe**). `da40_ils_approach_ppo`: caught classic early-termination reward hack (`unsafe_rate=0.85`, fix queued for Day 4!). |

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
- **Remaining Day 4 AI Fix:** In `ai/envs/jsbsim_env.py`, fix `da40_ils_approach` reward hacking (increase `unsafe` penalty from `-25` → `-150` + ensure non-negative cruising step reward so early bank-crash never beats finishing the approach) and clamp `d_spd >= 0` before A320 `do_trim(1)` to eliminate trim warnings on random negative-speed resets.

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

- [ ] **Lock Primary Engine:** Both frontends are synced and passing; choose **one** engine to carry forward for VR + live instruments (see Section 6) so work isn't duplicated in Phases 2–3.
- [x] **Fix A320 Approach Trim:** Resolved `140 kt / -3° / flap-30` trim (`fcs/flap-pos-deg` initialization + Conf 3/FULL `CLalpha` table in `A320.xml`); `test_flight_checks.py` passes (`EXIT=0`).
- [x] **Define Shared Protocol v2 (`shared/protocol.py` + `shared/protocol_v2.json`):** `ControlFrame`, `TelemetryFrame`, `AutonomyMode`, `AIRCRAFT_SPECS`, `SPAWNS`, coord helpers + `shared/test_protocol.py` passing.
- [x] **Fix Airport QA & Drift:** `Modern_Airport_v2` `qa_report.json` passes (`pass: true`), Godot GLB size explained (uncompressed for Godot import), `specs.js` / `jsbsimClient.js` / `main.js` / `main.gd` synced and green.
- [x] **Python AI Environment & Track B Env:** Installed `gymnasium 1.1.1`, `stable-baselines3 2.6.0` (preserving `torch 2.6.0+cu124` CUDA), `pyserial 3.5`; built & verified `ai/envs/jsbsim_env.py` (`369.8×` DA40, `240.6×` A320 real-time).

**Exit Gate:** `test_flight_checks.py` ✅, `Modern_Airport_v2` `qa_report.json` ✅, Protocol v2 frozen ✅, `JSBSimFlightEnv` ✅, frontend engine lock pending user choice (Section 6).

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
| 1 | **DA40 NG** (3D done) | Upgrade `c172r` → **custom DA40 NG XML** | Low-speed piston trainer, forgiving HITL onboarding |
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

- [ ] **Rig Parity:** Wire missing controls in the chosen engine (`slat_L/R`, gear doors, wheel spin, cockpit sticks/sidesticks, throttle/thrust levers, Orbit camera, surface-override rig test).
- [ ] **Live Glass Cockpit Instruments:** Replace static baked screens with live Canvas/SubViewport textures driven by telemetry:
  - **DA40 G1000 PFD/MFD** + standby ASI/AI/ALT.
  - **A320 PFD / ND / ECAM** + ILS localizer/glideslope deviation diamonds, flight director, stall strip, **Shared-Autonomy Authority Indicator (`α` arc + mode badge)**.
- [ ] **Procedural Aviation Audio:** Engine RPM/N1 loop, prop/airflow noise, gear & flap actuators, tire touchdown chirp, stall warning horn, GPWS callouts (`50-40-30-20-10`, `SINK RATE`, `PULL UP`).
- [ ] **Physics Boundaries & Landing Quality Grader:**
  - Surface friction differentiation (runway, taxiway, apron, grass), ground elevation query.
  - Automatic detection of tailstrike, hard landing (`> 600 fpm`), runway excursion, stall/spin.
  - Post-flight scorecard (touchdown zone error, centerline RMSE, glideslope RMSE, sink rate).
- [ ] **Scenario & Fault Injector:** JSON-defined scenarios (`calm_ils`, `crosswind_15kt`, `gust_windshear`, `engine_failure`, `upset_recovery`, `low_vis_night`, `pattern_circuit`) with fixed random seeds for repeatable academic benchmarks.
- [ ] **Flight Data Recorder & Replay:** Stream JSONL/CSV/Parquet black-box logs + deterministic timeline replay for demo videos & study plots.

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
- [x] **Training Pipeline (`ai/train.py`, `ai/eval.py`):** First PPO runs completed & benchmarked (`da40_attitude_hold_ppo` & `a320_ils_approach_ppo` passing strongly; `da40_ils_approach_ppo` reward shaping fix queued for Day 4).
  - Algorithms: `PPO` and `SAC` (optionally warm-started via Behavioral Cloning from recorded human flights).
  - Export clean checkpoints + TorchScript/ONNX policy for low-latency (`< 2 ms`) real-time inference inside `ai/autonomy_server.py`.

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

## 6. Three Key Decisions Pending Before Day 2

1. **Primary 3D / VR Engine:** Standardize on **Godot 4.8** (native OpenXR VR, crisp PBR/shadows, SubViewport live glass cockpit, desktop performance) **or** **Three.js** (instant browser `?mode=vr` phone-cardboard VR, easier remote/web demo)? *(Keeping both doubles every feature's work.)*
2. **Smart-Glove Hardware Scope:** Confirm whether physical ESP32 + IMU + flex parts are ready, or build **webcam hand-tracking / gamepad fallback first** behind the same `ControlFrame` interface.
3. **Phase 1 Asset Scope:** Confirm building **`Intl_Hub_v1` (`3,000 m` full-scale runway + `25 km` horizon)** first before adding a 3rd aircraft (or specify if a particular 3rd aircraft is mandatory).
