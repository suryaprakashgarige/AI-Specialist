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
