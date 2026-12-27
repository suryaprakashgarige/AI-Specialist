# Video 04 — I finally sat in my own race car (Cockpit POV, Episode 9)

## 1. Metadata
- **Filename:** `I finally sat in my own race car. There were some problems.1. The hands. Burnt pretzels.2. A flo.mp4`
- **Duration:** `73.6 s` | **Resolution:** `720×1280` | **Size:** `14.94 MB`
- **Episode:** Episode 9 ("I finally sat in my own race car")
- **Subject:** First-person cockpit inspection — hands/gloves, floating prop bug, live instrument screen replacing baked wallpaper, labeled buttons, eye-point visibility, and seat Height/Tilt sliders

## 2. Transcript & Exact Numbers
- **Problem 1 (Hands):** Looked like "burnt pretzels" → replaced with actual racing gloves with **wrinkles & stitched seams**.
- **Problem 2 (Floating stick):** Blue stick floating in cockpit → driver's drink tube detached from nothing → removed/stowed.
- **Problem 3 (Screen):** Showed **two gears at once** because a static `"N"` was painted on the texture like wallpaper behind the live digit → replaced with **100% live screen** (speed, gear, lap time, tire temps).
- **Problem 4 (Buttons):** Blank shapes → crisp labeled buttons (`RAD`, `BOX`, `PIT`, `OT`, `ACK`, colored anodized knobs).
- **Problem 5 (Road visibility):** Halo/top bar blocked sightline → moved camera to true **driver's eyes** and raised top bar **`+3 cm`**, plus added **Seat Height & Tilt sliders** (`Height: -3`, `Tilt: +15°`).
- **Performance cost:** **`250 fps → 245 fps`** (`-5 fps`, `worth it: yes`).

## 3. Frame-by-Frame Visual Breakdown
- `00:00–00:04`: Before vs After cockpit POV — massive jump in clarity, wheel detail, gloves, sightline, and lighting.
- `00:08–00:16`: Dark crumpled "pretzel" hands replaced by stitched pale-grey suede racing gloves with **#61** cuff printing and finger crease normal detail.
- `00:18–00:20`: Floating cyan tube clipped straight into cockpit air — immediately obvious from POV, invisible from chase cam.
- `00:22–00:34`: Baked `"N"` ghosting directly underneath live `2 / 3 / 4` gear indicator → replaced by razor-sharp **100% live OLED** showing `KM/H`, gear, delta, lap time, RPM LED strip, `45/43/58/56` tire temps, `DRS`.
- `00:38–00:40`: Labeled crisp physical buttons + colored anodized rotary dials + crisp carbon weave bezel.
- `00:44–01:02`: Red sightline box showing obstructed track vs raised halo bar `+3 cm` + **interactive `cockpit_camera` panel (`Height`, `Tilt` sliders)**.
- `01:04–01:08`: `fps.txt`: `250 → 245 fps` (`-2%` frame cost for full live cockpit upgrade).

## 4. Technical Techniques & Engineering Lessons
1. **Always Audit From First-Person POV:** Floating tubes, clipped interior walls, inverted gauges, and blocked runway sightlines only show up from the pilot's seat.
2. **Never Draw Live Digits Over Static Baked Screens:** Wipe the baked texture to a clean black frame and render 100% live inside a `SubViewport` texture (`G1000`, `PFD/ND/ECAM`).
3. **Give Pilots Seat Calibration Controls:** Simple `Seat Height` and `Seat Tilt` sliders solve every player's sightline preference immediately — and double as VR eye-point calibration!
4. **Tactile Micro-Materials:** Wrinkled glove fabric, woven carbon bezels, brushed metal, and labeled crisp buttons sell photorealism up close at tiny GPU cost (`~2%`).

## 5. Direct Applicability to SYNC-PILOT (`Godot 4.8` + `JSBSim`)
- **High Priority:** Replace static baked cockpit screen PNGs (`DA40NG_Trainer_v4` G1000 PFD/MFD + `Airbus_A320neo_v2` 6 screens) with **100% live `SubViewport` textures** (NO ghosting baked text underneath!).
- **High Priority (Quick Win):** Add **`Seat Height` and `Seat Tilt` sliders** to Godot's Sim Panel for cockpit POV (and reuse for OpenXR VR recenter/calibration!).
- **Medium Priority:** Inspect `DA40NG_Trainer_v4`, `Airbus_A320neo_v2`, and `F16C_Block50_v4` closely from pilot POV at full zoom for any floating objects, sightline blockages (glareshield/window pillars), or blurry button labels.
- **Medium Priority:** Keep live pilot gloves/hands crisp when adding a pilot mesh (Phase 3 smart-glove VR embodiment).
