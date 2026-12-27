# Video 06 — My road thought it was grass (Episode 3: Kart School & Material Bug)

## 1. Metadata
- **Filename:** `My road thought it was grass.It took three wrong guesses to find out why.Then five karts raced o.mp4`
- **Duration:** `63.4 s` | **Resolution:** `720×1280` | **Size:** `17.14 MB`
- **Episode:** Episode 3 ("Kart School")
- **Subject:** Matching track size to vehicle speed, single-switch shader/material bug debugging, rear-brake/steering spin fix, and AI pack verification (`5 karts, 0 crashes`)

## 2. Transcript & Exact Numbers
- F1 track (`3.7 km`) was too big/easy for a slow kart → built **Kart School (`1.1 km`)** with corners and hand-painted walls.
- Kart physics: **`1` gear**, **no front brakes**, **rear brakes only**; full steering at **`30 km/h`** spun it around before fix.
- Green asphalt bug: **3 wrong suspects** (`light: innocent`, `texture: innocent`, `reflection: innocent`) → **`one switch: guilty`** (`asphalt.material` had the grass flag turned on!).
- Top speed comparison: **`KART-1 = 91 km/h`** vs **`Formula One = 341 km/h`**.
- AI test: **`5` karts, `0` crashes**.
- Teaser: Episode 4 — better HUD (`video_10.md`).

## 3. Frame-by-Frame Visual Breakdown
- `00:00–00:04`: Striking before/after (`road.exe` green grass-tinted asphalt vs dark crisp textured road!).
- `00:10–00:20`: Side-by-side track sizing (`3.7 km` vs `1.1 km`) showing vehicle-class-matched environments.
- `00:22–00:28`: `physics.txt` + `first_test.log` top-down diagram showing full-lock turn at `30 km/h` snapping sideways.
- `00:30–00:36`: `asphalt.material` toggle box + `suspects.txt` elimination matrix isolating the single boolean switch.
- `00:40`: Gorgeous trackside shot — **short grass tufts + wildflowers right along concrete curb** + dense broadleaf/conifer trees + layered mountain ridge.
- `00:42–00:46`: `top_speed.exe` bar (`91 km/h` vs `341 km/h`) with crisp Episode 4 HUD preview!
- `00:48–00:54`: First-person kart POV racing close alongside 4 AI karts (`crash_report.txt`: `5 karts, 0 walls hit`) with 1-word orange `CAR` pill.

## 4. Technical Techniques & Engineering Lessons
1. **Eliminate Single-Flag Shader Bugs Systematically:** Write a quick suspect list (`lighting`, `texture`, `reflection`, `shader switch`) instead of blindly tweaking visuals when a surface looks wildly wrong.
2. **Match World Scale to Vehicle Class:** Fast jets need wide long valleys & `3,000–4,000 m` runways; slow trainers thrive on compact airfields (`960 m`).
3. **Top-Down Simple Diagrams Validate Handling Bugs Instantly:** Plotting vehicle heading/velocity arrows clarifies ground-loop/spin physics immediately.
4. **Always Verify AI Agents With Zero-Crash Sweeps:** Keep testing PPO/autopilot agents across full packs/seeds expecting `0` crashes.

## 5. Direct Applicability to SYNC-PILOT (`Godot 4.8` + `JSBSim`)
- **Already Verified Alignment:** `DA40NG → Modern_Airport_v2 (960 m)`, `A320neo → Intl_Hub_v1 (3,000 m)`. If adding `F16C_Block50_v4`, give it a dedicated high-speed `3,600+ m` airbase / valley range.
- **High Priority (Debugging Discipline):** Whenever a `WorldEnhancer` shader override looks off, check material flags first (`use_tex`, `vertex_color_use_as_albedo`, `alphaMode`, `roughness` channel) before tweaking sun/exposure.
- **Medium Priority (Physics):** Add optional **differential left/right toe braking** (`fcs/left-brake-cmd-norm` vs `right`) for realistic DA40 NG ground steering / crosswind rollout control.
- **Low Priority (Visual):** Add a few subtle **wildflower / taller dry-weed clusters** right beside the runway edge signs & distance markers (`00:40`).
