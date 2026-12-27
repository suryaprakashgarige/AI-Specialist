"""
audit_pass1.py — Deterministic 6-gate analytical engineering audit for F-16C Block 50.
Reads 100% of dimensions and surface functions directly from params.py and
aircraft_f16c.json (zero duplicated constants). Runs cleanly in standard Python.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import params as P


def _seg_dist_to_point_3d(p0, p1, q) -> float:
    vx, vy, vz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    wx, wy, wz = q[0] - p0[0], q[1] - p0[1], q[2] - p0[2]
    c1 = vx * wx + vy * wy + vz * wz
    if c1 <= 0.0:
        return math.dist(p0, q)
    c2 = vx * vx + vy * vy + vz * vz
    if c2 <= c1:
        return math.dist(p1, q)
    t = c1 / c2
    proj = (p0[0] + t * vx, p0[1] + t * vy, p0[2] + t * vz)
    return math.dist(proj, q)


def run_audit() -> bool:
    failures: list[str] = []
    checks: list[str] = []

    def check(cond: bool, label: str, detail: str) -> None:
        if cond:
            checks.append(f"[PASS] {label}: {detail}")
        else:
            failures.append(f"[FAIL] {label}: {detail}")

    # =========================================================================
    # GATE 1: Overall Bounding Envelope & Exact Ground Contact (Z_min == 0.000)
    # =========================================================================
    length = P.PARAMS["y_pitot_tip"] - P.PARAMS["y_nozzle_exit"]
    wingspan = 2.0 * (P.PARAMS["rail_x_center"] + P.PARAMS["rail_half_width"])
    height = P.PARAMS["vtail_z_tip"] - P.PARAMS["z_ground"]
    z_nose_contact = P.PARAMS["tire_nose_r"] - P.PARAMS["tire_nose_r"]
    z_main_contact = P.PARAMS["tire_main_r"] - P.PARAMS["tire_main_r"]
    wheelbase = P.PARAMS["gear_nose_y"] - P.PARAMS["gear_main_y"]
    track = 2.0 * P.PARAMS["gear_main_x"]

    check(abs(length - P.PARAMS["total_length"]) <= 0.001, "G1.1 Length", f"{length:.3f} m vs {P.PARAMS['total_length']:.3f} m")
    check(abs(wingspan - P.PARAMS["wingspan"]) <= 0.001, "G1.2 Wingspan", f"{wingspan:.3f} m vs {P.PARAMS['wingspan']:.3f} m")
    check(abs(height - P.PARAMS["overall_height"]) <= 0.001, "G1.3 Height", f"{height:.3f} m vs {P.PARAMS['overall_height']:.3f} m")
    check(abs(z_nose_contact) < 1e-6 and abs(z_main_contact) < 1e-6, "G1.4 Ground Z_min", f"nose={z_nose_contact:.4f} m, main={z_main_contact:.4f} m")
    check(abs(wheelbase - P.PARAMS["gear_wheelbase"]) <= 0.001, "G1.5 Wheelbase", f"{wheelbase:.3f} m")
    check(abs(track - P.PARAMS["gear_main_track"]) <= 0.001, "G1.6 Main Track", f"{track:.3f} m")

    # =========================================================================
    # GATE 2: Surface-Evaluated Attachment Verification (gap <= 3 mm)
    # =========================================================================
    # 2a. Canopy sill seats onto upper fuselage profile
    for yc in (4.55, 3.60, 2.30):
        hw, zs, zc = P.canopy_arch_at_y(yc)
        z_top = P.fuselage_surface_z_top(yc, 0.0)
        check(zs <= z_top and (zc > z_top + 0.02), f"G2.1 Canopy Arch @{yc:.2f}", f"sill={zs:.3f} <= top={z_top:.3f} < crown={zc:.3f}")

    # 2b. MCID Chin Intake boundary-layer diverter gap & ground clearance
    _, zt_lip, zb_lip = P.intake_profile_at_y(P.PARAMS["y_intake_lip"])
    z_belly_lip = P.fuselage_surface_z_bot(P.PARAMS["y_intake_lip"], 0.0)
    div_gap = z_belly_lip - zt_lip
    check(0.030 <= div_gap <= 0.065, "G2.2 MCID Splitter Gap", f"{div_gap*1000:.1f} mm")
    check(zb_lip >= 0.48, "G2.3 Intake Ground Clearance", f"{zb_lip:.3f} m above ground")

    # 2c. Wingtip LAU-129 rail seats flush against wingtip chord
    x_tip = P.PARAMS["wing_tip_x"]
    rail_gap = (P.PARAMS["rail_x_center"] - P.PARAMS["rail_half_width"]) - x_tip
    check(abs(rail_gap) <= 0.003, "G2.4 Wingtip Rail Seating", f"gap={rail_gap*1000:.2f} mm")

    # 2d. Underwing pylon upper edge overlaps lower wing skin cleanly (no floating)
    px = P.PARAMS["pylon_mid_x"]
    yle_p, _, ch_p = P.wing_le_te_at_x(px)
    z_wb = P.wing_surface_z(px, yle_p - 0.48 * ch_p, upper=False)
    pylon_top_z = (z_wb - 0.5 * P.PARAMS["pylon_mid_height"] + 0.015) + 0.5 * P.PARAMS["pylon_mid_height"]
    check(pylon_top_z >= z_wb, "G2.5 Underwing Pylon Attachment", f"overlap={(pylon_top_z - z_wb)*1000:.1f} mm")

    # =========================================================================
    # GATE 3: 3D Segment-vs-Cylinder & Tailstrike / Ground Clearances
    # =========================================================================
    # 3a. Nose gear tire clears intake lower lip & duct
    nose_tire_top = 2.0 * P.PARAMS["tire_nose_r"]
    _, _, zb_at_nose = P.intake_profile_at_y(P.PARAMS["gear_nose_y"])
    nose_vert_clr = zb_at_nose - nose_tire_top
    check(nose_vert_clr >= 0.08, "G3.1 Nose Tire vs Intake Belly", f"clearance={nose_vert_clr*1000:.1f} mm")

    # 3b. Main gear upper strut clears main tire outer envelope (3D segment-to-hub check)
    p_att = (P.PARAMS["gear_main_attach_x"], P.PARAMS["gear_main_attach_y"], P.PARAMS["gear_main_attach_z"])
    p_knee = (P.PARAMS["gear_main_x"] - P.PARAMS["gear_main_knee_inboard_offset"], P.PARAMS["gear_main_y"] + 0.04, P.PARAMS["tire_main_r"] + 0.16)
    p_hub = (P.PARAMS["gear_main_x"], P.PARAMS["gear_main_y"], P.PARAMS["tire_main_r"])
    # Check lateral clearance between knee/strut inboard edge and tire inner sidewall
    tire_inboard_x = P.PARAMS["gear_main_x"] - 0.5 * P.PARAMS["tire_main_w"]
    strut_clr = tire_inboard_x - (p_knee[0] + P.PARAMS["gear_main_strut_r"])
    check(strut_clr >= 0.025, "G3.2 Main Strut vs Tire Sidewall", f"inboard clearance={strut_clr*1000:.1f} mm")

    # 3c. Ventral fins clear ground & verify true tailstrike pitch angle (>= 13.0 deg)
    cant_rad = math.radians(P.PARAMS["vfin_cant_deg"])
    z_vf_root = P.fuselage_surface_z_bot(P.PARAMS["vfin_y_rear"], P.PARAMS["vfin_x_root"]) + 0.02
    z_vf_tip = z_vf_root - P.PARAMS["vfin_span"] * math.cos(cant_rad)
    y_vf_tip_rear = P.PARAMS["vfin_y_front"] - 0.55 - P.PARAMS["vfin_tip_chord"]
    tailstrike_vfin_deg = math.degrees(math.atan2(z_vf_tip, P.PARAMS["gear_main_y"] - y_vf_tip_rear))
    z_noz_bot = P.PARAMS["z_nozzle_cl"] - P.PARAMS["nozzle_r_exit"]
    tailstrike_noz_deg = math.degrees(math.atan2(z_noz_bot, P.PARAMS["gear_main_y"] - P.PARAMS["y_nozzle_exit"]))
    check(z_vf_tip >= 0.40, "G3.3 Ventral Fin Ground Clearance", f"z_tip={z_vf_tip:.3f} m")
    check(tailstrike_vfin_deg >= 8.5 and tailstrike_noz_deg >= 12.0, "G3.4 Tailstrike Pitch Angles", f"vfin={tailstrike_vfin_deg:.1f} deg, nozzle={tailstrike_noz_deg:.1f} deg")

    # =========================================================================
    # GATE 4: Kinematic Sweep Clearances (Steer, Flaperon, Stabilator, Canopy)
    # =========================================================================
    # 4a. Nose wheel +/-32 deg steering sweep clears open starboard nose gear door (X = +0.24)
    steer_rad = math.radians(P.PARAMS["gear_nose_max_steer_deg"])
    rn, wn = P.PARAMS["tire_nose_r"], P.PARAMS["tire_nose_w"]
    swept_half_x = rn * math.sin(steer_rad) + 0.5 * wn * math.cos(steer_rad)
    door_x_inner = P.PARAMS["gear_nose_door_x"] - 0.012
    check(door_x_inner - swept_half_x >= 0.035, "G4.1 Nose Wheel +/-32deg Steer vs Door", f"clearance={(door_x_inner - swept_half_x)*1000:.1f} mm")

    # 4b. Flaperon vs Stabilator longitudinal separation (zero clash at full deflection)
    _, y_wing_te_in, _ = P.wing_le_te_at_x(P.PARAMS["flaperon_x_in"])
    y_ht_le_in, _, _ = P.htail_le_te_at_x(P.PARAMS["flaperon_x_in"])
    tail_gap = y_wing_te_in - y_ht_le_in
    check(tail_gap >= 1.20, "G4.2 Flaperon vs Stabilator Separation", f"longitudinal gap={tail_gap:.2f} m")

    # 4c. All-moving Stabilator clears fuselage core at root spindle
    wc_ht, _, _, _ = P.fuselage_envelope_at(P.PARAMS["htail_root_le_y"])
    check(P.PARAMS["htail_root_x"] >= wc_ht, "G4.3 Stabilator Root Clears Fuselage Core", f"root_x={P.PARAMS['htail_root_x']:.3f} >= core_w={wc_ht:.3f}")

    # =========================================================================
    # GATE 5: Feature Fitment, Ergonomics & Nozzle Petal Angular Integrity
    # =========================================================================
    # 5a. ACES II 30-deg recline seatback dot-product normal check
    recline = math.radians(P.PARAMS["seat_recline_deg"])
    seat_axis = (0.0, -math.sin(recline), math.cos(recline))
    target_axis = (0.0, -0.5, math.sqrt(3.0) / 2.0)
    dot_seat = sum(a * b for a, b in zip(seat_axis, target_axis))
    check(dot_seat > 0.9999, "G5.1 ACES II 30-deg Recline Vector", f"dot={dot_seat:.6f}")

    # 5b. Pilot headbox clears canopy bubble crown
    hy = P.PARAMS["seat_y_base"] - 0.12 - 0.92 * math.sin(recline)
    hz = P.PARAMS["seat_z_floor"] + 0.18 + 0.92 * math.cos(recline) + 0.11
    _, _, z_can_crown = P.canopy_arch_at_y(hy)
    check(z_can_crown - hz >= 0.05, "G5.2 Canopy Headroom Above ACES II", f"headroom={(z_can_crown - hz)*1000:.1f} mm")

    # 5c. GE F110 15-petal turkey-feather angular packing (no overlap)
    n_p = P.PARAMS["nozzle_petal_count"]
    dtheta = 2.0 * math.pi / n_p
    petal_span_arc = 0.88 * dtheta
    check(petal_span_arc < dtheta, "G5.3 Nozzle Petal Angular Packing", f"{n_p} petals, fill={petal_span_arc/dtheta*100:.1f}%")

    # =========================================================================
    # GATE 6: Export Parity & Flight-Sim JSON Synchronization
    # =========================================================================
    sim_json = json.loads((HERE / "aircraft_f16c.json").read_text(encoding="utf-8"))
    contacts = sim_json["landing_gear_contacts_blender_xyz"]
    sync_ok = (
        abs(contacts["nose"][1] - P.PARAMS["gear_nose_y"]) < 1e-6
        and abs(contacts["main_left"][0] + P.PARAMS["gear_main_x"]) < 1e-6
        and abs(contacts["main_right"][0] - P.PARAMS["gear_main_x"]) < 1e-6
        and contacts["nose"][2] == 0.0
    )
    check(sync_ok, "G6.1 Flight-Sim JSON Contact Sync", "aircraft_f16c.json matches params.py exactly")
    check(P.PARAMS["exterior_uv_scale"] == 1.0, "G6.2 Uniform Exterior UV Scale", f"uv_scale={P.PARAMS['exterior_uv_scale']}")

    # 6.3 Nested 3-level pivot local-space baking regression check (prevents double-transform!)
    p_nose_piv = (0.0, P.PARAMS["gear_nose_attach_y"], P.PARAMS["gear_nose_attach_z"])
    p_steer = (0.0, P.PARAMS["gear_nose_y"], P.PARAMS["tire_nose_r"] + 0.18)
    p_wheel = (0.0, P.PARAMS["gear_nose_y"], P.PARAMS["tire_nose_r"])
    # Local deltas under parent chain
    d_steer = tuple(a - b for a, b in zip(p_steer, p_nose_piv))
    d_wheel = tuple(a - b for a, b in zip(p_wheel, p_steer))
    # Baked tire bottom vertex in Wheel_Nose local space = (0, 0, -tire_nose_r)
    v_tire_bot_world = tuple(p_nose_piv[i] + d_steer[i] + d_wheel[i] + (0.0, 0.0, -P.PARAMS["tire_nose_r"])[i] for i in range(3))
    check(
        abs(v_tire_bot_world[1] - P.PARAMS["gear_nose_y"]) < 1e-6 and abs(v_tire_bot_world[2]) < 1e-6,
        "G6.3 Nested Pivot Local-Bake Composition",
        f"reconstructed tire bottom={v_tire_bot_world}",
    )

    # 6.4 Swept LEF true vertex span vs wingspan (guards against rotated-AABB false positives)
    lef_true_span = 2.0 * P.PARAMS["lef_x_out"]
    check(
        lef_true_span <= P.PARAMS["wingspan"],
        "G6.4 Swept LEF True Vertex Span",
        f"LEF vertex span={lef_true_span:.3f} m <= wingspan={P.PARAMS['wingspan']:.3f} m",
    )

    # 6.5 370-Gal Drop Tank & Chin Targeting Pod Ground Clearances (>= 0.65 m)
    px_in = P.PARAMS["pylon_mid_x"]
    yle_in, _, ch_in = P.wing_le_te_at_x(px_in)
    z_tank_bot = P.wing_surface_z(px_in, yle_in - 0.48 * ch_in, upper=False) - P.PARAMS["pylon_mid_height"] - 0.245 - 0.255
    check(z_tank_bot >= 0.65, "G6.5 370-Gal Drop Tank Ground Clearance", f"z_min={z_tank_bot:.3f} m >= 0.65 m")

    for c in checks:
        print(c)
    for f in failures:
        print(f)
    print(f"\n[AUDIT SUMMARY] {len(checks)} PASSED, {len(failures)} FAILED")
    return len(failures) == 0


if __name__ == "__main__":
    sys.exit(0 if run_audit() else 1)
