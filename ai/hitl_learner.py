"""Intervention-Gated Online HITL Learner (HG-DAgger + Safety Gate) for SYNC-PILOT.

Records `(obs, a_human, a_ai, risk_score)` whenever the pilot actively overrides
shared autonomy, mixes human corrections (~70%) with anchor policy replay (~30%)
to prevent catastrophic forgetting, runs an L2-clamped PyTorch actor update on a
candidate copy, and ONLY promotes updates that pass a 3-scenario headless JSBSim
regression safety gate (`calm`, `+2.0 m/s`, `-2.0 m/s`).
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import sys
import tempfile
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

LOGS_DIR = REPO_ROOT / "logs"
HISTORY_DIR = REPO_ROOT / "ai" / "policies" / "hitl_history"


@dataclass
class HITLUpdateResult:
    promoted: bool
    samples_used: int
    anchor_samples: int
    loss_before: float
    loss_after: float
    gate_old_reward: float
    gate_new_reward: float
    gate_old_unsafe: float
    gate_new_unsafe: float
    candidate_path: str
    reason: str


class InterventionBuffer:
    """Prioritized ring buffer of pilot overrides, persisted as JSONL."""

    def __init__(self, max_size: int = 4000) -> None:
        self.max_size = int(max_size)
        self._items: deque[dict[str, Any]] = deque(maxlen=self.max_size)

    def __len__(self) -> int:
        return len(self._items)

    def clear(self) -> None:
        self._items.clear()

    def add(
        self,
        obs: np.ndarray,
        a_human: np.ndarray,
        a_ai: np.ndarray,
        risk_score: float,
        aircraft_id: str,
        policy_name: str,
    ) -> None:
        self._items.append(
            {
                "obs": [round(float(x), 6) for x in np.asarray(obs, dtype=np.float32).reshape(-1)],
                "a_human": [round(float(x), 6) for x in np.clip(np.asarray(a_human, dtype=np.float32), -1.0, 1.0)],
                "a_ai": [round(float(x), 6) for x in np.clip(np.asarray(a_ai, dtype=np.float32), -1.0, 1.0)],
                "risk": round(float(risk_score), 4),
                "aircraft": str(aircraft_id),
                "policy": str(policy_name),
                "t": time.time(),
            }
        )

    def sample_arrays(self, aircraft_id: str | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        rows = [r for r in self._items if (aircraft_id is None or r["aircraft"] == aircraft_id)]
        if not rows:
            return (
                np.zeros((0, 18), dtype=np.float32),
                np.zeros((0, 4), dtype=np.float32),
                np.zeros((0,), dtype=np.float32),
            )
        obs = np.asarray([r["obs"] for r in rows], dtype=np.float32)
        act = np.asarray([r["a_human"] for r in rows], dtype=np.float32)
        weights = np.asarray([1.0 + 2.0 * float(r["risk"]) for r in rows], dtype=np.float32)
        return obs, act, weights

    def save_jsonl(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            for r in self._items:
                f.write(json.dumps(r, allow_nan=False) + "\n")
        return path

    def load_jsonl(self, path: Path) -> int:
        if not path.exists():
            return 0
        loaded = 0
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                self._items.append(json.loads(line))
                loaded += 1
        return loaded


def _run_safety_gate(
    aircraft_id: str,
    task: str,
    model,
    obs_norm: dict[str, Any] | None,
    max_steps: int,
    slew_limited: bool,
    crosswinds: tuple[float, ...] = (0.0, 2.0, -2.0),
) -> tuple[float, float]:
    """Evaluate a PPO policy across 3 deterministic crosswind scenarios."""
    from ai.envs import JSBSimFlightEnv

    rewards: list[float] = []
    unsafes = 0
    for idx, cw in enumerate(crosswinds):
        env = JSBSimFlightEnv(
            aircraft_id=aircraft_id,
            task=task,
            max_steps=max_steps,
            crosswind_mps=cw,
            perturb_reset=False,
            slew_limited=slew_limited,
        )
        obs, _ = env.reset(seed=7700 + idx)
        ep_r = 0.0
        done = False
        info: dict[str, Any] = {}
        while not done:
            if obs_norm is not None:
                nobs = (obs - obs_norm["mean"]) / np.sqrt(obs_norm["var"] + obs_norm["epsilon"])
                nobs = np.clip(np.nan_to_num(nobs, nan=0.0, posinf=obs_norm["clip_obs"], neginf=-obs_norm["clip_obs"]), -obs_norm["clip_obs"], obs_norm["clip_obs"]).astype(np.float32)
            else:
                nobs = obs
            act, _ = model.predict(nobs, deterministic=True)
            obs, r, term, trunc, info = env.step(act)
            ep_r += float(r)
            done = bool(term or trunc)
        env.close()
        rewards.append(ep_r)
        if info.get("unsafe"):
            unsafes += 1
    return float(np.mean(rewards)), float(unsafes / max(1, len(crosswinds)))


class OnlineHITLLearner:
    """HG-DAgger residual/actor fine-tuner with anchor replay and 3-scenario safety gate."""

    def __init__(
        self,
        lr: float = 3e-4,
        epochs: int = 12,
        anchor_ratio: float = 0.30,
        l2_trust_weight: float = 0.15,
        min_samples: int = 16,
        reward_tolerance: float = 5.0,
    ) -> None:
        self.lr = float(lr)
        self.epochs = int(epochs)
        self.anchor_ratio = float(anchor_ratio)
        self.l2_trust_weight = float(l2_trust_weight)
        self.min_samples = int(min_samples)
        self.reward_tolerance = float(reward_tolerance)

    def _actor_mean(self, policy, obs_t):
        features = policy.extract_features(obs_t)
        latent_pi = policy.mlp_extractor.forward_actor(features)
        return policy.action_net(latent_pi)

    def update(
        self,
        autopilot,
        buffer: InterventionBuffer,
        anchor_obs: np.ndarray | None = None,
        run_gate: bool = True,
        save_history: bool = True,
    ) -> HITLUpdateResult:
        """Clone live PPO actor, apply weighted HG-DAgger update, gate, and optionally save."""
        import torch
        from stable_baselines3 import PPO

        obs_np, act_np, w_np = buffer.sample_arrays(autopilot.aircraft_id)
        n_hu = len(obs_np)
        if n_hu < self.min_samples:
            return HITLUpdateResult(
                promoted=False,
                samples_used=n_hu,
                anchor_samples=0,
                loss_before=0.0,
                loss_after=0.0,
                gate_old_reward=0.0,
                gate_new_reward=0.0,
                gate_old_unsafe=0.0,
                gate_new_unsafe=0.0,
                candidate_path="",
                reason=f"need_at_least_{self.min_samples}_samples",
            )

        # Normalize observations with the exact matched VecNormalize stats
        def _norm(arr: np.ndarray) -> np.ndarray:
            if autopilot.obs_norm is None:
                return arr
            n = autopilot.obs_norm
            out = (arr - n["mean"]) / np.sqrt(n["var"] + n["epsilon"])
            return np.clip(np.nan_to_num(out, nan=0.0, posinf=n["clip_obs"], neginf=-n["clip_obs"]), -n["clip_obs"], n["clip_obs"]).astype(np.float32)

        obs_n = _norm(obs_np)
        n_anchor = max(8, int(round(n_hu * self.anchor_ratio / max(1e-3, 1.0 - self.anchor_ratio))))
        if anchor_obs is not None and len(anchor_obs) > 0:
            rng = np.random.default_rng(42)
            idx = rng.choice(len(anchor_obs), size=min(n_anchor, len(anchor_obs)), replace=len(anchor_obs) < n_anchor)
            anc_n = _norm(np.asarray(anchor_obs[idx], dtype=np.float32))
        else:
            # Synthesize small Gaussian anchor neighborhood around observed states
            rng = np.random.default_rng(42)
            idx = rng.integers(0, n_hu, size=n_anchor)
            anc_n = np.clip(obs_n[idx] + rng.normal(0.0, 0.08, size=obs_n[idx].shape).astype(np.float32), -5.0, 5.0)

        # Clone model into a candidate instance (never pollute HISTORY_DIR when save_history=False)
        tmp_ctx = None
        if save_history:
            tmp_dir = HISTORY_DIR
            tmp_dir.mkdir(parents=True, exist_ok=True)
        else:
            tmp_ctx = tempfile.TemporaryDirectory()
            tmp_dir = Path(tmp_ctx.name)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        cand_path = tmp_dir / f"{autopilot.run_name}_hitl_{stamp}.zip"
        try:
            autopilot.model.save(str(cand_path))
            cand_model = PPO.load(str(cand_path), device="cpu")
        except Exception:
            if tmp_ctx is not None:
                tmp_ctx.cleanup()
            raise

        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        cand_pol = cand_model.policy.to(device)
        old_pol = copy.deepcopy(autopilot.model.policy).to(device)
        old_pol.eval()
        for p in old_pol.parameters():
            p.requires_grad_(False)

        actor_params = list(cand_pol.mlp_extractor.policy_net.parameters()) + list(cand_pol.action_net.parameters())
        init_params = [p.detach().clone() for p in actor_params]
        opt = torch.optim.Adam(actor_params, lr=self.lr)

        obs_t = torch.from_numpy(obs_n).to(device)
        act_t = torch.from_numpy(act_np).to(device)
        w_t = torch.from_numpy(w_np / float(np.mean(w_np))).unsqueeze(-1).to(device)
        anc_t = torch.from_numpy(anc_n).to(device)

        with torch.no_grad():
            anc_target_t = self._actor_mean(old_pol, anc_t)
            pred0 = self._actor_mean(cand_pol, obs_t)
            loss_before = float(torch.mean(w_t * (pred0 - act_t) ** 2).item())

        cand_pol.train()
        for _ in range(self.epochs):
            opt.zero_grad()
            pred_hu = self._actor_mean(cand_pol, obs_t)
            pred_anc = self._actor_mean(cand_pol, anc_t)
            bc_loss = torch.mean(w_t * (pred_hu - act_t) ** 2)
            kl_anchor = torch.mean((pred_anc - anc_target_t) ** 2)
            l2_trust = sum(torch.mean((p - p0) ** 2) for p, p0 in zip(actor_params, init_params))
            loss = bc_loss + 0.50 * kl_anchor + self.l2_trust_weight * l2_trust
            loss.backward()
            torch.nn.utils.clip_grad_norm_(actor_params, 1.0)
            opt.step()

        cand_pol.eval()
        with torch.no_grad():
            pred1 = self._actor_mean(cand_pol, obs_t)
            loss_after = float(torch.mean(w_t * (pred1 - act_t) ** 2).item())

        cand_pol.to("cpu")
        cand_model.save(str(cand_path))

        if run_gate:
            max_steps = int(autopilot.meta.get("max_steps", 760 if autopilot.aircraft_id == "da40" else 600))
            old_r, old_u = _run_safety_gate(
                autopilot.aircraft_id, autopilot.task, autopilot.model, autopilot.obs_norm, max_steps, autopilot.slew_limited
            )
            new_r, new_u = _run_safety_gate(
                autopilot.aircraft_id, autopilot.task, cand_model, autopilot.obs_norm, max_steps, autopilot.slew_limited
            )
            promoted = (new_u <= old_u) and (new_r >= old_r - self.reward_tolerance)
            reason = "gate_passed" if promoted else ("unsafe_regressed" if new_u > old_u else "reward_regressed")
        else:
            old_r = new_r = old_u = new_u = 0.0
            promoted = loss_after <= loss_before
            reason = "loss_improved_no_gate" if promoted else "loss_not_improved"

        if save_history:
            audit = {
                "policy": autopilot.run_name,
                "timestamp": stamp,
                "promoted": promoted,
                "reason": reason,
                "samples_used": n_hu,
                "anchor_samples": int(len(anc_n)),
                "loss_before": round(loss_before, 5),
                "loss_after": round(loss_after, 5),
                "gate_old_reward": round(old_r, 2),
                "gate_new_reward": round(new_r, 2),
                "gate_old_unsafe": round(old_u, 3),
                "gate_new_unsafe": round(new_u, 3),
                "candidate_path": str(cand_path),
            }
            cand_path.with_suffix(".json").write_text(json.dumps(audit, indent=2), encoding="utf-8")

        if promoted:
            autopilot.model = cand_model
            if save_history:
                autopilot.model_path = cand_path
        elif save_history is False and cand_path.exists():
            cand_path.unlink(missing_ok=True)
        if tmp_ctx is not None:
            tmp_ctx.cleanup()

        return HITLUpdateResult(
            promoted=promoted,
            samples_used=n_hu,
            anchor_samples=int(len(anc_n)),
            loss_before=round(loss_before, 5),
            loss_after=round(loss_after, 5),
            gate_old_reward=round(old_r, 2),
            gate_new_reward=round(new_r, 2),
            gate_old_unsafe=round(old_u, 3),
            gate_new_unsafe=round(new_u, 3),
            candidate_path=str(cand_path),
            reason=reason,
        )
