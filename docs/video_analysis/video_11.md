# Video 11 — This is a straight road (Fixed Timestep Determinism, Episode 5)

## 1. Metadata
- **Filename:** `This is a straight road.The car disagrees.Same car. Same track. Same code. New computer.The fix .mp4`
- **Duration:** `67.4 s` | **Resolution:** `720×1280` | **Size:** `17.56 MB`
- **Episode:** Episode 5 (Determinism & Fixed Timestep)
- **Subject:** Same car, same track, same code — broke catastrophically on a new machine because `Fixed Timestep` reverted from `0.005 s (200 Hz)` to default `0.02 s (50 Hz)`

## 2. Transcript & Exact Numbers
- Before (old computer): **`57 s`** lap, straight and planted.
- New computer (`same car, same track, same code`): **`133.6 s`** lap, **`13 s`** on the grass, launching airborne from wild oscillation.
- Physics rate: **`200 checks/sec` (`0.005 s`)** vs **`50 checks/sec` (`0.02 s`, `2 m` blind per step at top speed!)**.
- The fix (`TimeManager.diff`): `- step: 0.02` → **`+ step: 0.005`** (`1 line`).
- Result after fix: **`56.6 s` lap, `0 s` on grass**.
- Teaser: Episode 6 — 6-gear kart (`video_01.md`).

## 3. Frame-by-Frame Visual Breakdown
- `00:00–00:16`: Identical car flipping wildly off a straight road on the new computer (`lap_times.csv`: `57 s → 133.6 s`, `on the grass: 13 s`).
- `00:18–00:36`: Brilliant animated step diagram showing `200 Hz` tight green dots vs `50 Hz` sparse red dots (`2 m, blind`) causing late steering correction → classic diverging oscillation.
- `00:38–00:44`: `project_settings.exe` showing `Fixed Timestep = 0.02` reverted to default.
- `00:46–00:56`: **`1 line` diff** restores `56.6 s` lap, `0 s` grass, rock-solid cockpit POV.
- `00:58–01:02`: Preview of #24 shifter kart (6 gears, exposed engine/radiator, crisp helmeted driver).

## 4. Technical Techniques & Engineering Lessons
1. **Explicitly Lock Physics `dt` in Code & Assert It:** Stiff suspensions, landing gear springs, and PID/SAS dampers blow up with lag-induced oscillation if `dt` silently drifts to engine defaults (`0.02 s`).
2. **Never Trust Project-Level Unversioned Defaults Across Machines:** Check physics rate directly inside automated tests (`assert abs(dt - 1/120) < 1e-6`).
3. **Separate Render Rate from Physics Substeps:** Keep physics sub-stepping fixed (`120–240 Hz`), interpolate poses visually (`render_pos.lerp`), regardless of GPU FPS.

## 5. Direct Applicability to SYNC-PILOT (`Godot 4.8` + `JSBSim`)
- **Already Verified Alignment:** Both `physics_server.py` and `ai/envs/jsbsim_env.py` explicitly call `fdm.set_dt(1.0 / 120.0)` and `main.gd` smoothly interpolates poses independently of render FPS.
- **High Priority (Hardening):** Add explicit `assert abs(r.fdm.get_delta_t() - 1.0/120.0) < 1e-7` to `test_flight_checks.py`, lock `physics/common/physics_ticks_per_second=120` in `sync_pilot_godot/project.godot`, and check **A320 gear-spring stability at `240 Hz`** if ever tuning stiff touchdown bounces!
- **Note for Smart-Glove / HITL (`Phase 3–5`):** Log `dt` and loop jitter (`ms`) alongside every `ControlFrame` so latency-induced pilot-induced oscillation (PIO) is measurable on any PC.
