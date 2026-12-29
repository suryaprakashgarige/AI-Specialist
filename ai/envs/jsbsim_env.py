"""Headless JSBSim Gymnasium environment for SYNC-PILOT RL curriculum (S1-S3).

Runs 120 Hz JSBSim physics completely headless (no 3D rendering) at 20 Hz control
rate (`substeps=6`) so PPO/SAC training executes tens of times faster than real-time.
Supports:
  - aircraft_id: "da40" (custom DA40NG.xml + AE300) or "a320" (local tuned A320.xml)
  - task: "attitude_hold" (S1) | "heading_hold" (S2) | "ils_approach" (S3)
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import gymnasium as gym
import jsbsim
import numpy as np
from gymnasium import spaces

from shared.protocol import (
    ACTUATOR_SLEW_PER_STEP,
    AIRCRAFT_SPECS,
    AIRPORTS,
    DEG,
    FT_TO_M,
    KTS_TO_MPS,
    M_TO_FT,
    clamp,
    latlon_to_xz,
    xz_to_latlon,
)
from sim_core.env_physics import (
    CONTROL_SUBSTEPS as DEFAULT_SUBSTEPS,
    GLIDESLOPE_DEG,
    SIM_HZ,
    compute_ils_errors_deg,
    compute_wind_vector,
    surface_coeffs,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
LOCAL_AIRCRAFT_DIR = str(REPO_ROOT / "sync_pilot_v1" / "aircraft")
LOCAL_ENGINE_DIR = str(REPO_ROOT / "sync_pilot_v1" / "engine")


def _wrap_angle_rad(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


class JSBSimFlightEnv(gym.Env[np.ndarray, np.ndarray]):
    """Continuous-control JSBSim flight environment compliant with Gymnasium 1.x."""

    metadata = {"render_modes": []}

    def __init__(
        self,
        aircraft_id: str = "da40",
        task: str = "attitude_hold",
        max_steps: int = 600,
        substeps: int = DEFAULT_SUBSTEPS,
        crosswind_mps: float = 0.0,
        crosswind_range_mps: float = 0.0,
        crosswind_cycle: tuple[float, ...] | None = None,
        perturb_reset: bool = True,
        slew_limited: bool = False,
        weather: dict[str, Any] | None = None,
    ) -> None:
        super().__init__()
        if aircraft_id not in AIRCRAFT_SPECS:
            raise ValueError(f"Unknown aircraft_id={aircraft_id!r}; expected one of {list(AIRCRAFT_SPECS)}")
        if task not in ("attitude_hold", "heading_hold", "ils_approach"):
            raise ValueError(f"Unknown task={task!r}")

        self.aircraft_id = aircraft_id
        self.cfg = AIRCRAFT_SPECS[aircraft_id]
        self.airport_id = str(self.cfg.get("default_airport", "modern_airport_v2"))
        self.airport = AIRPORTS[self.airport_id]
        self.rwy_tdz_x = float(self.airport["runway09_tdz_x"])
        self.rwy_z = float(self.airport["runway_center_xz"][1])
        self.rwy_half_len = float(self.airport["runway_length_m"]) * 0.5
        self.rwy_half_w = float(self.airport["runway_width_m"]) * 0.5
        self.ground_y = float(self.airport["runway_top_y"])
        self.approach_x = -2460.0 if self.airport_id == "intl_hub_v1" else -1570.0
        self.task = task
        self.max_steps = int(max_steps)
        self.substeps = int(substeps)
        self.crosswind_mps = float(crosswind_mps)
        self.crosswind_range_mps = max(0.0, float(crosswind_range_mps))
        self.crosswind_cycle = tuple(float(c) for c in crosswind_cycle) if crosswind_cycle else None
        self._cw_idx = 0
        self.active_crosswind_mps = self.crosswind_mps
        self.perturb_reset = bool(perturb_reset)
        self.slew_limited = bool(slew_limited)
        self.weather = dict(weather) if weather is not None else None
        self._slew_vec = np.asarray(ACTUATOR_SLEW_PER_STEP, dtype=np.float32)

        # Action: [pitch, roll, yaw, throttle_norm] in [-1, 1] (throttle maps [-1, 1] -> [0, 1])
        self.action_space = spaces.Box(low=-1.0, high=1.0, shape=(4,), dtype=np.float32)

        # Observation (18-D normalized float32):
        # [theta, phi, p, q, r, speed_err, vs_norm, aoa_norm, beta_norm,
        #  agl_norm, hdg_err, alt_err, gs_err, loc_err, prev_p, prev_r, prev_y, prev_t]
        self.observation_space = spaces.Box(low=-5.0, high=5.0, shape=(18,), dtype=np.float32)

        self.fdm = jsbsim.FGFDMExec(jsbsim.get_default_root_dir())
        self.fdm.set_debug_level(0)
        if self.cfg["local_xml"]:
            self.fdm.set_aircraft_path(LOCAL_AIRCRAFT_DIR)
        if self.cfg.get("local_engine"):
            self.fdm.set_engine_path(LOCAL_ENGINE_DIR)
        self.fdm.load_model(self.cfg["jsbsim_model"])
        self.fdm.set_dt(1.0 / SIM_HZ)

        self.step_count = 0
        self.prev_action = np.zeros(4, dtype=np.float32)
        self.prev_dx = float(self.rwy_tdz_x - self.approach_x)
        self.target_alt_m = 300.0
        self.target_hdg_rad = math.radians(90.0)
        self.target_speed_mps = float(self.cfg["approach_mps"])

    def _compute_ils_errors_deg(self, x: float, z: float, agl_m: float) -> tuple[float, float]:
        """Returns (localizer_err_deg, glideslope_err_deg) relative to active Runway 09 or 27."""
        hdg_deg = float(self.fdm["attitude/psi-deg"]) % 360.0
        return compute_ils_errors_deg(self.airport, x, z, agl_m, hdg_deg, GLIDESLOPE_DEG)

    def _get_obs(self) -> np.ndarray:
        f = self.fdm
        x, z = latlon_to_xz(f["position/lat-geod-deg"], f["position/long-gc-deg"])
        agl_m = max(0.0, f["position/h-agl-ft"] * FT_TO_M - float(self.cfg["rest_agl"]))
        speed_mps = max(0.0, f["velocities/vc-kts"] * KTS_TO_MPS)
        vs_mps = -f["velocities/v-down-fps"] * FT_TO_M
        theta = f["attitude/theta-rad"]
        phi = f["attitude/phi-rad"]
        p = f["velocities/p-rad_sec"]
        q = f["velocities/q-rad_sec"]
        r = f["velocities/r-rad_sec"]
        aoa = f["aero/alpha-rad"]
        beta = f["aero/beta-rad"]
        hdg_rad = f["attitude/psi-rad"]

        hdg_err = _wrap_angle_rad(self.target_hdg_rad - hdg_rad)
        alt_err = (agl_m - self.target_alt_m) / 100.0
        spd_err = (speed_mps - self.target_speed_mps) / 20.0
        loc_deg, gs_deg = self._compute_ils_errors_deg(x, z, agl_m)

        obs = np.array(
            [
                theta / 0.5,
                phi / 1.0,
                p / 1.0,
                q / 1.0,
                r / 1.0,
                spd_err,
                vs_mps / 15.0,
                aoa / 0.35,
                beta / 0.35,
                (agl_m - 65.0) / 300.0,
                hdg_err / math.pi,
                alt_err,
                gs_deg / 5.0,
                loc_deg / 10.0,
                self.prev_action[0],
                self.prev_action[1],
                self.prev_action[2],
                self.prev_action[3],
            ],
            dtype=np.float32,
        )
        return np.clip(np.nan_to_num(obs, nan=0.0, posinf=5.0, neginf=-5.0), -5.0, 5.0)

    def _on_ground(self) -> bool:
        f = self.fdm
        return (
            f["gear/unit[0]/WOW"] > 0.5
            or f["gear/unit[1]/WOW"] > 0.5
            or f["gear/unit[2]/WOW"] > 0.5
        )

    def reset(
        self,
        *,
        seed: int | None = None,
        options: dict[str, Any] | None = None,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        super().reset(seed=seed)
        f = self.fdm
        f.reset_to_initial_conditions(2)
        rng = self.np_random
        self.step_count = 0
        self.prev_action.fill(0.0)

        if self.task == "ils_approach":
            x0, z0 = self.approach_x, self.rwy_z
            alt0 = 65.0
            gamma_deg = -GLIDESLOPE_DEG
            flap_deg = float(self.cfg["approach_flap_deg"])
            self.target_alt_m = alt0
            self.target_hdg_rad = math.radians(90.0)
        else:
            x0, z0 = self.approach_x, self.rwy_z
            alt0 = 300.0
            gamma_deg = 0.0
            flap_deg = 0.0
            self.target_alt_m = alt0
            hdg_offset = float(rng.uniform(-25.0, 25.0)) if (self.task == "heading_hold" and self.perturb_reset) else 0.0
            self.target_hdg_rad = math.radians(90.0 + hdg_offset)

        d_phi = float(rng.uniform(-8.0, 8.0)) if self.perturb_reset else 0.0
        d_theta = float(rng.uniform(-3.0, 3.0)) if self.perturb_reset else 0.0
        d_spd = float(rng.uniform(-4.0, 4.0)) if self.perturb_reset else 0.0
        if self.aircraft_id in ("a320", "a320neo"):
            d_spd = max(0.0, d_spd)
        self.target_speed_mps = float(self.cfg["approach_mps"])

        lat, lon = xz_to_latlon(x0, z0)
        f["ic/lat-geod-deg"] = lat
        f["ic/long-gc-deg"] = lon
        f["ic/terrain-elevation-ft"] = self.ground_y * M_TO_FT
        f["ic/h-agl-ft"] = (self.cfg["rest_agl"] + alt0) * M_TO_FT
        f["ic/psi-true-deg"] = 90.0
        f["ic/theta-deg"] = 2.0 + d_theta
        f["ic/phi-deg"] = d_phi
        f["ic/vc-kts"] = (self.target_speed_mps + d_spd) / KTS_TO_MPS
        f["ic/gamma-deg"] = gamma_deg
        f.run_ic()

        f["propulsion/set-running"] = -1
        f["fcs/mixture-cmd-norm"] = 1.0
        f["fcs/flap-cmd-norm"] = flap_deg / 40.0
        f["fcs/flap-pos-deg"] = flap_deg
        f["fcs/flap-pos-norm"] = flap_deg / 40.0
        f["gear/gear-cmd-norm"] = 1.0 if self.task == "ils_approach" else 0.0 if self.cfg["retractable_gear"] else 1.0
        f["gear/gear-pos-norm"] = f["gear/gear-cmd-norm"]
        f["fcs/elevator-cmd-norm"] = 0.0
        f["fcs/aileron-cmd-norm"] = 0.0
        f["fcs/rudder-cmd-norm"] = 0.0
        f["fcs/steer-cmd-norm"] = 0.0
        f["fcs/left-brake-cmd-norm"] = 0.0
        f["fcs/right-brake-cmd-norm"] = 0.0
        f["fcs/center-brake-cmd-norm"] = 0.0
        f["fcs/pitch-trim-cmd-norm"] = 0.0
        f["fcs/roll-trim-cmd-norm"] = 0.0
        f["fcs/yaw-trim-cmd-norm"] = 0.0
        for i in range(self.cfg["num_engines"]):
            f[f"fcs/throttle-cmd-norm[{i}]"] = 0.5
        cw = self.crosswind_mps
        if self.crosswind_cycle:
            cw = self.crosswind_mps + self.crosswind_cycle[self._cw_idx % len(self.crosswind_cycle)]
            self._cw_idx += 1
        elif self.crosswind_range_mps > 0.0:
            cw += float(rng.uniform(-self.crosswind_range_mps, self.crosswind_range_mps))
        self.active_crosswind_mps = cw

        if self.weather is not None:
            sp = str(self.weather.get("surfacePreset", "PAVED")).upper()
            roll_mu, stat_mu, dyn_mu = surface_coeffs(sp, self.aircraft_id)
            for i in range(3):
                try:
                    f[f"gear/unit[{i}]/rolling_friction_coeff"] = roll_mu
                    f[f"gear/unit[{i}]/static_friction_coeff"] = stat_mu
                    f[f"gear/unit[{i}]/dynamic_friction_coeff"] = dyn_mu
                except Exception:
                    pass
            wn0, we0, wd0 = compute_wind_vector(self.weather, 0.0, alt0)
            self.active_crosswind_mps = wn0
        else:
            wn0, we0, wd0 = cw, 0.0, 0.0

        f["atmosphere/wind-north-fps"] = wn0 * M_TO_FT
        f["atmosphere/wind-east-fps"] = we0 * M_TO_FT
        f["atmosphere/wind-down-fps"] = wd0 * M_TO_FT

        try:
            f.do_trim(1)
        except Exception:
            for i in range(self.cfg["num_engines"]):
                f[f"fcs/throttle-cmd-norm[{i}]"] = 0.45

        # Re-apply wind AFTER do_trim() — JSBSim 1.3.3 clears wind-north-fps during trim
        f["atmosphere/wind-north-fps"] = wn0 * M_TO_FT
        f["atmosphere/wind-east-fps"] = we0 * M_TO_FT
        f["atmosphere/wind-down-fps"] = wd0 * M_TO_FT

        if self.slew_limited:
            init_t = float(clamp(f["fcs/throttle-cmd-norm[0]"], 0.0, 1.0))
            self.prev_action = np.array([0.0, 0.0, 0.0, 2.0 * init_t - 1.0], dtype=np.float32)

        obs = self._get_obs()
        x_init, _ = latlon_to_xz(f["position/lat-geod-deg"], f["position/long-gc-deg"])
        self.prev_dx = float(self.rwy_tdz_x - x_init)
        info = {"aircraft_id": self.aircraft_id, "task": self.task, "trimmed_thr": float(f["fcs/throttle-cmd-norm[0]"])}
        return obs, info

    def step(self, action: np.ndarray) -> tuple[np.ndarray, float, bool, bool, dict[str, Any]]:
        raw_act = np.nan_to_num(np.asarray(action, dtype=np.float32), nan=0.0, posinf=1.0, neginf=-1.0)
        raw_act = np.clip(raw_act, -1.0, 1.0)
        if self.slew_limited:
            delta = np.clip(raw_act - self.prev_action, -self._slew_vec, self._slew_vec)
            act = np.clip(self.prev_action + delta, -1.0, 1.0)
        else:
            act = raw_act
        pitch_cmd, roll_cmd, yaw_cmd = float(act[0]), float(act[1]), float(act[2])
        thr = float(0.5 * (act[3] + 1.0))

        f = self.fdm
        for i in range(self.cfg["num_engines"]):
            f[f"fcs/throttle-cmd-norm[{i}]"] = thr
        f["fcs/elevator-cmd-norm"] = -pitch_cmd
        f["fcs/aileron-cmd-norm"] = roll_cmd
        f["fcs/rudder-cmd-norm"] = -yaw_cmd
        if self.weather is not None:
            sim_t = self.step_count * (self.substeps / SIM_HZ)
            agl_cur = max(0.0, f["position/h-agl-ft"] * FT_TO_M - float(self.cfg["rest_agl"]))
            wn, we, wd = compute_wind_vector(self.weather, sim_t, agl_cur)
            f["atmosphere/wind-north-fps"] = wn * M_TO_FT
            f["atmosphere/wind-east-fps"] = we * M_TO_FT
            f["atmosphere/wind-down-fps"] = wd * M_TO_FT
        else:
            f["atmosphere/wind-north-fps"] = self.active_crosswind_mps * M_TO_FT
            f["atmosphere/wind-east-fps"] = 0.0

        for _ in range(self.substeps):
            f.run()

        self.step_count += 1
        x, z = latlon_to_xz(f["position/lat-geod-deg"], f["position/long-gc-deg"])
        agl_m = max(0.0, f["position/h-agl-ft"] * FT_TO_M - float(self.cfg["rest_agl"]))
        speed_mps = max(0.0, f["velocities/vc-kts"] * KTS_TO_MPS)
        theta_deg = f["attitude/theta-deg"]
        phi_deg = f["attitude/phi-deg"]
        aoa_deg = f["aero/alpha-deg"]
        hdg_err = abs(_wrap_angle_rad(self.target_hdg_rad - f["attitude/psi-rad"]))
        loc_deg, gs_deg = self._compute_ils_errors_deg(x, z, agl_m)

        # Control smoothness (jerk) & effort penalties eliminate bang-bang oscillation
        jerk = float(np.mean(np.square(act - self.prev_action)))
        effort = float(np.mean(np.square(act)))
        self.prev_action = act

        if self.task == "ils_approach":
            # Corridor-gated ILS tracking + forward progress-to-TDZ (kills 360-deg loitering),
            # asymmetric below-GS guard (prevents short touchdowns over grass),
            # class-specific flare taper, and pitch-limit envelope.
            gs_eff = abs(gs_deg) * (1.4 if (gs_deg < 0.0 and agl_m > 12.0) else 1.0)
            gs_r = math.exp(-0.55 * gs_eff)
            loc_r = math.exp(-0.45 * abs(loc_deg))
            hdg_r = math.exp(-4.0 * hdg_err)
            spd_r = math.exp(-0.18 * abs(speed_mps - self.target_speed_mps))
            phi_r = math.exp(-0.08 * abs(phi_deg))
            corridor = math.sqrt(gs_r * loc_r)
            fwd_gate = 1.0 if hdg_err < math.radians(45.0) else 0.0

            flare_h = 13.0 if self.aircraft_id in ("a320", "a320neo") else 10.0
            if agl_m < flare_h:
                vs_fpm = -f["velocities/v-down-fps"] * 60.0
                nom_sink_fpm = self.target_speed_mps * math.sin(math.radians(GLIDESLOPE_DEG)) * 196.85
                vs_target_fpm = 110.0 + (agl_m / flare_h) * (nom_sink_fpm - 110.0)
                flare_r = math.exp(-abs(vs_fpm + vs_target_fpm) / 180.0)
                gs_weight = 0.12
                flare_weight = 0.40 * (1.0 - agl_m / flare_h)
                track_r = fwd_gate * (
                    gs_weight * gs_r
                    + 0.30 * loc_r
                    + (0.08 * hdg_r + 0.22 * spd_r + 0.08 * phi_r) * corridor
                    + flare_weight * flare_r * loc_r
                )
                prog_gate = 1.0
            else:
                # Gate loc/progress rewards by glideslope tracking so level high flight cannot score highly
                track_r = fwd_gate * (
                    0.42 * gs_r
                    + 0.26 * loc_r * (0.25 + 0.75 * gs_r)
                    + (0.08 * hdg_r + 0.18 * spd_r + 0.08 * phi_r) * corridor
                )
                prog_gate = 0.2 + 0.8 * gs_r

            dx_raw = float(self.rwy_tdz_x - x)
            nom_step_m = self.target_speed_mps * (self.substeps / SIM_HZ)
            prog_r = 0.25 * prog_gate * clamp((self.prev_dx - dx_raw) / max(nom_step_m, 0.1), -1.5, 1.5) if dx_raw > 0.0 else 0.0
            self.prev_dx = dx_raw

            theta_lim = 9.0 if self.aircraft_id in ("a320", "a320neo") else 12.0
            pitch_pen = 0.20 * max(0.0, theta_deg - theta_lim)
            jerk_w = 0.18 if self.slew_limited else 0.45
            reward = track_r + prog_r - jerk_w * jerk - 0.04 * effort - pitch_pen
        elif self.task == "heading_hold":
            reward = (
                1.0
                - 1.2 * hdg_err
                - 0.008 * abs(agl_m - self.target_alt_m)
                - 0.025 * abs(speed_mps - self.target_speed_mps)
                - 0.20 * jerk
            )
        else:  # attitude_hold
            reward = (
                1.0
                - 0.05 * abs(phi_deg)
                - 0.04 * abs(theta_deg - 2.0)
                - 0.008 * abs(agl_m - self.target_alt_m)
                - 0.02 * abs(speed_mps - self.target_speed_mps)
                - 0.20 * jerk
            )

        # Safety / terminal checks (includes loiter/overshoot abort for ils_approach)
        overshoot_x = min(self.rwy_half_len, self.rwy_tdz_x + 1000.0)
        missed_or_loiter = (
            self.task == "ils_approach"
            and (hdg_err > math.radians(55.0) or x > overshoot_x)
        )
        unsafe = (
            abs(phi_deg) > 65.0
            or abs(theta_deg) > 40.0
            or abs(aoa_deg) > 22.0
            or speed_mps < 0.55 * float(self.cfg["stall_mps"])
            or not all(math.isfinite(v) for v in (agl_m, speed_mps, phi_deg, theta_deg, aoa_deg, x, z))
            or missed_or_loiter
            or (agl_m < 5.0 and self.task != "ils_approach")
        )
        landed = self.task == "ils_approach" and not unsafe and (self._on_ground() or agl_m <= 0.30)
        terminated = bool(unsafe or landed)
        cl_err_m = float(z - self.rwy_z)
        on_rwy = bool(abs(cl_err_m) < self.rwy_half_w and -self.rwy_half_len <= x <= self.rwy_half_len)
        vs_fpm_abs = float(abs(-f["velocities/v-down-fps"] * 60.0))
        if unsafe:
            reward -= 150.0
        elif landed:
            if on_rwy:
                cl_factor = max(0.0, 1.0 - abs(cl_err_m) / self.rwy_half_w)
                flare_bonus = 250.0 * math.exp(-vs_fpm_abs / 220.0)
                tdz_bonus = 60.0 * math.exp(-abs(x - self.rwy_tdz_x) / 250.0)
                hard_pen = 0.12 * max(0.0, vs_fpm_abs - 350.0)
                reward += 100.0 + flare_bonus + 100.0 * cl_factor + tdz_bonus - hard_pen
            else:
                short_m = max(0.0, -self.rwy_half_len - x)
                reward -= 60.0 + min(120.0, 1.5 * short_m)

        truncated = self.step_count >= self.max_steps
        obs = self._get_obs()
        info = {
            "x": round(float(x), 5),
            "z": round(float(z), 5),
            "agl_m": round(float(agl_m), 5),
            "speed_mps": round(float(speed_mps), 5),
            "phi_deg": round(float(phi_deg), 5),
            "theta_deg": round(float(theta_deg), 5),
            "gs_deg": round(float(gs_deg), 5),
            "loc_deg": round(float(loc_deg), 5),
            "cl_err_m": round(cl_err_m, 4),
            "td_fpm": round(vs_fpm_abs, 2) if landed else 0.0,
            "on_rwy": on_rwy if landed else False,
            "unsafe": unsafe,
            "landed": landed,
        }
        # Cast reward via float32 to match SB3 buffers and ignore JSBSim ~1e-13 residual trim ULP drift
        return obs, float(np.float32(reward)), terminated, truncated, info

    def close(self) -> None:
        self.fdm = None
