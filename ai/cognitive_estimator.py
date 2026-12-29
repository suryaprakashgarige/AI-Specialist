"""Real-time Cognitive Workload & Flight-Envelope Risk Estimator for SYNC-PILOT.

Produces a normalized score W(t) in [0, 1] from observable control and flight-state
signals (zero bio-sensor hardware required; pluggable optional `head_rate_dps` for VR):
  - effort_score: rolling control reversal rate, RMS deflection, and stick jerk
  - risk_score:   stall margin/AoA, bank/pitch excess, ILS deviation, ground-sink TTI
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass
from typing import Any

from shared.protocol import AIRCRAFT_SPECS, FT_TO_M, clamp


@dataclass
class WorkloadEstimate:
    workload: float = 0.0
    raw_workload: float = 0.0
    risk: float = 0.0
    effort: float = 0.0
    stall_risk: float = 0.0
    attitude_risk: float = 0.0
    ils_risk: float = 0.0
    tti_risk: float = 0.0
    extreme_upset: bool = False
    reason: str = ""


def _ramp(val: float, lo: float, hi: float) -> float:
    if hi <= lo:
        return 1.0 if val >= hi else 0.0
    return clamp((val - lo) / (hi - lo), 0.0, 1.0)


class CognitiveEstimator:
    """Tracks sliding-window human control effort and envelope hazard at ~20 Hz."""

    def __init__(self, window_sec: float = 3.0, rate_hz: float = 20.0) -> None:
        self.window_sec = max(0.5, float(window_sec))
        self.rate_hz = max(1.0, float(rate_hz))
        self._maxlen = max(4, int(round(self.window_sec * self.rate_hz)))
        self._hist: deque[tuple[float, float, float]] = deque(maxlen=self._maxlen)
        self._prev_u: tuple[float, float, float] | None = None
        self._smoothed_w = 0.0

    def reset(self) -> None:
        self._hist.clear()
        self._prev_u = None
        self._smoothed_w = 0.0

    def update(
        self,
        state: dict[str, Any],
        human_ctrl: dict[str, Any],
        dt: float = 0.05,
        head_rate_dps: float = 0.0,
    ) -> WorkloadEstimate:
        dt = max(1e-3, float(dt))
        aid = str(state.get("aircraftId", "da40"))
        cfg = AIRCRAFT_SPECS.get(aid, AIRCRAFT_SPECS["da40"])
        on_ground = bool(state.get("onGround", True))

        # --- 1. Control Effort / Entropy proxy ---
        p_in = clamp(float(human_ctrl.get("pitchCmd", human_ctrl.get("pitch", 0.0))), -1.0, 1.0)
        r_in = clamp(float(human_ctrl.get("rollCmd", human_ctrl.get("roll", 0.0))), -1.0, 1.0)
        y_in = clamp(float(human_ctrl.get("yawCmd", human_ctrl.get("yaw", 0.0))), -1.0, 1.0)
        u = (p_in, r_in, y_in)
        self._hist.append(u)

        reversals = 0
        sq_sum = 0.0
        jerk_sum = 0.0
        n = len(self._hist)
        prev_sign = [0, 0, 0]
        prev_sample = None
        for sample in self._hist:
            for ax in range(3):
                v = sample[ax]
                sq_sum += v * v
                if abs(v) > 0.08:
                    s = 1 if v > 0.0 else -1
                    if prev_sign[ax] != 0 and s != prev_sign[ax]:
                        reversals += 1
                    prev_sign[ax] = s
            if prev_sample is not None:
                jerk_sum += (
                    abs(sample[0] - prev_sample[0])
                    + abs(sample[1] - prev_sample[1])
                    + abs(sample[2] - prev_sample[2])
                ) / 3.0
            prev_sample = sample

        eff_dur = max(dt, (n / self.rate_hz))
        rev_rate = reversals / eff_dur
        rms = math.sqrt(sq_sum / max(1, n * 3))
        mean_jerk = jerk_sum / max(1, n - 1) if n > 1 else 0.0
        vr_head = _ramp(abs(float(head_rate_dps)), 30.0, 140.0)

        effort = clamp(
            0.38 * _ramp(rev_rate, 0.2, 2.5)
            + 0.30 * _ramp(rms, 0.08, 0.55)
            + 0.24 * _ramp(mean_jerk, 0.02, 0.18)
            + 0.08 * vr_head,
            0.0,
            1.0,
        )
        self._prev_u = u

        # --- 2. Flight-Envelope & Time-to-Impact Risk ---
        if on_ground:
            stall_risk = 0.0
            att_risk = 0.0
            ils_risk = 0.0
            tti_risk = 0.0
            extreme = False
            reason = ""
        else:
            aoa_deg = float(state.get("aoaDeg", 0.0))
            stall_margin = float(state.get("stallMargin", 1.0))
            speed_mps = max(0.0, float(state.get("speedMps", 0.0)))
            roll_deg = abs(float(state.get("rollDeg", 0.0)))
            pitch_deg = math.degrees(float(state.get("pitchRad", 0.0)))
            agl_m = max(0.0, float(state.get("aglM", 0.0)))
            vs_fpm = float(state.get("verticalSpeedFpm", 0.0))
            gs_deg = abs(float(state.get("ilsGsErrDeg", 0.0)))
            loc_deg = abs(float(state.get("ilsLocErrDeg", 0.0)))

            sm_risk = _ramp(0.38 - stall_margin, 0.0, 0.32)
            aoa_risk = _ramp(aoa_deg, 10.5, 15.5)
            spd_risk = _ramp(1.12 * float(cfg["stall_mps"]) - speed_mps, 0.0, 8.0)
            stall_risk = max(sm_risk, aoa_risk, spd_risk)

            bank_risk = _ramp(roll_deg, 25.0, 55.0)
            pitch_hi = 11.5 if aid in ("a320", "a320neo") else 16.0
            pitch_risk = max(_ramp(pitch_deg, pitch_hi, pitch_hi + 10.0), _ramp(-pitch_deg, 12.0, 28.0))
            att_risk = max(bank_risk, pitch_risk)

            # Only score ILS error when on a plausible forward approach cone
            if agl_m > 3.0 and loc_deg < 60.0:
                ils_risk = max(_ramp(gs_deg, 1.2, 4.5), _ramp(loc_deg, 2.0, 10.0))
            else:
                ils_risk = 0.0

            sink_mps = max(0.0, -vs_fpm * (FT_TO_M / 60.0))
            if agl_m < 140.0 and sink_mps > 2.2:
                tti_s = agl_m / sink_mps
                tti_risk = _ramp(10.0 - tti_s, 0.0, 7.2)
            else:
                tti_s = 999.0
                tti_risk = 0.0

            extreme = (
                stall_margin < 0.14
                or aoa_deg >= 14.5
                or roll_deg >= 52.0
                or abs(pitch_deg) >= 30.0
                or (agl_m < 90.0 and sink_mps > 4.5 and tti_s < 2.8)
            )
            reason = ""
            if extreme:
                if stall_margin < 0.14 or aoa_deg >= 14.5:
                    reason = "stall_upset"
                elif roll_deg >= 52.0:
                    reason = "excess_bank"
                elif abs(pitch_deg) >= 30.0:
                    reason = "excess_pitch"
                else:
                    reason = "sink_tti"

        hazards = sorted((stall_risk, att_risk, ils_risk, tti_risk), reverse=True)
        # Compounding multi-hazard risk (never collapses to hazards[0])
        risk = clamp(hazards[0] + 0.25 * hazards[1], 0.0, 1.0)
        raw_w = clamp(0.65 * risk + 0.35 * effort, 0.0, 1.0)

        # Asymmetric EMA: rises fast for safety, decays smoothly to prevent flicker
        tau = 0.25 if raw_w > self._smoothed_w else 1.2
        blend = 1.0 - math.exp(-dt / tau)
        self._smoothed_w = clamp(self._smoothed_w + (raw_w - self._smoothed_w) * blend, 0.0, 1.0)

        if not reason:
            top = max(
                (("stall", stall_risk), ("attitude", att_risk), ("ils_drift", ils_risk), ("sink", tti_risk), ("effort", effort)),
                key=lambda kv: kv[1],
            )
            reason = top[0] if top[1] > 0.20 else "nominal"

        return WorkloadEstimate(
            workload=round(self._smoothed_w, 4),
            raw_workload=round(raw_w, 4),
            risk=round(risk, 4),
            effort=round(effort, 4),
            stall_risk=round(stall_risk, 4),
            attitude_risk=round(att_risk, 4),
            ils_risk=round(ils_risk, 4),
            tti_risk=round(tti_risk, 4),
            extreme_upset=extreme,
            reason=reason,
        )
