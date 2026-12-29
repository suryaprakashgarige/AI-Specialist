"""Aircraft digital twin: detect, identify and date a fault by comparing a flight with its model.

The "asset" is a simulated aircraft with a hidden fault and noisy sensors. The twin sees only
the pilot inputs and the sensor readings, as it would with a real aircraft.

    python twin/digital_twin.py --fault engine_fail_1 --onset 20
    python twin/digital_twin.py --thrust-health 0.6 --onset 15
"""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "sync_pilot_v1")]

import numpy as np
import physics_server as ps

DT = 0.05
CHANNELS = ("speed m/s", "pitch deg", "roll deg", "vertical speed fpm", "AGL m")
SIGMA = np.array([0.5, 0.2, 0.3, 40.0, 1.0])  # assumed sensor noise, one standard deviation
FAULTS = ("engine_fail_1", "engine_fail_2", "pitot_block", "adiru_fail_1", "adiru_fail_2")


@dataclass(frozen=True)
class Hypothesis:
    fault: str = "none"
    onset_s: float = 0.0
    thrust_health: float = 1.0  # 1.0 = healthy; 0.6 = engines respond to 60 % of the throttle

    def __str__(self) -> str:
        if self.thrust_health < 1.0:
            return f"thrust degraded to {self.thrust_health:.0%} from t={self.onset_s:.1f} s"
        return "healthy" if self.fault == "none" else f"{self.fault} from t={self.onset_s:.1f} s"


def pilot_inputs(seconds: float) -> list[dict]:
    """A repeatable manoeuvring flight. Excitation is what makes faults visible."""
    out = []
    for i in range(int(seconds / DT)):
        t = i * DT
        out.append({"throttle01": 0.65, "pitchCmd": 0.08 * math.sin(0.5 * t),
                    "rollCmd": 0.06 * math.sin(0.3 * t), "flapDeg": 0.0, "gearTarget": 0.0})
    return out


def simulate(inputs: list[dict], h: Hypothesis, aircraft: str = "a320neo") -> np.ndarray:
    r = ps.JSBSimRunner(auto_record=False)
    r.load_aircraft(aircraft, {"x": 0, "z": 0, "groundY": 0.105, "headingDeg": 90, "airborne": True,
                               "altOffset": 800, "speedMps": 110.0, "turbSeed": 1})
    rows, injected = [], False
    for i, c in enumerate(inputs):
        faulty = i * DT >= h.onset_s
        if faulty and not injected and h.fault != "none":
            r.apply_fault(h.fault)
            injected = True
        r.apply_controls({**c, "throttle01": c["throttle01"] * (h.thrust_health if faulty else 1.0)})
        r.step(int(ps.SIM_HZ * DT))
        s = r.get_state(record=False)
        rows.append([s["measuredSpeedMps"], math.degrees(s["measuredPitchRad"]), s["measuredRollDeg"],
                     s["verticalSpeedFpm"], s["measuredAglM"]])
    return np.array(rows)


def detect(measured: np.ndarray, expected: np.ndarray, threshold: float = 2.0, window_s: float = 1.0):
    """First time the RMS residual of any channel, over a sliding window, exceeds threshold sigmas."""
    n = int(window_s / DT)
    z2 = ((measured - expected) / SIGMA) ** 2
    for end in range(n, len(z2) + 1):
        rms = np.sqrt(z2[end - n:end].mean(axis=0))
        if rms.max() > threshold:
            return end * DT, CHANNELS[int(rms.argmax())]
    return None


def diagnose(inputs, measured, alarm_s: float, aircraft: str = "a320neo") -> list[tuple[float, Hypothesis]]:
    """Rank fault hypotheses by how well each re-simulation explains the readings (1.0 = noise only)."""
    end = min(len(inputs), int((alarm_s + 10.0) / DT))  # only data available 10 s after the alarm

    def score(h: Hypothesis) -> float:
        z = (measured[:end] - simulate(inputs[:end], h, aircraft)) / SIGMA
        return float(np.sqrt(np.mean(z ** 2)))

    candidates = [{"fault": f} for f in FAULTS] + [{"thrust_health": x} for x in (0.4, 0.5, 0.6, 0.7, 0.8, 0.9)]
    coarse = []
    for kw in candidates:
        onsets = np.arange(max(0.0, alarm_s - 8.0), alarm_s + 0.01, 1.0)
        coarse.append(min(((score(h), h) for h in (Hypothesis(onset_s=float(t), **kw) for t in onsets)),
                          key=lambda p: p[0]))
    return sorted(coarse, key=lambda p: p[0])


def run(truth: Hypothesis, seconds: float = 45.0, seed: int = 0, aircraft: str = "a320neo"):
    inputs = pilot_inputs(seconds)
    rng = np.random.default_rng(seed)
    measured = simulate(inputs, truth, aircraft)
    measured = measured + rng.normal(0.0, SIGMA, measured.shape)
    alarm = detect(measured, simulate(inputs, Hypothesis(), aircraft))
    if alarm is None:
        return None, []
    return alarm, diagnose(inputs, measured, alarm[0], aircraft)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fault", choices=("none", *FAULTS), default="none")
    ap.add_argument("--thrust-health", type=float, default=1.0)
    ap.add_argument("--onset", type=float, default=20.0)
    a = ap.parse_args()
    truth = Hypothesis(a.fault, a.onset, a.thrust_health)
    alarm, ranked = run(truth)
    print(f"Hidden truth : {truth}")
    if alarm is None:
        print("Twin         : no alarm")
    else:
        print(f"Alarm        : t={alarm[0]:.1f} s on {alarm[1]}")
        for score, h in ranked[:3]:
            print(f"  {score:6.2f}  {h}")
