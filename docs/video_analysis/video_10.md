# Video 10 — Somebody said my game needs a good HUD (Episode 4)

## 1. Metadata
- **Filename:** `Somebody said my game needs a good HUD.Rude. But fair.The old one- grey boxes, a volume slider m.mp4`
- **Duration:** `68.0 s` | **Resolution:** `720×1280` | **Size:** `14.07 MB`
- **Episode:** Episode 4 (HUD redesign)
- **Subject:** Replacing crude grey boxes, mid-race volume slider, and keybind walls with clean corner-anchored motorsport HUD, 1-word proximity alert, live wheel screen, and results card

## 2. Transcript & Exact Numbers
- **Old HUD:** 4 grey boxes, a volume slider mid-race, and 2 full lines of keyboard instructions (even left in Turkish!).
- **New HUD:** Left running order (driver + gap), right lap time + track map, bottom-right speed + gear + shift LEDs.
- **Proximity warning:** word count = **`1`** (`CAR` badge right next to the car!).
- **Wheel screen bug:** painted placeholder `"N"` stayed visible behind live gear **`4`** at **`300 km/h`** → removed painted placeholder completely.
- **End-of-race screen:** sleek dark results table with winner, times, gaps, points, `RACE AGAIN`, `RACE SETUP`, `MAIN MENU`.
- **Next episode teaser:** Episode 5 — car forgets how to drive in a straight line (determinism bug).

## 3. Frame-by-Frame Visual Breakdown
- `00:02–00:12`: Old HUD (`old_hud.jpg`) — washed translucent grey boxes, raw `+/- SES KAPALI` volume slider, cluttered keyboard hint string at bottom.
- `00:16–00:28`: New HUD — dark translucent crisp sans/mono corner cards, warm orange accent for **active player row / player dot on minimap**, white-outlined **track minimap** in top-right, bottom-right compact speed/gear/RPM LED strip, zero mid-screen clutter!
- `00:30–00:36`: Cockpit view with **1-word orange `CAR` proximity pill** positioned spatially near the threat — zero text noise.
- `00:38–00:50`: Baked `"N"` ghosting underneath live digits (`old_cockpit.jpg`) → clean **100% live OLED** (`140 km/h`, `3`, `9658 RPM`, `+0.000`, `45/43/58/56`).
- `00:56`: Sleek dark-themed **Results Modal** (`YOU WON THE RACE`) with structured table and clear action buttons (`RACE AGAIN`, `RACE SETUP`, `MAIN MENU`).

## 4. Technical Techniques & Engineering Lessons
1. **Never Put Settings/Manuals Inside Active Gameplay HUD:** Tuck volume, keybinds, weather, faults, and sliders inside a collapsible menu/pause overlay — keep flying/racing screens pure!
2. **Edge-Anchor + Single Accent Color:** Compact dark translucent corner widgets with ONE bold accent (orange/amber/cyan) keep `85%+` of the viewport unobstructed and readable over bright sky or dark night.
3. **Minimap Situational Awareness:** Simple crisp 2D vector outline of the course/runway + dot/arrow eliminates spatial confusion instantly.
4. **1-Word Threat Badges:** Short high-contrast pills (`STALL`, `SINK`, `BANK`, `GRASS`, `WIND`) communicate faster than sentences under high cognitive workload.
5. **Polished Post-Run Scorecard:** Structured results card (`FLY AGAIN`, `SETUP`) makes every landing feel rewarding and repeatable for academic experiments.

## 5. Direct Applicability to SYNC-PILOT (`Godot 4.8` + `JSBSim`)
- **High Priority (UI):** Upgrade Godot's default grey `PanelContainer` `TopBar` + long `TelemetryBar` to **clean dark-glass corner widgets** with a single accent color (`#FF8C2A` / `#38BDF8`) and move key hints/audio/settings neatly into the collapsible `SimPanel`.
- **High Priority (Navigation):** Add a crisp **top-right Runway / ILS Approach Minimap** (`Control._draw()` — runway strip, extended centerline, glideslope/distance-to-TDZ, aircraft heading arrow, wind vector arrow!).
- **High Priority (Safety):** Use **1-word threat pills** (`STALL`, `SINK`, `BANK`, `EXCURSION`, `GRASS`, `ENG1`, `ENG2`) matching cognitive shared-autonomy low-clutter design.
- **Medium Priority:** Upgrade the compact touchdown toast inside `PfdHud` to a sleek **Post-Flight Landing Scorecard Modal** (`FLY AGAIN`, `NEW SCENARIO`, `REPLAY`) showing sink fpm, centerline err, TDZ offset, and approach RMSE.
