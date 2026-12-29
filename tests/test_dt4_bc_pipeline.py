"""Phase DT-4 End-to-End Verification: Record -> Curate Dataset -> Train BC -> Fly Live.

Runs completely in a temporary directory (zero pollution of `logs/` or `ai/policies/`):
  1. Records 12 varied 20 Hz DA40NG (`1310 kg` calibrated AFM twin) ILS approaches
     driven by a clean PD teacher pilot.
  2. Curates dataset via `ai/build_dataset.py` (flight-ID split, train-only stats, plot).
  3. Trains `ai/train_bc.py` on RTX 4050 CUDA (falls back to CPU if unavailable).
  4. Loads the exported SB3-compatible BC policy directly inside `PolicyAutopilot`
     (`ai/autonomy_server.py`) and flies it closed-loop inside `JSBSimRunner` to touchdown!
"""

from __future__ import annotations

import math
import sys
import tempfile
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "sync_pilot_v1"))

import physics_server as ps  # noqa: E402
from ai.autonomy_server import PolicyAutopilot  # noqa: E402
from ai.build_dataset import build_dataset  # noqa: E402
from ai.train_bc import train_bc  # noqa: E402
from shared.protocol import AIRCRAFT_SPECS, AIRPORTS, clamp  # noqa: E402
from sim_core.env_physics import CONTROL_SUBSTEPS, SIM_HZ  # noqa: E402


def _teacher_cmd(st: dict, init_thr: float) -> dict:
    """Simple stabilized PD approach & flare teacher for pipeline smoke verification."""
    gs_err = float(st["ilsGsErrDeg"])
    loc_err = float(st["ilsLocErrDeg"])
    agl_m = float(st["aglM"])
    spd = float(st["speedMps"])
    theta_deg = math.degrees(float(st["pitchRad"]))
    phi_deg = float(st["rollDeg"])
    hdg_err = 90.0 - float(st["headingDeg"])
    q = float(st["qRadSec"])
    p = float(st["pRadSec"])
    vs_fpm = float(st["verticalSpeedFpm"])

    if agl_m < 9.0:
        target_vs = -160.0
        target_theta = clamp(3.5 + (target_vs - vs_fpm) * 0.012, -2.0, 9.5)
        thr = 0.05
    else:
        target_theta = clamp(3.5 - gs_err * 2.2, -5.0, 10.0)
        thr = clamp(init_thr + (AIRCRAFT_SPECS["da40"]["approach_mps"] - spd) * 0.06, 0.05, 0.95)

    target_phi = clamp(hdg_err * 0.9 - loc_err * 2.4, -18.0, 18.0)
    pitch_cmd = clamp((target_theta - theta_deg) * 0.08 - q * 0.9, -1.0, 1.0)
    roll_cmd = clamp((target_phi - phi_deg) * 0.05 - p * 0.6, -1.0, 1.0)
    yaw_cmd = clamp(-loc_err * 0.05, -0.4, 0.4)
    return {
        "pitchCmd": pitch_cmd,
        "rollCmd": roll_cmd,
        "yawCmd": yaw_cmd,
        "throttle01": thr,
        "flapDeg": 15.0,
        "gearTarget": 1.0,
        "source": "teacher_demo",
    }


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        logs_d = tmp_p / "logs"
        ds_d = tmp_p / "dataset"
        pol_d = tmp_p / "bc_policy"
        orig_logs = ps.LOGS_DIR
        ps.LOGS_DIR = logs_d
        try:
            # 1. Record 12 varied 20 Hz approaches on calibrated DA40NG
            ap = AIRPORTS["modern_airport_v2"]
            rwy_z = float(ap["runway_center_xz"][1])
            rng = np.random.default_rng(7)
            for ep in range(12):
                r = ps.JSBSimRunner(auto_record=True)
                sp = {
                    "x": -1570.0,
                    "z": rwy_z + float(rng.uniform(-35.0, 35.0)),
                    "groundY": float(ap["runway_top_y"]),
                    "altOffset": 65.0 + float(rng.uniform(-8.0, 8.0)),
                    "headingDeg": 90.0 + float(rng.uniform(-6.0, 6.0)),
                    "speedMps": AIRCRAFT_SPECS["da40"]["approach_mps"],
                    "airborne": True,
                }
                r.load_aircraft("da40", sp, airport_id="modern_airport_v2")
                r.sas_enabled = False
                init_thr = float(r.ctrl["throttle01"])
                for k in range(SIM_HZ * 45):
                    if k % CONTROL_SUBSTEPS == 0:
                        st = r.get_state(record=False)
                        r.apply_controls(_teacher_cmd(st, init_thr))
                    r.step_once()
                    if r._is_on_ground():
                        break
                r.recorder.stop(outcome=r.last_landing["rating"] if r.last_landing else "COMPLETED")

            # 2. Build dataset
            stats = build_dataset(logs_d, ds_d, aircraft="da40", task="ils_approach", action_source="applied")
            print(f"[INFO] Recorded dataset stats: flights={stats['flights_total']} outcomes={stats['outcome_counts']} samples={stats['total_samples']}")
            assert stats["flights_total"] == 12, f"Expected 12 flights, got {stats['flights_total']} (outcomes={stats['outcome_counts']})"
            assert stats["total_samples"] > 4000
            assert stats["split_flights"]["train"] >= 8
            assert (ds_d / "dataset_summary.png").exists()
            print(
                f"[OK] build_dataset: {stats['flights_total']} flights, {stats['total_samples']:,} samples "
                f"({stats['total_minutes']:.2f} min), split={stats['split_flights']}"
            )

            # 3. Train BC on CUDA/CPU
            meta = train_bc(ds_d, pol_d, epochs=40, batch_size=256, lr=1.5e-3, slew_limited=True, device_name="auto")
            assert meta["best_val_mse"] < meta["init_val_mse"] * 0.25, f"BC failed to converge: {meta}"
            print(
                f"[OK] train_bc ({meta['device']}): val_mse {meta['init_val_mse']:.4f} -> {meta['best_val_mse']:.4f}, "
                f"test_mse={meta['test_mse']:.4f}, test_mae={meta['test_mae']:.4f} ({meta['elapsed_sec']} s)"
            )

            # 4. Load natively inside PolicyAutopilot and fly closed-loop!
            pilot = PolicyAutopilot(pol_d)
            r = ps.JSBSimRunner(auto_record=False)
            sp_eval = {
                "x": -1570.0,
                "z": rwy_z + 10.0,
                "groundY": float(ap["runway_top_y"]),
                "altOffset": 65.0,
                "headingDeg": 90.0,
                "speedMps": AIRCRAFT_SPECS["da40"]["approach_mps"],
                "airborne": True,
            }
            r.load_aircraft("da40", sp_eval, airport_id="modern_airport_v2")
            r.sas_enabled = False
            prev_act = np.array([0.0, 0.0, 0.0, 2.0 * float(r.ctrl["throttle01"]) - 1.0], dtype=np.float32)
            for k in range(SIM_HZ * 50):
                if k % CONTROL_SUBSTEPS == 0:
                    st = r.get_state(record=False)
                    cf, prev_act, lat_ms = pilot.predict(st, prev_act)
                    r.apply_controls({
                        "pitchCmd": cf.pitch,
                        "rollCmd": cf.roll,
                        "yawCmd": cf.yaw,
                        "throttle01": cf.throttle,
                        "flapDeg": cf.flap_cmd,
                        "gearTarget": cf.gear_cmd,
                    })
                r.step_once()
                if r._is_on_ground():
                    break
            assert not r.crashed, "BC pilot crashed!"
            lnd = r.last_landing
            assert lnd is not None, "BC pilot did not touch down within 50 s!"
            print(
                f"[OK] Live BC closed-loop flight: rating={lnd['rating']} vs={lnd['touchdownFpm']} fpm "
                f"cl={lnd['centerlineErrM']:+.2f} m on_rwy={lnd['onRunway']} lat={lat_ms:.2f} ms"
            )
            print("[PASS] Phase DT-4 Record -> Dataset -> BC Train -> Live Flight pipeline PASSED.")
            return 0
        finally:
            ps.LOGS_DIR = orig_logs


if __name__ == "__main__":
    raise SystemExit(main())
