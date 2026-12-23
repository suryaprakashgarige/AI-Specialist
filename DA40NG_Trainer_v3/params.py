"""
params.py - Single Source of Truth for DA40NG_Trainer_v3 (True 4-Seat Diamond DA40 NG).
Blender native frame: +X right wing, +Y forward nose, +Z up, Origin (0,0,0) = CG (25% MAC).
glTF export (export_yup=True) maps: +X -> +X (right), +Y -> -Z (forward), +Z -> +Y (up).
"""
from __future__ import annotations

import math

PARAMS = {
    # --- Primary Envelope (Strict Metric, Meters) ---
    "overall_length": 8.060,
    "wingspan": 11.940,
    "overall_height": 1.970,
    "main_gear_track": 2.970,
    "z_ground": -1.020,
    "z_tail_top": 0.950,            # z_ground + 1.970 = +0.950 m
    "y_nose_tip": 2.620,            # Spinner apex (+Y forward)
    "y_tail_aft": -5.440,           # Aftmost elevator TE -> 2.620 - (-5.440) = 8.060 m

    # --- Propulsion (Austro AE300 + MT 3-Blade Scimitar Prop) ---
    "y_prop_plane": 2.240,
    "y_cowl_front": 2.205,          # Flush 6 mm shadow gap behind spinner backplate (y=2.211)
    "z_thrust": 0.100,              # 1.120 m above ground
    "spinner_length": 0.380,        # 2.240 + 0.380 = 2.620 m
    "spinner_base_radius": 0.160,
    "spinner_bolt_count": 10,
    "prop_diameter": 1.800,         # R = 0.900 m -> 220 mm FAR 23.925 ground clearance
    "prop_blade_count": 3,
    "prop_root_chord": 0.088,
    "prop_max_chord": 0.136,
    "prop_tip_chord": 0.040,

    # --- 4-Seat Fuselage, Forward Canopy, B-Pillar & Rear Teardrop Windows ---
    "y_firewall": 1.040,
    "y_canopy_front": 0.960,        # Steeply raked forward windshield sill / hinge
    "y_bpillar_front": -0.520,      # Front edge of structural composite B-pillar roll arch
    "y_bpillar_rear": -0.680,       # Rear edge of B-pillar roll arch
    "y_rear_win_rear": -1.520,      # Aft tip of teardrop rear passenger side windows
    "y_tail_cone_end": -5.140,      # Ends cleanly at rudder hinge line (no dangling spike!)
    "fuselage_max_half_w": 0.590,   # 1.180 m cabin exterior width
    "z_floor": -0.345,              # Strictly above belly OML (-0.415)
    "z_belly_min": -0.415,
    "z_canopy_crown": 0.615,        # Full 4-seat Diamond cabin crown

    # --- Main Wing (True Glider-Derived DA40 NG Planform: Constant Inboard -> Tapered Outboard -> Tall Swept Winglets) ---
    "wing_half_span": 5.970,        # 11.940 / 2
    "wing_winglet_x_start": 5.680,  # Smooth 0.290 m radius elbow transitioning into tall 0.420 m swept winglet
    "wing_root_x": 0.420,           # Deeply embedded inside fuselage for seamless root fillet
    "wing_root_y_le": 0.420,
    "wing_inboard_chord": 1.320,    # Constant rectangular inboard chord out to kink (40% span)
    "wing_kink_x": 2.400,           # Real DA40 planform break
    "wing_kink_y_le": 0.420,        # Straight inboard leading edge
    "wing_tip_y_le": 0.220,         # Subtle outboard LE sweep
    "wing_tip_chord": 0.560,        # High-aspect slender outboard tip
    "wing_dihedral_deg": 5.0,
    "wing_root_z": -0.265,
    "wing_twist_tip_deg": -2.0,
    "wing_t_c_root": 0.152,
    "wing_t_c_tip": 0.118,
    "winglet_height": 0.420,        # Tall graceful DA40 NG blended winglet
    "winglet_sweep_y": -0.420,      # Swept aft along sailplane profile
    "winglet_tip_chord": 0.210,

    # --- Control Surfaces (Wings) ---
    "flap_x_in": 0.720,
    "flap_x_out": 2.940,
    "flap_chord_frac": 0.25,
    "aileron_x_in": 2.990,
    "aileron_x_out": 5.520,
    "aileron_chord_frac": 0.23,

    # --- T-Tail Empennage & Ventral Fin ---
    "vtail_root_y_le": -3.960,
    "vtail_root_chord": 1.240,
    "vtail_root_z": -0.020,
    "vtail_tip_y_le": -4.640,
    "vtail_tip_chord": 0.720,
    "vtail_tip_z": 0.945,
    "rudder_z_bot": -0.020,         # Rudder extends cleanly down to tail boom centerline!
    "rudder_z_top": 0.865,
    "rudder_chord_frac": 0.36,
    "htail_half_span": 1.440,
    "htail_z": 0.885,
    "htail_root_y_le": -4.560,
    "htail_root_chord": 0.880,      # TE at -5.440 m (exact 8.060 m length)
    "htail_tip_y_le": -4.630,
    "htail_tip_chord": 0.620,
    "elevator_chord_frac": 0.38,
    "elevator_x_in": 0.080,
    "elevator_x_out": 1.400,

    # --- Landing Gear (Robust Composite Main + 14-deg Raked Trailing-Link Nose + Torpedo Wheel Pants) ---
    "y_nose_axle": 1.760,
    "nose_tire_radius": 0.185,
    "nose_tire_width": 0.120,
    "nose_pant_top_clearance": 0.026,   # Razor-sleek low-slung torpedo clearance (no marshmallow bulge!)
    "nose_pant_side_clearance": 0.022,
    "y_main_axle": -0.380,
    "x_main_wheel": 1.485,              # Track = 2.970 m
    "main_tire_radius": 0.205,
    "main_tire_width": 0.140,
    "main_pant_top_clearance": 0.028,
    "main_pant_side_clearance": 0.024,
    "main_gear_root_x": 0.420,
    "main_gear_root_y": -0.260,
    "main_gear_root_z": -0.340,

    # --- Exterior Micro-Hardware ---
    "pitot_x": -2.450,
    "pitot_u": 0.28,
    "stall_vane_x": -1.780,
    "landing_light_x_in": -1.160,
    "landing_light_x_out": -1.420,
    "fuel_cap_x": 1.850,
    "fuel_cap_u": 0.34,
    "vhf_antenna_y": -2.250,
    "xpdr_antenna_y": -1.550,
    "tail_skid_y": -4.450,
    "exhaust_y": 1.480,
    "exhaust_x": -0.210,

    # --- VR 4-Seat Cockpit Layout (G1000 NXi) ---
    "seat_x": 0.265,
    "seat_y": -0.180,               # Front pilot/copilot seats
    "seat_rear_y": -0.960,          # Rear 2-seat passenger bench!
    "seat_z": -0.285,
    "panel_y": 0.650,
    "glare_z": 0.205,
    "stick_x": 0.265,
    "stick_y": 0.230,
    "stick_z_base": -0.320,
    "throttle_x": 0.000,
    "throttle_y": 0.330,
    "throttle_z_base": -0.140,
    "pedal_y": 0.770,
    "pedal_z": -0.225,
    "vr_eye_x": -0.265,
    "vr_eye_y": -0.150,
    "vr_eye_z": 0.375,
}

# ---------------------------------------------------------------------------
# Fuselage Analytical OML Table: (y, half_width, z_sill, z_bot_hull, z_canopy_oml)
# Smooth 4-seat Diamond DA40 NG teardrop mold line from nose cowl to tail fin.
# ---------------------------------------------------------------------------
FUSELAGE_STATIONS = [
    (2.205, 0.162,  0.260, -0.060,  0.260),   # Cowl nose ring (mates R=0.160 spinner w/ 6 mm shadow gap)
    (2.080, 0.325,  0.305, -0.155,  0.305),   # Sculpted AE300 nose cowl cheeks & lower chin scoop
    (1.840, 0.435,  0.342, -0.262,  0.342),   # Mid cowling (chin radiator mouth & port turbo intake)
    (1.460, 0.504,  0.368, -0.348,  0.368),   # Aft cowling
    (1.060, 0.552,  0.382, -0.394,  0.382),   # Firewall
    (0.960, 0.562,  0.255, -0.402,  0.396),   # Forward windshield sill base
    (0.580, 0.585,  0.165, -0.412,  0.530),   # Steeply raked windshield over glare shield
    (0.120, 0.590,  0.140, -0.415,  0.605),   # Front cabin crown (CG)
    (-0.340, 0.582, 0.148, -0.410,  0.615),   # Front headrests / peak canopy crown
    (-0.600, 0.566, 0.165, -0.402,  0.602),   # Structural composite B-pillar roll arch center!
    (-0.980, 0.530, 0.195, -0.382,  0.558),   # Rear passenger seats / teardrop side window bay
    (-1.350, 0.468, 0.250, -0.352,  0.482),   # Aft rear passenger window taper
    (-1.620, 0.412, 0.422, -0.322,  0.422),   # Rear window closes cleanly into composite spine
    (-2.050, 0.328, 0.345, -0.268,  0.345),   # Smooth teardrop transition into slender tail boom
    (-2.650, 0.248, 0.268, -0.205,  0.268),   # Forward tail boom
    (-3.350, 0.186, 0.205, -0.140,  0.205),   # Mid tail boom
    (-4.050, 0.140, 0.160, -0.078,  0.160),   # Aft tail boom at fin root
    (-4.720, 0.095, 0.130, -0.025,  0.130),   # Fin transition
    (-5.140, 0.036, 0.108,  0.002,  0.108),   # Clean tail cone termination at rudder hinge
]


def _interp_station(y: float, col: int) -> float:
    pts = FUSELAGE_STATIONS
    if y >= pts[0][0]:
        return pts[0][col]
    if y <= pts[-1][0]:
        return pts[-1][col]
    for i in range(len(pts) - 1):
        y0, y1 = pts[i][0], pts[i + 1][0]
        if y0 >= y >= y1:
            t = (y0 - y) / (y0 - y1)
            t2 = t * t * (3.0 - 2.0 * t)
            return pts[i][col] + (pts[i + 1][col] - pts[i][col]) * t2
    return pts[-1][col]


def fuselage_half_width_at(y: float) -> float:
    return _interp_station(y, 1)


def fuselage_z_top_at(y: float) -> float:
    return _interp_station(y, 2)


def fuselage_z_bot_at(y: float) -> float:
    return _interp_station(y, 3)


def canopy_z_top_at(y: float) -> float:
    return _interp_station(y, 4)


def fuselage_surface_point(y: float, theta: float, use_canopy_oml: bool = True) -> tuple[float, float, float]:
    """
    Evaluate superellipse cross-section at longitudinal station y.
    theta=0 is starboard (+X), theta=pi/2 is crown (+Z), theta=-pi/2 is belly (-Z).
    """
    hw = fuselage_half_width_at(y)
    zt = canopy_z_top_at(y) if use_canopy_oml else fuselage_z_top_at(y)
    zb = fuselage_z_bot_at(y)
    zc = 0.5 * (zt + zb)
    hz = max(0.02, 0.5 * (zt - zb))

    ct = math.cos(theta)
    st = math.sin(theta)
    exp = 0.88 if (y > -1.55 and st < 0.0) else 0.94
    x = math.copysign(abs(ct) ** exp, ct) * hw
    z = zc + math.copysign(abs(st) ** exp, st) * hz
    return (x, y, z)


def fuselage_inner_half_width_at(y: float, z: float, wall_margin: float = 0.026) -> float:
    """Exact safe interior half-width at (y, z) so zero interior components ever bleed through exterior OML."""
    hw = fuselage_half_width_at(y)
    zt = canopy_z_top_at(y)
    zb = fuselage_z_bot_at(y)
    zc = 0.5 * (zt + zb)
    hz = max(0.02, 0.5 * (zt - zb))
    nz = max(-0.98, min(0.98, (z - zc) / hz))
    exp = 0.88 if (y > -1.55 and nz < 0.0) else 0.94
    s_term = abs(nz) ** (2.0 / exp)
    if s_term >= 0.99:
        return 0.0
    c_term = (1.0 - s_term) ** (exp * 0.5)
    return max(0.0, hw * c_term - wall_margin)


def fuselage_side_uv(y: float, z: float) -> tuple[float, float]:
    """
    Orthographic side-profile UV projection for Fuselage_Monocoque:
    u runs 0 (nose cowl) -> 1 (tail cone); v runs 0 (belly) -> 1 (crown).
    Guarantees 100% laser-straight livery stripes & panel seams with ZERO sill distortion!
    """
    u = (PARAMS["y_cowl_front"] - y) / (PARAMS["y_cowl_front"] - PARAMS["y_tail_cone_end"])
    v = (z - PARAMS["z_belly_min"]) / (PARAMS["z_canopy_crown"] - PARAMS["z_belly_min"])
    return (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))


# ---------------------------------------------------------------------------
# Wing & Airfoil Analytical Functions (True Glider-Derived DA40 NG Planform)
# ---------------------------------------------------------------------------
def airfoil_z_offsets(u: float, t_c: float, camber: float = 0.024, p: float = 0.40) -> tuple[float, float]:
    u = max(0.0, min(1.0, u))
    yt = 5.0 * t_c * (
        0.2969 * math.sqrt(u)
        - 0.1260 * u
        - 0.3516 * u * u
        + 0.2843 * u * u * u
        - 0.1015 * u * u * u * u
    )
    if u < p:
        yc = (camber / (p * p)) * (2.0 * p * u - u * u)
    else:
        yc = (camber / ((1.0 - p) ** 2)) * ((1.0 - 2.0 * p) + 2.0 * p * u - u * u)
    return (yc + yt, yc - yt)


def wing_planform_at(abs_x: float) -> tuple[float, float, float, float, float]:
    """
    True DA40 NG planform:
    - Constant rectangular inboard chord (1.32 m) from wing_root_x to wing_kink_x (2.40 m)
    - Smooth straight sailplane taper from wing_kink_x to wing_winglet_x_start (5.68 m)
    """
    P = PARAMS
    xr = P["wing_root_x"]
    xk = P["wing_kink_x"]
    xt = P["wing_winglet_x_start"]
    ax = max(xr, min(xt, abs_x))

    if ax <= xk:
        y_le = P["wing_root_y_le"]
        chord = P["wing_inboard_chord"]
    else:
        t = (ax - xk) / (xt - xk)
        y_le = P["wing_kink_y_le"] + t * (P["wing_tip_y_le"] - P["wing_kink_y_le"])
        chord = P["wing_inboard_chord"] + t * (P["wing_tip_chord"] - P["wing_inboard_chord"])

    span_frac = (ax - xr) / (xt - xr)
    dihedral_rad = math.radians(P["wing_dihedral_deg"])
    z_c = P["wing_root_z"] + (ax - xr) * math.tan(dihedral_rad)
    t_c = P["wing_t_c_root"] + span_frac * (P["wing_t_c_tip"] - P["wing_t_c_root"])
    twist_deg = span_frac * P["wing_twist_tip_deg"]
    return (y_le, chord, z_c, t_c, twist_deg)


def wing_surface_point(x: float, u: float, upper: bool = True) -> tuple[float, float, float]:
    y_le, chord, z_c, t_c, twist_deg = wing_planform_at(abs(x))
    zu, zl = airfoil_z_offsets(u, t_c)
    z_local = (zu if upper else zl) * chord
    dy_qc = (0.25 - u) * chord
    tw = math.radians(twist_deg)
    dy_rot = dy_qc * math.cos(tw) - z_local * math.sin(tw)
    dz_rot = dy_qc * math.sin(tw) + z_local * math.cos(tw)
    y_qc = y_le - 0.25 * chord
    return (x, y_qc + dy_rot, z_c + dz_rot)


def wing_hinge_line(side: float, x_in: float, x_out: float, chord_frac: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    u_h = 1.0 - chord_frac
    p_in_u = wing_surface_point(side * x_in, u_h, True)
    p_in_l = wing_surface_point(side * x_in, u_h, False)
    p_out_u = wing_surface_point(side * x_out, u_h, True)
    p_out_l = wing_surface_point(side * x_out, u_h, False)
    p_in = (side * x_in, 0.5 * (p_in_u[1] + p_in_l[1]), 0.5 * (p_in_u[2] + p_in_l[2]))
    p_out = (side * x_out, 0.5 * (p_out_u[1] + p_out_l[1]), 0.5 * (p_out_u[2] + p_out_l[2]))
    return p_in, p_out


def vtail_planform_at(z: float) -> tuple[float, float, float]:
    P = PARAMS
    z0, z1 = P["vtail_root_z"], P["vtail_tip_z"]
    t = max(0.0, min(1.0, (z - z0) / (z1 - z0)))
    y_le = P["vtail_root_y_le"] + t * (P["vtail_tip_y_le"] - P["vtail_root_y_le"])
    chord = P["vtail_root_chord"] + t * (P["vtail_tip_chord"] - P["vtail_root_chord"])
    t_c = 0.115 - 0.025 * t
    return (y_le, chord, t_c)


def htail_planform_at(abs_x: float) -> tuple[float, float, float]:
    P = PARAMS
    t = max(0.0, min(1.0, abs_x / P["htail_half_span"]))
    y_le = P["htail_root_y_le"] + t * (P["htail_tip_y_le"] - P["htail_root_y_le"])
    chord = P["htail_root_chord"] + t * (P["htail_tip_chord"] - P["htail_root_chord"])
    t_c = 0.105 - 0.015 * t
    return (y_le, chord, t_c)


def nose_wheel_center() -> tuple[float, float, float]:
    P = PARAMS
    return (0.0, P["y_nose_axle"], P["z_ground"] + P["nose_tire_radius"])


def main_wheel_center(side: float) -> tuple[float, float, float]:
    P = PARAMS
    return (side * P["x_main_wheel"], P["y_main_axle"], P["z_ground"] + P["main_tire_radius"])


def wheel_pant_dimensions(is_nose: bool) -> dict[str, float]:
    """Low-slung razor-sleek DA40 torpedo wheel pant dimensions with guaranteed tire clearance."""
    P = PARAMS
    if is_nose:
        tr, tw = P["nose_tire_radius"], P["nose_tire_width"]
        clr_z, clr_x = P["nose_pant_top_clearance"], P["nose_pant_side_clearance"]
    else:
        tr, tw = P["main_tire_radius"], P["main_tire_width"]
        clr_z, clr_x = P["main_pant_top_clearance"], P["main_pant_side_clearance"]
    dz = 0.022
    rz_max = tr + clr_z - dz
    rx_max = 0.5 * tw + clr_x
    z_skirt_offset = -tr * 0.44
    return {"dz": dz, "rz_max": rz_max, "rx_max": rx_max, "z_skirt_offset": z_skirt_offset, "tire_r": tr, "tire_w": tw}
