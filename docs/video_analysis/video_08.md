# Video 08 — One of these cars is old (Spot the Difference, Episode 8)

## 1. Metadata
- **Filename:** `One of these cars is old. Seven things are different. You have three seconds.No pausing. I will .mp4`
- **Duration:** `74.8 s` | **Resolution:** `720×1280` | **Size:** `17.96 MB`
- **Episode:** Episode 8 ("spot the difference")
- **Subject:** 7 micro-realism & readability upgrades that made the car + track look dramatically better *and* run faster (`259 → 268 fps`)

## 2. Transcript & Exact Numbers
1. **Wheel covers:** stood apart on two legs → now hug the tire closely.
2. **Nose:** pointy → rounded cleanly.
3. **Front wing:** many noisy tiny fins → calmer, cleaner geometry.
4. **Sparks:** constant fireworks → physically gated (`floor touches road < 1% of fast driving`).
5. **Under-car light:** shadow underside was pure black → now bounced light reveals struts, diffuser, and mechanical parts.
6. **Road cracks:** looked drawn with a thick black marker → removed fake cracks, cleaner micro-aggregate surface.
7. **Trackside building:** completely blank wall → added real windows, louvers, doors, signage, vents.
- **Performance:** **`259 fps` (before) → `268 fps` (after)** — cleaner geometry + better materials ran *faster*.

## 3. Frame-by-Frame Visual Breakdown
- `00:00–00:08`: Side-by-side comparison of old vs new open-wheel car (`#61`).
- `00:10–00:16`: Close-up of front wheel cover fitment (tight clearance wrapping tire curvature).
- `00:18–00:28`: Nose cone silhouette softening & decluttering overly noisy front-wing strakes.
- `00:30–00:36`: Diffuser/plank sparks (`sparks.log`: `floor touches road < 1% of fast driving`).
- `00:38–00:44`: **Huge lighting lesson**: split circle comparing crushed black underside/diffuser shadow vs lifted sky/ground bounce revealing every fin, arm, and bolt.
- `00:46–00:54`: Asphalt comparison — fake black marker crack removed for clean fine-grain asphalt with faint longitudinal rubber marks.
- `00:56–01:00`: Trackside garage building — blank sunlit plaster wall upgraded with dark window bays, mullions, roller doors, vents, pipes, and signage.
- `01:02–01:04`: `fps.txt` confirms `259 → 268` fps while racing multi-car pack.
- `01:06–01:08`: Cockpit preview (`episode 9`) showing live steering-wheel display (`112 / 2`, `148 / 3`, shift LEDs, `+0.000`).

## 4. Technical Techniques & Engineering Lessons
1. **No Crushed Black Shadows:** Ground/asphalt bounce in sky reflections & ambient light makes dark undersides (wheel wells, suspension, diffusers, gear bays) readable without cheap fill lamps.
2. **Physically Gated FX Only:** Gate sparks/smoke/trails strictly on real physical contact/thresholds (`< 1%`), never continuous eye-candy spam.
3. **Declutter Over-Noisy Detail:** Fewer, better-proportioned shapes beat scattered micro-fins — higher visual clarity *and* better FPS (`259 → 268`).
4. **No Thick Cartoon Cracks:** Procedural thick dark lines scream "fake shader"; subtle fine mineral aggregate + longitudinal wear beats bold cracks.
5. **Audit Every Building Face:** Check rear/side walls of buildings for completely blank expanses; dress with bays, doors, louvers, pipes, signs.

## 5. Direct Applicability to SYNC-PILOT (`Godot 4.8` + `JSBSim`)
- **High Priority (Lighting):** Lift `ground_color` slightly in `airport_sky.gdshader` / test DA40 & A320 underside gear bays so undercarriage shadows reveal struts, brake lines, and doors instead of crushing to black.
- **High Priority (FX):** Gate **tire touchdown smoke**, **tailstrike sparks** (only when `tailstrike` pitch/AGL triggers!), and **wingtip/engine condensation** strictly on real JSBSim physical state.
- **Medium Priority (Assets):** Audit `Modern_Airport_v2` / `Intl_Hub_v1` hangar/cargo/ATC-base side walls for blank expanses (add windows/vents/doors/signage if any show bare).
- **Medium Priority (Cockpit):** Follow Episode 8's live steering-wheel OLED example with crisp **live `SubViewport` G1000 / A320 PFD-ND-ECAM** screens inside the 3D cockpit.
