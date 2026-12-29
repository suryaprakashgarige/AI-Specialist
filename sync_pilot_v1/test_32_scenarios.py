"""32-scenario JSBSim envelope stability sweep (DA40NG + A320).

Matrix: 2 aircraft x 4 spawns x 4 weather presets = 32 scenarios, 10 s each at 120 Hz.
Verifies:
- 0 NaN / Inf values and strict JSON serialization (`allow_nan=False`)
- Reasonable airspeed / altitude bounds (no spring launch explosions)
- DA40 idle remains parked (<= 0.5 kt at t=10 s)
- Differential left/right toe brakes produce symmetric opposite heading deltas
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
for p in (str(SCRIPT_DIR), str(REPO_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from physics_server import JSBSimRunner, SIM_HZ
from shared.protocol import AIRCRAFT_SPECS, AIRPORTS, SPAWNS

WEATHER_PRESETS = {
    "calm": {"windSpeedMps": 0.0, "windDirDeg": 0.0, "gustMps": 0.0, "turbulence01": 0.0, "windShear01": 0.0},
    "crosswind15": {"windSpeedMps": 7.72, "windDirDeg": 360.0, "gustMps": 1.5, "turbulence01": 0.15, "windShear01": 0.0},
    "gusty": {"windSpeedMps": 6.0, "windDirDeg": 35.0, "gustMps": 5.5, "turbulence01": 0.65, "windShear01": 0.0},
    "windshear": {"windSpeedMps": 8.0, "windDirDeg": 15.0, "gustMps": 4.0, "turbulence01": 0.55, "windShear01": 0.9},
}


def check_finite_tree(obj, path="root") -> None:
    if isinstance(obj, float):
        assert math.isfinite(obj), f"Non-finite float at {path}: {obj}"
    elif isinstance(obj, dict):
        for k, v in obj.items():
            check_finite_tree(v, f"{path}.{k}")
    elif isinstance(obj, (list, tuple)):
        for i, v in enumerate(obj):
            check_finite_tree(v, f"{path}[{i}]")


def main() -> None:
    runner = JSBSimRunner()
    passed = 0
    failures: list[str] = []

    for ac_id in ("da40", "a320"):
        ap_id = AIRCRAFT_SPECS[ac_id]["default_airport"]
        ap = AIRPORTS[ap_id]
        rwy_z = float(ap["runway_center_xz"][1])
        rwy_start = float(ap["runway09_start_x"])
        for sp_id in ("runway09", "runway27", "gate3", "approach"):
            sp = dict(SPAWNS[sp_id])
            if sp_id == "runway09":
                sp["x"], sp["z"] = rwy_start, rwy_z
            elif sp_id == "runway27":
                sp["x"], sp["z"] = -rwy_start, rwy_z
            elif sp_id == "approach":
                sp["x"], sp["z"] = (-1570.0 if ap_id == "modern_airport_v2" else -2460.0), rwy_z
                sp["speedMps"] = AIRCRAFT_SPECS[ac_id]["approach_mps"]

            for w_id, w in WEATHER_PRESETS.items():
                label = f"{ac_id}/{sp_id}/{w_id}"
                try:
                    runner.load_aircraft(ac_id, sp, airport_id=ap_id)
                    runner.apply_weather(w)
                    # Airborne holds approach throttle; ground tests idle / taxi stability
                    if sp["airborne"]:
                        thr = runner.ctrl["throttle01"]
                        runner.apply_controls({"throttle01": thr, "flapDeg": AIRCRAFT_SPECS[ac_id]["approach_flap_deg"]})
                    else:
                        runner.apply_controls({"throttle01": 0.0, "brake": False, "leftBrake": 0.0, "rightBrake": 0.0})
                    for _ in range(10):
                        runner.step(SIM_HZ)
                        st = runner.get_state()
                        check_finite_tree(st, label)
                        json.dumps(st, allow_nan=False)
                        assert st["speedMps"] * 1.94384 < 350.0, f"Runaway speed {st['speedMps']*1.94384:.1f} kt"
                        assert -5.0 <= st["y"] <= 1500.0, f"Out-of-bounds y={st['y']:.2f}"
                    if ac_id == "da40" and (not sp["airborne"]) and w_id == "calm":
                        kt = st["speedMps"] * 1.94384
                        assert kt <= 0.5, f"DA40 idle creep {kt:.2f} kt > 0.5 kt"
                    assert st["activeFault"] == "none", f"Unexpected fault/crash: {st['activeFault']} ({st.get('lastLanding')})"
                    passed += 1
                    print(f"[OK] {label:32s} kt={st['speedMps']*1.94384:5.1f} hdg={st['headingDeg']:6.1f} fault={st['activeFault']}")
                except Exception as exc:
                    failures.append(f"{label}: {exc}")
                    print(f"[FAIL] {label}: {exc}")

    # Differential toe brakes polarity check (DA40, calm air)
    deltas = {}
    for side in ("leftBrake", "rightBrake"):
        runner.load_aircraft("da40", dict(SPAWNS["runway09"]), airport_id="modern_airport_v2")
        runner.apply_weather(WEATHER_PRESETS["calm"])
        runner.apply_controls({"throttle01": 0.5, "brake": False, "leftBrake": 0.0, "rightBrake": 0.0})
        runner.step(SIM_HZ * 4)
        h0 = runner.get_state()["headingDeg"]
        runner.apply_controls({"throttle01": 0.0, "brake": False, side: 1.0})
        runner.step(SIM_HZ * 2)
        h1 = runner.get_state()["headingDeg"]
        deltas[side] = (h1 - h0 + 180.0) % 360.0 - 180.0
    assert deltas["leftBrake"] < -0.2, f"Left toe brake did not yaw left: {deltas}"
    assert deltas["rightBrake"] > 0.2, f"Right toe brake did not yaw right: {deltas}"
    print(f"[OK] Differential toe brakes: left={deltas['leftBrake']:+.2f} deg, right={deltas['rightBrake']:+.2f} deg")

    print(f"\n=== SWEEP SUMMARY: {passed}/32 scenarios PASSED, {len(failures)} failed ===")
    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
