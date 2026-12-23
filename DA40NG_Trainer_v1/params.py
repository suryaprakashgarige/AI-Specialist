"""
params.py - Single Source of Truth for Diamond DA40 NG-inspired Trainer Aircraft.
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
    "y_tail_aft": -5.440,           # Aftmost elevator/rudder tip -> 2.620 - (-5.440) = 8.060 m

    # --- Propulsion ---
    "y_prop_plane": 2.240,          # Prop blade pitch-change axis Y
    "y_cowl_front": 2.185,          # Nose cowling front lip Y
    "z_thrust": 0.100,              # Thrust axis Z (1.120 m above ground)
    "spinner_length": 0.380,        # 2.240 + 0.380 = 2.620 m
    "spinner_base_radius": 0.158,
    "spinner_bolt_count": 10,
    "prop_diameter": 1.800,         # R = 0.900 m -> 220 mm FAR 23.925 ground clearance
    "prop_blade_count": 3,
    "prop_root_chord": 0.088,
    "prop_max_chord": 0.132,
    "prop_tip_chord": 0.044,

    # --- Fuselage & Canopy ---
    "y_firewall": 1.050,
    "y_canopy_front": 0.940,        # Forward canopy hinge & windshield base
    "y_canopy_rear": -1.250,        # Aft canopy arch
    "y_cabin_mid": -0.100,
    "y_tail_cone_end": -5.180,
    "fuselage_max_half_w": 0.590,   # 1.180 m cabin exterior width
    "z_floor": -0.340,
    "z_belly_min": -0.415,
    "z_canopy_crown": 0.600,
    "canopy_wall_offset": 0.008,

    # --- Main Wing (High-Aspect Tapered Composite Low Wing) ---
    "wing_half_span": 5.970,        # 11.940 / 2
    "wing_winglet_x_start": 5.8326, # Exact start so canted winglet tip lands at 5.9700 m (11.940 m span)
    "wing_root_x": 0.460,           # Embedded inside fuselage for seamless root fillet
    "wing_root_y_le": 0.440,        # Quarter-chord near Y=0.000
    "wing_root_chord": 1.380,
    "wing_kink_x": 2.100,           # Slight planform kink / flap-aileron boundary
    "wing_kink_y_le": 0.420,
    "wing_kink_chord": 1.180,
    "wing_tip_y_le": 0.280,
    "wing_tip_chord": 0.620,
    "wing_dihedral_deg": 5.0,
    "wing_root_z": -0.265,
    "wing_twist_tip_deg": -2.0,     # Aerodynamic washout
    "wing_t_c_root": 0.155,
    "wing_t_c_tip": 0.120,
    "winglet_height": 0.340,
    "winglet_cant_deg": 22.0,       # Outward cant from vertical (0.340*tan(22)=0.1374 m)
    "winglet_sweep_y": -0.280,
    "winglet_tip_chord": 0.260,

    # --- Control Surfaces (Wings) ---
    "flap_x_in": 0.720,
    "flap_x_out": 2.950,
    "flap_chord_frac": 0.26,
    "aileron_x_in": 3.000,
    "aileron_x_out": 5.480,
    "aileron_chord_frac": 0.24,
    "control_gap": 0.012,

    # --- T-Tail Empennage ---
    "vtail_root_y_le": -3.950,
    "vtail_root_chord": 1.240,
    "vtail_root_z": -0.020,
    "vtail_tip_y_le": -4.620,
    "vtail_tip_chord": 0.740,
    "vtail_tip_z": 0.945,
    "rudder_z_bot": 0.040,
    "rudder_z_top": 0.870,
    "rudder_chord_frac": 0.36,
    "htail_half_span": 1.440,       # 2.88 m horizontal tail span
    "htail_z": 0.885,               # High T-tail mounted near top of fin
    "htail_root_y_le": -4.560,
    "htail_root_chord": 0.880,      # TE at -5.440 m (exact overall_length!)
    "htail_tip_y_le": -4.640,
    "htail_tip_chord": 0.640,
    "elevator_chord_frac": 0.38,
    "elevator_x_in": 0.085,
    "elevator_x_out": 1.400,

    # --- Landing Gear (Fixed Tricycle + Wheel Pants) ---
    "y_nose_axle": 1.760,
    "nose_tire_radius": 0.185,
    "nose_tire_width": 0.125,
    "y_main_axle": -0.380,          # Aft of CG (0.0) for stable tricycle stance
    "x_main_wheel": 1.485,          # Track = 2.970 m
    "main_tire_radius": 0.205,
    "main_tire_width": 0.145,
    "main_gear_root_x": 0.420,
    "main_gear_root_y": -0.260,
    "main_gear_root_z": -0.340,

    # --- Exterior Micro-Hardware ---
    "pitot_x": -2.450,
    "pitot_u": 0.28,
    "stall_vane_x": -1.720,
    "landing_light_x": -1.280,
    "fuel_cap_x": 1.850,
    "fuel_cap_u": 0.34,
    "vhf_antenna_y": -2.250,
    "xpdr_antenna_y": -1.550,
    "tail_skid_y": -4.420,
    "exhaust_y": 1.480,
    "exhaust_x": -0.240,

    # --- VR Cockpit Layout ---
    "seat_x": 0.275,                # Pilot (-X) and Copilot (+X) lateral offset
    "seat_y": -0.220,
    "seat_z": -0.285,
    "panel_y": 0.660,
    "glare_z": 0.205,
    "stick_x": 0.275,
    "stick_y": 0.240,
    "stick_z_base": -0.320,
    "throttle_x": 0.000,
    "throttle_y": 0.330,
    "throttle_z_base": -0.140,
    "pedal_y": 0.780,
    "pedal_z": -0.225,
    "vr_eye_x": -0.275,
    "vr_eye_y": -0.160,
    "vr_eye_z": 0.365,
}

# ---------------------------------------------------------------------------
# Fuselage Analytical Station Table: (y, half_width, z_top_hull, z_bot_hull, z_canopy_top)
# Monotonically ordered nose (+Y) to tail (-Y)
# ---------------------------------------------------------------------------
FUSELAGE_STATIONS = [
    (2.185, 0.160,  0.258, -0.058,  0.258),   # Cowl front lip (centered on z_thrust=0.100, R=0.158)
    (2.050, 0.310,  0.345, -0.105,  0.345),   # Sculpted nose cowl shoulder
    (1.780, 0.425,  0.365, -0.235,  0.365),   # Mid cowling / intake region
    (1.420, 0.495,  0.378, -0.335,  0.378),   # Aft cowling
    (1.050, 0.545,  0.382, -0.388,  0.382),   # Firewall
    (0.940, 0.560,  0.225, -0.400,  0.385),   # Canopy windshield sill start
    (0.550, 0.585,  0.145, -0.412,  0.515),   # Instrument panel / glareshield bay
    (0.100, 0.590,  0.125, -0.415,  0.592),   # Cabin widest section (CG)
    (-0.350, 0.578, 0.135, -0.408,  0.600),   # Pilot shoulder / canopy crown peak
    (-0.850, 0.530, 0.180, -0.380,  0.548),   # Aft cabin / rear passenger bench
    (-1.250, 0.460, 0.460, -0.345,  0.460),   # Canopy aft arch closes back into fuselage
    (-1.750, 0.365, 0.375, -0.295,  0.375),   # Smooth teardrop narrowing transition
    (-2.400, 0.270, 0.290, -0.225,  0.290),   # Forward tail boom
    (-3.200, 0.195, 0.215, -0.150,  0.215),   # Mid tail boom
    (-4.000, 0.145, 0.165, -0.085,  0.165),   # Aft tail boom at fin root
    (-4.700, 0.105, 0.135, -0.025,  0.135),   # Fin transition
    (-5.180, 0.042, 0.115,  0.025,  0.115),   # Tail cone termination
]


def _interp_station(y: float, col: int) -> float:
    """Smooth piecewise cubic Hermite (Catmull-Rom) interpolation along fuselage Y."""
    pts = FUSELAGE_STATIONS
    if y >= pts[0][0]:
        return pts[0][col]
    if y <= pts[-1][0]:
        return pts[-1][col]
    for i in range(len(pts) - 1):
        y0, y1 = pts[i][0], pts[i + 1][0]
        if y0 >= y >= y1:
            t = (y0 - y) / (y0 - y1)
            # Smoothstep blend for C1 continuity
            v0 = pts[i][col]
            v1 = pts[i + 1][col]
            t2 = t * t * (3.0 - 2.0 * t)
            return v0 + (v1 - v0) * t2
    return pts[-1][col]


def fuselage_half_width_at(y: float) -> float:
    return _interp_station(y, 1)


def fuselage_z_top_at(y: float) -> float:
    """Upper hull sill / spine Z (drops to sill inside canopy bay)."""
    return _interp_station(y, 2)


def fuselage_z_bot_at(y: float) -> float:
    """Lower fuselage belly Z."""
    return _interp_station(y, 3)


def canopy_z_top_at(y: float) -> float:
    """Outer mold line Z including bubble canopy crown."""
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
    # Fuller belly in cabin, sleeker ellipse in tail boom
    exp = 0.86 if (y > -1.3 and st < 0.0) else 0.94
    x = math.copysign(abs(ct) ** exp, ct) * hw
    z = zc + math.copysign(abs(st) ** exp, st) * hz
    return (x, y, z)


# ---------------------------------------------------------------------------
# Wing & Airfoil Analytical Functions (Right Wing +X; Mirror X for Left Wing)
# ---------------------------------------------------------------------------
def airfoil_z_offsets(u: float, t_c: float, camber: float = 0.024, p: float = 0.40) -> tuple[float, float]:
    """
    NACA 4-digit / laminar-inspired profile returning (z_upper/c, z_lower/c) for chord fraction u in [0, 1].
    Guarantees crisp closed-but-finite trailing edge (0.002c) for watertight meshes.
    """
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
    Returns (y_le, chord, z_center, t_c, twist_deg) along the main wing for abs_x in [wing_root_x, wing_winglet_x_start].
    """
    P = PARAMS
    xr = P["wing_root_x"]
    xk = P["wing_kink_x"]
    xt = P["wing_winglet_x_start"]
    ax = max(xr, min(xt, abs_x))

    if ax <= xk:
        t = (ax - xr) / (xk - xr)
        y_le = P["wing_root_y_le"] + t * (P["wing_kink_y_le"] - P["wing_root_y_le"])
        chord = P["wing_root_chord"] + t * (P["wing_kink_chord"] - P["wing_root_chord"])
    else:
        t = (ax - xk) / (xt - xk)
        y_le = P["wing_kink_y_le"] + t * (P["wing_tip_y_le"] - P["wing_kink_y_le"])
        chord = P["wing_kink_chord"] + t * (P["wing_tip_chord"] - P["wing_kink_chord"])

    span_frac = (ax - xr) / (xt - xr)
    dihedral_rad = math.radians(P["wing_dihedral_deg"])
    z_c = P["wing_root_z"] + (ax - xr) * math.tan(dihedral_rad)
    t_c = P["wing_t_c_root"] + span_frac * (P["wing_t_c_tip"] - P["wing_t_c_root"])
    twist_deg = span_frac * P["wing_twist_tip_deg"]
    return (y_le, chord, z_c, t_c, twist_deg)


def wing_surface_point(x: float, u: float, upper: bool = True) -> tuple[float, float, float]:
    """Exact 3D point on wing upper or lower skin at signed span coordinate x and chord fraction u in [0,1]."""
    y_le, chord, z_c, t_c, twist_deg = wing_planform_at(abs(x))
    zu, zl = airfoil_z_offsets(u, t_c)
    z_local = (zu if upper else zl) * chord
    # Chord runs from +y_le aft to y_le - chord; apply washout around quarter-chord
    dy_qc = (0.25 - u) * chord
    tw = math.radians(twist_deg)
    dy_rot = dy_qc * math.cos(tw) - z_local * math.sin(tw)
    dz_rot = dy_qc * math.sin(tw) + z_local * math.cos(tw)
    y_qc = y_le - 0.25 * chord
    return (x, y_qc + dy_rot, z_c + dz_rot)


def wing_hinge_line(side: float, x_in: float, x_out: float, chord_frac: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """Compute exact 3D inner and outer hinge-line endpoints for a wing flap or aileron."""
    u_h = 1.0 - chord_frac
    p_in_u = wing_surface_point(side * x_in, u_h, True)
    p_in_l = wing_surface_point(side * x_in, u_h, False)
    p_out_u = wing_surface_point(side * x_out, u_h, True)
    p_out_l = wing_surface_point(side * x_out, u_h, False)
    p_in = (side * x_in, 0.5 * (p_in_u[1] + p_in_l[1]), 0.5 * (p_in_u[2] + p_in_l[2]))
    p_out = (side * x_out, 0.5 * (p_out_u[1] + p_out_l[1]), 0.5 * (p_out_u[2] + p_out_l[2]))
    return p_in, p_out


def vtail_planform_at(z: float) -> tuple[float, float, float]:
    """Returns (y_le, chord, t_c) for vertical stabilizer at height z."""
    P = PARAMS
    z0, z1 = P["vtail_root_z"], P["vtail_tip_z"]
    t = max(0.0, min(1.0, (z - z0) / (z1 - z0)))
    y_le = P["vtail_root_y_le"] + t * (P["vtail_tip_y_le"] - P["vtail_root_y_le"])
    chord = P["vtail_root_chord"] + t * (P["vtail_tip_chord"] - P["vtail_root_chord"])
    t_c = 0.115 - 0.025 * t
    return (y_le, chord, t_c)


def htail_planform_at(abs_x: float) -> tuple[float, float, float]:
    """Returns (y_le, chord, t_c) for T-tail horizontal stabilizer at |x|."""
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
