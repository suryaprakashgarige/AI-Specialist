"""Single source of truth for SYNC-PILOT environment physics & SAS control.

Shared identically by `sync_pilot_v1/physics_server.py` (live WebSocket twin)
and `ai/envs/jsbsim_env.py` (headless RL/validation twin) so human flight logs,
headless evaluations, and live autopilots never diverge.
"""

from __future__ import annotations

import math
import random
from typing import Any

from shared.protocol import DEG, clamp

SIM_HZ = 120
CONTROL_HZ = 20
CONTROL_SUBSTEPS = SIM_HZ // CONTROL_HZ  # 6 physics ticks per 20 Hz control/log step
GLIDESLOPE_DEG = 3.0

# Friction coefficients keyed by surface preset (preserving exact PAVED/GRASS baselines)
SURFACE_FRICTION: dict[str, tuple[float, float, float]] = {
    # (rolling_mu_default, static_mu, dynamic_mu)
    "PAVED": (0.020, 0.80, 0.55),
    "GRASS": (0.095, 0.55, 0.45),
    "WET": (0.030, 0.45, 0.30),
    "ICY": (0.028, 0.18, 0.12),
}


def surface_coeffs(surface_type: str, aircraft_id: str) -> tuple[float, float, float]:
    """Return (rolling_mu, static_mu, dynamic_mu) for the given surface & aircraft."""
    key = str(surface_type).upper()
    if key == "PAVED":
        return (0.022 if aircraft_id == "da40" else 0.020), 0.80, 0.55
    return SURFACE_FRICTION.get(key, SURFACE_FRICTION["PAVED"])


def is_on_paved_surface(airport_id: str, airport: dict[str, Any], x: float, z: float) -> bool:
    """Return True if local (x, z) lies on runway, blast pads, shoulders, apron, or taxiways."""
    is_hub = airport_id == "intl_hub_v1"
    half_l = float(airport["runway_length_m"]) * 0.5 + 60.0
    rwy_z = float(airport["runway_center_xz"][1])
    half_w = float(airport["runway_width_m"]) * 0.5 + 7.5
    if abs(x) <= half_l and abs(z - rwy_z) <= half_w:
        return True
    # Apron concrete slab (exact GLB bounds: [-390, 210] x [-20, 80])
    if -390.0 <= x <= 210.0 and -20.0 <= z <= 80.0:
        return True
    # Parallel taxiway strip (exact GLB bounds)
    twy_z0, twy_z1 = (106.0, 146.0) if is_hub else (95.0, 132.0)
    if abs(x) <= half_l and twy_z0 <= z <= twy_z1:
        return True
    # Apron-to-taxiway connectors (both airports: x = -340, -185, 0, +185 +- 22 m)
    if 80.0 <= z <= twy_z0 and any(abs(x - cx) <= 22.0 for cx in (-340.0, -185.0, 0.0, 185.0)):
        return True
    # Runway-to-taxiway turnoffs (exact GLB clusters)
    turnoffs = (
        ((-1500.0, -1455.0), (-545.0, -495.0), (495.0, 545.0), (1455.0, 1500.0))
        if is_hub
        else ((-480.0, -435.0), (-185.0, -135.0), (135.0, 185.0), (435.0, 480.0))
    )
    if twy_z1 <= z <= (rwy_z - half_w) and any(lo <= x <= hi for lo, hi in turnoffs):
        return True
    return False


def _dryden_sample(
    sim_time: float, agl_m: float, turb01: float, seed: int
) -> tuple[float, float, float]:
    """Deterministic multi-band MIL-F-8785C Dryden turbulence spectrum.

    Computes altitude-dependent length scales (L_u, L_v, L_w), weights 10
    log-spaced spatial wave numbers per axis by the exact Dryden PSD, and uses
    fixed phases for seed=0 (bit-exact DT-0 replay) or seeded phases otherwise.
    """
    h = max(3.0, min(600.0, float(agl_m)))
    # MIL-F-8785C low-altitude turbulence scale lengths (converted to meters)
    h_ft = h * 3.28084
    lu_m = max(12.0, (h_ft / ((0.177 + 0.000823 * h_ft) ** 1.2)) * 0.3048)
    lv_m = lu_m
    lw_m = max(3.0, h)
    # Reference airspeed proxy keeps spatial wave numbers smooth across approach/cruise
    v_ref = 48.0
    sigma_u = turb01 * 4.8 * (0.72 + 0.28 * min(1.0, h / 120.0))
    sigma_v = sigma_u * 0.88
    sigma_w = sigma_u * 0.55

    rng = random.Random(seed * 7919 + 131 if seed else 0)
    # 10 log-spaced incommensurate angular frequencies (0.18..14 rad/s)
    freqs = (0.18, 0.31, 0.53, 0.89, 1.47, 2.38, 3.81, 5.93, 9.17, 13.8)
    axes: list[float] = []
    for sigma, scale_m, is_w in ((sigma_u, lu_m, False), (sigma_v, lv_m, False), (sigma_w, lw_m, True)):
        if sigma <= 1e-5:
            axes.append(0.0)
            continue
        acc = 0.0
        w_sum2 = 0.0
        for f in freqs:
            k_om = (scale_m * f) / v_ref
            denom = 1.0 + k_om * k_om
            if is_w:
                # Dryden vertical PSD shape: (1 + 3*(Lw*k)^2) / (1 + (Lw*k)^2)^2
                amp = math.sqrt((1.0 + 3.0 * k_om * k_om) / (denom * denom))
            else:
                # Dryden longitudinal/lateral PSD shape: 1 / (1 + (Lu*k)^2)
                amp = math.sqrt(1.0 / denom)
            phi = rng.uniform(0.0, 2.0 * math.pi)
            acc += amp * math.sin(f * sim_time + phi)
            w_sum2 += 0.5 * amp * amp  # RMS normalization so total variance == sigma^2
        norm = math.sqrt(max(1e-6, w_sum2))
        axes.append(sigma * (acc / norm))
    return axes[0], axes[1], axes[2]


def compute_wind_vector(
    weather: dict[str, Any], sim_time: float, agl_m: float, seed: int = 0
) -> tuple[float, float, float]:
    """Compute (wind_north_mps, wind_east_mps, wind_down_mps) from weather state.

    Follows meteorological FROM direction (0 deg = from North => blows South => -N)
    with a logarithmic atmospheric boundary layer near the ground, non-cyclic
    gust squalls, and a 10-band MIL-F-8785C Dryden turbulence spectrum.
    """
    w_spd = float(weather.get("windSpeedMps", 0.0))
    from_rad = float(weather.get("windDirDeg", 0.0)) * DEG
    # Logarithmic surface boundary layer (z0=0.05 m open airfield, ref=10 m AGL)
    # Clamped >= 0.45 so taxi/takeoff crosswind remains physically felt on the runway.
    bl_h = max(0.35, float(agl_m))
    bl_scale = clamp(math.log(bl_h / 0.05) / math.log(10.0 / 0.05), 0.45, 1.18) if w_spd > 0.05 else 1.0
    eff_spd = w_spd * bl_scale
    wn = -eff_spd * math.cos(from_rad)
    we = -eff_spd * math.sin(from_rad)
    wd = 0.0

    gust = float(weather.get("gustMps", 0.0))
    if gust > 0.01:
        t_g = sim_time + (random.Random(seed + 17).uniform(0.0, 500.0) if seed else 0.0)
        g_raw = 0.55 * math.sin(0.41 * t_g) + 0.30 * math.sin(0.97 * t_g + 1.3) + 0.15 * math.cos(1.73 * t_g + 0.6)
        g_env = clamp(0.42 + 0.58 * g_raw, 0.0, 1.0)
        wn += -gust * g_env * math.cos(from_rad)
        we += -gust * g_env * math.sin(from_rad)

    turb = float(weather.get("turbulence01", 0.0))
    if turb > 0.01:
        du, dv, dw = _dryden_sample(sim_time, agl_m, turb, seed)
        wn += du
        we += dv
        wd += dw

    shear = float(weather.get("windShear01", 0.0))
    if shear > 0.01 and agl_m < 140.0:
        band = clamp((140.0 - agl_m) / 125.0, 0.0, 1.0)
        we += shear * 10.0 * math.sin(band * math.pi)
        wd += shear * 3.8 * math.sin(band * math.pi)

    return wn, we, wd


def active_tdz_x(airport: dict[str, Any], heading_deg: float) -> float:
    """Return active runway TDZ x coordinate mirrored around runway_center_xz[0]."""
    cx = float(airport["runway_center_xz"][0])
    tdz09 = float(airport["runway09_tdz_x"])
    hdg = heading_deg % 360.0
    return (2.0 * cx - tdz09) if 180.0 <= hdg < 360.0 else tdz09


def compute_ils_errors_deg(
    airport: dict[str, Any],
    x: float,
    z: float,
    agl_m: float,
    heading_deg: float,
    glideslope_deg: float = GLIDESLOPE_DEG,
) -> tuple[float, float]:
    """Return (localizer_err_deg, glideslope_err_deg) for active Runway 09 or Runway 27."""
    rwy_z = float(airport["runway_center_xz"][1])
    hdg = heading_deg % 360.0
    is_rwy27 = 180.0 <= hdg < 360.0
    tdz_x = active_tdz_x(airport, hdg)
    if is_rwy27:
        dx = max(50.0, x - tdz_x)
        loc_rad = math.atan2(rwy_z - z, dx)
    else:
        dx = max(50.0, tdz_x - x)
        loc_rad = math.atan2(z - rwy_z, dx)
    gs_rad = math.atan2(max(0.0, agl_m), dx) - math.radians(glideslope_deg)
    return math.degrees(loc_rad), math.degrees(gs_rad)


def infer_flight_phase(
    on_ground: bool,
    agl_m: float,
    speed_mps: float,
    vs_fpm: float,
    gs_err_deg: float,
    loc_err_deg: float,
) -> str:
    """Deterministic phase tag stored with each 20 Hz twin sample for dataset curation."""
    if on_ground:
        return "GROUND_IDLE" if speed_mps < 1.5 else "TAXI_TAKEOFF"
    if agl_m < 18.0 and vs_fpm < -50.0:
        return "FLARE"
    if agl_m < 220.0 and vs_fpm < -120.0 and abs(loc_err_deg) < 25.0 and abs(gs_err_deg) < 8.0:
        return "APPROACH"
    if vs_fpm > 250.0:
        return "CLIMB"
    if vs_fpm < -250.0:
        return "DESCENT"
    return "CRUISE"


class SASController:
    """Explicit Stability Augmentation System returning exact per-axis deltas.

    Logging `sasDelta` + `sasWeight` removes hidden control transformations between
    human flight recordings, RL rollouts, and deterministic replay.
    """

    def __init__(self, sim_hz: int = SIM_HZ) -> None:
        self.sim_hz = int(sim_hz)
        self.hold_pitch_rad = 0.0
        self.pitch_trim = 0.0
        self.roll_trim = 0.0

    def reset(self, hold_pitch_rad: float = 0.0) -> None:
        self.hold_pitch_rad = clamp(float(hold_pitch_rad), -22.0 * DEG, 22.0 * DEG)
        self.pitch_trim = 0.0
        self.roll_trim = 0.0

    def compute(
        self,
        pitch_cmd: float,
        roll_cmd: float,
        yaw_cmd: float,
        theta_rad: float,
        phi_rad: float,
        p_rate: float,
        q_rate: float,
        r_rate: float,
        beta_rad: float,
        on_ground: bool,
        weight: float = 1.0,
    ) -> tuple[float, float, float, dict[str, float]]:
        """Return (elev_cmd, ail_cmd, rud_cmd, sas_delta_dict) in JSBSim sign convention."""
        w = clamp(float(weight), 0.0, 1.0)
        elev_base = -pitch_cmd
        ail_base = roll_cmd
        rud_base = -yaw_cmd

        d_elev = 0.0
        d_ail = 0.0
        d_rud = 0.0

        if w > 1e-4:
            if on_ground:
                if abs(yaw_cmd) < 0.05 and abs(roll_cmd) < 0.05:
                    d_rud = clamp(r_rate * 1.4, -0.35, 0.35)
                if abs(pitch_cmd) < 0.05:
                    d_elev = clamp(q_rate * 0.6, -0.25, 0.25)
                self.hold_pitch_rad = clamp(theta_rad, 0.0, 12.0 * DEG)
            else:
                if abs(pitch_cmd) < 0.05:
                    pitch_err = self.hold_pitch_rad - theta_rad
                    self.pitch_trim = clamp(self.pitch_trim - pitch_err * (0.40 / self.sim_hz), -0.65, 0.65)
                    d_elev = clamp(self.pitch_trim - pitch_err * 2.0 + q_rate * 1.15, -0.75, 0.75)
                else:
                    d_elev = clamp(self.pitch_trim + q_rate * 0.40, -0.75, 0.75)
                    self.hold_pitch_rad = clamp(theta_rad, -22.0 * DEG, 22.0 * DEG)

                if abs(roll_cmd) < 0.05:
                    if abs(phi_rad) < 1.1:
                        self.roll_trim = clamp(self.roll_trim - phi_rad * (0.35 / self.sim_hz), -0.45, 0.45)
                        d_ail = clamp(self.roll_trim - phi_rad * 1.35 - p_rate * 0.85, -0.60, 0.60)
                    else:
                        d_ail = clamp(-p_rate * 0.65, -0.50, 0.50)
                else:
                    d_ail = clamp(self.roll_trim - p_rate * 0.25, -0.45, 0.45)

                d_rud = clamp(r_rate * 1.2 - beta_rad * 1.8, -0.50, 0.50)

            d_elev *= w
            d_ail *= w
            d_rud *= w

        elev_out = clamp(elev_base + d_elev, -1.0, 1.0)
        ail_out = clamp(ail_base + d_ail, -1.0, 1.0)
        rud_out = clamp(rud_base + d_rud, -1.0, 1.0)
        delta = {
            "elev": round(d_elev, 6),
            "ail": round(d_ail, 6),
            "rud": round(d_rud, 6),
            "weight": round(w, 4),
            "holdPitchRad": round(self.hold_pitch_rad, 6),
        }
        return elev_out, ail_out, rud_out, delta
