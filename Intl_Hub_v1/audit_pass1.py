"""
audit_pass1.py - Pure-Python analytical geometry, clearance, surroundings & GSE closure audit (v2.0).
Reads exclusively from params.py (PARAMS + helper functions). Zero hardcoded duplicates.
"""
from __future__ import annotations

import math
import sys

from params import (
    PARAMS,
    UV_SCALES,
    Z_LAYERS,
    ZONES,
    atc_cab_cant_deg,
    fence_bounds,
    jet_bridge_endpoints,
    rect_bounds,
    service_road_inner_bounds,
    service_road_outer_bounds,
    surroundings_elevation_z,
    terminal_roof_z,
    viaduct_surface_z,
)

FAILURES: list[str] = []


def check(cond: bool, msg: str) -> None:
    status = "PASS" if cond else "FAIL"
    print(f"[{status}] {msg}")
    if not cond:
        FAILURES.append(msg)


def aabb_overlap_2d(a: tuple[float, float, float, float], b: tuple[float, float, float, float], margin: float = 0.0) -> bool:
    return (
        (a[0] - margin) < b[1]
        and (a[1] + margin) > b[0]
        and (a[2] - margin) < b[3]
        and (a[3] + margin) > b[2]
    )


def rotated_aabb(cx: float, cy: float, sx: float, sy: float, yaw_deg: float) -> tuple[float, float, float, float]:
    rad = math.radians(yaw_deg)
    c, s = abs(math.cos(rad)), abs(math.sin(rad))
    hx = 0.5 * (sx * c + sy * s)
    hy = 0.5 * (sx * s + sy * c)
    return (cx - hx, cx + hx, cy - hy, cy + hy)


def run_audit() -> bool:
    print("=" * 74)
    print(f"PRE-FLIGHT ANALYTICAL AUDIT :: {PARAMS['project']} v{PARAMS['version']}")
    print("=" * 74)

    # Gate 1: Ground datum, Z-layers, and Blender 5.2 sky / AgX lighting config
    check(Z_LAYERS["terrain_top"] == 0.0, f"Terrain ground datum Z == 0.000 m (got {Z_LAYERS['terrain_top']})")
    z_seq = [
        ("surroundings_edge", Z_LAYERS["surroundings_edge"]),
        ("terrain_top", Z_LAYERS["terrain_top"]),
        ("gravel_shoulder_top", Z_LAYERS["gravel_shoulder_top"]),
        ("service_road_top", Z_LAYERS["service_road_top"]),
        ("apron_top", Z_LAYERS["apron_top"]),
        ("taxiway_top", Z_LAYERS["taxiway_top"]),
        ("runway_top", Z_LAYERS["runway_top"]),
    ]
    min_dz = min(z_seq[i + 1][1] - z_seq[i][1] for i in range(len(z_seq) - 1))
    check(min_dz >= 0.014 - 1e-9, f"Monotonic pavement Z separation >= 14 mm (min dz = {min_dz*1000:.1f} mm)")

    lt = PARAMS["lighting"]
    check(lt["sky_type"] == "MULTIPLE_SCATTERING", f"Blender 5.2 sky_type == MULTIPLE_SCATTERING (got {lt['sky_type']})")
    dl = lt["variants"]["DAYLIGHT"]
    check(0.20 <= dl["bg_strength"] <= 0.40 and -1.3 <= dl["exposure"] <= -0.7,
          f"DAYLIGHT exposure calibrated against whiteout (bg={dl['bg_strength']}, exp={dl['exposure']})")

    # Gate 2: Surrounding terrain skirt never pokes above Z=0 inside site pad, rises smoothly outside
    s = ZONES["site"]
    hx_s, hy_s = 0.5 * s["width_x"], 0.5 * s["depth_y"]
    in_max = max(surroundings_elevation_z(x, y) for x in (-hx_s, 0, hx_s) for y in (-hy_s, 0, hy_s))
    far_max = max(surroundings_elevation_z(x, y) for x in (-9000, 9000) for y in (-8000, 8000))
    check(in_max <= Z_LAYERS["surroundings_edge"] + 1e-6, f"Surroundings skirt stays below airfield pad (max inside Z={in_max:.3f} m)")
    check(far_max >= 20.0, f"Surroundings skirt rises into rolling 25.6 km horizon hills (far Z={far_max:.1f} m)")
    check(ZONES["runway"]["length_x"] >= 2800.0, f"Full-scale A320neo runway >= 2800 m (got {ZONES['runway']['length_x']} m)")
    check(ZONES["runway"]["length_x"] - 1115.2 >= 1500.0, f"A320neo takeoff margin >= 1500 m (got {ZONES['runway']['length_x'] - 1115.2:.1f} m)")

    # Gate 3: Fence & service road concentric clearance + Runway/Blastpad containment
    fx0, fx1, fy0, fy1 = fence_bounds()
    rx0, rx1, ry0, ry1 = service_road_outer_bounds()
    ix0, ix1, iy0, iy1 = service_road_inner_bounds()
    fence_clear = min(rx0 - fx0, fx1 - rx1, ry0 - fy0, fy1 - ry1)
    check(fence_clear >= 5.0, f"Perimeter fence clears service road outer edge by >= 5.0 m (got {fence_clear:.2f} m)")

    rwy = ZONES["runway"]
    rwy_x_half = 0.5 * rwy["length_x"] + rwy["blast_pad_length"]
    rwy_y_south = rwy["center"][1] - 0.5 * rwy["width_y"] - rwy["shoulder_width"]
    check(ix1 - rwy_x_half >= 20.0, f"Runway + blast pads clear East/West service road by >= 20 m (got {ix1 - rwy_x_half:.2f} m)")
    check(rwy_y_south - iy0 >= 20.0, f"Runway south shoulder clears South service road by >= 20 m (got {rwy_y_south - iy0:.2f} m)")
    check(rwy["blast_deflector_offset_x"] < ix1 - 10.0, f"Blast deflectors X=+-{rwy['blast_deflector_offset_x']} fit inside service road")

    # Gate 4: Runway-to-taxiway separation & flush connectors
    twy = ZONES["taxiway_parallel"]
    cl_sep = abs(twy["center"][1] - rwy["center"][1])
    check(cl_sep >= 90.0, f"Runway-to-taxiway centerline separation >= 90 m (got {cl_sep:.2f} m)")
    rwy_n_edge = rwy["center"][1] + 0.5 * rwy["width_y"]
    twy_s_edge = twy["center"][1] - 0.5 * twy["width_y"]
    twy_n_edge = twy["center"][1] + 0.5 * twy["width_y"]
    for c in ZONES["taxiway_connectors"]:
        check(abs(c["y_start"] - rwy_n_edge) <= 1e-6 and abs(c["y_end"] - twy_s_edge) <= 1e-6,
              f"{c['name']} meets runway & parallel taxiway flush")

    # Gate 5: Zero drainage-to-taxiway collisions
    for d in ZONES["drainage_segments"]:
        da = (d["x_start"], d["x_end"], d["y"] - 0.5 * d["width"], d["y"] + 0.5 * d["width"])
        for c in ZONES["taxiway_connectors"]:
            ca = (c["x"] - 0.5 * c["width"], c["x"] + 0.5 * c["width"], c["y_start"], c["y_end"])
            check(not aabb_overlap_2d(da, ca, margin=5.0), f"Drainage {d['name']} clears {c['name']} by >= 5.0 m")
        check(d["depth"] >= 0.25 and Z_LAYERS["drainage_invert"] < 0.0, f"Drainage {d['name']} recessed below Z=0")

    # Gate 6: Zero grass moats across Apron, Hangar Apron, Connectors, Terminal, Hangar, Cargo
    ap = ZONES["apron"]
    hap = ZONES["hangar_apron"]
    term = ZONES["terminal"]
    hc = ZONES["hangar_cargo"]
    ap_x0, ap_x1, ap_y0, ap_y1 = rect_bounds(ap["center"][0], ap["center"][1], ap["length_x"], ap["depth_y"])
    hap_x0, hap_x1, hap_y0, hap_y1 = rect_bounds(hap["center"][0], hap["center"][1], hap["length_x"], hap["depth_y"])
    t_x0, t_x1, t_y0, t_y1 = rect_bounds(term["center"][0], term["center"][1], term["length_x"], term["depth_y"])
    h_x0, h_x1, h_y0, h_y1 = rect_bounds(hc["hangar_center"][0], hc["hangar_center"][1], hc["hangar_size"][0], hc["hangar_size"][1])
    cg_x0, cg_x1, cg_y0, cg_y1 = rect_bounds(hc["cargo_center"][0], hc["cargo_center"][1], hc["cargo_size"][0], hc["cargo_size"][1])

    check(abs(hap_x1 - ap_x0) <= 1e-6, "Hangar apron meets main apron flush (0.0 m gap)")
    check(abs(ap_y1 - t_y0) <= 1e-6, "Main apron meets terminal south facade flush (0.0 m moat)")
    check(abs(hap_y1 - h_y0) <= 1e-6, "Hangar apron meets hangar door line flush")
    check(abs(hap_y1 - cg_y0) <= 1e-6, "Hangar apron meets cargo airside facade flush")
    for ac in ZONES["apron_connectors"]:
        check(abs(ac["y_start"] - twy_n_edge) <= 1e-6 and abs(ac["y_end"] - ap_y0) <= 1e-6,
              f"Apron connector {ac['name']} bridges taxiway to apron flush")

    # Gate 7: Jet Bridges inside terminal, aligned to L1 door, and stair clearance
    jb = ZONES["jet_bridges"]
    pbb_boxes = []
    for idx in range(jb["count"]):
        p0, p1 = jet_bridge_endpoints(idx)
        margin_x = min(p0[0] - t_x0, t_x1 - p0[0])
        check(margin_x >= 10.0, f"Jet bridge {idx+1} rotunda sits inside terminal (margin {margin_x:.1f} m)")
        check(abs(p0[1] - t_y0) <= 1e-6, f"Jet bridge {idx+1} anchored flush on terminal wall")
        l1_x = ap["stand_x_positions"][idx] + ap["stand_l1_door_x_offset"]
        l1_y = ap["stand_l1_door_y"]
        tlen = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        check(abs(p1[0] - l1_x) <= 1.5 and abs(p1[1] - l1_y) <= 0.01 and 20.0 <= tlen <= 42.0,
              f"Jet bridge {idx+1} reaches L1 door cleanly (len={tlen:.2f} m)")
        # Record PBB cab + bogie + external stair footprint box for GSE clearance check
        pbb_boxes.append((min(p0[0], p1[0]) - 3.5, max(p0[0], p1[0]) + 2.2, min(p0[1], p1[1]) - 3.0, max(p0[1], p1[1]) + 0.5))

    # Gate 8: GSE Props (mod09_gse_props.py) strictly inside apron, zero overlap with each other, PBBs, or terminal
    gse_list = ZONES["gse_placements"]
    gse_boxes = []
    for g in gse_list:
        box = rotated_aabb(g["x"], g["y"], g["footprint"][0], g["footprint"][1], g["yaw_deg"])
        in_apron = box[0] >= ap_x0 + 1.0 and box[1] <= ap_x1 - 1.0 and box[2] >= ap_y0 + 1.0 and box[3] <= ap_y1 - 1.0
        check(in_apron, f"GSE {g['id']} sits completely inside concrete apron bounds")
        for p_idx, pbox in enumerate(pbb_boxes, start=1):
            check(not aabb_overlap_2d(box, pbox, margin=0.8), f"GSE {g['id']} clears PBB_{p_idx:02d} & stair footprint by >= 0.8 m")
        gse_boxes.append((g["id"], box))
    for i in range(len(gse_boxes)):
        for j in range(i + 1, len(gse_boxes)):
            check(not aabb_overlap_2d(gse_boxes[i][1], gse_boxes[j][1], margin=0.8),
                  f"GSE pairwise clearance {gse_boxes[i][0]} vs {gse_boxes[j][0]} >= 0.8 m")

    # Gate 9: Landside Viaduct flush + smooth grounded ramps + ATC height/cant
    ls = ZONES["landside"]
    v_y0 = ls["viaduct_center"][1] - 0.5 * ls["viaduct_width_y"]
    check(abs(v_y0 - t_y1) <= 1e-6, "Viaduct south edge meets terminal north facade flush")
    ramp_end_x = 0.5 * ls["viaduct_length_x"] + ls["viaduct_ramp_length_x"]
    z_crest = viaduct_surface_z(0.0)
    z_toe = viaduct_surface_z(ramp_end_x)
    grade_pct = 100.0 * (z_crest - z_toe) / ls["viaduct_ramp_length_x"]
    check(abs(z_toe - Z_LAYERS["service_road_top"]) <= 1e-6 and 3.0 <= grade_pct <= 7.0,
          f"Viaduct ramps descend smoothly to ground road Z={z_toe:.3f} m ({grade_pct:.2f}% grade)")

    atc = ZONES["atc_tower"]
    calc_h = atc["shaft_top_z"] + atc["cab_height"] + atc["roof_crown_height"]
    cant = atc_cab_cant_deg()
    check(abs(calc_h - atc["total_height"]) <= 1e-6, f"ATC height closure == {atc['total_height']:.1f} m")
    check(10.0 <= cant <= 20.0, f"ATC cab cant angle in [10,20] deg (got {cant:.2f} deg)")
    check(atc["center"][0] - 0.5 * atc["base_footprint"][0] - t_x1 >= 40.0, "ATC tower clears terminal east facade >= 40 m")
    check(cg_x0 - h_x1 >= 15.0 and t_x0 - cg_x1 >= 30.0, "Hangar/Cargo/Terminal fire & security lanes clear")
    check(terminal_roof_z(term["center"][1]) >= term["height_z"], "Terminal roof height >= 16.5 m")
    check(all(v > 0.0 for v in UV_SCALES.values()), "Shared UV scales strictly positive")

    print("=" * 74)
    if FAILURES:
        print(f"AUDIT FAILED: {len(FAILURES)} defect(s) detected.")
        return False
    print("AUDIT PASSED: 100% of v2.0 analytical closure, surroundings & GSE gates verified.")
    return True


if __name__ == "__main__":
    sys.exit(0 if run_audit() else 1)
