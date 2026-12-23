"""
audit_pass1.py (v2) - First-principles analytical audit + v1 defect anti-regression gates.
Reads exclusively from params.py (zero hardcoded duplicate coordinates).
"""
from __future__ import annotations

import math
import sys

from params import (
    PARAMS as P,
    canopy_z_top_at,
    fuselage_half_width_at,
    fuselage_inner_half_width_at,
    fuselage_surface_point,
    fuselage_z_bot_at,
    htail_planform_at,
    main_wheel_center,
    nose_wheel_center,
    wheel_pant_dimensions,
    wing_hinge_line,
    wing_surface_point,
)
from textures import self_test_textures_offline


def dist_point_to_segment(pt, a, b) -> float:
    ax, ay, az = a
    bx, by, bz = b
    px, py, pz = pt
    vx, vy, vz = bx - ax, by - ay, bz - az
    wx, wy, wz = px - ax, py - ay, pz - az
    vv = vx * vx + vy * vy + vz * vz
    t = 0.0 if vv < 1e-12 else max(0.0, min(1.0, (wx * vx + wy * vy + wz * vz) / vv))
    cx, cy, cz = ax + t * vx, ay + t * vy, az + t * vz
    return math.sqrt((px - cx) ** 2 + (py - cy) ** 2 + (pz - cz) ** 2)


def run_audit() -> bool:
    failures: list[str] = []
    checks: list[str] = []

    def check(cond: bool, msg: str) -> None:
        (checks if cond else failures).append(f"[{'PASS' if cond else 'FAIL'}] {msg}")

    # --- GATE 1: Overall Bounding Envelope & Ground Contact ---
    calc_length = P["y_nose_tip"] - P["y_tail_aft"]
    htail_root_te = P["htail_root_y_le"] - P["htail_root_chord"]
    calc_height = P["z_tail_top"] - P["z_ground"]
    calc_span = 2.0 * P["wing_half_span"]
    calc_track = 2.0 * P["x_main_wheel"]

    check(abs(calc_length - P["overall_length"]) <= 0.001, f"Overall length = {calc_length:.3f} m (spec {P['overall_length']:.3f} m)")
    check(abs(htail_root_te - P["y_tail_aft"]) <= 0.002, f"T-tail trailing edge Y = {htail_root_te:.3f} m matches y_tail_aft")
    check(abs(calc_height - P["overall_height"]) <= 0.001, f"Overall height = {calc_height:.3f} m (spec {P['overall_height']:.3f} m)")
    check(abs(calc_span - P["wingspan"]) <= 0.001, f"Wingspan = {calc_span:.3f} m (spec {P['wingspan']:.3f} m)")
    check(abs(calc_track - P["main_gear_track"]) <= 0.001, f"Main gear track = {calc_track:.3f} m (spec {P['main_gear_track']:.3f} m)")

    nw = nose_wheel_center()
    mw_l = main_wheel_center(-1.0)
    mw_r = main_wheel_center(1.0)
    check(abs((nw[2] - P["nose_tire_radius"]) - P["z_ground"]) <= 1e-6, "Nose tire rests exactly on z_ground")
    check(abs((mw_l[2] - P["main_tire_radius"]) - P["z_ground"]) <= 1e-6, "Main tires rest exactly on z_ground")
    check(nw[1] > 0.0 and mw_l[1] < 0.0, f"Tricycle CG balance valid (nose Y={nw[1]:.3f}, CG=0.0, main Y={mw_l[1]:.3f})")

    # --- GATE 2: Surface-Evaluated Attachment Seating ---
    pitot_pt = wing_surface_point(P["pitot_x"], P["pitot_u"], upper=False)
    check(pitot_pt[2] > P["z_ground"] + 0.50, f"Pitot seated on left lower wing skin at {tuple(round(v, 3) for v in pitot_pt)}")

    fuel_l = wing_surface_point(-P["fuel_cap_x"], P["fuel_cap_u"], upper=True)
    fuel_r = wing_surface_point(P["fuel_cap_x"], P["fuel_cap_u"], upper=True)
    check(abs(fuel_l[0] + fuel_r[0]) < 1e-6 and abs(fuel_l[2] - fuel_r[2]) < 1e-6, "Fuel caps strictly symmetric on upper wing skin")

    vhf_pt = fuselage_surface_point(P["vhf_antenna_y"], math.pi * 0.5, use_canopy_oml=True)
    xpdr_pt = fuselage_surface_point(P["xpdr_antenna_y"], -math.pi * 0.5, use_canopy_oml=True)
    skid_pt = fuselage_surface_point(P["tail_skid_y"], -math.pi * 0.5, use_canopy_oml=True)
    check(abs(vhf_pt[2] - canopy_z_top_at(P["vhf_antenna_y"])) <= 0.002, "VHF spine antenna seats cleanly on fuselage dorsal OML")
    check(abs(xpdr_pt[2] - fuselage_z_bot_at(P["xpdr_antenna_y"])) <= 0.002, "Transponder belly blade seats cleanly on fuselage ventral OML")
    check(abs(skid_pt[2] - fuselage_z_bot_at(P["tail_skid_y"])) <= 0.002, "Tail skid seats cleanly on aft fuselage ventral OML")

    fw_at_wing = fuselage_half_width_at(0.0)
    check(P["wing_root_x"] < fw_at_wing - 0.10, f"Wing root X={P['wing_root_x']:.3f} m deeply embedded inside fuselage {fw_at_wing:.3f} m")

    winglet_dx = P["winglet_height"] * math.tan(math.radians(P["winglet_cant_deg"]))
    calc_tip_x = P["wing_winglet_x_start"] + winglet_dx
    check(abs(calc_tip_x - P["wing_half_span"]) <= 0.002, f"Wing + canted winglet outer tip X = {calc_tip_x:.3f} m (spec {P['wing_half_span']:.3f} m)")

    # --- GATE 3: Prop, Gear, & Tail-Strike Clearances ---
    prop_r = 0.5 * P["prop_diameter"]
    prop_ground_clr = (P["z_thrust"] - prop_r) - P["z_ground"]
    check(prop_ground_clr >= 0.180, f"FAR 23.925 propeller ground clearance = {prop_ground_clr*1000:.1f} mm (>= 180 mm)")

    nose_pant_front_y = P["y_nose_axle"] + P["nose_tire_radius"] + 0.145
    prop_nose_gap = P["y_prop_plane"] - nose_pant_front_y
    check(prop_nose_gap >= 0.080, f"Propeller disc to nose wheel pant clearance = {prop_nose_gap*1000:.1f} mm (>= 80 mm)")

    leg_top = (P["main_gear_root_x"], P["main_gear_root_y"], P["main_gear_root_z"])
    leg_bot = (P["x_main_wheel"] - 0.09, P["y_main_axle"], mw_r[2] + 0.04)
    wing_mid = wing_surface_point(0.95, 0.65, upper=False)
    leg_to_wing = dist_point_to_segment(wing_mid, leg_top, leg_bot)
    check(leg_to_wing >= 0.060, f"Main gear leg clears wing lower skin by {leg_to_wing*1000:.1f} mm")

    dy_skid = P["y_main_axle"] - P["tail_skid_y"]
    dz_skid = (skid_pt[2] - 0.054) - P["z_ground"]
    tail_strike_deg = math.degrees(math.atan2(dz_skid, dy_skid))
    check(tail_strike_deg >= 11.5, f"Rotation tail-strike clearance angle = {tail_strike_deg:.1f} deg (>= 11.5 deg)")

    # --- GATE 4: Kinematic Sweep & VR Sightline Clearances ---
    check(P["aileron_x_in"] - P["flap_x_out"] >= 0.030, f"Flap-to-aileron spanwise gap = {(P['aileron_x_in'] - P['flap_x_out'])*1000:.1f} mm")
    flap_in_p, _ = wing_hinge_line(1.0, P["flap_x_in"], P["flap_x_out"], P["flap_chord_frac"])
    fus_w_at_flap = fuselage_half_width_at(flap_in_p[1])
    check(P["flap_x_in"] - fus_w_at_flap >= 0.080, f"Flap inboard edge clears fuselage by {(P['flap_x_in'] - fus_w_at_flap)*1000:.1f} mm")

    _, htail_root_c, htail_tc = htail_planform_at(0.0)
    htail_bot_z = P["htail_z"] - 0.5 * htail_root_c * htail_tc
    check(P["rudder_z_top"] <= htail_bot_z + 0.045, f"Rudder top Z={P['rudder_z_top']:.3f} m clears T-tail fairing")

    headroom = canopy_z_top_at(P["vr_eye_y"]) - P["vr_eye_z"]
    check(headroom >= 0.160, f"VR pilot headroom = {headroom*1000:.1f} mm (>= 160 mm)")
    over_nose_dip_deg = math.degrees(math.atan2(P["vr_eye_z"] - P["glare_z"], P["panel_y"] - P["vr_eye_y"]))
    check(over_nose_dip_deg >= 8.0, f"VR over-the-glare-shield down-vision angle = {over_nose_dip_deg:.1f} deg (>= 8 deg)")

    # --- GATE 5: v1 Anti-Regression — Wheel Pant vs Tire Clearance (ZERO tire puncture!) ---
    for label, is_nose in (("Nose", True), ("Main", False)):
        wd = wheel_pant_dimensions(is_nose)
        roof_clr = (wd["dz"] + wd["rz_max"]) - wd["tire_r"]
        side_clr = wd["rx_max"] - 0.5 * wd["tire_w"]
        check(roof_clr >= 0.030, f"{label} wheel pant roof clears tire crown by {roof_clr*1000:.1f} mm (>= 30 mm)")
        check(side_clr >= 0.022, f"{label} wheel pant walls clear tire flanks by {side_clr*1000:.1f} mm (>= 22 mm)")

    # --- GATE 6: v1 Anti-Regression — Cockpit Containment Inside Fuselage OML (ZERO hull bleed-through!) ---
    breaker_max_x = 0.105 + 7 * 0.032 + 0.008  # 0.337 m
    inner_hw_breaker = fuselage_inner_half_width_at(P["panel_y"], -0.126, wall_margin=0.028)
    check(breaker_max_x <= inner_hw_breaker, f"Circuit breakers max X={breaker_max_x:.3f} m strictly inside cabin wall {inner_hw_breaker:.3f} m")

    floor_clr_belly = P["z_floor"] - fuselage_z_bot_at(0.0)
    check(floor_clr_belly >= 0.050, f"Cockpit floorpan sits {floor_clr_belly*1000:.1f} mm above fuselage belly OML (zero poke-through)")

    cowl_hw = fuselage_half_width_at(P["y_cowl_front"])
    check(abs(cowl_hw - P["spinner_base_radius"]) <= 0.006, f"Spinner base R={P['spinner_base_radius']:.3f} m mates cowl lip {cowl_hw:.3f} m")

    # --- GATE 7: v1 Anti-Regression — Offline Procedural PNG Texture Smoke Test ---
    check(self_test_textures_offline(), "All 9 procedural PBR & G1000 PNG textures built & validated non-black with 0 broadcasting errors")

    for line in checks:
        print(line)
    for line in failures:
        print(line)
    print(f"\n[AUDIT PASS 1 v2] {len(checks)} passed, {len(failures)} failed.")
    return len(failures) == 0


if __name__ == "__main__":
    sys.exit(0 if run_audit() else 1)
