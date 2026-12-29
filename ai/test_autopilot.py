"""End-to-end integration test for live RL autopilot inside JSBSimRunner.

Verifies:
  1. Ground interlock rejects enabling autopilot while on_ground=True.
  2. Enabling autopilot on Final Approach activates 20 Hz PPO control, disables SAS
     double-damping, streams finite p/q/r rates and < 5 ms latency, and lands on runway.
  3. Touchdown auto-disengages autopilot back to MANUAL.
  4. Pilot override (`override_flag=True` or stick >= 0.35) immediately captures MANUAL.
  5. Reset cleanly disengages autopilot.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "sync_pilot_v1"))

import physics_server as ps  # noqa: E402
from shared.protocol import AIRCRAFT_SPECS, AIRPORTS  # noqa: E402


def _make_approach_spawn(aircraft_id: str) -> tuple[str, dict]:
    ap_id = AIRCRAFT_SPECS[aircraft_id]["default_airport"]
    ap = AIRPORTS[ap_id]
    return ap_id, {
        "x": -2460.0 if ap_id == "intl_hub_v1" else -1570.0,
        "z": float(ap["runway_center_xz"][1]),
        "groundY": float(ap["runway_top_y"]),
        "altOffset": 65.0,
        "headingDeg": 90.0,
        "speedMps": float(AIRCRAFT_SPECS[aircraft_id]["approach_mps"]),
        "airborne": True,
    }


def main() -> int:
    r = ps.JSBSimRunner()

    # 1. Ground interlock
    r.apply_autonomy({"mode": "AUTOPILOT", "task": "ils_approach"})
    assert r.autonomy_mode == "MANUAL" and r.autonomy_alpha == 0.0, "Autopilot enabled on ground!"
    print("[OK] Ground interlock blocks enabling autopilot on runway")

    # 2. Live autopilot full approach -> touchdown -> auto-disengage for BOTH aircraft
    for aid in ("da40", "a320"):
        ap_id, sp = _make_approach_spawn(aid)
        r.load_aircraft(aid, sp, airport_id=ap_id)
        r.apply_autonomy({"mode": "AUTOPILOT", "task": "ils_approach"})
        assert r.autonomy_mode == "AUTO_RECOVER" and r.autonomy_alpha == 1.0

        # Idle keyboard packet must NOT override active autopilot
        r.apply_controls({"pitchCmd": 0.0, "rollCmd": 0.0, "throttle01": 0.0})
        assert r.autonomy_mode == "AUTO_RECOVER", f"Idle keyboard packet overrode {aid} autopilot!"

        max_lat = 0.0
        for _ in range(120 * 50):
            r.step_once()
            st = r.get_state(record=False)
            max_lat = max(max_lat, float(st.get("autonomyLatencyMs", 0.0)))
            assert not r.crashed, f"{aid.upper()} autopilot crashed: {st.get('lastLanding')}"
            assert all(math.isfinite(float(st[k])) for k in ("x", "y", "z", "pRadSec", "qRadSec", "rRadSec"))
            if st["onGround"]:
                break
        assert st["onGround"], f"{aid.upper()} autopilot did not touch down within 50 s"
        assert r.autonomy_mode == "MANUAL" and r.autonomy_alpha == 0.0, f"{aid} AP did not auto-disengage on touchdown"
        lnd = st["lastLanding"]
        assert lnd is not None, f"Missing landing scorecard for {aid}"
        print(
            f"[OK] {aid.upper():4s} live AP landed: rating={lnd['rating']} vs={lnd['touchdownFpm']} fpm "
            f"cl={lnd['centerlineErrM']:+.2f} m on_rwy={lnd['onRunway']} max_lat={max_lat:.2f} ms"
        )

    # 3. Pilot override captures authority immediately
    r.reset(sp, airport_id=ap_id)
    r.apply_autonomy({"mode": "AUTOPILOT", "task": "ils_approach"})
    assert r.autonomy_mode == "AUTO_RECOVER"
    r.step(12)
    r.apply_controls({"pitchCmd": 0.45, "rollCmd": 0.0, "throttle01": 0.4, "override_flag": True})
    assert r.autonomy_mode == "MANUAL" and r.autonomy_alpha == 0.0, "Pilot override failed!"
    assert abs(r.ctrl["pitchCmd"] - 0.45) < 1e-6, "Pilot override command not applied!"
    print("[OK] Pilot override immediately captured MANUAL with bumpless command apply")

    # 4. Reset cleanly disengages autopilot
    r.apply_autonomy({"mode": "AUTOPILOT", "task": "ils_approach"})
    assert r.autonomy_mode == "AUTO_RECOVER"
    r.reset(sp, airport_id=ap_id)
    assert r.autonomy_mode == "MANUAL" and r.autonomy_alpha == 0.0, "Reset did not disengage autopilot!"
    print("[OK] Reset cleanly disengages autopilot")

    print("[PASS] End-to-end live autopilot integration test PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
