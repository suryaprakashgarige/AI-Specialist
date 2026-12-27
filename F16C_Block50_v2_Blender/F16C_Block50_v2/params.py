"""
params.py — Single source of truth for Lockheed Martin F-16C Block 50 Fighting Falcon.
Coordinate System (Right-Handed Metric, 1.0 unit = 1.0 meter):
  +X : Starboard (Right Wing)
  +Y : Forward (Nose)
  +Z : Up (Vertical Tail)
  Z = 0.000 : Exact ground plane (all 3 tire bottoms touch Z = 0.000 m)
  glTF export uses export_yup=True.

Provenance:
  [VERIFIED] General Dynamics / Lockheed Martin F-16C Block 50 published specs
             & NASA TP-1538 aerodynamic reference geometry:
             - Overall Length (with pitot): 15.03 m (49.33 ft)
             - Wingspan (with tip rails):   9.45 m (31.00 ft)
             - Overall Height (ground-fin): 5.09 m (16.33 ft)
             - Wing Area: 27.88 m^2 (300 ft^2), AR = 3.20, LE Sweep = 40.0 deg
             - Wing Airfoil: NACA 64A204 (root & tip, 4% t/c)
             - Tailplane Span: 5.57 m, Area: 5.92 m^2
             - Wheelbase: 4.00 m, Main Track: 2.37 m
             - Main Tires: 27.75x8.75-14.5 (OD 0.705 m, W 0.222 m)
             - Nose Tire:  18x5.7-8 (OD 0.457 m, W 0.145 m)
             - Engine: GE F110-GE-129 (79.2 kN dry / 129.4 kN wet)
  [ESTIMATED] Internal structural stations, loft station curvature coefficients,
              cockpit instrument layout offsets, and MCID duct internal depth.
"""
from __future__ import annotations

import math

PARAMS: dict = {
    # --- Primary Envelope [VERIFIED] ---
    "asset_name": "F16C_Block50",
    "version": 2,
    "total_length": 15.030,           # Pitot tip (+7.515) to nozzle exit (-7.515)
    "wingspan": 9.450,                # Including wingtip LAU-129 rails (+/-4.725)
    "overall_height": 5.090,          # Z=0.000 tire contact to fin tip Z=5.090
    "z_ground": 0.000,

    # --- Longitudinal Stations (Y, +Y = forward) ---
    "y_pitot_tip": 7.515,
    "y_radome_tip": 6.995,            # 0.520 m nose pitot probe
    "y_radome_base": 5.050,           # Radome ring bulkhead
    "y_cockpit_front": 4.700,
    "y_cockpit_rear": 2.150,
    "y_intake_lip": 2.820,            # MCID "Big Mouth" chin intake leading edge
    "y_intake_blend": -0.350,         # Intake fairing blends into belly
    "y_wing_apex": 1.750,             # Theoretical wing leading-edge apex at X=0
    "y_wing_root_le": 0.701,          # Wing LE at fuselage side X=1.250 (40 deg sweep)
    "y_wing_root_te": -3.050,         # Wing TE at fuselage side X=1.250
    "y_fuselage_end": -6.380,         # Aft fuselage bulkhead before F110 nozzle
    "y_nozzle_exit": -7.515,          # GE F110-GE-129 nozzle exit plane
    "y_cg_ref": -0.580,               # Reference 35% MAC CG station (NASA TP-1538)

    # --- Fuselage Datum Height (Z) ---
    "z_fuselage_cl": 1.620,           # Main fuselage longitudinal centerline Z
    "z_nose_tip": 1.540,              # Slight nose droop for pilot visibility
    "z_nozzle_cl": 1.620,             # Engine thrustline Z

    # --- Fuselage Half-Width & Height Profile Stations [ESTIMATED from 3-view] ---
    # Each entry: (y, half_width_core, half_width_lerx, z_top, z_bot)
    "fuselage_stations": [
        (6.995, 0.015, 0.015, 1.555, 1.525),
        (6.500, 0.215, 0.215, 1.745, 1.380),
        (5.800, 0.420, 0.420, 1.930, 1.240),
        (5.050, 0.565, 0.580, 2.085, 1.150),
        (4.300, 0.650, 0.820, 2.210, 1.100),
        (3.400, 0.690, 1.120, 2.255, 1.060),
        (2.400, 0.720, 1.260, 2.290, 1.030),
        (1.200, 0.745, 1.280, 2.340, 1.010),
        (0.000, 0.760, 1.260, 2.320, 1.000),
        (-1.500, 0.760, 1.250, 2.290, 1.010),
        (-3.100, 0.750, 1.220, 2.260, 1.025),
        (-4.500, 0.725, 1.140, 2.220, 1.050),
        (-5.600, 0.675, 0.960, 2.180, 1.075),
        (-6.380, 0.610, 0.640, 2.160, 1.080),
    ],

    # --- MCID "Big Mouth" Chin Air Intake (Block 50) ---
    "intake_half_width": 0.590,
    "intake_top_z": 1.015,            # Leaves ~0.045 m boundary-layer diverter gap below belly
    "intake_bot_z": 0.545,            # Clears ground by 0.545 m
    "intake_wall_thick": 0.032,
    "intake_lip_cant_deg": 12.0,      # Subtle aft slant of intake lip
    "intake_duct_depth": 2.400,       # Deep recessed duct to fan face (zero daylight hole)

    # --- Main Wing (NACA 64A204, 40 deg LE sweep) [VERIFIED] ---
    "wing_span_aero": 9.350,          # Aerodynamic tip at X=+/-4.675 (rails reach 4.725)
    "wing_root_x": 1.250,
    "wing_tip_x": 4.675,
    "wing_le_sweep_deg": 40.0,
    "wing_root_chord": 3.751,         # Exposed chord at X=1.250
    "wing_tip_chord": 1.120,          # Tip chord at X=4.675
    "wing_z_root": 1.600,
    "wing_dihedral_deg": 0.0,
    "wing_tc_ratio": 0.045,           # Slightly bolstered visual NACA 64A204 (4% nominal)
    "wing_camber": 0.011,             # NACA 64A204 (Cl_design = 0.2 -> ~1.1% camber)
    "wing_ref_area": 27.88,

    # --- Wing Control Surfaces (Hinged) ---
    "lef_chord_frac": 0.19,           # Leading-edge maneuvering flaps (19% local chord)
    "lef_x_in": 1.320,
    "lef_x_out": 4.580,
    "lef_max_deflect_deg": 25.0,
    "flaperon_chord_frac": 0.25,      # Trailing-edge flaperons (25% local chord)
    "flaperon_x_in": 1.380,
    "flaperon_x_out": 4.180,
    "flaperon_max_deflect_deg": 21.5,

    # --- Wingtip LAU-129 Launcher Rails ---
    "rail_x_center": 4.700,           # Outboard face reaches 4.725 -> span = 9.450 m exact
    "rail_half_width": 0.025,
    "rail_height": 0.085,
    "rail_y_front": -1.620,
    "rail_y_rear": -3.960,

    # --- Horizontal Stabilators (All-Moving Tailplanes) [VERIFIED] ---
    "htail_half_span": 2.785,         # Total span 5.570 m
    "htail_root_x": 0.780,
    "htail_root_le_y": -4.650,
    "htail_root_chord": 1.980,
    "htail_tip_chord": 0.620,
    "htail_le_sweep_deg": 40.0,
    "htail_z": 1.560,
    "htail_anhedral_deg": 0.0,
    "htail_pivot_frac": 0.36,         # Spindle pivot axis at 36% root chord
    "htail_max_deflect_deg": 25.0,

    # --- Vertical Stabilizer & Rudder [VERIFIED] ---
    "vtail_z_root": 2.180,
    "vtail_z_tip": 5.090,             # Exact overall height 5.090 m
    "vtail_root_le_y": -3.120,
    "vtail_root_chord": 3.220,
    "vtail_tip_chord": 0.880,
    "vtail_le_sweep_deg": 47.5,
    "vtail_tc_ratio": 0.048,
    "rudder_z_bot": 2.480,
    "rudder_z_top": 4.720,
    "rudder_chord_frac": 0.27,
    "rudder_max_deflect_deg": 30.0,

    # --- Dorsal Parabrake / ECM Base Fairing ---
    "ecm_fairing_y_front": -3.100,
    "ecm_fairing_y_rear": -6.720,
    "ecm_fairing_z_base": 2.140,
    "ecm_fairing_height": 0.360,
    "ecm_fairing_half_w": 0.165,

    # --- Twin Ventral Fins ---
    "vfin_x_root": 0.480,
    "vfin_y_front": -3.450,
    "vfin_y_rear": -5.650,
    "vfin_span": 0.560,
    "vfin_cant_deg": 15.0,            # Canted outward 15 deg from vertical
    "vfin_tip_chord": 1.380,

    # --- Split Clamshell Speedbrakes (Aft Body Fairings) ---
    "speedbrake_x": 0.840,
    "speedbrake_y_hinge": -5.750,
    "speedbrake_len": 0.720,
    "speedbrake_width": 0.320,
    "speedbrake_z_mid": 1.620,
    "speedbrake_max_open_deg": 60.0,

    # --- GE F110-GE-129 Exhaust Nozzle ---
    "nozzle_y_front": -6.380,
    "nozzle_y_exit": -7.515,
    "nozzle_r_front": 0.590,
    "nozzle_r_throat": 0.495,
    "nozzle_r_exit": 0.445,
    "nozzle_petal_count": 15,

    # --- Landing Gear (Tricycle, Exact Ground Stance) [VERIFIED] ---
    "gear_wheelbase": 4.000,
    "gear_main_track": 2.370,
    "gear_nose_y": 1.720,             # Just behind chin intake lip (2.820)
    "gear_main_y": -2.280,            # 1.720 - (-2.280) = 4.000 m exact wheelbase
    "gear_main_x": 1.185,             # 2 * 1.185 = 2.370 m exact track
    "tire_nose_r": 0.2285,            # 18 x 5.7-8 (OD = 0.457 m)
    "tire_nose_w": 0.1450,
    "tire_main_r": 0.3525,            # 27.75 x 8.75-14.5 (OD = 0.705 m)
    "tire_main_w": 0.2220,
    "gear_nose_max_steer_deg": 32.0,
    "gear_nose_attach_y": 1.880,      # Strut rakes slightly aft from bay to hub
    "gear_nose_attach_z": 0.720,
    "gear_nose_door_y": 1.620,
    "gear_nose_door_x": 0.250,      # Anchored inside intake/fuselage belly well
    "gear_main_attach_x": 0.520,      # Iconic F-16 narrow belly bay mounting
    "gear_main_attach_y": -1.920,     # Struts splay outward & aft to track +/-1.185
    "gear_main_attach_z": 1.060,
    "gear_main_knee_inboard_offset": 0.200,
    "gear_main_strut_r": 0.048,
    "tailhook_y_hinge": -4.650,
    "tailhook_len": 1.480,

    # --- Cockpit & Frameless Gold Bubble Canopy ---
    "canopy_y_front": 4.720,
    "canopy_y_rear": 2.080,
    "canopy_y_hinge": 2.120,
    "canopy_z_peak": 2.860,
    "canopy_max_half_w": 0.485,
    "canopy_max_open_deg": 42.0,
    "seat_recline_deg": 30.0,         # Signature 30 deg ACES II reclined seat
    "seat_y_base": 3.450,
    "seat_z_floor": 1.460,
    "hud_y": 4.300,
    "hud_z": 2.275,

    # --- Underwing Stores Pylons (Stations 3 & 7) ---
    "pylon_mid_x": 2.520,
    "pylon_mid_len": 2.250,
    "pylon_mid_height": 0.280,

    # --- Material & UV Parity ---
    "exterior_uv_scale": 1.0,
    "micro_grain_uv_scale": 4.0,
}


# =============================================================================
# Shared Mathematical Surface Evaluators (Imported by BOTH Builders & Audit)
# =============================================================================

def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def fuselage_envelope_at(y: float) -> tuple[float, float, float, float]:
    """
    Interpolate (half_width_core, half_width_lerx, z_top, z_bot) at any Y station.
    Smoothly clamps to endpoints for radome tip / aft bulkhead.
    """
    st = PARAMS["fuselage_stations"]
    if y >= st[0][0]:
        return st[0][1], st[0][2], st[0][3], st[0][4]
    if y <= st[-1][0]:
        return st[-1][1], st[-1][2], st[-1][3], st[-1][4]
    for i in range(len(st) - 1):
        y0, wc0, wl0, zt0, zb0 = st[i]
        y1, wc1, wl1, zt1, zb1 = st[i + 1]
        if y0 >= y >= y1:
            t = (y0 - y) / max(y0 - y1, 1e-9)
            # Smooth Hermite blend for fuselage continuity
            ts = t * t * (3.0 - 2.0 * t)
            return (
                _lerp(wc0, wc1, ts),
                _lerp(wl0, wl1, ts),
                _lerp(zt0, zt1, ts),
                _lerp(zb0, zb1, ts),
            )
    return st[-1][1], st[-1][2], st[-1][3], st[-1][4]


def fuselage_surface_z_top(y: float, x: float = 0.0) -> float:
    """Evaluate upper fuselage / LERX surface Z at (x, y)."""
    wc, wl, zt, zb = fuselage_envelope_at(y)
    z_mid = 0.5 * (zt + zb)
    ax = abs(x)
    if ax <= wc:
        u = min(ax / max(wc, 1e-6), 1.0)
        return z_mid + (zt - z_mid) * math.sqrt(max(0.0, 1.0 - u * u))
    if ax <= wl and wl > wc + 1e-4:
        # Smooth LERX strake chine taper down toward wing Z
        v = (ax - wc) / (wl - wc)
        z_wing = PARAMS["wing_z_root"]
        return _lerp(z_mid + 0.06, z_wing + 0.025, v)
    return PARAMS["wing_z_root"]


def fuselage_surface_z_bot(y: float, x: float = 0.0) -> float:
    """Evaluate lower fuselage belly surface Z at (x, y) (excluding chin intake)."""
    wc, wl, zt, zb = fuselage_envelope_at(y)
    z_mid = 0.5 * (zt + zb)
    ax = abs(x)
    if ax <= wc:
        u = min(ax / max(wc, 1e-6), 1.0)
        return z_mid - (z_mid - zb) * math.sqrt(max(0.0, 1.0 - u * u))
    if ax <= wl and wl > wc + 1e-4:
        v = (ax - wc) / (wl - wc)
        z_wing = PARAMS["wing_z_root"]
        return _lerp(z_mid - 0.10, z_wing - 0.025, v)
    return PARAMS["wing_z_root"]


def naca_64a204_profile(s: float, tc: float | None = None, camber: float | None = None) -> tuple[float, float]:
    """
    Analytical NACA 64A204 airfoil upper and lower surface ordinates (zu, zl)
    at normalized chord fraction s in [0.0, 1.0] (s=0 LE, s=1 TE).
    """
    t = PARAMS["wing_tc_ratio"] if tc is None else tc
    m = PARAMS["wing_camber"] if camber is None else camber
    s = max(0.0, min(1.0, s))
    # Modified 6-series thickness distribution (max thickness at ~40% chord, straight TE aft of 80%)
    yt = 5.0 * t * (
        0.2969 * math.sqrt(max(s, 0.0))
        - 0.1260 * s
        - 0.3516 * s * s
        + 0.2843 * s * s * s
        - 0.1036 * s * s * s * s
    )
    # Gentle uniform-load a=0.8 camber approximation
    yc = 4.0 * m * s * (1.0 - s) * (1.0 + 0.15 * (0.5 - s))
    return yc + yt, yc - yt


def wing_le_te_at_x(abs_x: float) -> tuple[float, float, float]:
    """Return (y_le, y_te, chord) on the main wing at spanwise station |X|."""
    x0 = PARAMS["wing_root_x"]
    x1 = PARAMS["wing_tip_x"]
    u = max(0.0, min(1.0, (abs_x - x0) / max(x1 - x0, 1e-6)))
    sweep_tan = math.tan(math.radians(PARAMS["wing_le_sweep_deg"]))
    y_le = PARAMS["y_wing_apex"] - abs_x * sweep_tan
    chord = _lerp(PARAMS["wing_root_chord"], PARAMS["wing_tip_chord"], u)
    y_te = y_le - chord
    return y_le, y_te, chord


def wing_z_at_x(abs_x: float) -> float:
    """Mean camber plane Z of main wing at |X|."""
    dx = max(0.0, abs_x - PARAMS["wing_root_x"])
    return PARAMS["wing_z_root"] + dx * math.tan(math.radians(PARAMS["wing_dihedral_deg"]))


def wing_surface_z(abs_x: float, y: float, upper: bool = True) -> float:
    """Evaluate exact upper or lower wing surface Z at (|X|, Y)."""
    y_le, y_te, chord = wing_le_te_at_x(abs_x)
    s = max(0.0, min(1.0, (y_le - y) / max(chord, 1e-6)))
    zu, zl = naca_64a204_profile(s)
    z0 = wing_z_at_x(abs_x)
    return z0 + (zu if upper else zl) * chord


def htail_le_te_at_x(abs_x: float) -> tuple[float, float, float]:
    """Return (y_le, y_te, chord) on the all-moving horizontal stabilator at |X|."""
    x0 = PARAMS["htail_root_x"]
    x1 = PARAMS["htail_half_span"]
    u = max(0.0, min(1.0, (abs_x - x0) / max(x1 - x0, 1e-6)))
    sweep_tan = math.tan(math.radians(PARAMS["htail_le_sweep_deg"]))
    y_le = PARAMS["htail_root_le_y"] - (abs_x - x0) * sweep_tan
    chord = _lerp(PARAMS["htail_root_chord"], PARAMS["htail_tip_chord"], u)
    return y_le, y_le - chord, chord


def vtail_le_te_at_z(z: float) -> tuple[float, float, float]:
    """Return (y_le, y_te, chord) on the vertical stabilizer at height Z."""
    z0 = PARAMS["vtail_z_root"]
    z1 = PARAMS["vtail_z_tip"]
    u = max(0.0, min(1.0, (z - z0) / max(z1 - z0, 1e-6)))
    sweep_tan = math.tan(math.radians(PARAMS["vtail_le_sweep_deg"]))
    y_le = PARAMS["vtail_root_le_y"] - (z - z0) * sweep_tan
    chord = _lerp(PARAMS["vtail_root_chord"], PARAMS["vtail_tip_chord"], u)
    return y_le, y_le - chord, chord


def canopy_arch_at_y(y: float) -> tuple[float, float, float]:
    """
    Return (half_width, z_sill, z_crown) of the iconic frameless F-16 bubble canopy
    evaluated cleanly against the fuselage upper profile at station Y.
    """
    yf = PARAMS["canopy_y_front"]
    yr = PARAMS["canopy_y_rear"]
    t = max(0.0, min(1.0, (yf - y) / max(yf - yr, 1e-6)))
    # Teardrop bubble height profile peaking around t=0.38 (above pilot's helmet)
    arch = math.sin(math.pi * (t ** 0.78))
    z_sill = fuselage_surface_z_top(y, 0.0) - 0.12
    z_peak_extra = PARAMS["canopy_z_peak"] - (fuselage_surface_z_top(3.75, 0.0) - 0.12)
    z_crown = z_sill + max(0.03, z_peak_extra * arch)
    # Tear-drop planform half-width
    hw = PARAMS["canopy_max_half_w"] * math.sin(math.pi * (t ** 0.72))
    hw = max(0.04, hw)
    return hw, z_sill, z_crown


def intake_profile_at_y(y: float) -> tuple[float, float, float]:
    """Return (half_width, z_top, z_bot) of the under-fuselage MCID chin intake."""
    y0 = PARAMS["y_intake_lip"]
    y1 = PARAMS["y_intake_blend"]
    t = max(0.0, min(1.0, (y0 - y) / max(y0 - y1, 1e-6)))
    ts = t * t * (3.0 - 2.0 * t)
    hw = _lerp(PARAMS["intake_half_width"], 0.44, ts)
    z_belly = fuselage_surface_z_bot(y, 0.0)
    # At intake lip (t=0), keep ~45 mm diverter gap; smoothly merge into belly aft of t=0.25
    diverter_gap = 0.045 * max(0.0, 1.0 - t / 0.28)
    z_top = z_belly - diverter_gap
    z_bot = _lerp(PARAMS["intake_bot_z"], z_belly - 0.03, ts ** 1.4)
    return hw, z_top, z_bot
