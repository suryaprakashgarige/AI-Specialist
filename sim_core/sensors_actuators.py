"""Realistic Actuator Dynamics & Avionics Sensor Suite for SYNC-PILOT Digital Twin.

Separates TRUE physical aircraft state (for 3D rendering, physics & QTG) from
MEASURED sensor state (pitot-static, IMU, AoA vane, ILS receiver) so fault injection
(`pitot_block`, `adiru_fail_1/2`, `hyd_loss`) and domain randomization (`noise_scale`)
propagate physically into PFD/ECAM alerts, FBW laws, and AI observations.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any

from shared.protocol import clamp


@dataclass
class ActuatorParams:
    tau_s: float        # First-order lag time constant (s)
    rate_limit: float   # Max normalized deflection per second (1/s)


DEFAULT_ACTUATORS: dict[str, ActuatorParams] = {
    "da40": ActuatorParams(tau_s=0.025, rate_limit=6.0),
    "a320": ActuatorParams(tau_s=0.055, rate_limit=2.5),
    "a320neo": ActuatorParams(tau_s=0.050, rate_limit=2.5),
    "f16": ActuatorParams(tau_s=0.018, rate_limit=8.0),
}


class ActuatorDynamics:
    """Rate-limited first-order servo/linkage model applied before JSBSim surfaces."""

    def __init__(self, aircraft_id: str = "da40", sim_hz: int = 120) -> None:
        self.aircraft_id = aircraft_id
        self.dt = 1.0 / max(1, int(sim_hz))
        self.enabled = True  # Physical servo lag, hydraulic rate limits & engine spool lag ON by default
        self.elev = 0.0
        self.ail = 0.0
        self.rud = 0.0
        self.thr = 0.0

    def reset(self, aircraft_id: str | None = None, init_thr: float = 0.0) -> None:
        if aircraft_id is not None:
            self.aircraft_id = aircraft_id
        self.elev = 0.0
        self.ail = 0.0
        self.rud = 0.0
        self.thr = clamp(float(init_thr), 0.0, 1.0)

    def _step_axis(self, cur: float, target: float, tau_s: float, rate_lim: float) -> float:
        alpha = self.dt / max(tau_s, self.dt)
        want = cur + alpha * (target - cur)
        max_step = rate_lim * self.dt
        return clamp(cur + clamp(want - cur, -max_step, max_step), -1.0, 1.0)

    def step(
        self,
        elev_cmd: float,
        ail_cmd: float,
        rud_cmd: float,
        thr_cmd: float,
        fault: str = "none",
    ) -> tuple[float, float, float, float]:
        if not self.enabled:
            self.elev = clamp(elev_cmd, -1.0, 1.0)
            self.ail = clamp(ail_cmd, -1.0, 1.0)
            self.rud = clamp(rud_cmd, -1.0, 1.0)
            self.thr = clamp(thr_cmd, 0.0, 1.0)
            return self.elev, self.ail, self.rud, self.thr

        p = DEFAULT_ACTUATORS.get(self.aircraft_id, DEFAULT_ACTUATORS["da40"])
        hyd_scale = 0.5 if fault == "hyd_loss" else (0.25 if fault == "dual_hyd_loss" else 1.0)
        tau = p.tau_s / max(0.25, hyd_scale)
        rate = p.rate_limit * hyd_scale
        self.elev = self._step_axis(self.elev, clamp(elev_cmd, -1.0, 1.0), tau, rate)
        self.ail = self._step_axis(self.ail, clamp(ail_cmd, -1.0, 1.0), tau, rate)
        self.rud = self._step_axis(self.rud, clamp(rud_cmd, -1.0, 1.0), tau, rate)
        # Turbofan/piston throttle spool lag
        thr_tau = 0.85 if self.aircraft_id in ("a320", "a320neo") else 0.25
        thr_rate = 0.65 if self.aircraft_id in ("a320", "a320neo") else 1.5
        self.thr = clamp(self._step_axis(self.thr, clamp(thr_cmd, 0.0, 1.0), thr_tau, thr_rate), 0.0, 1.0)
        return self.elev, self.ail, self.rud, self.thr


class SensorSuite:
    """Simulated pitot-static, IMU, AoA vane & ILS measurements with fault injection."""

    def __init__(self, seed: int = 42) -> None:
        self.noise_scale = 0.0
        self._rng = random.Random(seed)
        self._pitot_frozen_mps: float | None = None
        self._pitot_frozen_alt_m: float | None = None
        self._adiru_pitch_drift = 0.0
        self._adiru_roll_drift = 0.0

    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self._rng.seed(seed)
        self._pitot_frozen_mps = None
        self._pitot_frozen_alt_m = None
        self._adiru_pitch_drift = 0.0
        self._adiru_roll_drift = 0.0

    def _gauss(self, sigma: float) -> float:
        return self._rng.gauss(0.0, sigma * self.noise_scale) if self.noise_scale > 0.0 else 0.0

    def step_faults(self, fault: str, dt: float) -> None:
        """Advance time-dependent fault drifts deterministically on physics sim_time."""
        if fault in ("adiru_fail_1", "adiru_fail_2"):
            rate = 0.008 if fault == "adiru_fail_1" else 0.025
            self._adiru_pitch_drift = clamp(self._adiru_pitch_drift + rate * dt, -0.25, 0.25)
            self._adiru_roll_drift = clamp(self._adiru_roll_drift + (rate * 40.0) * dt, -15.0, 15.0)
        else:
            self._adiru_pitch_drift = 0.0
            self._adiru_roll_drift = 0.0
        if fault != "pitot_block":
            self._pitot_frozen_mps = None
            self._pitot_frozen_alt_m = None

    def measure(self, state: dict[str, Any], fault: str) -> dict[str, Any]:
        true_spd = float(state.get("speedMps", 0.0))
        true_agl = float(state.get("aglM", 0.0))
        true_pitch = float(state.get("pitchRad", 0.0))
        true_roll_deg = float(state.get("rollDeg", 0.0))
        true_aoa = float(state.get("aoaDeg", 0.0))
        true_gs = float(state.get("ilsGsErrDeg", 0.0))
        true_loc = float(state.get("ilsLocErrDeg", 0.0))

        status = "NOMINAL"
        alert = ""

        # Pitot blockage freezes indicated airspeed & static pressure alt
        if fault == "pitot_block":
            if self._pitot_frozen_mps is None:
                self._pitot_frozen_mps = true_spd
                self._pitot_frozen_alt_m = true_agl
            meas_spd = max(0.0, self._pitot_frozen_mps + self._gauss(0.15))
            meas_agl = max(0.0, self._pitot_frozen_alt_m + self._gauss(0.3))
            status = "PITOT_BLOCKED"
            alert = "IAS UNRELIABLE"
        else:
            meas_spd = max(0.0, true_spd + self._gauss(0.25))
            meas_agl = max(0.0, true_agl + self._gauss(0.45))

        if fault in ("adiru_fail_1", "adiru_fail_2"):
            status = "ADIRU_DEGRADED" if fault == "adiru_fail_1" else "ADIRU_DUAL_FAIL"
            alert = "NAV ADR DISAGREE" if fault == "adiru_fail_1" else "USE MAN PITCH TRIM"

        return {
            "measuredSpeedMps": round(meas_spd, 4),
            "measuredAglM": round(meas_agl, 4),
            "measuredPitchRad": round(true_pitch + self._adiru_pitch_drift + self._gauss(0.003), 6),
            "measuredRollDeg": round(true_roll_deg + self._adiru_roll_drift + self._gauss(0.12), 4),
            "measuredAoaDeg": round(true_aoa + self._gauss(0.10), 4),
            "measuredIlsGsErrDeg": round(true_gs + self._gauss(0.03), 4),
            "measuredIlsLocErrDeg": round(true_loc + self._gauss(0.03), 4),
            "sensorStatus": status,
            "sensorAlert": alert,
        }
