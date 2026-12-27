# Video 02 — I built a go-kart (Episode 2: KART-1 & Inside-Out Normals)

## 1. Metadata
- **Filename:** `I built a go-kart. So did Claude.Mine has a wheel that falls off.Its has 102 individually made c.mp4`
- **Duration:** `64.4 s` | **Resolution:** `720×1280` | **Size:** `11.95 MB`
- **Episode:** Episode 2 (`KART-1`, `#07`)
- **Subject:** Building `KART-1` procedurally (`1.83 m` vs `5.67 m` F1), **`102` chain links** (`0` visible while driving!), fixing **inside-out normals**, and verifying steering polarity before shipping

## 2. Transcript & Exact Numbers
- Scale comparison: **`KART-1 = 1.83 m`** vs **`F1 = 5.67 m`** (`1/3` length, NOT `1/3` work!).
- `chain.py`: built **`102` individual chain links** (`links visible while driving: 0`).
- **Classic real bug:** `normals: inside out` — game engines cull backfaces, leaving gaping holes across sidepods, front fairing, and nose panel! Fixed via winding check / recalculation.
- **Unverified risk flagged:** `Laps driven: 0` — *"not even sure the wheel turns the right way"* (steering polarity check required!).

## 3. Frame-by-Frame Visual Breakdown
- `00:12–00:14`: Clean top-down scale comparison (`3 × 1.83 m = 5.67 m`).
- `00:18–00:28`: Bent tubular steel chassis → finned 1-cylinder pull-rope engine → sprocket + **`102` articulated chain links**.
- `00:34–00:38`: Red dashed boxes highlighting **see-through inside-out front bumper/sidepods/nose fairing** → solid shaded once normals fixed.
- `00:40–00:50`: Clay driver fit → painted `#07 KART SCHOOL` livery.
- `00:52–00:56`: Cockpit POV checking steering wheel turn polarity (`left turns left, right turns right?`).

## 4. Technical Techniques & Engineering Lessons
1. **Backface / Inside-Out Normal QA Is Non-Negotiable:** Blender renders two-sided; Godot/Three.js/Unity cull backfaces — always assert outward normals in `qa_check.py`!
2. **Don't Waste Tris on Invisible Parts (`links visible while driving: 0`):** Put geometry budget where the pilot actually looks (cockpit, wings, gear, intake, cowling, fuselage seams).
3. **Always Verify Control-Surface & Stick Polarity Visually:** Verify ailerons, elevator, rudder, nosewheel, control stick, and sidestick directions match real aviation conventions before declaring a rig done.

## 5. Direct Applicability to SYNC-PILOT (`Godot 4.8` + `JSBSim`)
- **Already Enforced by Global Rule 8:** `qa_check.py` checks zero inside-out normals on every aircraft/airport export, and we keep `slat_L/R`, `aileron_L/R`, `flap_L/R`, `elevator`, `rudder`, `wheel_nose` polarity checked.
- **Action Item:** Visually run a quick **control-surface polarity sweep** inside Godot 4.8 on **both** `DA40NG_Trainer_v4` and `Airbus_A320neo_v2` (left stick → left aileron UP, right aileron DOWN, right rudder → trailing edge RIGHT, pull back → elevator trailing edge UP!).
- **Optimization Discipline:** Keep unseen internal engine bay/fuel cell meshes out of the runtime GLB to keep triangles lean for VR (`90 Hz`).
