# Video 07 — Nobody is flying this jet

## 1. Metadata
- **Filename:** `Nobody is flying this jet.I’m making a flight simulator with Claude, and we forgot the pilot. We.mp4`
- **Duration:** `43.8 s` | **Resolution:** `720×1280` | **Size:** `6.26 MB`
- **Engine / Tools shown:** Blender (pilot modeling) + Unreal Engine (flight sim showcase)
- **Subject:** F-16 flight simulator — procedural pilot, NASA wind-tunnel physics, takeoff/landing calibration, cockpit teaser

## 2. Transcript & Exact Numbers
- Jet was flying with `0` pilots → modeled a pilot in Blender (`suit: on`, `straps: on`, `helmet: on`, `face: none`).
- Dynamic pilot animation: **looks into the turns**, and at **9 G's, his head drops**.
- Physics source: **real NASA wind-tunnel data** (`source.txt`: `paper / data`).
- Takeoff speed bug → fix: **`245 knots` (before) → `172 knots` (now)**.
- Landing: fiery explosion re-enactment before → **`3 degrees` approach, nose up flare, touchdown in one piece**.
- Next episode teaser: cockpit has **`274` controls** (switches, dials, gauges, MFDs).

## 3. Frame-by-Frame Visual Breakdown
- `00:00–00:04`: Empty F-16 ejection seat (`ACES II` style with yellow/black hazard stripes) framed inside frameless bubble canopy; super crisp fuselage **panel seams, fasteners, stencil decals** ("AVIONICS BAY / NO PUSH", red warning triangle).
- `00:06–00:10`: Wireframe seated pilot mesh (`Blender`) → tan harness/straps, G-suit leg pads, boots → close-up helmet with dark glossy **tinted visor** reflecting sky + ribbed **oxygen hose** (no face required!).
- `00:12–00:16`: Pilot seated in Unreal Engine cockpit; **subtle head yaw looking into bank turns** + downward pitch drop simulating 9 G load.
- `00:18`: F-16 rear **turkey-feather exhaust nozzle** macro showing heat-tarnished dark bronze/brown metallic streaks over hazy desert terrain.
- `00:20–00:26`: Runway takeoff roll on desert strip with scattered scrub bushes & distant mountain range; nose pitches up cleanly at **`172 kt`** (vs `245 kt` before).
- `00:28–00:34`: Explosion gag ("landing: before") → stabilized `3°` glideslope approach over piano keys → nose-up touchdown with **visible white tire-smoke plume** behind main wheels!
- `00:38–00:40`: High-detail **cockpit shot**: center pedestal with crisp backlit **standby gauges (ADI, altimeter, airspeed, RPM/oil/nozzle)**, yellow/black ejection pull handle, left **MFD** with crisp HUD/radar graphics, side-console toggle switches/radio frequency readout (`118.000` / `251.000`).

## 4. Technical Techniques & Engineering Lessons
1. **Helmeted Pilot Shortcut:** Skips uncanny-valley faces completely — dark reflective visor + oxygen mask + hose reads photoreal at cockpit/external distance.
2. **Diegetic G-Force Feedback:** Subtle pilot head turn-into-roll + G-load head droop conveys acceleration & turn intent immediately in chase/orbit cams.
3. **Wind-Tunnel Validation:** Never settle for "it flies" — benchmark real `V_LOF` (`245 → 172 kt`) and stabilized `3°` flare/touchdown.
4. **Touchdown Juice:** Even one simple **white tire-smoke puff** at main gear WOW makes landings look 5× more physical and visceral.
5. **Close-Up Aircraft Detail:** Fuselage **panel lines, rivets/fasteners, stencils, heat-tinted exhaust petals**, and crisp **backlit cockpit gauges** carry realism up close.
6. **Note on Cockpit Scope:** `274` interactive controls showcase real sim depth — prioritize core flight-essential switches & crisp glass/analog instruments first before decorative breakers.

## 5. Direct Applicability to SYNC-PILOT (`Godot 4.8` + `JSBSim`)
- **High Priority (Quick Win):** Add **main-gear touchdown tire smoke** (`GPUParticles3D` triggered on `onGround` transition!) and a **pilot figure with turn-look + G-load head tilt** inside `DA40NG_Trainer_v4` & `Airbus_A320neo_v2` (and `F16C_Block50_v4`).
- **High Priority (Visual):** Bring **aircraft exterior detail parity** (crisp panel decals, stenciling, metallic exhaust heat tint, clearcoat reflection probe) into Godot 4.8.
- **High Priority (Cockpit):** Replace static baked cockpit screens with **live `SubViewport` glass instruments** (G1000 / A320 PFD-ND-ECAM / F-16 MFD) plus crisp standby gauges.
- **Already Verified Alignment:** Our `test_flight_checks.py` enforces exact `3°` approach trim and realistic `V_LOF` (`DA40 NG: 60.3 kt`, `A320: 152.2 kt`).
