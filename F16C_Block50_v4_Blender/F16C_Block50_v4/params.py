"""
params.py — Single source of truth for High-LOD Lockheed Martin F-16C Block 50
(v4 Photoreal Overhaul).
Coordinate System (Right-Handed Metric, 1.0 unit = 1.0 meter):
  +X : Starboard (Right Wing)
  +Y : Forward (Nose)
  +Z : Up (Vertical Tail)
  Z = 0.000 : Exact ground plane (all 3 tire bottoms touch Z = 0.000 m)
  glTF export uses export_yup=True.

Provenance:
  [VERIFIED] General Dynamics / Lockheed Martin F-16C Block 50 specs & NASA TP-1538:
             - Overall Length (with pitot): 15.03 m (49.33 ft)
             - Wingspan (with LAU-129 tip rails): 9.45 m (31.00 ft)
             - Overall Height (ground to fin tip): 5.09 m (16.33 ft)
             - Wing Area: 27.88 m^2, LE Sweep = 40.0 deg, Airfoil = NACA 64A204
             - Tailplane Span: 5.57 m
             - Wheelbase: 4.00 m, Main Track: 2.37 m
             - Main Tires: 27.75x8.75-14.5 (OD 0.705 m, W 0.222 m)
             - Nose Tire:  18x5.7-8 (OD 0.457 m, W 0.145 m)
             - Engine: GE F110-GE-129 (79.2 kN dry / 129.4 kN wet, 15 outer petals)
             - Single-seat USAF Block 50 has a sleek turtledeck (NO F-16D dorsal spine).
  [ESTIMATED] High-resolution fuselage/LERX concave blending exponents,
              internal cockpit switch positions, and targeting pod dimensions.
"""
from __future__ import annotations

import math

PARAMS: dict = {
    # --- Primary Envelope [VERIFIED] ---
    "asset_name": "F16C_Block50",
    "version": 4,
    "total_length": 15.030,           # Pitot tip (+7.515) to nozzle exit (-7.515)
    "wingspan": 9.450,                # Wingtip LAU-129 outer faces (+/-4.725)
    "overall_height": 5.090,          # Z=0.000 tire contact to fin tip Z=5.090
    "z_ground": 0.000,

    # --- Longitudinal Stations (Y, +Y = forward) ---
    "y_pitot_tip": 7.515,
    "y_radome_tip": 6.995,            # 0.520 m nose pitot probe
    "y_radome_base": 5.180,           # Dielectric radome ring bulkhead
    "y_cockpit_front": 4.920,
    "y_cockpit_rear": 2.020,
    "y_intake_lip": 2.860,            # MCID "Big Mouth" chin intake lip
    "y_intake_blend": -0.450,         # Intake fairing blends smoothly into belly
    "y_wing_apex": 1.750,             # Theoretical wing leading-edge apex at X=0
    "y_wing_root_le": 0.701,          # Wing LE at X=1.250 (40 deg sweep)
    "y_wing_root_te": -3.050,         # Wing TE at X=1.250
    "y_fuselage_end": -6.340,         # Aft fuselage bulkhead before F110 shroud
    "y_nozzle_exit": -7.515,          # GE F110-GE-129 nozzle exit plane
    "y_cg_ref": -0.580,               # Reference 35% MAC CG station (NASA TP-1538)

    # --- Fuselage Datum Height (Z) ---
    "z_fuselage_cl": 1.620,
    "z_nose_tip": 1.540,
    "z_nozzle_cl": 1.620,

    # --- High-Resolution Slender Blended Wing-Body + Razor LERX Stations ---
    # Each entry: (y, half_width_core, half_width_lerx, z_top, z_bot)
    # Note: Slender fighter core (max 0.67 m), razor-edged LERX flares cleanly
    # ahead of wing root (1.26 m) and wasp-waists sharply behind wing TE!
    "fuselage_stations": [
        (6.995, 0.014, 0.014, 1.554, 1.526),
        (6.720, 0.135, 0.135, 1.670, 1.430),
        (6.300, 0.275, 0.275, 1.805, 1.320),
        (5.780, 0.405, 0.405, 1.930, 1.225),
        (5.180, 0.505, 0.515, 2.045, 1.155),
        (4.550, 0.560, 0.690, 2.130, 1.115),
        (3.850, 0.595, 0.940, 2.175, 1.080),
        (3.050, 0.615, 1.150, 2.210, 1.055),
        (2.150, 0.635, 1.245, 2.255, 1.035),
        (1.250, 0.660, 1.265, 2.345, 1.020),  # Sleek turtledeck peak behind canopy
        (0.200, 0.670, 1.260, 2.310, 1.015),
        (-1.100, 0.670, 1.250, 2.275, 1.025),
        (-2.400, 0.665, 1.235, 2.245, 1.040),
        (-3.200, 0.660, 1.130, 2.225, 1.055), # Wasp-waist taper aft of wing TE
        (-4.200, 0.650, 0.920, 2.200, 1.070),
        (-5.250, 0.630, 0.860, 2.180, 1.085), # Aft stabilator/speedbrake shelf fairing
        (-6.050, 0.610, 0.800, 2.165, 1.095),
        (-6.340, 0.595, 0.615, 2.160, 1.095),
    ],

    # --- MCID "Big Mouth" Chin Air Intake (Block 50) ---
    "intake_half_width": 0.585,
    "intake_top_z": 1.015,
    "intake_bot_z": 0.548,
    "intake_wall_thick": 0.028,
    "intake_lip_cant_deg": 14.0,      # Authentic aft-slanted smiling MCID mouth
    "intake_duct_depth": 2.400,

    # --- Main Wing (NACA 64A204, 40 deg LE sweep) [VERIFIED] ---
    "wing_span_aero": 9.350,
    "wing_root_x": 1.250,
    "wing_tip_x": 4.675,
    "wing_le_sweep_deg": 40.0,
    "wing_root_chord": 3.751,
    "wing_tip_chord": 1.120,
    "wing_z_root": 1.600,
    "wing_dihedral_deg": 0.0,
    "wing_tc_ratio": 0.044,
    "wing_camber": 0.011,
    "wing_ref_area": 27.88,

    # --- Wing Control Surfaces (Hinged) ---
    "lef_chord_frac": 0.19,
    "lef_x_in": 1.320,
    "lef_x_out": 4.580,
    "lef_max_deflect_deg": 25.0,
    "flaperon_chord_frac": 0.25,
    "flaperon_x_in": 1.380,
    "flaperon_x_out": 4.180,
    "flaperon_max_deflect_deg": 21.5,

    # --- Wingtip LAU-129 Launcher Rails (Reaches X = +/-4.725 Exact) ---
    "rail_x_center": 4.700,
    "rail_half_width": 0.025,
    "rail_height": 0.082,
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
    "htail_pivot_frac": 0.36,
    "htail_max_deflect_deg": 25.0,

    # --- Vertical Stabilizer & Rudder [VERIFIED] ---
    "vtail_z_root": 2.180,
    "vtail_z_tip": 5.090,             # Exact overall height 5.090 m
    "vtail_root_le_y": -3.120,
    "vtail_root_chord": 3.220,
    "vtail_tip_chord": 0.880,
    "vtail_le_sweep_deg": 47.5,
    "vtail_tc_ratio": 0.046,
    "rudder_z_bot": 2.480,
    "rudder_z_top": 4.720,
    "rudder_chord_frac": 0.27,
    "rudder_max_deflect_deg": 30.0,

    # --- Sculpted Tapered Fin-Base ECM Fairing (Block 50) ---
    "ecm_fairing_y_front": -2.950,
    "ecm_fairing_y_rear": -6.580,
    "ecm_fairing_z_base": 2.160,
    "ecm_fairing_height": 0.300,
    "ecm_fairing_half_w": 0.145,

    # --- Twin Sleek Ventral Stability Fins ---
    "vfin_x_root": 0.470,
    "vfin_y_front": -3.550,
    "vfin_y_rear": -5.550,
    "vfin_span": 0.490,
    "vfin_cant_deg": 15.0,
    "vfin_tip_chord": 1.240,

    # --- Split Clamshell Speedbrakes (Aft Body Shelf Fairings) ---
    "speedbrake_x": 0.780,
    "speedbrake_y_hinge": -5.720,
    "speedbrake_len": 0.680,
    "speedbrake_width": 0.280,
    "speedbrake_z_mid": 1.620,
    "speedbrake_max_open_deg": 60.0,

    # --- GE F110-GE-129 Exhaust Nozzle ---
    "nozzle_y_front": -6.340,
    "nozzle_y_exit": -7.515,
    "nozzle_r_front": 0.585,
    "nozzle_r_throat": 0.495,
    "nozzle_r_exit": 0.440,
    "nozzle_petal_count": 15,

    # --- Landing Gear (Tricycle, Exact Ground Stance) [VERIFIED] ---
    "gear_wheelbase": 4.000,
    "gear_main_track": 2.370,
    "gear_nose_y": 1.720,
    "gear_main_y": -2.280,            # 1.720 - (-2.280) = 4.000 m exact
    "gear_main_x": 1.185,             # 2 * 1.185 = 2.370 m exact
    "tire_nose_r": 0.2285,            # 18 x 5.7-8 (OD = 0.457 m)
    "tire_nose_w": 0.1450,
    "tire_main_r": 0.3525,            # 27.75 x 8.75-14.5 (OD = 0.705 m)
    "tire_main_w": 0.2220,
    "gear_nose_max_steer_deg": 32.0,
    "gear_nose_attach_y": 1.880,
    "gear_nose_attach_z": 0.740,
    "gear_nose_door_y": 1.600,
    "gear_nose_door_x": 0.255,
    "gear_main_attach_x": 0.500,
    "gear_main_attach_y": -1.920,
    "gear_main_attach_z": 1.060,
    "gear_main_knee_inboard_offset": 0.200,
    "gear_main_strut_r": 0.046,
    "tailhook_y_hinge": -4.650,
    "tailhook_len": 1.480,

    # --- Cockpit & Sleek 3.30 m Frameless Gold Teardrop Bubble Canopy ---
    "canopy_y_front": 5.020,          # Sleek swept windscreen forward lip
    "canopy_y_rear": 1.720,           # Tapers smoothly into turtledeck
    "canopy_y_hinge": 1.820,
    "canopy_z_peak": 2.685,           # Authentic sleek Viper profile (NOT bulbous!)
    "canopy_max_half_w": 0.455,
    "canopy_max_open_deg": 42.0,
    "seat_recline_deg": 30.0,         # Signature 30 deg ACES II reclined seat
    "seat_y_base": 3.450,
    "seat_z_floor": 1.380,
    "hud_y": 4.300,
    "hud_z": 2.265,

    # --- Underwing Stores Pylons (Stations 3/7 Drop Tanks + 2/8 AIM-9X) ---
    "pylon_mid_x": 2.150,             # 370-gal drop tank pylon
    "pylon_mid_len": 2.350,
    "pylon_mid_height": 0.260,
    "pylon_out_x": 3.350,             # Outboard AIM-9X / AIM-120 pylon
    "pylon_out_len": 1.750,
    "pylon_out_height": 0.220,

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
    """Interpolate (half_width_core, half_width_lerx, z_top, z_bot) at any Y station."""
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
            ts = t * t * (3.0 - 2.0 * t)
            return (
                _lerp(wc0, wc1, ts),
                _lerp(wl0, wl1, ts),
                _lerp(zt0, zt1, ts),
                _lerp(zb0, zb1, ts),
            )
    return st[-1][1], st[-1][2], st[-1][3], st[-1][4]


def fuselage_surface_z_top(y: float, x: float = 0.0) -> float:
    """Evaluate upper fuselage / razor-LERX blended surface Z at (x, y)."""
    wc, wl, zt, zb = fuselage_envelope_at(y)
    z_mid = 0.5 * (zt + zb)
    ax = abs(x)
    if ax <= wc:
        u = min(ax / max(wc, 1e-6), 1.0)
        return z_mid + (zt - z_mid) * math.sqrt(max(0.0, 1.0 - u * u))
    if ax <= wl and wl > wc + 1e-4:
        v = (ax - wc) / (wl - wc)
        z_wing = PARAMS["wing_z_root"]
        # Concave S-curve transition from fuselage shoulder down to razor chine
        vs = v ** 0.65
        return _lerp(z_mid + 0.08, z_wing + 0.015, vs)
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
        vs = v ** 0.70
        return _lerp(z_mid - 0.14, z_wing - 0.015, vs)
    return PARAMS["wing_z_root"]


def naca_64a204_profile(s: float, tc: float | None = None, camber: float | None = None) -> tuple[float, float]:
    """Analytical NACA 64A204 airfoil upper and lower ordinates (zu, zl)."""
    t = PARAMS["wing_tc_ratio"] if tc is None else tc
    m = PARAMS["wing_camber"] if camber is None else camber
    s = max(0.0, min(1.0, s))
    yt = 5.0 * t * (
        0.2969 * math.sqrt(max(s, 0.0))
        - 0.1260 * s
        - 0.3516 * s * s
        + 0.2843 * s * s * s
        - 0.1036 * s * s * s * s
    )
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
    return y_le, y_le - chord, chord


def wing_z_at_x(abs_x: float) -> float:
    dx = max(0.0, abs_x - PARAMS["wing_root_x"])
    return PARAMS["wing_z_root"] + dx * math.tan(math.radians(PARAMS["wing_dihedral_deg"]))


def wing_surface_z(abs_x: float, y: float, upper: bool = True) -> float:
    y_le, y_te, chord = wing_le_te_at_x(abs_x)
    s = max(0.0, min(1.0, (y_le - y) / max(chord, 1e-6)))
    zu, zl = naca_64a204_profile(s)
    return wing_z_at_x(abs_x) + (zu if upper else zl) * chord


def htail_le_te_at_x(abs_x: float) -> tuple[float, float, float]:
    x0 = PARAMS["htail_root_x"]
    x1 = PARAMS["htail_half_span"]
    u = max(0.0, min(1.0, (abs_x - x0) / max(x1 - x0, 1e-6)))
    sweep_tan = math.tan(math.radians(PARAMS["htail_le_sweep_deg"]))
    y_le = PARAMS["htail_root_le_y"] - (abs_x - x0) * sweep_tan
    chord = _lerp(PARAMS["htail_root_chord"], PARAMS["htail_tip_chord"], u)
    return y_le, y_le - chord, chord


def vtail_le_te_at_z(z: float) -> tuple[float, float, float]:
    z0 = PARAMS["vtail_z_root"]
    z1 = PARAMS["vtail_z_tip"]
    u = max(0.0, min(1.0, (z - z0) / max(z1 - z0, 1e-6)))
    sweep_tan = math.tan(math.radians(PARAMS["vtail_le_sweep_deg"]))
    y_le = PARAMS["vtail_root_le_y"] - (z - z0) * sweep_tan
    chord = _lerp(PARAMS["vtail_root_chord"], PARAMS["vtail_tip_chord"], u)
    return y_le, y_le - chord, chord


def canopy_arch_at_y(y: float) -> tuple[float, float, float]:
    """
    Authentic sleek 3.30 m F-16C teardrop bubble canopy profile:
      - Smooth 24-deg forward windscreen ramp from Y=5.02 m
      - Peaks cleanly above pilot helmet at Y~3.55 m (Z=2.685 m)
      - Long graceful teardrop aft taper blending seamlessly into turtledeck at Y=1.72 m
    """
    yf = PARAMS["canopy_y_front"]
    yr = PARAMS["canopy_y_rear"]
    t = max(0.0, min(1.0, (yf - y) / max(yf - yr, 1e-6)))
    # Asymmetric fighter teardrop curve: smooth forward slope + long aft fairing
    arch = (math.sin(math.pi * (t ** 0.72))) ** 0.92
    z_top = fuselage_surface_z_top(y, 0.0)
    z_sill = z_top - 0.115
    z_peak_ref = fuselage_surface_z_top(3.55, 0.0) - 0.115
    z_peak_extra = PARAMS["canopy_z_peak"] - z_peak_ref
    z_crown = z_sill + max(0.025, z_peak_extra * arch)
    # Sleek teardrop planform half-width
    hw = PARAMS["canopy_max_half_w"] * (math.sin(math.pi * (t ** 0.76)) ** 0.85)
    hw = max(0.035, hw)
    return hw, z_sill, z_crown


def intake_profile_at_y(y: float) -> tuple[float, float, float]:
    """Return (half_width, z_top, z_bot) of the under-fuselage MCID chin intake."""
    y0 = PARAMS["y_intake_lip"]
    y1 = PARAMS["y_intake_blend"]
    t = max(0.0, min(1.0, (y0 - y) / max(y0 - y1, 1e-6)))
    ts = t * t * (3.0 - 2.0 * t)
    hw = _lerp(PARAMS["intake_half_width"], 0.42, ts)
    z_belly = fuselage_surface_z_bot(y, 0.0)
    diverter_gap = 0.045 * max(0.0, 1.0 - t / 0.26)
    z_top = z_belly - diverter_gap
    z_bot = _lerp(PARAMS["intake_bot_z"], z_belly - 0.025, ts ** 1.45)
    return hw, z_top, z_bot
