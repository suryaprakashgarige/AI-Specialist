# Video 03 — I can’t make games. So I asked AI to make a huge one. (Episode 1)

## 1. Metadata
- **Filename:** `I can’t make games. So I asked AI to make a huge one.Current status- one car, one track, zero fo.mp4`
- **Duration:** `64.1 s` | **Resolution:** `720×1280` | **Size:** `12.26 MB`
- **Episode:** Episode 1 (Origin / Vertical Slice in `03:44`!)
- **Subject:** Shipping a complete playable vertical slice in `< 4 hours` (`1 car, 1 track`), steering polarity bug (`left → wheel turned right`), AI rival crash bug, and iterative episode roadmap

## 2. Transcript & Exact Numbers
- Built first playable race (`1` car, `1` track, full pack) in **`03:44` (`< 4 hours`)** from first message.
- **Bug #1:** Turned left → steering wheel turned right (**inverted polarity!**).
- **Bug #2:** Two AI rivals locked together and drove straight off the track into the barrier.
- **Roadmap (`plan.txt`):** `[x] 1 car`, `[x] 1 track`, `[ ] go-karts`, `[ ] career mode`, `[ ] Formula One`.

## 3. Frame-by-Frame Visual Breakdown
- `00:00–00:16`: Crude red `vroom` proxy vs high-LOD `#61` open-wheeler (`its_car.blend` — matte tread/glossy rim contrast, carbon wishbones, halo, clearcoat livery).
- `00:20–00:24`: Cockpit POV highlighting inverted steering polarity (`ME: <-` vs `WHEEL: ->`).
- `00:26–00:30`: Two AI cars colliding and sliding off into gravel trap together.
- `00:32`: First playable race grid (`timer.exe: 03:44`) — cone trees & clean asphalt visible in Ep 1 before Ep 7's forest/mountain/grass overhaul!
- `00:38–00:54`: `plan.txt` progression checklist + Ep 4 HUD preview running smoothly behind it (`132 km/h 3`, `205 km/h 5`, `170 km/h 4`).

## 4. Technical Techniques & Engineering Lessons
1. **Ship One End-to-End Playable Slice First:** Don't stall building 6 cars/airports before 1 complete loop works visually, physically, and interactively.
2. **Test Polarity & AI Early:** Check stick/yoke/wheel/control-surface signs *immediately* from cockpit POV and test AI collision/envelope recovery early.
3. **Iterative Layered Quality:** Ep 1 (working slice) → Ep 3 (matched scale + material bug) → Ep 4 (HUD) → Ep 5 (fixed timestep) → Ep 7 (world/forest/mountains/textures) → Ep 8 (micro-realism/shadow bounce/FX gating) → Ep 9 (cockpit POV/live screen/seat sliders) → Ep 10 (progression!).

## 5. Direct Applicability to SYNC-PILOT (`Godot 4.8` + `JSBSim`)
- **Validates Our Exact Current Phase:** `SYNC-PILOT` has cleared the Ep 1 (`vertical slice`) & Ep 7 (`world/forest/mountains/grass/asphalt/sky`) milestones — our biggest immediate leverage is now **Ep 9 (live 3D SubViewport cockpit screens + seat sliders + POV audit)**, **Ep 4 (edge-anchored dark HUD + minimap + 1-word threat pills)**, **Ep 8 (underside bounce light + physically gated tire smoke/tailstrike FX)**, **Ep 5 (assert `120 Hz` physics `dt` everywhere)**, and **F-16 Ep 1–2 (input calibration UI + pilot head physics + threshold lights)**!
