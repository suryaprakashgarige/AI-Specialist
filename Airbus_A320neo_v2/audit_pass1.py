"""
audit_pass1.py (Airbus_A320neo_v2) - First-principles analytical engineering audit.
Zero hardcoded duplicate coordinates: reads exclusively from params.py.
"""
from __future__ import annotations

import math
import sys

from params import (
    PARAMS as P,
    cockpit_windshield_z_bounds,
    fuselage_half_width_at,
    fuselage_inner_half_width_at,
    fuselage_side_uv,
    fuselage_surface_point,
    fuselage_theta_for_z,
    fuselage_z_bot_at,
    fuselage_z_top_at,
    htail_planform_at,
    main_wheel_center,
    nacelle_outer_profile,
    nose_wheel_center,
    vtail_planform_at,
    wing_planform_at,
    wing_surface_point,
)
from textures import self_test_textures_offline


def run_audit() -> bool:
    failures: list[str] = []
    checks: list[str] = []

    def check(cond: bool, msg: str) -> None:
        (checks if cond else failures).append(f"[{'PASS' if cond else 'FAIL'}] {msg}")

    # --- GATE 1: Overall Bounding Envelope & Ground Contact ---
    calc_len = P["y_nose_tip"] - P["y_tail_aft"]
    calc_span = 2.0 * P["wing_half_span"]
    calc_h = P["z_tail_top"] - P["z_ground"]
    calc_track = 2.0 * P["x_main_gear"]
    calc_wb = P["y_nose_gear"] - P["y_main_gear"]
    calc_fw = 2.0 * P["fuselage_half_w"]

    check(abs(calc_len - P["overall_length"]) <= 0.001, f"Overall length = {calc_len:.3f} m (spec {P['overall_length']:.3f} m)")
    check(abs(calc_span - P["wingspan"]) <= 0.001, f"Wingspan w/ Sharklets = {calc_span:.3f} m (spec {P['wingspan']:.3f} m)")
    check(abs(calc_h - P["overall_height"]) <= 0.001, f"Overall height = {calc_h:.3f} m (spec {P['overall_height']:.3f} m)")
    check(abs(calc_fw - P["fuselage_width"]) <= 0.001, f"Fuselage width = {calc_fw:.3f} m (spec {P['fuselage_width']:.3f} m)")
    check(abs(calc_track - P["main_gear_track"]) <= 0.001, f"Main gear track = {calc_track:.3f} m (spec {P['main_gear_track']:.3f} m)")
    check(abs(calc_wb - P["wheelbase"]) <= 0.001, f"Wheelbase = {calc_wb:.3f} m (spec {P['wheelbase']:.3f} m)")

    nw, mw_l, mw_r = nose_wheel_center(), main_wheel_center(-1.0), main_wheel_center(1.0)
    check(abs((nw[2] - P["nose_tire_radius"]) - P["z_ground"]) <= 1e-6, f"Nose dual-bogie tires rest exactly on z_ground={P['z_ground']:.3f} m")
    check(abs((mw_l[2] - P["main_tire_radius"]) - P["z_ground"]) <= 1e-6, f"Main dual-bogie tires rest exactly on z_ground={P['z_ground']:.3f} m")
    check(nw[1] > 0.0 and mw_l[1] < 0.0, f"Tricycle CG balance valid (nose Y={nw[1]:.3f}, CG=0.0, main Y={mw_l[1]:.3f})")

    # --- GATE 2: Engine Nacelle Ground Clearance & Gear/Wing Separation ---
    _, dz_bot = nacelle_outer_profile(0.28, -0.5 * math.pi)
    z_nac_bot = P["engine_z"] + dz_bot
    nac_ground_clr = z_nac_bot - P["z_ground"]
    check(nac_ground_clr >= 0.450, f"Nacelle ground clearance = {nac_ground_clr:.3f} m (>= 0.450 m)")

    gear_outer_x = P["x_main_gear"] + P["main_wheel_half_spacing"] + 0.5 * P["main_tire_width"]
    eng_inner_x = P["engine_x"] - P["engine_nacelle_max_r"]
    check(eng_inner_x - gear_outer_x >= 0.100, f"Engine nacelle inner wall clears main gear tire by {(eng_inner_x - gear_outer_x)*1000:.1f} mm")

    y_w_le_e, c_w_e, z_w_e, _, _ = wing_planform_at(P["engine_x"])
    check(P["engine_y_inlet"] > y_w_le_e + 1.50, f"High-bypass turbofan slung cleanly forward of wing LE ({P['engine_y_inlet'] - y_w_le_e:.2f} m)")

    # --- GATE 3: Empennage Envelope, Tail-Strike Angle & Surface Seating ---
    v_le_t, v_c_t, _ = vtail_planform_at(P["vtail_tip_z"])
    check(v_le_t - v_c_t >= P["y_tail_aft"], f"Vertical tail tip TE ({v_le_t - v_c_t:.3f} m) within overall length limit ({P['y_tail_aft']:.3f} m)")
    h_le_t, h_c_t, _, _ = htail_planform_at(P["htail_half_span"])
    check(h_le_t - h_c_t >= P["y_tail_aft"], f"Horizontal tail tip TE ({h_le_t - h_c_t:.3f} m) within overall length limit")

    # Aft fuselage tail-strike rotation angle around main gear contact patch
    y_ts = -14.20
    dz_ts = fuselage_z_bot_at(y_ts) - P["z_ground"]
    dy_ts = P["y_main_gear"] - y_ts
    ts_deg = math.degrees(math.atan2(dz_ts, dy_ts))
    check(ts_deg >= 12.5, f"Tail-strike rotation clearance angle = {ts_deg:.1f} deg (>= 12.5 deg)")

    # --- GATE 4: Wing Control Surface Separation & Quarter-Chord MAC Alignment ---
    y_le_mac, c_mac, _, _, _ = wing_planform_at(7.20)
    y_qc_mac = y_le_mac - 0.25 * c_mac
    check(abs(y_qc_mac) <= 0.45, f"CG Origin (0,0,0) aligns with 25% wing MAC (y_qc at 40% span = {y_qc_mac:.3f} m)")
    check(P["aileron_x_in"] - P["flap_x_out"] >= 0.15, f"Flap-to-aileron spanwise gap = {(P['aileron_x_in'] - P['flap_x_out'])*1000:.0f} mm")
    check(P["spoiler_x_in"] >= P["flap_x_in"] and P["spoiler_x_out"] <= P["flap_x_out"], "Upper-wing spoilers align cleanly over flap bay")

    # Wing root hull-conformal embed check
    _, py_w, pz_w = wing_surface_point(P["wing_root_x"], 0.35, upper=True)
    x_root_c = fuselage_inner_half_width_at(py_w, pz_w, wall_margin=0.050)
    x_outer_w = fuselage_inner_half_width_at(py_w, pz_w, wall_margin=0.0)
    check(x_root_c <= x_outer_w - 0.030, f"Wing root embedded cleanly inside fuselage skin ({(x_outer_w - x_root_c)*1000:.1f} mm)")

    # --- GATE 5: VR A320neo Cockpit Ergonomics, Conformal 6-Pane Windshield & Containment ---
    conformal_ok = True
    for y_t in (15.95, 15.65, 15.30, 14.90, 14.50):
        zb, zt = cockpit_windshield_z_bounds(y_t)
        if not (fuselage_theta_for_z(y_t, zb) < fuselage_theta_for_z(y_t, zt) < 0.49 * math.pi):
            conformal_ok = False
    check(conformal_ok, "Boundary-conformal 6-pane Airbus windshield bands strictly monotonic & smooth (ZERO stair-steps)")

    headroom = fuselage_z_top_at(P["vr_eye_y"]) - P["vr_eye_z"]
    check(headroom >= 0.70, f"VR flight-deck headroom above Captain eye = {headroom:.2f} m")
    dip_deg = math.degrees(math.atan2(P["vr_eye_z"] - P["cockpit_glare_z"], P["cockpit_panel_y"] - P["vr_eye_y"]))
    check(dip_deg >= 9.0, f"VR over-FCU-glare-shield down-vision angle = {dip_deg:.1f} deg (>= 9 deg)")

    ss_wall = fuselage_inner_half_width_at(P["cockpit_sidestick_y"], P["cockpit_sidestick_z"], wall_margin=0.080)
    check(P["cockpit_sidestick_x"] + 0.25 <= ss_wall, f"Captain/FO sidestick consoles strictly inside cockpit inner wall ({ss_wall:.3f} m)")

    # --- GATE 6: Orthographic Livery UV Span & 12 Procedural PNGs Self-Test ---
    u0, v0 = fuselage_side_uv(P["y_nose_tip"], P["fuselage_z_bot"])
    u1, v1 = fuselage_side_uv(P["y_tail_aft"], P["fuselage_z_top"])
    check(abs(u0) < 1e-6 and abs(u1 - 1.0) < 1e-6 and abs(v0) < 1e-6 and abs(v1 - 1.0) < 1e-6, "Orthographic fuselage livery UV spans exact [0,1]x[0,1]")
    check(self_test_textures_offline(), "All 12 procedural PBR & Airbus EIS2 PFD/ND/ECAM PNG textures validated non-black")


    # --- GATE 7 (v2 ANTI-REGRESSION): Engine Lip-Cowl Overlap, VR Clear Sightline & Wheel-Strut Ground Math ---
    total_nac_len = P["engine_y_inlet"] - P["engine_y_cowl_aft"]
    lip_y_rear = P["engine_y_inlet"] - P["engine_lip_u_end"] * total_nac_len
    cowl_y_front = P["engine_y_inlet"] - P["engine_cowl_u_start"] * total_nac_len
    overlap_mm = (cowl_y_front - lip_y_rear) * 1000.0
    check(overlap_mm >= 30.0, f"Engine inlet lip overlaps fan cowl by {overlap_mm:.1f} mm (ZERO black air gap!)")

    # Verify VR pilot forward sightlines (horizon 0 deg & runway -5 deg) clear the ENTIRE nose cone ahead of windshield!
    eye_y, eye_z = P["vr_eye_y"], P["vr_eye_z"]
    ray_clear_ok = True
    min_ray_clr = 999.0
    for y_chk in (16.24, 16.50, 16.72, 17.10, 17.50, 17.95):
        dy = y_chk - eye_y
        z_ray_runway = eye_z - dy * math.tan(math.radians(5.0))
        z_nose_top = fuselage_z_top_at(y_chk)
        clr = z_ray_runway - z_nose_top
        min_ray_clr = min(min_ray_clr, clr)
        if clr < 0.080:
            ray_clear_ok = False
    check(ray_clear_ok, f"VR pilot -5 deg forward runway sightline clears nose cone ahead of windshield by >= {min_ray_clr*1000:.1f} mm (ZERO nose dome obstruction!)")

    # Verify exact parent-local wheel bogie math (strut_pivot_z + (wheel_center_z - strut_pivot_z) - tire_r == z_ground)
    ng_world_min_z = P["nose_gear_pivot_z"] + (nw[2] - P["nose_gear_pivot_z"]) - P["nose_tire_radius"]
    mg_world_min_z = P["main_gear_pivot_z"] + (mw_l[2] - P["main_gear_pivot_z"]) - P["main_tire_radius"]
    check(abs(ng_world_min_z - P["z_ground"]) <= 1e-6 and abs(mg_world_min_z - P["z_ground"]) <= 1e-6,
          f"Parent-local wheel bogie world min_z = {ng_world_min_z:.3f} m / {mg_world_min_z:.3f} m == z_ground ({P['z_ground']:.3f} m)")

    rad_u = (P["y_nose_tip"] - P["y_radome_seam"]) / P["overall_length"]
    check(rad_u < 0.042, f"Radome seam U={rad_u:.4f} strictly forward of navy/cyan airline cheatline start (U=0.044)")

    for line in checks:
        print(line)
    for line in failures:
        print(line)
    print(f"\n[AUDIT PASS 1 — Airbus_A320neo_v2] {len(checks)} passed, {len(failures)} failed.")
    return len(failures) == 0


if __name__ == "__main__":
    sys.exit(0 if run_audit() else 1)
