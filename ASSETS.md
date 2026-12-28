# ASSETS.md — External & Real-Data Asset Provenance Log

Every third-party texture, HDRI, 3D model, elevation dataset, aerial imagery tile,
or plugin added on branch `fix/visuals-pass3` MUST be CC0 / public domain (or
pre-approved in `.agents/rules/photoreal.md`) and logged below with its exact URL,
license, local path, and usage.

| Asset | Source / Provider | URL | License | Local Path | Used In | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Terrain3D v1.1.0-stable | TokisanGames (GitHub) | https://github.com/TokisanGames/Terrain3D/releases/download/v1.1.0-stable/Terrain3D_v1.1.0-stable.zip | MIT | `sync_pilot_godot/addons/terrain_3d/` | Step 3 — `Intl_Hub_v1` `8×4 km` clipmap terrain | Installed |
| USGS 3DEP Elevation (`512×256` F32) | U.S. Geological Survey / National Map | https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer | U.S. Federal Public Domain | `sync_pilot_godot/assets/terrain_data/hub_3dep_8x4km_farm.tif` | Step 3 — `8×4 km` Hub terrain relief (center `40.34, -88.45`, flat rural US farmland, fictional airport name) | Active |
| USGS Imagery Only Orthoimagery (`2048×1024`) | U.S. Geological Survey / National Map (NAIP-derived) | https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer | U.S. Federal Public Domain | `sync_pilot_godot/assets/terrain_data/hub_naip_8x4km_farm.jpg` → `hub_ortho_8x4km.png` | Step 3 — `8×4 km` Hub macro terrain imagery | Active |
| `Grass004` (1K Color, NormalGL, Roughness, AO) | ambientCG | https://ambientcg.com/view?id=Grass004 | CC0 1.0 | `sync_pilot_godot/assets/pbr_cc0/Grass004/` | Step 3 — `terrain3d_hub.gdshader`, `airfield_grass.gdshader`, `coastal_terrain.gdshader` | Active |
| `grass_ground` (1K Diff, NormalGL, Rough, AO) | Poly Haven | https://polyhaven.com/a/grass_ground | CC0 1.0 | `sync_pilot_godot/assets/pbr_cc0/grass_ground/` | Step 3 — `terrain3d_hub.gdshader`, `airfield_grass.gdshader`, `coastal_terrain.gdshader` | Active |
| `farm_soil` (1K Diff, NormalGL, Rough, AO) | Poly Haven | https://polyhaven.com/a/farm_soil | CC0 1.0 | `sync_pilot_godot/assets/pbr_cc0/farm_soil/` | Step 3 — `terrain3d_hub.gdshader`, `airfield_grass.gdshader` | Active |
| `aerial_asphalt_01` (1K Diff, NormalGL, Rough, AO) | Poly Haven | https://polyhaven.com/a/aerial_asphalt_01 | CC0 1.0 | `sync_pilot_godot/assets/pbr_cc0/aerial_asphalt_01/` | Step 3 — `runway_asphalt.gdshader` | Active |
| `asphalt_02` (1K Diff, NormalGL, Rough, AO) | Poly Haven | https://polyhaven.com/a/asphalt_02 | CC0 1.0 | `sync_pilot_godot/assets/pbr_cc0/asphalt_02/` | Step 4 — `Mat_Asphalt_Road` world-triplanar override (City North / E-W Approaches) | Active |
| `brushed_concrete` (1K Diff, NormalGL, Rough, AO) | Poly Haven | https://polyhaven.com/a/brushed_concrete | CC0 1.0 | `sync_pilot_godot/assets/pbr_cc0/brushed_concrete/` | Staged (apron optional) | Downloaded |
| `dirty_concrete` (1K Diff, NormalGL, Rough, AO) | Poly Haven | https://polyhaven.com/a/dirty_concrete | CC0 1.0 | `sync_pilot_godot/assets/pbr_cc0/dirty_concrete/` | Step 4 — `Mat_Concrete_Industrial`, `Mat_Concrete_Infra`, `TechPark_GroundPad`, `Downtown_GroundPad` | Active |
| `cliff_side` (1K Diff, NormalGL, Rough, AO) | Poly Haven | https://polyhaven.com/a/cliff_side | CC0 1.0 | `sync_pilot_godot/assets/pbr_cc0/cliff_side/` | Step 3 — `coastal_terrain.gdshader` (triplanar); Step 6 coast | Active |
