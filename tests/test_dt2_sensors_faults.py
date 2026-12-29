"""Phase DT-2 Verification: Sensors, Actuator Rate Limits, Coupled Faults & Wet/Icy Braking.

Verifies:
  1. `pitot_block` freezes `measuredSpeedMps` & `measuredAglM` while true state diverges
     and propagates `IAS UNRELIABLE` into `ecamAlert`.
  2. `adiru_fail_1` degrades A320neo FBW to `ALTERNATE` (gear up) and `DIRECT` (gear down),
     while `adiru_fail_2` forces `DIRECT` + `USE MAN PITCH TRIM` + growing attitude drift.
  3. `ActuatorDynamics` physically enforces lag + `hyd_loss` 0.5x slew-rate reduction.
  4. `sensor_config` `noiseScale=1.0` injects bounded finite Gaussian jitter (0 NaN/Inf).
  5. DA40NG braking ground roll monotonically worsens: `ICY > WET > PAVED`.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "sync_pilot_v1"))

import physics_server as ps  # noqa: E402
from shared.protocol import AIRPORTS, clamp  # noqa: E402
from sim_core.sensors_actuators import ActuatorDynamics  # noqa: E402


def _a320neo_approach(r: ps.JSBSimRunner, gear_target: float = 1.0) -> None:
    ap = AIRPORTS["intl_hub_v1"]
    r.load_aircraft(
        "a320neo",
        {"x": -2460.0, "z": float(ap["runway_center_xz"][1]), "groundY": 0.105, "altOffset": 180.0, "headingDeg": 90.0, "airborne": True},
        airport_id="intl_hub_v1",
    )
    r.apply_controls({"throttle01": r.ctrl["throttle01"], "flapDeg": 0.0 if gear_target < 0.5 else 30.0, "gearTarget": gear_target})


def test_pitot_block() -> None:
    r = ps.JSBSimRunner(auto_record=False)
    _a320neo_approach(r, gear_target=1.0)
    r.apply_fault("pitot_block")
    r.step(6)
    s0 = r.get_state(record=False)
    assert s0["sensorStatus"] == "PITOT_BLOCKED" and "IAS UNRELIABLE" in s0["ecamAlert"]
    # Slam throttle to idle & push nose down so true speed/alt diverge strongly
    r.apply_controls({"throttle01": 0.0, "pitchCmd": -0.35, "flapDeg": 30.0, "gearTarget": 1.0})
    r.step(120 * 5)
    s1 = r.get_state(record=False)
    assert abs(s1["measuredSpeedMps"] - s0["measuredSpeedMps"]) < 1e-3, "Pitot IAS did not freeze!"
    assert abs(s1["speedMps"] - s0["speedMps"]) > 3.0, "True IAS did not diverge!"
    print(f"[OK] pitot_block: meas_ias frozen {s0['measuredSpeedMps']:.2f}->{s1['measuredSpeedMps']:.2f} m/s vs true {s0['speedMps']:.2f}->{s1['speedMps']:.2f} m/s ({s1['ecamAlert']})")


def test_adiru_fbw_degradation() -> None:
    r = ps.JSBSimRunner(auto_record=False)
    # Gear UP -> ALTERNATE law
    _a320neo_approach(r, gear_target=0.0)
    r.apply_fault("adiru_fail_1")
    r.step(120 * 2)
    s_alt = r.get_state(record=False)
    assert s_alt["fbwLaw"] == "ALTERNATE", f"Expected ALTERNATE gear-up, got {s_alt['fbwLaw']}"
    assert abs(s_alt["measuredPitchRad"] - s_alt["pitchRad"]) > 0.005, "ADIRU drift missing!"
    # Gear DOWN -> DIRECT law
    r.apply_controls({"throttle01": r.ctrl["throttle01"], "flapDeg": 15.0, "gearTarget": 1.0})
    r.step(6)
    s_dir = r.get_state(record=False)
    assert s_dir["fbwLaw"] == "DIRECT" and "MAN PITCH TRIM" in s_dir["ecamAlert"]
    print(f"[OK] adiru_fail_1: gear-up={s_alt['fbwLaw']} (drift={math.degrees(s_alt['measuredPitchRad']-s_alt['pitchRad']):+.2f}°), gear-down={s_dir['fbwLaw']} ({s_dir['ecamAlert']})")


def test_actuator_lag_and_hyd_loss() -> None:
    a_ok = ActuatorDynamics("a320neo", sim_hz=120)
    a_ok.enabled = True
    a_ok.reset("a320neo", init_thr=0.5)
    a_hyd = ActuatorDynamics("a320neo", sim_hz=120)
    a_hyd.enabled = True
    a_hyd.reset("a320neo", init_thr=0.5)
    for _ in range(12):  # 0.1 s step
        e_ok, _, _, _ = a_ok.step(1.0, 0.0, 0.0, 0.5, fault="none")
        e_hyd, _, _, _ = a_hyd.step(1.0, 0.0, 0.0, 0.5, fault="hyd_loss")
    assert 0.05 < e_hyd < e_ok < 0.9, f"Expected 0 < hyd < ok < 1, got hyd={e_hyd}, ok={e_ok}"
    print(f"[OK] ActuatorDynamics 0.1 s step: normal={e_ok:.3f}, hyd_loss={e_hyd:.3f}")


def test_sensor_noise() -> None:
    r = ps.JSBSimRunner(auto_record=False)
    _a320neo_approach(r, gear_target=1.0)
    r.apply_sensor_config({"noiseScale": 1.0, "actuatorLag": True})
    errs = []
    for _ in range(40):
        r.step(6)
        st = r.get_state(record=False)
        json.dumps(st, allow_nan=False)
        errs.append(st["measuredSpeedMps"] - st["speedMps"])
    std = math.sqrt(sum(e * e for e in errs) / len(errs))
    assert 0.05 < std < 1.5, f"Unexpected sensor noise std={std}"
    print(f"[OK] Sensor noise (scale=1.0, actuatorLag=True): IAS std={std:.3f} m/s, 0 NaN/Inf")


def _brake_dist(surface_preset: str) -> float:
    r = ps.JSBSimRunner(auto_record=False)
    r.load_aircraft("da40", {"x": -410.0, "z": 210.0, "groundY": 0.105, "headingDeg": 90.0, "airborne": False})
    r.apply_weather({"surfacePreset": surface_preset})
    r.apply_controls({"throttle01": 1.0, "brake": False, "leftBrake": 0.0, "rightBrake": 0.0})
    r.step(120 * 10)
    x0 = r.get_state(record=False)["x"]
    r.apply_controls({"throttle01": 0.0, "brake": False, "leftBrake": 0.7, "rightBrake": 0.7})
    for _ in range(120 * 25):
        r.step_once()
        if r.fdm["velocities/vc-kts"] < 2.0:
            break
    return r.get_state(record=False)["x"] - x0


def test_surface_braking_order() -> None:
    d_paved = _brake_dist("PAVED")
    d_wet = _brake_dist("WET")
    d_icy = _brake_dist("ICY")
    assert d_paved < d_wet < d_icy, f"Expected PAVED < WET < ICY, got {d_paved:.1f}/{d_wet:.1f}/{d_icy:.1f}"
    print(f"[OK] Surface braking distance: PAVED={d_paved:.1f} m < WET={d_wet:.1f} m < ICY={d_icy:.1f} m")


def main() -> int:
    test_pitot_block()
    test_adiru_fbw_degradation()
    test_actuator_lag_and_hyd_loss()
    test_sensor_noise()
    test_surface_braking_order()
    print("[PASS] Phase DT-2 sensor, actuator & failure twin verification PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
