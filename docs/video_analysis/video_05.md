# Video 05 — I turned the wheel a little (Spin Tests & Lying Shadow Setting)

## 1. Metadata
- **Filename:** `I turned the wheel a little. Now I’m facing the other way.Send this to the friend who hides behi.mp4`
- **Duration:** `55.3 s` | **Resolution:** `720×1280` | **Size:** `15.43 MB`
- **Subject:** Automated stability test harness (`32` tests → `8` spins → `0`), discovering a UI "Shadows: High" setting that was never wired up, and slipstream aerodynamics (`+17 km/h`)

## 2. Transcript & Exact Numbers
- Slight steering input spun the car completely backwards → assumed driver error at first.
- Automated test grid: **`32` tests → `8` spins (before) → `0` spins (after fix)**.
- Audit of suspicious settings: menu said **`shadows: High`**, pixel-diff highlighted **pink flickering shadow edges** — the high-quality shadow setting was **never actually turned on since day one**!
- Aerodynamics showcase: trailing car in slipstream gets **`+17 km/h`** for free (real wake/drag reduction, HUD pill `SLIPSTREAM`).
- Teaser: rebuilding the car from scratch next episode (blocky red proxy preview at `00:48`).

## 3. Frame-by-Frame Visual Breakdown
- `00:00–00:04`: Snap oversteer spin off track into grass wall.
- `00:06–00:10`: Clean flat test-grid proving ground running **`32` automated steering tests**, before/after swipe showing `8` spins eliminated.
- `00:16–00:22`: Pixel-level **pink flicker diff mask** exposing jagged shimmering shadows even though the menu claimed `High` (`really: never on`).
- `00:26–00:36`: Identical cars A/B, blue airflow streaks behind lead car, trailing car gains **`+17 km/h`**.
- `00:54`: Dark curved **skid marks** laid onto tarmac where the car spun.

## 4. Technical Techniques & Engineering Lessons
1. **Never Blame the Pilot Before Running Automated Sweeps:** Build a deterministic headless test matrix (`32+` maneuvers) to separate real stability bugs from pilot input.
2. **Verify Every UI Setting Changes the Real Engine Property:** UI menus silently lie (`menu: High`, `really: never on`) unless a test reads back the actual runtime value (`RenderingServer` / JSBSim property).
3. **Pixel-Flicker Mask Debugging:** Comparing consecutive frames highlights shimmering shadow aliasing immediately.
4. **Visible Physics History:** Tire skid marks and aerodynamic wake/airflow cues turn invisible math into immediately readable intuition.

## 5. Direct Applicability to SYNC-PILOT (`Godot 4.8` + `JSBSim`)
- **High Priority (Testing):** Expand `fuzz_nan.py` / `test_flight_checks.py` into a **32-scenario flight envelope matrix** (DA40NG & A320: steep turns, slips, stalls, crosswind takeoffs/landings, grass excursions, OEI engine-out, flap/gear jams) asserting `0` crashes/spins/NaNs and verifying every HUD/WS toggle actually updates JSBSim/Godot state.
- **High Priority (Shadow Check):** Double-check `directional_shadow_atlas_size` + `RenderingServer.directional_soft_shadow_filter_set_quality` across our future Godot Graphics Settings menu (`Serion89/gamedev/scripts/godot/graphics_settings.gd`) — assert no shimmering shadow edges on wingtips and canopy!
- **Medium Priority (Immersion):** Spawn subtle **touchdown tire skid decals** on the runway at main-gear WOW contact points.
