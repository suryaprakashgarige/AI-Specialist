"""Real-time RL autopilot inference & policy manager for SYNC-PILOT (Protocol v2).

Loads trained SB3 PPO checkpoints (`best_model.zip` + matched `best_vecnorm.pkl`,
falling back to `final_model.zip`/`vecnorm.pkl`) and maps live `physics_server.py`
telemetry dicts into exact 18-D `JSBSimFlightEnv` observations and normalized
`ControlFrame` commands at 20 Hz (< 2 ms inference budget on CPU).

CLI self-check & latency benchmark:
    python ai/autonomy_server.py --check
"""

from __future__ import annotations

import argparse
import json
import math
import pickle
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai.cognitive_estimator import CognitiveEstimator
from ai.hitl_learner import HITLUpdateResult, InterventionBuffer, LOGS_DIR, OnlineHITLLearner
from ai.shared_autonomy import ArbiterDecision, SharedAutonomyArbiter
from shared.protocol import (  # noqa: E402
    ACTUATOR_SLEW_PER_STEP,
    AIRCRAFT_SPECS,
    FT_TO_M,
    AutonomyMode,
    ControlFrame,
    clamp,
)

POLICIES_DIR = REPO_ROOT / "ai" / "policies"


def _wrap_angle_rad(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def _load_vecnorm_stats(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    with path.open("rb") as f:
        vn = pickle.load(f)
    obs_rms = getattr(vn, "obs_rms", None)
    if obs_rms is None:
        return None
    return {
        "mean": np.asarray(obs_rms.mean, dtype=np.float64),
        "var": np.maximum(0.0, np.asarray(obs_rms.var, dtype=np.float64)),
        "epsilon": float(getattr(vn, "epsilon", 1e-8)),
        "clip_obs": float(getattr(vn, "clip_obs", 5.0)),
    }


def build_obs_from_state(
    state: dict[str, Any],
    aircraft_id: str,
    task: str,
    prev_action: np.ndarray,
    target_alt_m: float | None = None,
    target_hdg_deg: float | None = None,
) -> np.ndarray:
    """Build the exact 18-D JSBSimFlightEnv observation from a legacy telemetry dict.

    IMPORTANT: reads `rollDeg` and `headingDeg` (JSBSim aerospace sign convention)
    rather than Godot-negated `rollRad` / `headingRad`.
    """
    cfg = AIRCRAFT_SPECS.get(aircraft_id, AIRCRAFT_SPECS["da40"])
    target_speed_mps = float(cfg["approach_mps"])
    agl_m = max(0.0, float(state.get("aglM", 0.0)))
    speed_mps = max(0.0, float(state.get("speedMps", 0.0)))
    vs_mps = float(state.get("verticalSpeedFpm", 0.0)) * (FT_TO_M / 60.0)

    theta = float(state.get("pitchRad", 0.0))
    phi = math.radians(float(state.get("rollDeg", 0.0)))
    p = float(state.get("pRadSec", 0.0))
    q = float(state.get("qRadSec", 0.0))
    r = float(state.get("rRadSec", 0.0))
    aoa = math.radians(float(state.get("aoaDeg", 0.0)))
    beta = math.radians(float(state.get("betaDeg", 0.0)))
    hdg_deg = float(state.get("headingDeg", 90.0)) % 360.0
    hdg_rad = math.radians(hdg_deg)

    if target_hdg_deg is None:
        target_hdg_deg = 270.0 if (task == "ils_approach" and 180.0 <= hdg_deg < 360.0) else 90.0
    if target_alt_m is None:
        target_alt_m = 65.0 if task == "ils_approach" else 300.0

    hdg_err = _wrap_angle_rad(math.radians(target_hdg_deg) - hdg_rad)
    alt_err = (agl_m - target_alt_m) / 100.0
    spd_err = (speed_mps - target_speed_mps) / 20.0
    gs_deg = float(state.get("ilsGsErrDeg", 0.0))
    loc_deg = float(state.get("ilsLocErrDeg", 0.0))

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
            float(prev_action[0]),
            float(prev_action[1]),
            float(prev_action[2]),
            float(prev_action[3]),
        ],
        dtype=np.float32,
    )
    return np.clip(np.nan_to_num(obs, nan=0.0, posinf=5.0, neginf=-5.0), -5.0, 5.0)


class PolicyAutopilot:
    """Wraps a single SB3 PPO checkpoint + VecNormalize observation stats."""

    def __init__(self, run_dir: Path) -> None:
        from stable_baselines3 import PPO  # lazy import so physics server starts fast

        self.run_dir = Path(run_dir)
        self.meta = json.loads((self.run_dir / "meta.json").read_text(encoding="utf-8"))
        self.run_name = str(self.meta.get("run_name", self.run_dir.name))
        self.aircraft_id = str(self.meta["aircraft"])
        self.task = str(self.meta["task"])
        self.slew_limited = bool(self.meta.get("slew_limited", False))
        self._slew_vec = np.asarray(ACTUATOR_SLEW_PER_STEP, dtype=np.float32)

        model_path = self.run_dir / "best_model.zip"
        vecnorm_path = self.run_dir / "best_vecnorm.pkl"
        if not model_path.exists():
            model_path = self.run_dir / "final_model.zip"
            vecnorm_path = self.run_dir / "vecnorm.pkl"
        elif not vecnorm_path.exists():
            vecnorm_path = self.run_dir / "vecnorm.pkl"
            print(f"[AI][WARN] {self.run_name}: best_vecnorm.pkl missing; falling back to vecnorm.pkl")

        self.model = PPO.load(str(model_path), device="cpu")
        self.obs_norm = _load_vecnorm_stats(vecnorm_path)
        self.model_path = model_path
        self.vecnorm_path = vecnorm_path
        self.last_raw_obs = np.zeros(18, dtype=np.float32)

    def normalize_obs(self, obs: np.ndarray) -> np.ndarray:
        if self.obs_norm is None:
            return obs
        mean = self.obs_norm["mean"]
        var = self.obs_norm["var"]
        eps = self.obs_norm["epsilon"]
        clip = self.obs_norm["clip_obs"]
        normed = (obs - mean) / np.sqrt(var + eps)
        return np.clip(np.nan_to_num(normed, nan=0.0, posinf=clip, neginf=-clip), -clip, clip).astype(np.float32)

    def predict(
        self,
        state: dict[str, Any],
        prev_action: np.ndarray,
        epoch: int = 0,
        target_alt_m: float | None = None,
        target_hdg_deg: float | None = None,
        slew_limit: bool | None = None,
    ) -> tuple[ControlFrame, np.ndarray, float]:
        t0 = time.perf_counter()
        raw_obs = build_obs_from_state(
            state,
            self.aircraft_id,
            self.task,
            prev_action,
            target_alt_m=target_alt_m,
            target_hdg_deg=target_hdg_deg,
        )
        self.last_raw_obs = raw_obs
        obs = self.normalize_obs(raw_obs)
        action, _ = self.model.predict(obs, deterministic=True)
        raw_act = np.clip(np.asarray(action, dtype=np.float32).reshape(4), -1.0, 1.0)
        do_slew = self.slew_limited if slew_limit is None else bool(slew_limit)
        if do_slew:
            delta = np.clip(raw_act - prev_action, -self._slew_vec, self._slew_vec)
            act = np.clip(prev_action + delta, -1.0, 1.0)
        else:
            act = raw_act
        latency_ms = (time.perf_counter() - t0) * 1000.0

        cfg = AIRCRAFT_SPECS[self.aircraft_id]
        cf = ControlFrame(
            source=f"ppo:{self.run_name}",
            epoch=epoch,
            pitch=float(act[0]),
            roll=float(act[1]),
            yaw=float(act[2]),
            throttle=float(clamp(0.5 * (act[3] + 1.0), 0.0, 1.0)),
            flap_cmd=float(cfg["approach_flap_deg"]) if self.task == "ils_approach" else float(state.get("flapDeg", 0.0)),
            gear_cmd=1.0 if self.task == "ils_approach" else float(state.get("gear01", 1.0)),
            brake=False,
            left_brake=0.0,
            right_brake=0.0,
            clutch=False,
            override_flag=False,
            sas_enabled=False,  # RL policies trained on bare JSBSim dynamics
        )
        return cf, act, latency_ms


class AutonomyManager:
    """Caches PPO policies (calm + _cw) and orchestrates cognitive shared autonomy + HITL."""

    def __init__(self, policies_dir: Path = POLICIES_DIR, fixed_alpha: float | None = None) -> None:
        self.policies_dir = Path(policies_dir)
        self._cache: dict[tuple[str, str, bool], PolicyAutopilot] = {}
        self.mode: AutonomyMode = AutonomyMode.MANUAL
        self.requested_mode: AutonomyMode = AutonomyMode.MANUAL
        self.enabled: bool = False
        self.active_task: str = "ils_approach"
        self.active_policy_name: str = ""
        self.alpha: float = 0.0
        self.workload: float = 0.0
        self.risk: float = 0.0
        self.effort: float = 0.0
        self.override_active: bool = False
        self.last_reason: str = "manual"
        self.prev_action = np.zeros(4, dtype=np.float32)
        self.last_latency_ms: float = 0.0
        self.override_threshold: float = 0.35

        self.estimator = CognitiveEstimator(window_sec=3.0, rate_hz=20.0)
        self.arbiter = SharedAutonomyArbiter(fixed_alpha=fixed_alpha)
        self.hitl_buffer = InterventionBuffer(max_size=4000)
        self.hitl_learner = OnlineHITLLearner()
        self.last_hitl_result: HITLUpdateResult | None = None

    def _resolve_dir(self, aircraft_id: str, task: str, prefer_cw: bool = False) -> Path | None:
        cw_dir = self.policies_dir / f"{aircraft_id}_{task}_ppo_cw"
        exact = self.policies_dir / f"{aircraft_id}_{task}_ppo"
        candidates = (cw_dir, exact) if prefer_cw else (exact, cw_dir)
        for cand in candidates:
            if cand.exists() and ((cand / "best_model.zip").exists() or (cand / "final_model.zip").exists()):
                return cand
        return None

    def get_policy(self, aircraft_id: str, task: str, prefer_cw: bool = False) -> PolicyAutopilot | None:
        key = (aircraft_id, task, bool(prefer_cw))
        if key in self._cache:
            return self._cache[key]
        run_dir = self._resolve_dir(aircraft_id, task, prefer_cw=prefer_cw)
        if run_dir is None:
            return None
        pol = PolicyAutopilot(run_dir)
        self._cache[key] = pol
        return pol

    def enable(
        self,
        aircraft_id: str,
        task: str = "ils_approach",
        init_throttle01: float | None = None,
        requested_mode: str = "AUTOPILOT",
    ) -> bool:
        req_upper = str(requested_mode).upper()
        if req_upper in ("AUTOPILOT", "AUTO_RECOVER"):
            req_enum = AutonomyMode.AUTO_RECOVER
        elif req_upper == "ASSIST":
            req_enum = AutonomyMode.ASSIST
        else:
            req_enum = AutonomyMode.SHARED

        pol = self.get_policy(aircraft_id, task, prefer_cw=False)
        if pol is None:
            print(f"[AI][WARN] No trained policy found for ({aircraft_id}, {task})")
            self.disable()
            return False
        self.enabled = True
        self.requested_mode = req_enum
        self.mode = req_enum
        self.active_task = task
        self.active_policy_name = pol.run_name
        self.alpha = 1.0 if req_enum == AutonomyMode.AUTO_RECOVER else 0.0
        self.override_active = False
        self.last_reason = "enabled"
        self.prev_action.fill(0.0)
        if pol.slew_limited and init_throttle01 is not None:
            self.prev_action[3] = float(clamp(2.0 * init_throttle01 - 1.0, -1.0, 1.0))
        self.estimator.reset()
        self.arbiter.reset()
        if req_enum == AutonomyMode.AUTO_RECOVER:
            self.arbiter.alpha = 1.0
        print(f"[AI] Enabled {req_enum.value}: {pol.run_name} (init_alpha={self.alpha:.2f}, slew={pol.slew_limited})")
        return True

    def disable(self, reason: str = "") -> None:
        if self.enabled:
            msg = f" ({reason})" if reason else ""
            print(f"[AI] Disabled autonomy{msg}")
        self.enabled = False
        self.mode = AutonomyMode.MANUAL
        self.requested_mode = AutonomyMode.MANUAL
        self.active_policy_name = ""
        self.alpha = 0.0
        self.override_active = False
        self.last_reason = reason or "manual"
        self.prev_action.fill(0.0)
        self.estimator.reset()
        self.arbiter.reset()

    def should_override(self, ctrl_msg: dict[str, Any]) -> bool:
        # Full AUTOPILOT disengages immediately on deliberate stick/override input;
        # ASSIST/SHARED use continuous hysteresis blending instead of disconnecting.
        if not self.enabled or self.requested_mode != AutonomyMode.AUTO_RECOVER:
            return False
        if bool(ctrl_msg.get("override_flag", False)):
            return True
        p = abs(float(ctrl_msg.get("pitchCmd", 0.0)))
        r = abs(float(ctrl_msg.get("rollCmd", 0.0)))
        return p >= self.override_threshold or r >= self.override_threshold

    def compute(self, state: dict[str, Any], aircraft_id: str, epoch: int) -> ControlFrame | None:
        if not self.enabled:
            return None
        wind_mag = math.hypot(float(state.get("windNorthMps", 0.0)), float(state.get("windEastMps", 0.0)))
        pol = self.get_policy(aircraft_id, self.active_task, prefer_cw=(wind_mag > 0.5))
        if pol is None:
            self.disable("missing policy")
            return None
        cf, act, ms = pol.predict(state, self.prev_action, epoch=epoch)
        self.prev_action = act
        self.last_latency_ms = ms
        self.active_policy_name = pol.run_name
        return cf

    def compute_blended(
        self,
        state: dict[str, Any],
        human_ctrl: dict[str, Any],
        aircraft_id: str,
        epoch: int,
        dt: float = 0.05,
        head_rate_dps: float = 0.0,
        record_hitl: bool = True,
    ) -> tuple[ControlFrame, ArbiterDecision]:
        est = self.estimator.update(state, human_ctrl, dt=dt, head_rate_dps=head_rate_dps)
        self.workload = est.workload
        self.risk = est.risk
        self.effort = est.effort

        human_cf = ControlFrame.from_legacy_msg(human_ctrl, source=str(human_ctrl.get("source", "pilot")))
        human_cf.epoch = epoch

        if not self.enabled or self.requested_mode == AutonomyMode.MANUAL:
            blended, dec = self.arbiter.blend(AutonomyMode.MANUAL, human_cf, None, est, dt=dt)
            self.mode = dec.mode
            self.alpha = dec.alpha
            self.override_active = dec.override_active
            self.last_reason = dec.reason
            return blended, dec

        wind_mag = math.hypot(float(state.get("windNorthMps", 0.0)), float(state.get("windEastMps", 0.0)))
        prefer_cw = wind_mag > 0.5
        pol = self.get_policy(aircraft_id, self.active_task, prefer_cw=prefer_cw)
        if pol is None:
            self.disable("missing policy")
            blended, dec = self.arbiter.blend(AutonomyMode.MANUAL, human_cf, None, est, dt=dt)
            return blended, dec

        ai_cf, act, ms = pol.predict(state, self.prev_action, epoch=epoch)
        self.last_latency_ms = ms
        self.active_policy_name = pol.run_name

        blended, dec = self.arbiter.blend(
            self.requested_mode,
            human_cf,
            ai_cf,
            est,
            dt=dt,
            allow_auto_recover=(self.requested_mode in (AutonomyMode.SHARED, AutonomyMode.AUTO_RECOVER)),
        )
        # Track the ACTUAL applied blended action (not ignored AI output)
        self.prev_action = np.array(
            [blended.pitch, blended.roll, blended.yaw, 2.0 * blended.throttle - 1.0],
            dtype=np.float32,
        )
        self.mode = dec.mode
        self.alpha = dec.alpha
        self.override_active = dec.override_active
        self.last_reason = dec.reason

        if record_hitl and dec.override_active and self.requested_mode in (AutonomyMode.SHARED, AutonomyMode.ASSIST):
            a_hu = np.array([human_cf.pitch, human_cf.roll, human_cf.yaw, 2.0 * human_cf.throttle - 1.0], dtype=np.float32)
            if float(np.linalg.norm(a_hu - act)) > 0.20:
                self.hitl_buffer.add(pol.last_raw_obs, a_hu, act, est.risk, aircraft_id, pol.run_name)

        return blended, dec

    def trigger_hitl_update(self, aircraft_id: str, run_gate: bool = True, samples=None) -> HITLUpdateResult | None:
        buffer = self.hitl_buffer if samples is None else samples
        prefer_cw = self.active_policy_name.endswith("_cw") if self.active_policy_name else True
        pol = self.get_policy(aircraft_id, self.active_task, prefer_cw=prefer_cw) or self.get_policy(aircraft_id, self.active_task, prefer_cw=(not prefer_cw))
        if pol is None:
            return None
        if len(buffer) > 0:
            buffer.save_jsonl(LOGS_DIR / f"hitl_buffer_{aircraft_id}.jsonl")
        res = self.hitl_learner.update(pol, buffer, run_gate=run_gate, save_history=True)
        self.last_hitl_result = res
        print(
            f"[HITL] {pol.run_name}: promoted={res.promoted} reason={res.reason} "
            f"samples={res.samples_used} loss={res.loss_before:.4f}->{res.loss_after:.4f} "
            f"gate_r={res.gate_old_reward:.1f}->{res.gate_new_reward:.1f} unsafe={res.gate_old_unsafe:.2f}->{res.gate_new_unsafe:.2f}"
        )
        return res


def run_self_check() -> int:
    mgr = AutonomyManager()
    found = 0
    dummy_state = {
        "aglM": 55.0,
        "speedMps": 36.01,
        "verticalSpeedFpm": -380.0,
        "pitchRad": 0.03,
        "rollDeg": 1.2,
        "headingDeg": 90.5,
        "pRadSec": 0.0,
        "qRadSec": 0.0,
        "rRadSec": 0.0,
        "aoaDeg": 4.5,
        "betaDeg": 0.2,
        "ilsGsErrDeg": -0.1,
        "ilsLocErrDeg": 0.3,
        "flapDeg": 15.0,
        "gear01": 1.0,
    }
    for run_dir in sorted(POLICIES_DIR.glob("*_ppo")):
        if not (run_dir / "meta.json").exists():
            continue
        pol = PolicyAutopilot(run_dir)
        state = dict(dummy_state)
        state["speedMps"] = float(AIRCRAFT_SPECS[pol.aircraft_id]["approach_mps"])
        prev = np.zeros(4, dtype=np.float32)
        latencies: list[float] = []
        cf = None
        for _ in range(50):
            cf, prev, ms = pol.predict(state, prev)
            latencies.append(ms)
            assert math.isfinite(cf.pitch) and math.isfinite(cf.roll) and math.isfinite(cf.yaw) and math.isfinite(cf.throttle)
        # Drop first warmup inference when reporting steady-state latency
        steady = latencies[5:]
        print(
            f"[OK] {pol.run_name:28s} | model={pol.model_path.name:14s} | norm={pol.vecnorm_path.name:16s} "
            f"| mean={np.mean(steady):.2f} ms p95={np.percentile(steady, 95):.2f} ms "
            f"| sample=(P={cf.pitch:+.2f}, R={cf.roll:+.2f}, Y={cf.yaw:+.2f}, T={cf.throttle:.2f})"
        )
        found += 1
    assert found > 0, f"No policies found in {POLICIES_DIR}"
    print(f"[PASS] autonomy_server self-check passed ({found} policies, all finite).")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="SYNC-PILOT RL autopilot manager & latency check.")
    p.add_argument("--check", action="store_true", help="Load all trained policies and benchmark CPU inference latency.")
    args = p.parse_args()
    if args.check:
        return run_self_check()
    p.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
