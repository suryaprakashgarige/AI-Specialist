"""End-to-end verification of Phase 5: CognitiveEstimator, SharedAutonomyArbiter,
InterventionBuffer + OnlineHITLLearner safety gate, and live JSBSimRunner SHARED mode.
"""

from __future__ import annotations

import pytest
import math
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "sync_pilot_v1"))

from ai.cognitive_estimator import CognitiveEstimator  # noqa: E402
from ai.hitl_learner import InterventionBuffer, OnlineHITLLearner  # noqa: E402
from ai.shared_autonomy import SharedAutonomyArbiter  # noqa: E402
import physics_server as ps  # noqa: E402
from shared.protocol import AIRCRAFT_SPECS, AIRPORTS, AutonomyMode, ControlFrame  # noqa: E402


def test_cognitive_estimator() -> None:
    est = CognitiveEstimator(window_sec=2.0, rate_hz=20.0)
    calm_state = {
        "aircraftId": "da40", "onGround": False, "aoaDeg": 4.0, "stallMargin": 0.74,
        "speedMps": 36.0, "rollDeg": 1.0, "pitchRad": 0.04, "aglM": 60.0,
        "verticalSpeedFpm": -380.0, "ilsGsErrDeg": 0.1, "ilsLocErrDeg": 0.2,
    }
    calm_ctrl = {"pitchCmd": 0.0, "rollCmd": 0.0, "yawCmd": 0.0}
    for _ in range(20):
        w_calm = est.update(calm_state, calm_ctrl, dt=0.05)
    assert w_calm.workload < 0.20 and not w_calm.extreme_upset, f"Calm W too high: {w_calm}"

    # Rapid stick reversals raise effort
    est.reset()
    for k in range(30):
        sign = 1.0 if (k // 2) % 2 == 0 else -1.0
        w_rev = est.update(calm_state, {"pitchCmd": 0.7 * sign, "rollCmd": -0.6 * sign, "yawCmd": 0.0}, dt=0.05)
    assert w_rev.effort > 0.50, f"Reversal effort too low: {w_rev}"

    # Extreme bank + stall triggers extreme_upset
    upset_state = dict(calm_state, aoaDeg=15.0, stallMargin=0.05, rollDeg=58.0)
    w_up = est.update(upset_state, calm_ctrl, dt=0.05)
    assert w_up.extreme_upset and w_up.risk > 0.85, f"Upset missed: {w_up}"
    print(f"[OK] CognitiveEstimator: calm W={w_calm.workload:.2f}, rev effort={w_rev.effort:.2f}, upset risk={w_up.risk:.2f} ({w_up.reason})")


def test_shared_autonomy_arbiter() -> None:
    est = CognitiveEstimator()
    arb = SharedAutonomyArbiter()
    ai_cf = ControlFrame(source="ppo", pitch=0.3, roll=-0.2, yaw=0.0, throttle=0.5)
    calm_st = {"aircraftId": "da40", "onGround": False, "aoaDeg": 4.0, "stallMargin": 0.74, "speedMps": 36.0, "rollDeg": 0.5, "pitchRad": 0.04, "aglM": 60.0, "verticalSpeedFpm": -380.0, "ilsGsErrDeg": 0.1, "ilsLocErrDeg": 0.1}
    drift_st = dict(calm_st, ilsGsErrDeg=3.8, ilsLocErrDeg=8.0, rollDeg=35.0)
    upset_st = dict(calm_st, rollDeg=60.0, stallMargin=0.05, aoaDeg=15.2)
    h_idle = ControlFrame(source="pilot", pitch=0.0, roll=0.0, yaw=0.0, throttle=0.4)
    h_override = ControlFrame(source="pilot", pitch=0.75, roll=0.0, yaw=0.0, throttle=0.4, override_flag=False)

    # 1. Calm SHARED keeps alpha low
    for _ in range(10):
        _, dec_calm = arb.blend(AutonomyMode.SHARED, h_idle, ai_cf, est.update(calm_st, {}, dt=0.05), dt=0.05)
    assert dec_calm.alpha < 0.05

    # 2. Drift/high-risk ramps alpha smoothly up in SHARED
    for _ in range(25):
        _, dec_drift = arb.blend(AutonomyMode.SHARED, h_idle, ai_cf, est.update(drift_st, {}, dt=0.05), dt=0.05)
    assert dec_drift.alpha > 0.45, f"SHARED did not ramp up: {dec_drift}"

    # 3. Deliberate override drops alpha rapidly without fighting
    for _ in range(10):
        bl_ov, dec_ov = arb.blend(AutonomyMode.SHARED, h_override, ai_cf, est.update(drift_st, {"pitchCmd": 0.75}, dt=0.05), dt=0.05)
    assert dec_ov.override_active and dec_ov.alpha < 0.15 and bl_ov.pitch > 0.65, f"Override failed: {dec_ov}, {bl_ov}"

    # 4. AUTO_RECOVER latches alpha=1.0 on extreme upset, then clears after >= 0.8 s stable
    for _ in range(10):
        _, dec_rec = arb.blend(AutonomyMode.SHARED, h_idle, ai_cf, est.update(upset_st, {}, dt=0.05), dt=0.05)
    assert dec_rec.mode == AutonomyMode.AUTO_RECOVER and dec_rec.alpha > 0.90
    for _ in range(20):
        _, dec_clr = arb.blend(AutonomyMode.SHARED, h_idle, ai_cf, est.update(calm_st, {}, dt=0.05), dt=0.05)
    assert not dec_clr.auto_recover_active and dec_clr.mode == AutonomyMode.SHARED
    print(f"[OK] SharedAutonomyArbiter: calm_a={dec_calm.alpha:.2f}, drift_a={dec_drift.alpha:.2f}, ov_a={dec_ov.alpha:.2f}, rec_a={dec_rec.alpha:.2f} -> cleared={dec_clr.alpha:.2f}")


@pytest.mark.skipif(not (Path(__file__).parent / "policies").is_dir(), reason="trained policies not present")
def test_live_shared_and_hitl() -> None:
    r = ps.JSBSimRunner()
    ap = AIRPORTS["modern_airport_v2"]
    sp = {
        "x": -1570.0, "z": float(ap["runway_center_xz"][1]), "groundY": float(ap["runway_top_y"]),
        "altOffset": 65.0, "headingDeg": 90.0, "speedMps": float(AIRCRAFT_SPECS["da40"]["approach_mps"]), "airborne": True,
    }
    r.load_aircraft("da40", sp, airport_id="modern_airport_v2")
    r.apply_weather({"windSpeedMps": 2.5, "windDirDeg": 180.0})
    r.apply_autonomy({"mode": "SHARED", "task": "ils_approach"})

    # Fly 2.5 s with a mild drift, verify _cw auto-selected and finite workload telemetry
    for _ in range(120 * 2):
        r.apply_controls({"pitchCmd": 0.0, "rollCmd": 0.0, "throttle01": 0.38})
        r.step_once()
    st = r.get_state(record=False)
    assert st["autonomyPolicy"].endswith("_cw"), f"Expected _cw policy in 2.5 m/s wind, got {st['autonomyPolicy']!r}"
    assert math.isfinite(st["workloadScore"]) and math.isfinite(st["riskScore"]) and math.isfinite(st["autonomyAlpha"])

    # Now inject 1.2 s of active pilot corrections -> populates InterventionBuffer
    for _ in range(24):
        r.apply_controls({"pitchCmd": 0.15, "rollCmd": -0.55, "throttle01": 0.42, "override_flag": True})
        r.step(6)
    n_buf = len(r.autonomy_mgr.hitl_buffer)
    assert n_buf >= 16, f"Expected >=16 HITL samples, got {n_buf}"

    # Run OnlineHITLLearner with real 3-scenario safety gate (do not mutate base best_model.zip)
    hist_dir = REPO_ROOT / "ai" / "policies" / "hitl_history"
    before_zips = set(hist_dir.glob("*.zip")) if hist_dir.exists() else set()
    pol = r.autonomy_mgr.get_policy("da40", "ils_approach", prefer_cw=True)
    orig_path = pol.model_path
    res = OnlineHITLLearner(epochs=10, min_samples=16).update(pol, r.autonomy_mgr.hitl_buffer, run_gate=True, save_history=False)
    after_zips = set(hist_dir.glob("*.zip")) if hist_dir.exists() else set()
    assert after_zips == before_zips, f"Orphan .zip leaked when save_history=False: {after_zips - before_zips}"
    assert res.loss_after < res.loss_before, f"HITL BC loss did not drop: {res}"
    assert orig_path.exists()
    print(
        f"[OK] Live SHARED + HITL: policy={st['autonomyPolicy']} samples={n_buf} "
        f"loss={res.loss_before:.4f}->{res.loss_after:.4f} "
        f"gate_r={res.gate_old_reward:.1f}->{res.gate_new_reward:.1f} "
        f"unsafe={res.gate_old_unsafe:.2f}->{res.gate_new_unsafe:.2f} promoted={res.promoted} ({res.reason})"
    )


def main() -> int:
    test_cognitive_estimator()
    test_shared_autonomy_arbiter()
    test_live_shared_and_hitl()
    print("[PASS] Phase 5 Cognitive Shared Autonomy + Online HITL suite PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
