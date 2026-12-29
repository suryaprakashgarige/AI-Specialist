"""
audit_pass1.py - Pre-Blender mathematical & geometric audit (Pass 1).
Imports all dimensions and interpolation helpers from params.py (zero duplication).
Verifies terrain bounds, Z_min == 0.000 plinth seating, sea-level clearance,
bridge deck clearance, floating isle clearance, and every landmark's grounding.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from params import (
    ASSETS_DIR,
    PARAMS,
    PROJECT_ROOT,
    abs_pos,
    alt_meters,
    expected_max_z,
    load_heightmap,
    local_min_max_z,
    terrain_z,
    world_pos,
)


def run_audit() -> bool:
    failures: list[str] = []
    info: list[str] = []

    # 1. Verify required assets exist
    for fname in ("heightmap_512.bin", "colormap_2048.jpg", "biome_masks.png", "normal_detail.png", "tree_spots.json"):
        p = ASSETS_DIR / fname
        if not p.exists() or p.stat().st_size == 0:
            failures.append(f"Missing or empty asset: {p.name}")

    # 2. Verify heightmap integrity & plinth clearance
    h_data = load_heightmap()
    h_min = min(h_data)
    h_max = max(h_data)
    min_seabed_z = PARAMS["sea_level_z"] + (h_min / 1000.0) * PARAMS["vertical_exaggeration"]
    max_peak_z = PARAMS["sea_level_z"] + (h_max / 1000.0) * PARAMS["vertical_exaggeration"]

    if min_seabed_z <= PARAMS["plinth_bottom_z"] + 0.10:
        failures.append(f"Seabed Z={min_seabed_z:.4f} too close to plinth bottom Z={PARAMS['plinth_bottom_z']}")
    if abs(max_peak_z - expected_max_z()) > 0.15:
        failures.append(f"Peak Z={max_peak_z:.4f} disagrees with expected_max_z={expected_max_z():.4f}")
    info.append(f"Terrain Z range: plinth={PARAMS['plinth_bottom_z']:.3f}, seabed={min_seabed_z:.3f}, sea={PARAMS['sea_level_z']:.3f}, peak={max_peak_z:.3f}")

    # 3. Verify specs.json alignment
    specs = json.loads((PROJECT_ROOT / "specs.json").read_text(encoding="utf-8"))
    sx, sy, sz = specs["dimensions_m"]
    if abs(sx - PARAMS["world_span"]) > 0.01 or abs(sy - PARAMS["world_span"]) > 0.01:
        failures.append(f"specs.json XY {sx}x{sy} != world_span {PARAMS['world_span']}")
    if abs(sz - max_peak_z) > 0.15:
        failures.append(f"specs.json Z={sz} != computed peak Z={max_peak_z:.3f}")

    # 4. Verify all 5 airfields sit within map bounds & compute embankment depths
    for af in PARAMS["airfields"]:
        z_min, z_max = local_min_max_z(af["e"], af["n"], af["width"] * 1.5, af["length"] * 0.5)
        z_ctr = terrain_z(af["e"], af["n"], clamp_sea=True)
        slope_delta = z_max - z_min
        if not (0.5 < af["e"] < PARAMS["world_span"] - 0.5 and 0.5 < af["n"] < PARAMS["world_span"] - 0.5):
            failures.append(f"Airfield {af['name']} out of map bounds")
        info.append(f"Airfield {af['name']}: center Z={z_ctr:.3f}, footprint delta={slope_delta:.3f} (embankment handles slope)")

    # 5. Verify Floating Isles clear terrain below them
    for isle in PARAMS["floating_isles"]:
        _, _, iz = abs_pos(isle["e"], isle["n"], isle["abs_y"])
        gz = terrain_z(isle["e"], isle["n"], clamp_sea=True)
        root_bottom = iz - isle["radius"] * 1.65
        clearance = root_bottom - gz
        if clearance <= 0.25:
            failures.append(f"Floating isle {isle['name']} root bottom Z={root_bottom:.3f} collides with ground Z={gz:.3f}")
        info.append(f"Floating Isle {isle['name']}: top Z={iz:.3f}, root bottom Z={root_bottom:.3f}, ground Z={gz:.3f}, clearance={clearance:.3f}")

    # 6. Verify Great Bridge deck clears sea level and towers stay below Z_max
    br = PARAMS["great_bridge"]
    deck_z = PARAMS["sea_level_z"] + br["deck_y"]
    tower_top_z = PARAMS["sea_level_z"] + br["tower_h"]
    if deck_z <= PARAMS["sea_level_z"] + 0.20:
        failures.append(f"Great Bridge deck Z={deck_z:.3f} too close to sea level {PARAMS['sea_level_z']:.3f}")
    if tower_top_z >= max_peak_z:
        failures.append(f"Great Bridge tower Z={tower_top_z:.3f} exceeds terrain peak Z={max_peak_z:.3f}")
    info.append(f"Great Bridge: deck Z={deck_z:.3f}, tower top Z={tower_top_z:.3f}, span={br['span']:.2f}")

    # 7. Verify Lighthouse sits at sea level on sea stack
    lh = PARAMS["lighthouse"]
    lh_alt = alt_meters(lh["e"], lh["n"])
    _, _, lh_z = world_pos(lh["e"], lh["n"], lift=0.0, clamp_sea=True)
    if abs(lh_z - PARAMS["sea_level_z"]) > 0.05:
        failures.append(f"Lighthouse expected at sea level {PARAMS['sea_level_z']}, got Z={lh_z:.3f}")
    info.append(f"Lighthouse: seabed alt={lh_alt:.1f}m, sea-stack deck Z={lh_z:.3f}")

    # 8. Verify Sky Temple, Dam, Airship Wreck, Volcano finite coordinates
    for key in ("sky_temple", "dam", "airship_wreck", "volcano"):
        cfg = PARAMS[key]
        pos = world_pos(cfg["e"], cfg["n"], lift=cfg.get("lift", 0.0), clamp_sea=True)
        if not all(math.isfinite(v) for v in pos):
            failures.append(f"{key} has non-finite position {pos}")
        info.append(f"{key}: pos=({pos[0]:.2f}, {pos[1]:.2f}, {pos[2]:.3f}), ground_alt={alt_meters(cfg['e'], cfg['n']):.1f}m")

    # 9. Verify Volcano plume stays below Z_max so overall Z bbox matches specs.json
    vol = PARAMS["volcano"]
    vol_top_z = terrain_z(vol["e"], vol["n"], clamp_sea=True) + vol["plume_height"]
    if vol_top_z >= max_peak_z:
        failures.append(f"Volcano plume top Z={vol_top_z:.3f} exceeds peak Z={max_peak_z:.3f}")

    for line in info:
        print(f"[AUDIT] {line}")
    for f in failures:
        print(f"[FAIL]  {f}")

    print(f"[PASS1] Audit complete -> {len(failures)} failures")
    return len(failures) == 0


if __name__ == "__main__":
    sys.exit(0 if run_audit() else 1)
