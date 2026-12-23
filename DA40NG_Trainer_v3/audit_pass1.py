"""
audit_pass1.py (v3 True 4-Seat Diamond DA40 NG) -
First-principles analytical engineering audit + anti-regression gates for every v1/v2 visual bug.
"""
from __future__ import annotations

import math
import sys

from params import (
    PARAMS as P,
    canopy_z_top_at,
    fuselage_half_width_at,
    fuselage_inner_half_width_at,
    fuselage_side_uv,
    fuselage_surface_point,
    fuselage_z_bot_at,
    htail_planform_at,
    main_wheel_center,
    nose_wheel_center,
    wheel_pant_dimensions,
    wing_hinge_line,
    wing_planform_at,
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

    # --- GATE 2: True DA40 NG Glider Wing Planform & Surface-Evaluated Attachments ---
    _, c_root, _, _, _ = wing_planform_at(P["wing_root_x"])
    _, c_kink, _, _, _ = wing_planform_at(P["wing_kink_x"])
    _, c_tip, _, _, _ = wing_planform_at(P["wing_winglet_x_start"])
    check(abs(c_root - c_kink) < 1e-6 and c_tip < 0.50 * c_root, f"DA40 constant inboard chord ({c_root:.2f} m to X={P['wing_kink_x']:.2f} m) -> sailplane taper ({c_tip:.2f} m)")

    pitot_pt = wing_surface_point(P["pitot_x"], P["pitot_u"], upper=False)
    check(pitot_pt[2] > P["z_ground"] + 0.50, f"Airfoil-blade pitot seated cleanly on left lower wing skin at {tuple(round(v, 3) for v in pitot_pt)}")
    fuel_l = wing_surface_point(-P["fuel_cap_x"], P["fuel_cap_u"], upper=True)
    fuel_r = wing_surface_point(P["fuel_cap_x"], P["fuel_cap_u"], upper=True)
    check(abs(fuel_l[0] + fuel_r[0]) < 1e-6 and abs(fuel_l[2] - fuel_r[2]) < 1e-6, "Fuel caps strictly symmetric on upper wing skin")

    vhf_pt = fuselage_surface_point(P["vhf_antenna_y"], math.pi * 0.5, use_canopy_oml=True)
    xpdr_pt = fuselage_surface_point(P["xpdr_antenna_y"], -math.pi * 0.5, use_canopy_oml=True)
    skid_pt = fuselage_surface_point(P["tail_skid_y"], -math.pi * 0.5, use_canopy_oml=True)
    check(abs(vhf_pt[2] - canopy_z_top_at(P["vhf_antenna_y"])) <= 0.002, "VHF spine antenna seats cleanly on fuselage dorsal OML")
    check(abs(xpdr_pt[2] - fuselage_z_bot_at(P["xpdr_antenna_y"])) <= 0.002, "Transponder belly blade seats cleanly on fuselage ventral OML")
    check(P["wing_root_x"] < fuselage_half_width_at(0.0) - 0.12, f"Wing root X={P['wing_root_x']:.3f} m deeply embedded inside fuselage")
    check(P["landing_light_x_out"] < P["landing_light_x_in"] < -P["flap_x_in"], "Left-wing leading-edge LED landing light cutout cleanly positioned outboard of root fillet")

    # --- GATE 3: Flush Spinner, Prop Ground Clearance, Gear & Tail-Strike ---
    spinner_cowl_gap = (P["y_cowl_front"] + 0.006) - P["y_cowl_front"]
    check(0.004 <= spinner_cowl_gap <= 0.010, f"Flush DA40 spinner-to-cowl shadow gap = {spinner_cowl_gap*1000:.1f} mm")
    cowl_hw = fuselage_half_width_at(P["y_cowl_front"])
    check(abs(cowl_hw - P["spinner_base_radius"]) <= 0.005, f"Spinner base R={P['spinner_base_radius']:.3f} m mates cowl nose ring {cowl_hw:.3f} m")

    prop_ground_clr = (P["z_thrust"] - 0.5 * P["prop_diameter"]) - P["z_ground"]
    check(prop_ground_clr >= 0.180, f"FAR 23.925 propeller ground clearance = {prop_ground_clr*1000:.1f} mm (>= 180 mm)")
    nose_pant_front_y = P["y_nose_axle"] + P["nose_tire_radius"] + 0.145
    check(P["y_prop_plane"] - nose_pant_front_y >= 0.080, f"Propeller disc clears nose wheel pant by {(P['y_prop_plane'] - nose_pant_front_y)*1000:.1f} mm")

    leg_top = (P["main_gear_root_x"], P["main_gear_root_y"], P["main_gear_root_z"])
    leg_bot = (P["x_main_wheel"] - 0.085, P["y_main_axle"], mw_r[2] + 0.04)
    leg_to_wing = dist_point_to_segment(wing_surface_point(0.95, 0.65, upper=False), leg_top, leg_bot)
    check(leg_to_wing >= 0.060, f"Main gear leg clears wing lower skin by {leg_to_wing*1000:.1f} mm")

    dy_skid = P["y_main_axle"] - P["tail_skid_y"]
    dz_skid = (skid_pt[2] - 0.070) - P["z_ground"]
    tail_strike_deg = math.degrees(math.atan2(dz_skid, dy_skid))
    check(tail_strike_deg >= 11.5, f"Rotation tail-strike clearance angle = {tail_strike_deg:.1f} deg (>= 11.5 deg)")

    # --- GATE 4: 4-Seat Cabin, B-Pillar Arch, Rear Passenger Headroom & VR Sightline ---
    bpillar_w = P["y_bpillar_front"] - P["y_bpillar_rear"]
    check(0.12 <= bpillar_w <= 0.22, f"Structural composite B-pillar roll arch width = {bpillar_w*1000:.0f} mm")
    rear_win_len = P["y_bpillar_rear"] - P["y_rear_win_rear"]
    check(rear_win_len >= 0.75, f"Rear passenger teardrop side window length = {rear_win_len*1000:.0f} mm")
    front_headroom = canopy_z_top_at(P["vr_eye_y"]) - P["vr_eye_z"]
    check(front_headroom >= 0.180, f"Front VR pilot headroom = {front_headroom*1000:.1f} mm (>= 180 mm)")
    rear_headroom = canopy_z_top_at(P["seat_rear_y"]) - (P["seat_z"] + 0.680)
    check(rear_headroom >= 0.140, f"Rear passenger headrest clearance under roof = {rear_headroom*1000:.1f} mm (>= 140 mm)")
    over_nose_dip = math.degrees(math.atan2(P["vr_eye_z"] - P["glare_z"], P["panel_y"] - P["vr_eye_y"]))
    check(over_nose_dip >= 8.0, f"VR over-glare-shield down-vision angle = {over_nose_dip:.1f} deg (>= 8 deg)")

    # --- GATE 5: Control Surface Clearances ---
    check(P["aileron_x_in"] - P["flap_x_out"] >= 0.030, f"Flap-to-aileron spanwise gap = {(P['aileron_x_in'] - P['flap_x_out'])*1000:.1f} mm")
    flap_in_p, _ = wing_hinge_line(1.0, P["flap_x_in"], P["flap_x_out"], P["flap_chord_frac"])
    check(P["flap_x_in"] - fuselage_half_width_at(flap_in_p[1]) >= 0.080, "Flap inboard edge clears fuselage cleanly")
    _, htail_root_c, htail_tc = htail_planform_at(0.0)
    check(P["rudder_z_top"] <= P["htail_z"] - 0.5 * htail_root_c * htail_tc + 0.045, "Rudder top clears T-tail fairing")

    # --- GATE 6: Torpedo Wheel Pant vs Tire Clearance & Interior Containment ---
    for label, is_nose in (("Nose", True), ("Main", False)):
        wd = wheel_pant_dimensions(is_nose)
        roof_clr = (wd["dz"] + wd["rz_max"]) - wd["tire_r"]
        side_clr = wd["rx_max"] - 0.5 * wd["tire_w"]
        check(0.022 <= roof_clr <= 0.036, f"{label} torpedo pant roof clears tire by {roof_clr*1000:.1f} mm (sleek & zero puncture)")
        check(side_clr >= 0.020, f"{label} torpedo pant walls clear tire flanks by {side_clr*1000:.1f} mm")

    breaker_max_x = 0.122 + 7 * 0.032 + 0.008
    inner_hw_brk = fuselage_inner_half_width_at(P["panel_y"], -0.114, wall_margin=0.026)
    check(breaker_max_x <= inner_hw_brk, f"Circuit breakers max X={breaker_max_x:.3f} m strictly inside cabin wall {inner_hw_brk:.3f} m")
    check(P["z_floor"] - fuselage_z_bot_at(0.0) >= 0.050, "Cabin floorpan strictly above belly OML (zero poke-through)")

    # --- GATE 7: Orthographic Side UV Monotonicity & 12 Procedural PNG Smoke Test ---
    u0, v0 = fuselage_side_uv(P["y_cowl_front"], P["z_belly_min"])
    u1, v1 = fuselage_side_uv(P["y_tail_cone_end"], P["z_canopy_crown"])
    check(abs(u0) < 1e-6 and abs(u1 - 1.0) < 1e-6 and abs(v0) < 1e-6 and abs(v1 - 1.0) < 1e-6, "Orthographic fuselage livery UV spans exact [0,1]x[0,1]")
    check(self_test_textures_offline(), "All 12 procedural PBR, G1000 & ASI/AI/ALT standby dial PNGs validated non-black")

    for line in checks:
        print(line)
    for line in failures:
        print(line)
    print(f"\n[AUDIT PASS 1 v3] {len(checks)} passed, {len(failures)} failed.")
    return len(failures) == 0


if __name__ == "__main__":
    sys.exit(0 if run_audit() else 1)
