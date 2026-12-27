# Reference Video Analysis Index (13 Videos)

- **Source folder:** `C:\Users\Surya\Downloads\Videos`
- **Output folder:** `c:\AI_Specialist\docs\video_analysis\`
- **Method:** Inspect each video in full via `read_file` (`VideoOptions`: `frames` + `transcript`, `FPS=0.5`, `medium` resolution, ~41–75 s each → ~21–38 frames/video). Save **immediately after each video** to `video_XX.md` and mark status `done` here so zero findings are lost if context compacts.
- **Per-video report template (`video_XX.md`):**
  1. Metadata (filename, duration, resolution, size, series episode if visible)
  2. Full transcript summary (exact numbers & claims preserved)
  3. Frame-by-frame visual breakdown (before/after diffs, HUD/code/overlay stats)
  4. Technical techniques & engineering lessons (physics, rendering, modeling, UI/HUD, tooling, bugs & root causes)
  5. Direct applicability to **SYNC-PILOT (`Godot 4.8` + `JSBSim` + `DA40NG` / `A320neo` / `F-16C`)** (concrete actionable items, prioritized)

## Checklist & Progress

| # | Duration | Size | Short Title | Status | Saved File |
| --- | --- | --- | --- | --- | --- |
| 01 | `64.6 s` | `12.04 MB` | I built a faster go-kart (6 gears) | `done` | `video_01.md` |
| 02 | `64.4 s` | `11.95 MB` | I built a go-kart (102 parts) | `done` | `video_02.md` |
| 03 | `64.1 s` | `12.26 MB` | Asked AI to make a huge game (v0 status) | `done` | `video_03.md` |
| 04 | `73.6 s` | `14.94 MB` | Sat in my own race car (hands, cockpit) | `done` | `video_04.md` |
| 05 | `55.3 s` | `15.43 MB` | Turned wheel a little (physics / spin) | `done` | `video_05.md` |
| 06 | `63.4 s` | `17.14 MB` | My road thought it was grass (surface bug) | `done` | `video_06.md` |
| 07 | `43.8 s` | `6.26 MB` | Nobody is flying this jet (flight sim pilot) | `done` | `video_07.md` |
| 08 | `74.8 s` | `17.96 MB` | One of these cars is old (7 changes, Ep 8) | `done` | `video_08.md` |
| 09 | `72.6 s` | `17.27 MB` | Same track, same corner (Ep 7: world) | `done` | `video_09.md` |
| 10 | `68.0 s` | `14.07 MB` | Needs a good HUD | `done` | `video_10.md` |
| 11 | `67.4 s` | `17.56 MB` | Straight road, car disagrees (determinism) | `done` | `video_11.md` |
| 12 | `41.3 s` | `6.27 MB` | This is an F-16, technically (flight sim) | `done` | `video_12.md` |
| 13 | `73.0 s` | `13.67 MB` | Race car has no wings (physics) | `done` | `video_13.md` |

## Processing Order (Priority: Flight Sim & Highest SYNC-PILOT Impact First)
1. **Batch 1 — Flight Sim (Direct hit):** `#07`, `#12`
2. **Batch 2 — Polish, Cockpit & HUD:** `#08`, `#04`, `#10`, `#09` *(save earlier Ep 7 analysis + extra detail)*
3. **Batch 3 — Physics & Bug Lessons:** `#05`, `#06`, `#11`, `#13`
4. **Batch 4 — Origins & Procedural Parts:** `#01`, `#02`, `#03`
5. **Final Deliverable:** `MASTER_SYNTHESIS.md` — consolidated architecture, visual, physics, cockpit, HUD, and bug-prevention playbook mapped straight onto **SYNC-PILOT**.
