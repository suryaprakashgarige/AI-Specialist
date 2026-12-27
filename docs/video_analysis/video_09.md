# Video 09 — Same track. Same corner. Same camera. (Episode 7: World Upgrade)

## 1. Metadata
- **Filename:** `Same track. Same corner. Same camera.Before- about 400 trees, each one three cones on a stick.Af.mp4`
- **Duration:** `72.6 s` | **Resolution:** `720×1280` | **Size:** `17.27 MB`
- **Episode:** Episode 7 (World & Environment Realism)
- **Subject:** Upgrading trackside environment from cone trees, golf-course grass, smooth tarmac, and sky hole to dense mixed forest, layered mountains, high-frequency ground textures, and weathered curbs

## 2. Transcript & Exact Numbers
- **Before:** ~`400` trees, each 3 cones on a stick; flat horizon ending; striped golf-course grass; smooth plastic road; clean new curbs; hole in sky.
- **Grass detail:** **`892` blades/patch (before) → `356,622` blades/patch (after)** (dry spots, bare dirt, worn edges — "worse, on purpose").
- **Road aggregate:** **`670` stones/patch (before) → `234,080` stones/patch (after)**.
- **Curbs:** intentionally aged & scuffed ("old, on purpose").
- **Sky fix:** closed a visible seam/hole in the sky dome (`00:48`) + drifting clouds.
- **Laptop benchmark (`the_bill.txt`):** slowest run **`89 fps → 69 fps`** ("trees are heavy").
- **Next teaser:** Episode 8 (`7` changes; `2` not even on the car — covered in `video_08.md`).

## 3. Frame-by-Frame Visual Breakdown
- `00:00–00:28`: Same camera before/after comparison — ~400 cone trees replaced by thousands of dense multi-species broadleaf & pine trees + multi-layered hazy blue mountains closing the horizon.
- `00:30–00:36`: Dry straw spots & bare earth patches break up repetitive green stripes (`one_patch_of_grass.png`: `892 → 356,622` blades).
- `00:38–00:40`: Fine mineral stone aggregate (`one_patch_of_road.png`: `670 → 234,080` stones).
- `00:42–00:46`: Aged/scuffed red-and-white curbs instead of brand-new plastic paint.
- `00:48–00:52`: Bright seam/hole in the sky dome fixed with seamless sky + drifting clouds.
- `00:54–01:00`: Transparent laptop FPS cost readout (`89 → 69 fps`).
- `01:08–01:10`: Close-up grass tufts & wildflowers right next to track shoulder (`grass: do not touch`).

## 4. Technical Techniques & Engineering Lessons
1. **"Worse, On Purpose" Realism:** Adding dry spots, dirt, wear, scuffing, and subtle imperfection immediately defeats the sterile "AI-made / plastic" look.
2. **Ultra-Fine Texture Frequency Density:** High-detail grass (`356k` blades/patch) and asphalt aggregate (`234k` stones/patch) look photographic only when filtered cleanly (mipmaps / `fwidth`) so grazing angles don't Moiré.
3. **Close Every Horizon & Sky Seam:** Never leave a flat terrain drop-off or sky dome gap visible from gameplay elevation.
4. **Always Publish the Real FPS Bill:** Track the **slowest** run (`89 → 69 fps`, or our `slow1_ms <= 16.70 ms` gate) honestly after every visual pass.

## 5. Direct Applicability to SYNC-PILOT (`Godot 4.8` + `JSBSim`)
- **Already Implemented & Verified (`world_v3`):**
  - Replaced legacy cone trees with chunked `MultiMeshInstance3D` broadleaf + pine + bush forest strictly outside fences & ILS corridors.
  - Added 360° 3-layer ridged-fBm mountain rings with wide approach valleys.
  - Added `airfield_grass.gdshader` (olive/straw/bare-dirt/damp breakup) + `GrassTufts` culled at `95 m`.
  - Added `runway_asphalt.gdshader` (`fwidth` anti-aliased non-`sin()` mineral aggregate + wear) and `weathered_paint.gdshader`.
  - Added `airport_sky.gdshader` (seamless multi-octave clouds + night stars, zero sky hole).
  - Verified `4.80 ms` median / `15.01 ms` slowest 1% (`chase_rwy09`), all 4 views `< 16.70 ms`.
- **Follow-Up Opportunity:** Bake a crisp `2048×2048` high-frequency grass/aggregate detail texture set (matching `356k` blades / `234k` stones look at 0 extra ALU cost!) and repeat this pass for `Intl_Hub_v1` + A320neo!
