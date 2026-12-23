"""
params.py - Single Source of Truth for Airbus_A320neo_v1 (High-LOD Photoreal WebGL/JSBSim/VR Airliner).
Blender native frame: +X right wing, +Y forward nose, +Z up, Origin (0,0,0) = CG near 25% wing MAC.
glTF export (export_yup=True) maps: +X -> +X (right), +Y -> -Z (forward), +Z -> +Y (up).
"""
from __future__ import annotations

import math

PARAMS = {
    # --- Primary Published A320neo Envelope (Strict Metric, Meters) ---
    "overall_length": 37.570,
    "wingspan": 35.800,
    "overall_height": 11.760,
    "fuselage_width": 3.950,
    "fuselage_height": 4.140,
    "main_gear_track": 7.590,
    "wheelbase": 12.640,
    "z_ground": -4.050,
    "z_tail_top": 7.710,            # -4.050 + 11.760 = +7.710 m (exact 11.760 m height!)
    "y_nose_tip": 18.000,           # Radome apex (+Y forward)
    "y_tail_aft": -19.570,          # APU exhaust cone lip -> 18.000 - (-19.570) = 37.570 m exact!

    # --- Fuselage & Pressurized Cabin Cross-Section ---
    "fuselage_half_w": 1.975,       # 3.950 / 2
    "fuselage_z_top": 2.070,        # 4.140 m slightly oval double-bubble pressurized fuselage
    "fuselage_z_bot": -2.070,
    "y_radome_seam": 16.550,        # Radome / forward fuselage dark seam
    "y_win_front": 16.050,          # 6-pane Airbus cockpit windshield forward base
    "y_win_rear": 14.420,           # Cockpit side window aft edge
    "y_barrel_front": 12.400,
    "y_barrel_rear": -8.600,
    "z_apu_center": 1.320,
    "apu_exhaust_radius": 0.240,

    # --- Swept Low Wing + Yehudi Kink + Blended Sharklets ---
    "wing_half_span": 17.900,       # 35.800 / 2 exact!
    "wing_sharklet_x_start": 17.050,
    "wing_root_x": 1.880,           # Clamped per-(y,z) inside exterior OML & cleanly clear of cabin
    "wing_kink_x": 6.450,           # Classic A320 Yehudi trailing-edge kink
    "wing_root_y_le": 4.300,
    "wing_root_chord": 6.950,       # Root TE = -2.650 m; quarter-chord at +2.5625 m
    "wing_sweep_qc_deg": 25.0,      # True A320 25-degree quarter-chord sweep
    "wing_kink_chord": 3.850,
    "wing_tip_chord": 1.520,
    "wing_dihedral_deg": 5.0,       # True 5-degree upward wing dihedral
    "wing_root_z": -1.320,
    "wing_twist_tip_deg": -2.2,
    "wing_t_c_root": 0.148,
    "wing_t_c_kink": 0.118,
    "wing_t_c_tip": 0.105,
    "sharklet_height": 2.400,       # Tall 2.40 m signature A320neo Sharklet
    "sharklet_sweep_y": -1.850,
    "sharklet_tip_chord": 0.620,

    # --- Wing Control Surfaces (All Swept & Hinge-Aligned!) ---
    "slat_x_in": 3.300,
    "slat_x_out": 16.550,
    "slat_chord_frac": 0.14,
    "flap_x_in": 2.550,
    "flap_x_out": 12.150,
    "flap_chord_frac": 0.26,
    "aileron_x_in": 12.350,
    "aileron_x_out": 16.500,
    "aileron_chord_frac": 0.23,
    "spoiler_x_in": 4.100,
    "spoiler_x_out": 11.700,
    "spoiler_u_start": 0.54,
    "spoiler_u_end": 0.72,

    # --- Empennage (Tall Swept Vertical Fin + Horizontal Tailplane) ---
    "vtail_root_y_le": -11.400,
    "vtail_root_chord": 5.850,      # Root TE = -17.250 m
    "vtail_root_z": 1.650,
    "vtail_tip_y_le": -16.450,
    "vtail_tip_chord": 2.450,       # Tip TE = -18.900 m (strictly ahead of -19.570 m!)
    "vtail_tip_z": 7.710,           # Exact 11.760 m overall height!
    "rudder_z_bot": 2.050,
    "rudder_z_top": 7.520,
    "rudder_chord_frac": 0.34,

    "htail_half_span": 6.225,       # 12.45 m horizontal tail span
    "htail_z_root": 1.380,
    "htail_dihedral_deg": 6.0,
    "htail_root_y_le": -14.200,
    "htail_root_chord": 3.280,
    "htail_tip_y_le": -17.350,
    "htail_tip_chord": 1.240,       # Tip TE = -18.590 m
    "elevator_chord_frac": 0.33,
    "elevator_x_in": 0.720,
    "elevator_x_out": 5.950,

    # --- Twin High-Bypass Turbofans (LEAP-1A / PW1100G-JM Class) ---
    "engine_x": 5.750,              # Clear of main gear (3.795 m) by 1.955 m
    "engine_y_inlet": 4.100,        # Forward-slung turbofan inlet lip
    "engine_y_fan": 3.280,          # Fan blade plane
    "engine_y_cowl_aft": 0.320,     # Fan cowl / thrust reverser trailing edge
    "engine_y_core_exit": -0.580,   # Inner metallic exhaust nozzle exit
    "engine_y_plug_tip": -1.150,    # Exhaust centerbody cone tip
    "engine_z": -2.260,             # Nacelle bottom = -2.260 - 1.150 = -3.410 m -> 0.640 m ground clearance (>= 0.45 m!)
    "engine_fan_radius": 0.990,     # 1.98 m (78 in) true A320neo fan diameter
    "engine_nacelle_max_r": 1.210,  # 2.42 m outer diameter w/ flat-bottom cheek
    "engine_flat_bottom_m": 0.060,  # Signature A320neo flattened bottom lip
    "engine_fan_blades": 18,
    "engine_reverser_y_start": 1.850,
    "engine_reverser_y_end": 0.340,

    # --- Retractable Tricycle Landing Gear (Dual-Wheel Bogies, Exact Ground Contact) ---
    "y_main_gear": -1.350,          # Aft of CG (0.0) for positive tricycle stability
    "y_nose_gear": 11.290,          # -1.350 + 12.640 = +11.290 m exact wheelbase!
    "x_main_gear": 3.795,           # 7.590 / 2 exact main gear track!
    "main_tire_radius": 0.585,      # 1.17 m OD main tires
    "main_tire_width": 0.380,
    "main_wheel_half_spacing": 0.440,
    "nose_tire_radius": 0.380,      # 0.76 m OD nose tires
    "nose_tire_width": 0.230,
    "nose_wheel_half_spacing": 0.240,
    "main_gear_pivot_z": -1.180,
    "nose_gear_pivot_z": -1.680,

    # --- VR-Ready A320neo Glass Cockpit (Captain Left, First Officer Right) ---
    "cockpit_floor_z": -0.150,
    "cockpit_seat_x": 0.520,
    "cockpit_seat_y": 14.520,
    "cockpit_panel_y": 15.680,
    "cockpit_glare_z": 0.690,
    "cockpit_sidestick_x": 1.040,
    "cockpit_sidestick_y": 14.920,
    "cockpit_sidestick_z": 0.280,
    "cockpit_pedestal_y": 15.100,
    "cockpit_pedestal_z": 0.240,
    "cockpit_thrust_y": 15.140,
    "cockpit_thrust_z": 0.340,
    "vr_eye_x": -0.520,             # Captain left seat eye position
    "vr_eye_y": 14.560,
    "vr_eye_z": 0.920,
}

# Smooth analytical A320neo fuselage cross-section stations:
# (y, half_width, z_top, z_bot)
FUSELAGE_STATIONS = [
    (18.000, 0.025, -0.440, -0.500),  # Smooth nose radome apex
    (17.820, 0.340, -0.100, -0.840),
    (17.450, 0.720,  0.290, -1.160),
    (16.950, 1.110,  0.660, -1.450),
    (16.550, 1.360,  0.880, -1.630),  # Radome bezel seam
    (16.050, 1.620,  1.220, -1.800),  # Windshield forward sill base
    (15.350, 1.830,  1.720, -1.960),  # Windshield upper eyebrow / cockpit crown
    (14.420, 1.945,  1.990, -2.045),  # Aft cockpit side window
    (13.300, 1.972,  2.060, -2.068),
    (12.400, 1.975,  2.070, -2.070),  # Full 3.950 m x 4.140 m barrel starts
    ( 4.000, 1.975,  2.070, -2.070),
    (-4.000, 1.975,  2.070, -2.070),
    (-8.600, 1.975,  2.070, -2.070),  # Aft barrel ends; belly sweeps up for tail-strike margin
    (-10.800, 1.830, 2.045, -1.760),
    (-13.200, 1.490, 1.985, -1.160),
    (-15.600, 1.060, 1.890, -0.340),
    (-17.800, 0.610, 1.740,  0.480),
    (-19.100, 0.340, 1.600,  0.960),
    (-19.570, 0.240, 1.560,  1.080),  # Hollow APU exhaust cone lip at exact y = -19.570 m
]


def _interp_fus(y: float, col: int) -> float:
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
    return _interp_fus(y, 1)


def fuselage_z_top_at(y: float) -> float:
    return _interp_fus(y, 2)


def fuselage_z_bot_at(y: float) -> float:
    return _interp_fus(y, 3)


def fuselage_surface_point(y: float, theta: float) -> tuple[float, float, float]:
    """Smooth slightly oval Airbus pressurized fuselage OML (theta=0 starboard, pi/2 crown, pi port, 3pi/2 belly)."""
    hw = fuselage_half_width_at(y)
    zt = fuselage_z_top_at(y)
    zb = fuselage_z_bot_at(y)
    zc = 0.5 * (zt + zb)
    hz = max(0.02, 0.5 * (zt - zb))
    ct = math.cos(theta)
    st = math.sin(theta)
    # Subtle Airbus double-bubble cross-section fullness on lower cargo belly
    exp = 0.96 if st >= 0.0 else 0.93
    x = math.copysign(abs(ct) ** exp, ct) * hw
    z = zc + math.copysign(abs(st) ** exp, st) * hz
    return (x, y, z)


def fuselage_theta_for_z(y: float, target_z: float) -> float:
    """Invert fuselage Z(theta) -> starboard theta in (-pi/2, +pi/2) for exact boundary-conformal windshield cuts."""
    zt = fuselage_z_top_at(y)
    zb = fuselage_z_bot_at(y)
    zc = 0.5 * (zt + zb)
    hz = max(0.02, 0.5 * (zt - zb))
    nz = max(-0.992, min(0.992, (target_z - zc) / hz))
    exp = 0.96 if nz >= 0.0 else 0.93
    st = math.copysign(abs(nz) ** (1.0 / exp), nz)
    return math.asin(max(-0.998, min(0.998, st)))


def fuselage_inner_half_width_at(y: float, z: float, wall_margin: float = 0.085) -> float:
    hw = fuselage_half_width_at(y)
    zt = fuselage_z_top_at(y)
    zb = fuselage_z_bot_at(y)
    zc = 0.5 * (zt + zb)
    hz = max(0.02, 0.5 * (zt - zb))
    nz = max(-0.985, min(0.985, (z - zc) / hz))
    exp = 0.96 if nz >= 0.0 else 0.93
    s_term = abs(nz) ** (2.0 / exp)
    if s_term >= 0.99:
        return 0.0
    c_term = (1.0 - s_term) ** (exp * 0.5)
    return max(0.0, hw * c_term - wall_margin)


def cockpit_windshield_z_bounds(y: float) -> tuple[float, float]:
    """
    Signature Airbus A320 6-pane flat-bottomed wraparound windshield silhouette in y in [y_win_rear, y_win_front]:
    - Lower sill sits horizontally near z = 0.67 m across front panes, rising subtly to 0.72 m at rear corner
    - Upper eyebrow sits near z = 1.25 m (cleanly below overhead panel & cockpit crown).
    """
    y0, y1 = PARAMS["y_win_front"], PARAMS["y_win_rear"]
    t = max(0.0, min(1.0, (y0 - y) / (y0 - y1)))
    z_bot = 0.660 + 0.045 * (t ** 1.6)
    z_top = 1.180 + 0.130 * math.sin(min(1.0, t * 1.15) * math.pi * 0.5) - 0.040 * (t ** 3)
    # Clamp strictly inside local fuselage crown
    zt_fus = fuselage_z_top_at(y)
    z_top = min(z_top, zt_fus - 0.095)
    z_bot = min(z_bot, z_top - 0.12)
    return (z_bot, z_top)


def fuselage_side_uv(y: float, z: float) -> tuple[float, float]:
    """Orthographic side-profile UV mapping for laser-straight airline cheatlines & passenger window strip."""
    u = (PARAMS["y_nose_tip"] - y) / (PARAMS["y_nose_tip"] - PARAMS["y_tail_aft"])
    v = (z - PARAMS["fuselage_z_bot"]) / (PARAMS["fuselage_z_top"] - PARAMS["fuselage_z_bot"])
    return (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))


# ---------------------------------------------------------------------------
# Supercritical Airfoil, Swept Wing + Yehudi Kink & Empennage Functions
# ---------------------------------------------------------------------------
def supercritical_airfoil_z(u: float, t_c: float, camber: float = 0.018) -> tuple[float, float]:
    """Transonic supercritical-inspired airfoil section with flat upper roof & aft cusp."""
    u = max(0.0, min(1.0, u))
    yt = 5.0 * t_c * (
        0.2969 * math.sqrt(u) - 0.1260 * u - 0.3516 * u * u + 0.2843 * u * u * u - 0.1015 * u * u * u * u
    )
    # Subtle aft-loaded supercritical camber
    yc = camber * (4.0 * u * (1.0 - u) + 0.35 * math.sin(math.pi * (u ** 1.8)))
    return (yc + yt, yc - yt)


def sym_airfoil_z(u: float, t_c: float) -> float:
    u = max(0.0, min(1.0, u))
    return 5.0 * t_c * (
        0.2969 * math.sqrt(u) - 0.1260 * u - 0.3516 * u * u + 0.2843 * u * u * u - 0.1015 * u * u * u * u
    )


def wing_planform_at(abs_x: float) -> tuple[float, float, float, float, float]:
    """Returns (y_le, chord, z_c, t_c, twist_deg) with 25-deg quarter-chord sweep, Yehudi kink & 5-deg dihedral."""
    P = PARAMS
    xr, xk, xt = P["wing_root_x"], P["wing_kink_x"], P["wing_sharklet_x_start"]
    ax = max(xr, min(xt, abs_x))
    tan_sw = math.tan(math.radians(P["wing_sweep_qc_deg"]))
    y_qc_root = P["wing_root_y_le"] - 0.25 * P["wing_root_chord"]
    y_qc = y_qc_root - (ax - xr) * tan_sw

    if ax <= xk:
        t = (ax - xr) / (xk - xr)
        chord = P["wing_root_chord"] + t * (P["wing_kink_chord"] - P["wing_root_chord"])
        t_c = P["wing_t_c_root"] + t * (P["wing_t_c_kink"] - P["wing_t_c_root"])
    else:
        t = (ax - xk) / (xt - xk)
        chord = P["wing_kink_chord"] + t * (P["wing_tip_chord"] - P["wing_kink_chord"])
        t_c = P["wing_t_c_kink"] + t * (P["wing_t_c_tip"] - P["wing_t_c_kink"])

    y_le = y_qc + 0.25 * chord
    span_frac = (ax - xr) / (xt - xr)
    z_c = P["wing_root_z"] + (ax - xr) * math.tan(math.radians(P["wing_dihedral_deg"]))
    twist_deg = span_frac * P["wing_twist_tip_deg"]
    return (y_le, chord, z_c, t_c, twist_deg)


def wing_surface_point(x: float, u: float, upper: bool = True) -> tuple[float, float, float]:
    y_le, chord, z_c, t_c, twist_deg = wing_planform_at(abs(x))
    zu, zl = supercritical_airfoil_z(u, t_c)
    z_local = (zu if upper else zl) * chord
    dy_qc = (0.25 - u) * chord
    tw = math.radians(twist_deg)
    dy_rot = dy_qc * math.cos(tw) - z_local * math.sin(tw)
    dz_rot = dy_qc * math.sin(tw) + z_local * math.cos(tw)
    return (x, (y_le - 0.25 * chord) + dy_rot, z_c + dz_rot)


def wing_hinge_line(side: float, x_in: float, x_out: float, u_hinge: float) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    p_in_u, p_in_l = wing_surface_point(side * x_in, u_hinge, True), wing_surface_point(side * x_in, u_hinge, False)
    p_out_u, p_out_l = wing_surface_point(side * x_out, u_hinge, True), wing_surface_point(side * x_out, u_hinge, False)
    return (
        (side * x_in, 0.5 * (p_in_u[1] + p_in_l[1]), 0.5 * (p_in_u[2] + p_in_l[2])),
        (side * x_out, 0.5 * (p_out_u[1] + p_out_l[1]), 0.5 * (p_out_u[2] + p_out_l[2])),
    )


def vtail_planform_at(z: float) -> tuple[float, float, float]:
    P = PARAMS
    t = max(0.0, min(1.0, (z - P["vtail_root_z"]) / (P["vtail_tip_z"] - P["vtail_root_z"])))
    return (
        P["vtail_root_y_le"] + t * (P["vtail_tip_y_le"] - P["vtail_root_y_le"]),
        P["vtail_root_chord"] + t * (P["vtail_tip_chord"] - P["vtail_root_chord"]),
        0.112 - 0.024 * t,
    )


def htail_planform_at(abs_x: float) -> tuple[float, float, float, float]:
    P = PARAMS
    t = max(0.0, min(1.0, abs_x / P["htail_half_span"]))
    z = P["htail_z_root"] + abs_x * math.tan(math.radians(P["htail_dihedral_deg"]))
    return (
        P["htail_root_y_le"] + t * (P["htail_tip_y_le"] - P["htail_root_y_le"]),
        P["htail_root_chord"] + t * (P["htail_tip_chord"] - P["htail_root_chord"]),
        z,
        0.105 - 0.020 * t,
    )


def nose_wheel_center() -> tuple[float, float, float]:
    P = PARAMS
    return (0.0, P["y_nose_gear"], P["z_ground"] + P["nose_tire_radius"])


def main_wheel_center(side: float) -> tuple[float, float, float]:
    P = PARAMS
    return (side * P["x_main_gear"], P["y_main_gear"], P["z_ground"] + P["main_tire_radius"])


def nacelle_outer_profile(u: float, theta: float) -> tuple[float, float]:
    """
    Smooth aerodynamic LEAP-1A / PW1100G-JM high-bypass nacelle cross-section:
    u = 0 (inlet highlight lip) -> 1 (fan cowl trailing edge).
    Returns (dx, dz) around engine centerline with authentic subtle A320neo flat bottom.
    """
    r_max = PARAMS["engine_nacelle_max_r"]
    r_inlet = PARAMS["engine_fan_radius"] + 0.085
    r_exit = PARAMS["engine_fan_radius"] + 0.025
    if u < 0.28:
        t = u / 0.28
        r = r_inlet + (r_max - r_inlet) * math.sin(t * math.pi * 0.5) ** 0.78
    else:
        t = (u - 0.28) / 0.72
        r = r_max - (r_max - r_exit) * (t ** 1.45)

    ca, sa = math.cos(theta), math.sin(theta)
    dx = r * ca
    dz = r * sa
    # Signature Airbus A320neo subtle flat-bottomed lower lip ("hamster pouch") for ground clearance
    if sa < -0.25:
        flat_fac = ((-sa - 0.25) / 0.75) ** 1.6
        dz += PARAMS["engine_flat_bottom_m"] * flat_fac * (0.65 + 0.35 * math.sin(math.pi * u))
    return (dx, dz)
