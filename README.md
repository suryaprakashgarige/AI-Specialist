# AI Specialist (`ACSD44`) — SYNC-PILOT

Dual-Mode VR & Smart-Glove Embodied Flight Testbed with Online Human-in-the-Loop Learning and Cognitive Shared Autonomy.

## Repository Contents

- **`DA40NG_Trainer_v4/`** — Verified Diamond DA40 NG-inspired modern composite low-wing trainer (`3.10 MB` `.glb`, `75,206` tris, `14/14` movable JSBSim nodes, G1000 PFD/MFD + standby dials, VR-ready bubble canopy).
- **`Airbus_A320neo_v2/`** — Verified Airbus A320neo narrowbody airliner (`2.97 MB` `.glb`, `69,463` tris, `28/28` movable JSBSim nodes, retractable gear on ground `Z = -4.05 m`, 6 glass-cockpit screens, flush windshield frames & wipers).
- **`Modern_Airport_v1/`**, **`Modern_Airport_v2/`**, **`Intl_Hub_v1/`**, & **`airport_3d/`** — Airport environment assets (`Intl_Hub_v1/` is the full-scale `3,000 m` A320neo hub with ILS/ALSF-1/PAPI and `25.6 km` horizon).
- **`shared/`** & **`ai/`** — Protocol v2 contracts, headless JSBSim Gymnasium environment, and SB3 PPO trainer/evaluator (`ai/policies/`).
- Earlier asset iterations (`DA40NG_Trainer_v1`–`v3`, `Airbus_A320neo_v1`) preserved separately for reference.
- **`PROJECT_PLAN.md`** — Master phased roadmap (Day 1 baseline, Day 2 checklist, Phase 0–6 plan, architecture & open decisions).

## Stack

- **3D Assets:** Blender 5.2+ LTS → glTF 2.0 (`.glb`)
- **Primary 3D / VR Frontend:** Godot 4.8 (`sync_pilot_godot/` — OpenXR VR, SubViewport cockpit instruments); Three.js (`sync_pilot_v1/`) preserved as browser reference
- **Physics & AI:** JSBSim 6-DOF + PyTorch + Gymnasium / Stable-Baselines3

## Setup
    pip install -r requirements.txt
    python sync_pilot_v1/physics_server.py      # ws://127.0.0.1:8765
Then run the Godot project (sync_pilot_godot) or the web client:
    cd sync_pilot_v1 && npm install && npm run dev

## Needed data
- shared/world_colliders/ : The server starts without a collider file but logs an error, and loading that airport fails. SYNCPILOT_ALLOW_NO_COLLISION=1 allows flying without collision (development only).
- ai/policies/ : trained autopilot policies.

## Controls added
- ] trim nose-up, [ trim nose-down (needed in A320neo Direct Law).

## Settings
- SYNCPILOT_ORIGINS : extra allowed browser origins, comma separated.

## Tests
    python -m pytest

## Digital twin
    python twin/digital_twin.py --fault engine_fail_1 --onset 20
Compares a simulated, noisy "asset" flight with the model, raises an alarm and ranks what broke.
It is validated only against the same JSBSim model, not against real aircraft data.
