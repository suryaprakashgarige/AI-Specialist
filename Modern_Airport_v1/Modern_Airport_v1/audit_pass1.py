"""
audit_pass1.py - Pure-Python analytical geometry & closure audit.
Reads exclusively from params.py (PARAMS + helper functions). Zero hardcoded duplicates.
Exits 0 iff every engineering gate passes.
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


def run_audit() -> bool:
    print("=" * 72)
    print(f"PRE-FLIGHT ANALYTICAL AUDIT :: {PARAMS['project']} v{PARAMS['version']}")
    print("=" * 72)

    # Gate 1: Site envelope, ground datum, and Z-layer anti-Z-fighting separation
    site = ZONES["site"]
    check(Z_LAYERS["terrain_top"] == 0.0, f"Terrain ground datum Z == 0.000 m (got {Z_LAYERS['terrain_top']})")
    z_seq = [
        ("terrain_top", Z_LAYERS["terrain_top"]),
        ("service_road_top", Z_LAYERS["service_road_top"]),
        ("apron_top", Z_LAYERS["apron_top"]),
        ("taxiway_top", Z_LAYERS["taxiway_top"]),
        ("runway_top", Z_LAYERS["runway_top"]),
    ]
    min_dz = min(z_seq[i + 1][1] - z_seq[i][1] for i in range(len(z_seq) - 1))
    check(min_dz >= 0.02 - 1e-9, f"Monotonic pavement Z separation >= 20 mm (min dz = {min_dz*1000:.1f} mm)")

    # Gate 2: Fence & service road concentric clearance
    fx0, fx1, fy0, fy1 = fence_bounds()
    rx0, rx1, ry0, ry1 = service_road_outer_bounds()
    ix0, ix1, iy0, iy1 = service_road_inner_bounds()
    fence_clear = min(rx0 - fx0, fx1 - rx1, ry0 - fy0, fy1 - ry1)
    check(fence_clear >= 5.0, f"Perimeter fence clears service road outer edge by >= 5.0 m (got {fence_clear:.2f} m)")

    # Gate 3: Runway + blast pads containment inside service road loop
    rwy = ZONES["runway"]
    rwy_x_half = 0.5 * rwy["length_x"] + rwy["blast_pad_length"]
    rwy_y_south = rwy["center"][1] - 0.5 * rwy["width_y"] - rwy["shoulder_width"]
    rwy_clear_x = ix1 - rwy_x_half
    rwy_clear_y = rwy_y_south - iy0
    check(rwy_clear_x >= 20.0, f"Runway + blast pads clear East/West service road by >= 20 m (got {rwy_clear_x:.2f} m)")
    check(rwy_clear_y >= 20.0, f"Runway south shoulder clears South service road by >= 20 m (got {rwy_clear_y:.2f} m)")

    # Gate 4: Runway-to-parallel taxiway ICAO Code 4C clearance & exact connector flushness
    twy = ZONES["taxiway_parallel"]
    cl_sep = abs(twy["center"][1] - rwy["center"][1])
    check(cl_sep >= 90.0, f"Runway-to-taxiway centerline separation >= 90 m (got {cl_sep:.2f} m)")

    rwy_n_edge = rwy["center"][1] + 0.5 * rwy["width_y"]
    twy_s_edge = twy["center"][1] - 0.5 * twy["width_y"]
    twy_n_edge = twy["center"][1] + 0.5 * twy["width_y"]

    for c in ZONES["taxiway_connectors"]:
        gap_s = abs(c["y_start"] - rwy_n_edge)
        gap_n = abs(c["y_end"] - twy_s_edge)
        check(gap_s <= 1e-6 and gap_n <= 1e-6, f"{c['name']} meets runway & parallel taxiway flush (gaps {gap_s:.4f}/{gap_n:.4f} m)")

    # Gate 5: Zero drainage-to-taxiway intersections (the #1 bug in legacy v0)
    for d in ZONES["drainage_segments"]:
        da = (d["x_start"], d["x_end"], d["y"] - 0.5 * d["width"], d["y"] + 0.5 * d["width"])
        for c in ZONES["taxiway_connectors"]:
            ca = (c["x"] - 0.5 * c["width"], c["x"] + 0.5 * c["width"], c["y_start"], c["y_end"])
            overlap = aabb_overlap_2d(da, ca, margin=5.0)
            check(not overlap, f"Drainage {d['name']} clears {c['name']} by >= 5.0 m (no curb-across-taxiway collision)")
        check(d["depth"] >= 0.25 and Z_LAYERS["drainage_invert"] < 0.0, f"Drainage {d['name']} is recessed below Z=0 (invert {Z_LAYERS['drainage_invert']} m)")

    # Gate 6: Zero grass moats — Apron, Hangar Apron, Apron Connectors, Terminal, Hangar, Cargo flush closures
    ap = ZONES["apron"]
    hap = ZONES["hangar_apron"]
    term = ZONES["terminal"]
    hc = ZONES["hangar_cargo"]

    ap_x0, ap_x1, ap_y0, ap_y1 = rect_bounds(ap["center"][0], ap["center"][1], ap["length_x"], ap["depth_y"])
    hap_x0, hap_x1, hap_y0, hap_y1 = rect_bounds(hap["center"][0], hap["center"][1], hap["length_x"], hap["depth_y"])
    t_x0, t_x1, t_y0, t_y1 = rect_bounds(term["center"][0], term["center"][1], term["length_x"], term["depth_y"])
    h_x0, h_x1, h_y0, h_y1 = rect_bounds(hc["hangar_center"][0], hc["hangar_center"][1], hc["hangar_size"][0], hc["hangar_size"][1])
    cg_x0, cg_x1, cg_y0, cg_y1 = rect_bounds(hc["cargo_center"][0], hc["cargo_center"][1], hc["cargo_size"][0], hc["cargo_size"][1])

    check(abs(hap_x1 - ap_x0) <= 1e-6, f"Hangar apron east edge meets main apron west edge flush (gap {abs(hap_x1 - ap_x0):.4f} m)")
    check(abs(ap_y1 - t_y0) <= 1e-6, f"Main apron north edge meets terminal south facade flush (0.0 m grass moat, gap {abs(ap_y1 - t_y0):.4f} m)")
    check(abs(hap_y1 - h_y0) <= 1e-6, f"Hangar apron meets hangar door line flush (gap {abs(hap_y1 - h_y0):.4f} m)")
    check(abs(hap_y1 - cg_y0) <= 1e-6, f"Hangar apron meets cargo airside facade flush (gap {abs(hap_y1 - cg_y0):.4f} m)")

    for ac in ZONES["apron_connectors"]:
        gs = abs(ac["y_start"] - twy_n_edge)
        gn = abs(ac["y_end"] - ap_y0)
        check(gs <= 1e-6 and gn <= 1e-6, f"Apron connector {ac['name']} bridges taxiway to apron flush (gaps {gs:.4f}/{gn:.4f} m)")

    # Gate 7: Jet bridges strictly inside terminal facade & aligned to stand L1 door
    jb = ZONES["jet_bridges"]
    for idx in range(jb["count"]):
        p0, p1 = jet_bridge_endpoints(idx)
        margin_x = min(p0[0] - t_x0, t_x1 - p0[0])
        check(margin_x >= 10.0, f"Jet bridge {idx+1} rotunda X={p0[0]:.1f} sits inside terminal with >= 10 m margin (got {margin_x:.1f} m)")
        check(abs(p0[1] - t_y0) <= 1e-6, f"Jet bridge {idx+1} rotunda Y={p0[1]:.1f} anchored flush on terminal wall Y={t_y0:.1f}")
        l1_x = ap["stand_x_positions"][idx] + ap["stand_l1_door_x_offset"]
        l1_y = ap["stand_l1_door_y"]
        dx_door = abs(p1[0] - l1_x)
        dy_door = abs(p1[1] - l1_y)
        tunnel_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        check(dx_door <= 1.5 and dy_door <= 0.01 and 20.0 <= tunnel_len <= 42.0,
              f"Jet bridge {idx+1} reaches L1 door cleanly (len={tunnel_len:.2f} m, dx={dx_door:.2f} m, dy={dy_door:.3f} m)")

    # Gate 8: Landside viaduct flush to terminal north facade + smooth grounded ramps
    ls = ZONES["landside"]
    v_y0 = ls["viaduct_center"][1] - 0.5 * ls["viaduct_width_y"]
    check(abs(v_y0 - t_y1) <= 1e-6, f"Viaduct south edge meets terminal north facade flush (gap {abs(v_y0 - t_y1):.4f} m)")
    ramp_end_x = 0.5 * ls["viaduct_length_x"] + ls["viaduct_ramp_length_x"]
    z_crest = viaduct_surface_z(0.0)
    z_toe = viaduct_surface_z(ramp_end_x)
    grade_pct = 100.0 * (z_crest - z_toe) / ls["viaduct_ramp_length_x"]
    check(abs(z_toe - Z_LAYERS["service_road_top"]) <= 1e-6 and 3.0 <= grade_pct <= 7.0,
          f"Viaduct ramps descend cleanly to ground road Z={z_toe:.3f} m at {grade_pct:.2f}% grade")

    # Gate 9: ATC Tower height closure, cant angle, and building separation
    atc = ZONES["atc_tower"]
    calc_h = atc["shaft_top_z"] + atc["cab_height"] + atc["roof_crown_height"]
    cant = atc_cab_cant_deg()
    check(abs(calc_h - atc["total_height"]) <= 1e-6, f"ATC tower architectural height closure == {atc['total_height']:.1f} m")
    check(10.0 <= cant <= 20.0, f"ATC cab outward anti-glare window cant in [10, 20] deg (got {cant:.2f} deg)")
    atc_x0 = atc["center"][0] - 0.5 * atc["base_footprint"][0]
    check(atc_x0 - t_x1 >= 40.0, f"ATC tower clears terminal east facade by >= 40 m (got {atc_x0 - t_x1:.1f} m)")

    # Gate 10: Hangar/Cargo separation & Terminal roof height sanity & UV scale parity
    check(cg_x0 - h_x1 >= 15.0, f"Hangar-to-cargo fire lane >= 15 m (got {cg_x0 - h_x1:.1f} m)")
    check(t_x0 - cg_x1 >= 30.0, f"Cargo-to-terminal security lane >= 30 m (got {t_x0 - cg_x1:.1f} m)")
    check(terminal_roof_z(term["center"][1]) >= term["height_z"], f"Terminal roof centerline Z={terminal_roof_z(term['center'][1]):.2f} m >= {term['height_z']} m")
    check(all(v > 0.0 for v in UV_SCALES.values()), f"Shared UV scales strictly positive: {UV_SCALES}")

    print("=" * 72)
    if FAILURES:
        print(f"AUDIT FAILED: {len(FAILURES)} defect(s) detected.")
        return False
    print("AUDIT PASSED: 100% of analytical closure & clearance gates verified.")
    return True


if __name__ == "__main__":
    sys.exit(0 if run_audit() else 1)
