# SYNC-PILOT Master Rules

Project: `SYNC-PILOT`, Godot `4.8` Forward+, RTX 4050 Laptop `6 GB`.
Units: metres, `1:1` real-world scale, `VEX = 1.0`. Flight model: JSBSim (don't modify).
World: `220.0 × 370.0 km` (`X -112800..+107200`, `Z -200000..+170000`), `Camera3D.far = 300000`.
Locked: `FrostspineWorld_v1/`, `valencroft_blender.py`, `Valencroft_Alps_150km_3D_map.html`.
Blender target (when exporting): `5.3.1` (zero PIL, stdlib PNG packing).
Target: `60 FPS` at `1080p`, VRAM under `5 GB`.

## Workflow Rules
- **One system per task:** lighting/sky/tonemap → terrain & runway materials → haze & distance → scale objects → model detail & VFX.
- **Commit before and after** every task on the working branch (never push unless requested).
- **Never claim it looks better** without exact same-camera before/after screenshots inspected via `read_file`.
- **Verification gate per task:** `test_5maps.gd` (`25/25`), `0` shader/script errors in live Vulkan log, steady-state FPS (no `save_png` hitch), and `RENDER_VIDEO_MEM_USED`.

## Mandatory 12-Skill Realism Pipeline (DO NOT CODE WITHOUT READING FIRST)
Before writing or editing ANY mesh, prop, terrain, material, shader, lighting, camera, or environment code, **read the matching skill(s) from this exact 12-skill list** at `C:\Users\Surya\.gemini\config\skills\<skill>\SKILL.md`. Keep every task's active skill list `<= 12`. *(Runtime/test plumbing only: `blender-core` for Blender 5.3.1 CLI rules; `godot-gdscript-headless-testing` for `25/25`.)*

| Steps | Design Rule | Skill |
| --- | --- | --- |
| 1–2 | Reference, silhouette (must read in B&W), real scale & proportion | `realistic-style` |
| 3 | Procedural multi-part modeling (no blocks, capsules, or blobs) | `blender-hardsurface-modeling` |
| 4 | Close-up detail geometry (real trunks, branches, railings, girders) | `vegetation-artist` |
| 5–7 | Relief, PBR roughness/metalness breakup & procedural textures | `blender-pbr-materials` |
| 8 | Varied instancing & scattering (never identical copies) | `blender-environment-kits` |
| 9 | Environment & ground contact (shadow, dirt, wear, zero floating) | `environment-artist` |
| 10–12 | IBL, soft shadows, AO, atmosphere & fog matching weather/time | `blender-weather-fx` |
| 13 | Real reflections & refraction (water, glass, wet surfaces) | `godot-shaders` |
| 14–16 | Camera, lens, framing & clean beauty shots (no debug UI) | `blender-camera-framing` |
| 17–18 | One controlled color grade, bloom only on bright sources | `game-visuals` |
| 19 | Distance LODs & `>= 60 FPS` / `< 5 GB` VRAM budget | `lod-pipeline` |
| 20 | Before/after screenshot QA (keep only visible improvements) | `blender-asset-qa` |

### Hard Constraints
- **No effects before base shape, scale, contact, and materials pass close-up QA.**
- **No uniform flat color, no floating objects, no identical repeats.**
- **No debug UI in final beauty QA frames.**
- **State in one short line which skill(s) from the table above were opened before editing.**
