"""Headless RL curriculum trainer for SYNC-PILOT (S1-S3 PPO on JSBSim).

Usage:
    python ai/train.py --aircraft da40 --task attitude_hold --timesteps 80000
    python ai/train.py --aircraft da40 --task ils_approach --timesteps 120000
    python ai/train.py --aircraft a320 --task ils_approach --timesteps 120000

Note: SB3 MLP PPO trains fastest on CPU with vectorized JSBSim envs while PyTorch
CUDA (RTX 4050) shines for SAC/replay buffers or larger CNN/vision policies.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import EvalCallback
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize

from ai.envs import JSBSimFlightEnv

POLICIES_DIR = ROOT / "ai" / "policies"


def make_env(
    aircraft_id: str,
    task: str,
    max_steps: int,
    crosswind_mps: float,
    crosswind_range_mps: float,
    slew_limited: bool,
    seed: int,
    rank: int,
    crosswind_cycle: tuple[float, ...] | None = None,
):
    def _init():
        env = JSBSimFlightEnv(
            aircraft_id=aircraft_id,
            task=task,
            max_steps=max_steps,
            crosswind_mps=crosswind_mps,
            crosswind_range_mps=crosswind_range_mps,
            crosswind_cycle=crosswind_cycle,
            perturb_reset=True,
            slew_limited=slew_limited,
        )
        env.reset(seed=seed + rank * 100)
        return Monitor(env)

    return _init


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Train SB3 PPO agent on headless JSBSim.")
    p.add_argument("--aircraft", default="da40", choices=["da40", "a320", "a320neo"])
    p.add_argument("--task", default="ils_approach", choices=["attitude_hold", "heading_hold", "ils_approach"])
    p.add_argument("--timesteps", type=int, default=80_000)
    p.add_argument("--n-envs", type=int, default=4)
    p.add_argument("--max-steps", type=int, default=600)
    p.add_argument("--crosswind", type=float, default=0.0)
    p.add_argument("--crosswind-range", type=float, default=0.0)
    p.add_argument("--slew-limited", action="store_true")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--ent-coef", type=float, default=0.003)
    p.add_argument("--device", default="cpu", choices=["cpu", "cuda", "auto"])
    p.add_argument("--tag", default="")
    return p.parse_args()


class SyncNormEvalCallback(EvalCallback):
    """Saves matched best_vecnorm.pkl whenever EvalCallback updates best_model.zip."""

    def _on_step(self) -> bool:
        prev_best = self.best_mean_reward
        res = super()._on_step()
        if self.best_mean_reward > prev_best and self.best_model_save_path is not None:
            if isinstance(self.eval_env, VecNormalize):
                self.eval_env.save(str(Path(self.best_model_save_path) / "best_vecnorm.pkl"))
            elif isinstance(self.training_env, VecNormalize):
                self.training_env.save(str(Path(self.best_model_save_path) / "best_vecnorm.pkl"))
        return res


def main() -> int:
    args = parse_args()
    run_name = f"{args.aircraft}_{args.task}_ppo" + (f"_{args.tag}" if args.tag else "")
    out_dir = POLICIES_DIR / run_name
    if out_dir.exists():
        print(f"[WARN] Overwriting existing policy dir: {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    train_env = DummyVecEnv(
        [
            make_env(
                args.aircraft, args.task, args.max_steps, args.crosswind, args.crosswind_range,
                args.slew_limited, args.seed, i,
            )
            for i in range(args.n_envs)
        ]
    )
    train_env = VecNormalize(train_env, norm_obs=True, norm_reward=False, clip_obs=5.0)

    eval_cw_cycle = (
        (-args.crosswind_range, -0.5 * args.crosswind_range, 0.0, 0.5 * args.crosswind_range, args.crosswind_range)
        if args.crosswind_range > 0.0
        else None
    )
    eval_env = DummyVecEnv(
        [
            make_env(
                args.aircraft, args.task, args.max_steps, args.crosswind, 0.0,
                args.slew_limited, args.seed + 5000, 0,
                crosswind_cycle=eval_cw_cycle,
            )
        ]
    )
    eval_env = VecNormalize(eval_env, norm_obs=True, norm_reward=False, clip_obs=5.0, training=False)

    eval_cb = SyncNormEvalCallback(
        eval_env,
        best_model_save_path=str(out_dir),
        log_path=str(out_dir),
        eval_freq=max(2000, args.timesteps // (10 * args.n_envs)),
        n_eval_episodes=10 if eval_cw_cycle else 5,
        deterministic=True,
        verbose=0,
    )

    model = PPO(
        "MlpPolicy",
        train_env,
        learning_rate=args.lr,
        n_steps=512,
        batch_size=256,
        n_epochs=8,
        gamma=0.99,
        gae_lambda=0.95,
        clip_range=0.2,
        ent_coef=args.ent_coef,
        policy_kwargs={"net_arch": [128, 128]},
        seed=args.seed,
        device=args.device,
        verbose=0,
    )

    t0 = time.perf_counter()
    print(f"[TRAIN] {run_name} | timesteps={args.timesteps:,} | n_envs={args.n_envs} | device={args.device}")
    model.learn(total_timesteps=args.timesteps, callback=eval_cb)
    elapsed = time.perf_counter() - t0

    model.save(str(out_dir / "final_model"))
    train_env.save(str(out_dir / "vecnorm.pkl"))

    meta = {
        "run_name": run_name,
        "aircraft": args.aircraft,
        "task": args.task,
        "timesteps": args.timesteps,
        "n_envs": args.n_envs,
        "max_steps": args.max_steps,
        "crosswind_mps": args.crosswind,
        "crosswind_range_mps": args.crosswind_range,
        "slew_limited": bool(args.slew_limited),
        "seed": args.seed,
        "lr": args.lr,
        "device": args.device,
        "elapsed_sec": round(elapsed, 2),
        "steps_per_sec": round(args.timesteps / max(elapsed, 1e-6), 1),
    }
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"[DONE] Saved {out_dir} in {elapsed:.1f} s ({meta['steps_per_sec']:.0f} steps/s)")

    train_env.close()
    eval_env.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
