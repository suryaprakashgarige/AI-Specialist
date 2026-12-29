"""Behavioral Cloning (BC) Trainer exporting native SB3 PPO checkpoints (Phase DT-4).

Trains directly on curated `train.npz / val.npz / test.npz + stats.json` produced by
`ai/build_dataset.py` using PyTorch (RTX 4050 CUDA if available) with:
  - Weighted Huber + MSE loss (boosts rare flare/rudder/recovery commands)
  - Consecutive-frame action-smoothness (jerk) regularization per `flight_idx`
  - Early stopping on validation loss
  - Native SB3 `PPO("MlpPolicy", net_arch=[128,128])` export (`best_model.zip` +
    `best_vecnorm.pkl` + `meta.json`) so `ai/autonomy_server.py` & Godot load it
    with ZERO simulator changes!

Usage:
    python ai/train_bc.py --dataset-dir data/da40_bc --tag bc_v1 --epochs 80
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import gymnasium as gym
import numpy as np
import torch
import torch.nn.functional as F
from gymnasium import spaces
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

POLICIES_DIR = REPO_ROOT / "ai" / "policies"


class _StubFlightEnv(gym.Env[np.ndarray, np.ndarray]):
    """Minimal Gymnasium spec stub used only to serialize native SB3 PPO + VecNormalize."""

    def __init__(self) -> None:
        super().__init__()
        self.observation_space = spaces.Box(low=-5.0, high=5.0, shape=(18,), dtype=np.float32)
        self.action_space = spaces.Box(low=-1.0, high=1.0, shape=(4,), dtype=np.float32)

    def reset(self, *, seed: int | None = None, options: dict[str, Any] | None = None):
        super().reset(seed=seed)
        return np.zeros(18, dtype=np.float32), {}

    def step(self, action: np.ndarray):
        return np.zeros(18, dtype=np.float32), 0.0, True, False, {}


def _norm_obs(obs: np.ndarray, mean: np.ndarray, var: np.ndarray, eps: float, clip_obs: float) -> np.ndarray:
    out = (obs - mean) / np.sqrt(var + eps)
    return np.clip(np.nan_to_num(out, nan=0.0, posinf=clip_obs, neginf=-clip_obs), -clip_obs, clip_obs).astype(np.float32)


def _actor_forward(policy, obs_t: torch.Tensor) -> torch.Tensor:
    feats = policy.extract_features(obs_t)
    latent_pi = policy.mlp_extractor.forward_actor(feats)
    return policy.action_net(latent_pi)


def train_bc(
    dataset_dir: Path,
    out_dir: Path,
    epochs: int = 80,
    batch_size: int = 256,
    lr: float = 1e-3,
    jerk_weight: float = 0.05,
    slew_limited: bool = True,
    device_name: str = "auto",
    seed: int = 42,
    prev_action_noise: float = 0.0,
) -> dict[str, Any]:
    torch.manual_seed(seed)
    np.random.seed(seed)
    device = torch.device(
        ("cuda" if torch.cuda.is_available() else "cpu") if device_name == "auto" else device_name
    )

    dataset_dir = Path(dataset_dir)
    stats = json.loads((dataset_dir / "stats.json").read_text(encoding="utf-8"))
    tr = np.load(dataset_dir / "train.npz")
    va = np.load(dataset_dir / "val.npz")
    te = np.load(dataset_dir / "test.npz")

    mean = np.asarray(stats["obs_mean"], dtype=np.float32)
    var = np.asarray(stats["obs_var"], dtype=np.float32)
    eps = float(stats.get("epsilon", 1e-8))
    clip_obs = float(stats.get("clip_obs", 5.0))

    tr_x = _norm_obs(tr["obs"], mean, var, eps, clip_obs)
    tr_y = np.clip(tr["actions"].astype(np.float32), -1.0, 1.0)
    tr_fid = tr["flight_idx"].astype(np.int32)
    va_x = _norm_obs(va["obs"], mean, var, eps, clip_obs)
    va_y = np.clip(va["actions"].astype(np.float32), -1.0, 1.0)
    te_x = _norm_obs(te["obs"], mean, var, eps, clip_obs)
    te_y = np.clip(te["actions"].astype(np.float32), -1.0, 1.0)

    # Boost rare/larger-magnitude maneuvers (flare, crosswind rudder, recovery)
    act_mag = np.linalg.norm(tr_y[:, :3], axis=1)
    sample_w = (1.0 + 1.5 * np.clip(act_mag, 0.0, 1.5)).astype(np.float32)
    sample_w /= float(np.mean(sample_w))

    # Build native SB3 PPO model & matched VecNormalize
    stub_env = VecNormalize(DummyVecEnv([_StubFlightEnv]), norm_obs=True, norm_reward=False, clip_obs=clip_obs)
    stub_env.obs_rms.mean = mean.astype(np.float64)
    stub_env.obs_rms.var = var.astype(np.float64)
    stub_env.obs_rms.count = float(max(1, len(tr_x)))
    stub_env.epsilon = eps
    stub_env.training = False

    model = PPO(
        "MlpPolicy",
        stub_env,
        policy_kwargs={"net_arch": [128, 128]},
        seed=seed,
        device="cpu",
        verbose=0,
    )
    pol = model.policy.to(device)
    actor_params = list(pol.mlp_extractor.policy_net.parameters()) + list(pol.action_net.parameters())
    opt = torch.optim.AdamW(actor_params, lr=lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, epochs))

    tr_xt = torch.from_numpy(tr_x).to(device)
    tr_yt = torch.from_numpy(tr_y).to(device)
    tr_wt = torch.from_numpy(sample_w).unsqueeze(-1).to(device)
    va_xt = torch.from_numpy(va_x).to(device)
    va_yt = torch.from_numpy(va_y).to(device)
    te_xt = torch.from_numpy(te_x).to(device)
    te_yt = torch.from_numpy(te_y).to(device)

    # Precompute strictly contiguous consecutive-frame pairs inside the same flight_id (no dropped-gap jerk)
    if "steps" in tr.files:
        tr_steps = tr["steps"].astype(np.int32)
        pair_idx = np.where((tr_fid[1:] == tr_fid[:-1]) & ((tr_steps[1:] - tr_steps[:-1]) == 6))[0]
    else:
        pair_idx = np.where(tr_fid[1:] == tr_fid[:-1])[0]
    pair_t = torch.from_numpy(pair_idx.astype(np.int64)).to(device) if len(pair_idx) > 0 else None

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    best_val = float("inf")
    best_state = None
    history: list[dict[str, float]] = []
    rng = np.random.default_rng(seed)
    t0 = time.perf_counter()

    # Baseline initial loss before training
    pol.eval()
    with torch.no_grad():
        init_val = float(F.mse_loss(_actor_forward(pol, va_xt), va_yt).item()) if len(va_x) else 0.0

    for ep in range(1, epochs + 1):
        pol.train()
        perm = rng.permutation(len(tr_x))
        ep_losses: list[float] = []
        for s0 in range(0, len(tr_x), batch_size):
            b = torch.from_numpy(perm[s0 : s0 + batch_size].astype(np.int64)).to(device)
            bx = tr_xt[b]
            if prev_action_noise > 0.0:
                bx = bx.clone()
                bx[:, 14:18] = bx[:, 14:18] + torch.randn_like(bx[:, 14:18]) * prev_action_noise
            pred = _actor_forward(pol, bx)
            mse = torch.mean(tr_wt[b] * (pred - tr_yt[b]) ** 2)
            hub = torch.mean(tr_wt[b] * F.smooth_l1_loss(pred, tr_yt[b], reduction="none", beta=0.15))
            loss = 0.65 * mse + 0.35 * hub
            if jerk_weight > 0.0 and pair_t is not None and len(pair_t) > 0:
                pj = pair_t[torch.randint(0, len(pair_t), (min(256, len(pair_t)),), device=device)]
                dp_pred = _actor_forward(pol, tr_xt[pj + 1]) - _actor_forward(pol, tr_xt[pj])
                dp_true = tr_yt[pj + 1] - tr_yt[pj]
                loss = loss + jerk_weight * F.mse_loss(dp_pred, dp_true)
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(actor_params, 1.0)
            opt.step()
            ep_losses.append(float(loss.item()))
        sched.step()

        pol.eval()
        with torch.no_grad():
            val_loss = float(F.mse_loss(_actor_forward(pol, va_xt), va_yt).item()) if len(va_x) else float(np.mean(ep_losses))
        history.append({"epoch": ep, "train_loss": round(float(np.mean(ep_losses)), 6), "val_mse": round(val_loss, 6)})
        if val_loss < best_val:
            best_val = val_loss
            best_state = {k: v.detach().cpu().clone() for k, v in pol.state_dict().items()}

    elapsed = time.perf_counter() - t0
    if best_state is not None:
        pol.load_state_dict(best_state)
    pol.eval()
    with torch.no_grad():
        test_mse = float(F.mse_loss(_actor_forward(pol, te_xt), te_yt).item()) if len(te_x) else best_val
        test_mae = float(F.l1_loss(_actor_forward(pol, te_xt), te_yt).item()) if len(te_x) else 0.0

    # Save native SB3 PPO zip + matched VecNormalize + meta.json
    pol.to("cpu")
    model.save(str(out_dir / "best_model"))
    stub_env.save(str(out_dir / "best_vecnorm.pkl"))
    stub_env.close()

    meta = {
        "run_name": out_dir.name,
        "algorithm": "BC_MLP",
        "aircraft": str(stats["aircraft"]),
        "task": str(stats["task"]),
        "action_source": str(stats["action_source"]),
        "dataset_dir": str(dataset_dir),
        "slew_limited": bool(slew_limited),
        "epochs": epochs,
        "device": str(device),
        "train_samples": int(len(tr_x)),
        "val_samples": int(len(va_x)),
        "test_samples": int(len(te_x)),
        "init_val_mse": round(init_val, 6),
        "best_val_mse": round(best_val, 6),
        "test_mse": round(test_mse, 6),
        "test_mae": round(test_mae, 6),
        "elapsed_sec": round(elapsed, 2),
        "max_steps": 900 if stats["aircraft"] == "da40" else 600,
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (out_dir / "bc_history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    return meta


def main() -> int:
    p = argparse.ArgumentParser(description="Train Behavioral Cloning MLP policy and export SB3 checkpoint.")
    p.add_argument("--dataset-dir", required=True)
    p.add_argument("--tag", default="bc_v1")
    p.add_argument("--out-dir", default="")
    p.add_argument("--epochs", type=int, default=80)
    p.add_argument("--batch-size", type=int, default=256)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--jerk-weight", type=float, default=0.05)
    p.add_argument("--no-slew-limit", action="store_true")
    p.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()

    stats = json.loads((Path(args.dataset_dir) / "stats.json").read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir) if args.out_dir else (POLICIES_DIR / f"{stats['aircraft']}_{stats['task']}_{args.tag}")
    meta = train_bc(
        Path(args.dataset_dir),
        out_dir,
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        jerk_weight=args.jerk_weight,
        slew_limited=not args.no_slew_limit,
        device_name=args.device,
        seed=args.seed,
    )
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
