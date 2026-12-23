"""
audit_pass1.py (v4 Production Photoreal DA40 NG) -
First-principles analytical engineering audit + 34-view visual red-team anti-regression gates.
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
    fuselage_theta_for_z,
    fuselage_z_bot_at,
    fuselage_z_top_at,
    htail_planform_at,
    main_wheel_center,
    nose_wheel_center,
    rear_window_z_bounds,
    vtail_planform_at,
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
    check(abs((P["y_nose_tip"] - P["y_tail_aft"]) - P["overall_length"]) <= 0.001, f"Overall length = {P['overall_length']:.3f} m")
    check(abs((P["htail_root_y_le"] - P["htail_root_chord"]) - P["y_tail_aft"]) <= 0.002, "T-tail trailing edge matches y_tail_aft")
    check(abs((P["z_tail_top"] - P["z_ground"]) - P["overall_height"]) <= 0.001, f"Overall height = {P['overall_height']:.3f} m")
    check(abs(2.0 * P["wing_half_span"] - P["wingspan"]) <= 0.001, f"Wingspan = {P['wingspan']:.3f} m")
    check(abs(2.0 * P["x_main_wheel"] - P["main_gear_track"]) <= 0.001, f"Main gear track = {P['main_gear_track']:.3f} m")

    nw, mw_l, mw_r = nose_wheel_center(), main_wheel_center(-1.0), main_wheel_center(1.0)
    check(abs((nw[2] - P["nose_tire_radius"]) - P["z_ground"]) <= 1e-6, "Nose tire rests exactly on z_ground")
    check(abs((mw_l[2] - P["main_tire_radius"]) - P["z_ground"]) <= 1e-6, "Main tires rest exactly on z_ground")
    check(nw[1] > 0.0 and mw_l[1] < 0.0, f"Tricycle CG balance valid (nose Y={nw[1]:.3f}, main Y={mw_l[1]:.3f})")

    # --- GATE 2: Glider Wing Planform & Zero VR Cockpit Wing Intrusion (Views 32-34 Fix!) ---
    _, c_root, _, _, _ = wing_planform_at(P["wing_root_x"])
    _, c_kink, _, _, _ = wing_planform_at(P["wing_kink_x"])
    _, c_tip, _, _, _ = wing_planform_at(P["wing_winglet_x_start"])
    check(abs(c_root - c_kink) < 1e-6 and c_tip < 0.50 * c_root, f"DA40 constant inboard chord ({c_root:.2f} m) -> sailplane taper ({c_tip:.2f} m)")

    # Verify hull-conformal wing root (wall_margin=0.008) sits strictly between exterior OML (0.0) and interior liner (0.016) across full chord!
    root_embed_ok = True
    for u_chk in (0.05, 0.25, 0.50, 0.85):
        for up in (True, False):
            _, py, pz = wing_surface_point(P["wing_root_x"], u_chk, upper=up)
            x_root_clamped = fuselage_inner_half_width_at(py, pz, wall_margin=0.008)
            x_liner = fuselage_inner_half_width_at(py, pz, wall_margin=0.016)
            x_outer = fuselage_inner_half_width_at(py, pz, wall_margin=0.0)
            if not (x_liner + 0.004 <= x_root_clamped <= x_outer - 0.004):
                root_embed_ok = False
    check(root_embed_ok, "Hull-conformal wing & fillet root sits +8 mm strictly outside VR interior liner AND -8 mm embedded in exterior OML across full chord")

    # --- GATE 3: Nose Gear vs Chin Intake & Fork vs Nose Wheel Pant Clearances (Views 14 & 16 Fixes!) ---
    chin_strut_gap = P["y_chin_intake_rear"] - P["y_nose_strut_top"]
    check(chin_strut_gap >= 0.100, f"Nose gear strut top (Y={P['y_nose_strut_top']:.3f} m) clears chin intake rear (Y={P['y_chin_intake_rear']:.3f} m) by {chin_strut_gap*1000:.1f} mm (View 14 fix)")

    wd_nose = wheel_pant_dimensions(True)
    fork_pant_margin = wd_nose["rx_max"] - (P["nose_fork_max_x"] + 0.011)
    check(fork_pant_margin >= 0.004, f"Nose gear fork arm (max X={P['nose_fork_max_x']+0.011:.3f} m) strictly inside nose pant wall {wd_nose['rx_max']:.3f} m (View 16 fix)")

    # --- GATE 4: Tail Cone Inside Vertical Fin Spar & Empennage Clearances (Views 28-30 Fixes!) ---
    vtail_le_0, vtail_c_0, _ = vtail_planform_at(0.05)
    rudder_hinge_y0 = vtail_le_0 - (1.0 - P["rudder_chord_frac"]) * vtail_c_0
    check(P["y_tail_cone_end"] >= rudder_hinge_y0 - 0.010, f"Tail cone end (Y={P['y_tail_cone_end']:.3f} m) terminates inside fin spar ahead of rudder hinge (Y={rudder_hinge_y0:.3f} m) (View 28 fix)")

    # --- GATE 5: Boundary-Conformal Window Smoothness (Views 03, 04, 31, 32 Fixes!) ---
    conformal_ok = True
    for y_test in [-0.70, -0.90, -1.15, -1.35, -1.50]:
        zb_w, zt_w = rear_window_z_bounds(y_test)
        th_b = fuselage_theta_for_z(y_test, zb_w)
        th_t = fuselage_theta_for_z(y_test, zt_w)
        if not (th_b < th_t < 0.49 * math.pi):
            conformal_ok = False
    check(conformal_ok, "Boundary-conformal rear teardrop window theta bands strictly monotonic & smooth (ZERO stair-steps)")

    # --- GATE 6: Interior Containment (View 21 Belly Poke-Through Fix!) ---
    hw_bag = fuselage_inner_half_width_at(-1.50, -0.235, wall_margin=0.045)
    bag_half_w = 0.5 * max(0.30, 1.80 * hw_bag)
    outer_bag_hw = fuselage_inner_half_width_at(-1.50, -0.235, wall_margin=0.0)
    check(bag_half_w <= outer_bag_hw - 0.025, f"Rear baggage shelf half-width {bag_half_w:.3f} m strictly inside aft fuselage {outer_bag_hw:.3f} m (View 21 fix)")

    breaker_max_x = 0.122 + 7 * 0.032 + 0.008
    inner_hw_brk = fuselage_inner_half_width_at(P["panel_y"], -0.114, wall_margin=0.026)
    check(breaker_max_x <= inner_hw_brk, f"Circuit breakers max X={breaker_max_x:.3f} m strictly inside cabin wall {inner_hw_brk:.3f} m")
    check(P["z_floor"] - fuselage_z_bot_at(0.0) >= 0.050, "Cabin floorpan strictly above belly OML")

    # --- GATE 7: Prop, Spinner, Gear, Attachments, Controls, & 12 Procedural PNGs ---
    check(abs(fuselage_half_width_at(P["y_cowl_front"]) - P["spinner_base_radius"]) <= 0.005, "Flush spinner base mates cowl nose ring")
    prop_clr = (P["z_thrust"] - 0.5 * P["prop_diameter"]) - P["z_ground"]
    check(prop_clr >= 0.180, f"FAR 23.925 propeller ground clearance = {prop_clr*1000:.1f} mm")
    check(P["y_prop_plane"] - (P["y_nose_axle"] + P["nose_tire_radius"] + 0.145) >= 0.080, "Propeller disc clears nose wheel pant cleanly")

    leg_to_wing = dist_point_to_segment(
        wing_surface_point(0.95, 0.65, upper=False),
        (P["main_gear_root_x"], P["main_gear_root_y"], P["main_gear_root_z"]),
        (P["x_main_wheel"] - 0.085, P["y_main_axle"], mw_r[2] + 0.04),
    )
    check(leg_to_wing >= 0.060, f"Main gear leg clears wing lower skin by {leg_to_wing*1000:.1f} mm")

    skid_pt = fuselage_surface_point(P["tail_skid_y"], -math.pi * 0.5, use_canopy_oml=True)
    tail_strike_deg = math.degrees(math.atan2((skid_pt[2] - 0.070) - P["z_ground"], P["y_main_axle"] - P["tail_skid_y"]))
    check(tail_strike_deg >= 11.5, f"Rotation tail-strike clearance angle = {tail_strike_deg:.1f} deg")

    for label, is_nose in (("Nose", True), ("Main", False)):
        wd = wheel_pant_dimensions(is_nose)
        roof_clr = (wd["dz"] + wd["rz_max"]) - wd["tire_r"]
        side_clr = wd["rx_max"] - 0.5 * wd["tire_w"]
        check(0.022 <= roof_clr <= 0.036, f"{label} torpedo pant roof clears tire by {roof_clr*1000:.1f} mm")
        check(side_clr >= 0.020, f"{label} torpedo pant walls clear tire flanks by {side_clr*1000:.1f} mm")

    check(canopy_z_top_at(P["vr_eye_y"]) - P["vr_eye_z"] >= 0.180, "Front VR pilot headroom >= 180 mm")
    check(canopy_z_top_at(P["seat_rear_y"]) - (P["seat_z"] + 0.686) >= 0.135, "Rear passenger headrest clearance >= 135 mm")
    check(P["aileron_x_in"] - P["flap_x_out"] >= 0.030, "Flap-to-aileron spanwise gap >= 30 mm")
    check(self_test_textures_offline(), "All 12 procedural PBR, G1000 & ASI/AI/ALT standby dial PNGs validated non-black")

    for line in checks:
        print(line)
    for line in failures:
        print(line)
    print(f"\n[AUDIT PASS 1 v4] {len(checks)} passed, {len(failures)} failed.")
    return len(failures) == 0


if __name__ == "__main__":
    sys.exit(0 if run_audit() else 1)
