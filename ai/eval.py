"""Seeded evaluation harness comparing zero-action baseline vs trained SB3 PPO policies."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv, VecNormalize

from ai.envs import JSBSimFlightEnv


def _evaluate(
    aircraft_id: str,
    task: str,
    episodes: int,
    max_steps: int,
    crosswind: float,
    seed_base: int,
    model_path: Path | None,
    vecnorm_path: Path | None,
    slew_limited: bool = False,
) -> dict:
    def _make():
        return JSBSimFlightEnv(
            aircraft_id=aircraft_id,
            task=task,
            max_steps=max_steps,
            crosswind_mps=crosswind,
            perturb_reset=True,
            slew_limited=slew_limited,
        )

    vec_env = DummyVecEnv([_make])
    model = None
    if model_path is not None and model_path.exists():
        if vecnorm_path is not None and vecnorm_path.exists():
            vec_env = VecNormalize.load(str(vecnorm_path), vec_env)
            vec_env.training = False
            vec_env.norm_reward = False
        model = PPO.load(str(model_path), env=vec_env, device="cpu")

    ep_rewards: list[float] = []
    ep_lens: list[int] = []
    gs_abs: list[float] = []
    loc_abs: list[float] = []
    phi_abs: list[float] = []
    unsafe_count = 0
    landed_count = 0
    on_rwy_count = 0
    td_fpms: list[float] = []
    td_cls: list[float] = []

    for ep in range(episodes):
        vec_env.seed(seed_base + ep)
        obs = vec_env.reset()
        ep_r = 0.0
        steps = 0
        done = False
        last_info: dict = {}
        while not done:
            if model is not None:
                action, _ = model.predict(obs, deterministic=True)
            else:
                action = np.zeros((1, 4), dtype=np.float32)
            obs, reward, dones, infos = vec_env.step(action)
            ep_r += float(reward[0])
            steps += 1
            last_info = infos[0]
            gs_abs.append(abs(float(last_info.get("gs_deg", 0.0))))
            loc_abs.append(abs(float(last_info.get("loc_deg", 0.0))))
            phi_abs.append(abs(float(last_info.get("phi_deg", 0.0))))
            done = bool(dones[0])
        ep_rewards.append(ep_r)
        ep_lens.append(steps)
        if last_info.get("unsafe"):
            unsafe_count += 1
        if last_info.get("landed"):
            landed_count += 1
            td_fpms.append(float(last_info.get("td_fpm", 0.0)))
            td_cls.append(abs(float(last_info.get("cl_err_m", 0.0))))
            if last_info.get("on_rwy"):
                on_rwy_count += 1

    vec_env.close()
    return {
        "policy": str(model_path.parent.name) if model_path is not None else "zero_action_baseline",
        "aircraft": aircraft_id,
        "task": task,
        "episodes": episodes,
        "crosswind_mps": crosswind,
        "mean_reward": round(float(np.mean(ep_rewards)), 2),
        "std_reward": round(float(np.std(ep_rewards)), 2),
        "mean_steps": round(float(np.mean(ep_lens)), 1),
        "mean_abs_gs_deg": round(float(np.mean(gs_abs)), 3),
        "mean_abs_loc_deg": round(float(np.mean(loc_abs)), 3),
        "mean_abs_phi_deg": round(float(np.mean(phi_abs)), 3),
        "unsafe_rate": round(unsafe_count / max(episodes, 1), 3),
        "landed_rate": round(landed_count / max(episodes, 1), 3),
        "on_rwy_rate": round(on_rwy_count / max(episodes, 1), 3),
        "mean_td_fpm": round(float(np.mean(td_fpms)), 1) if td_fpms else None,
        "max_td_fpm": round(float(np.max(td_fpms)), 1) if td_fpms else None,
        "mean_abs_td_cl_m": round(float(np.mean(td_cls)), 2) if td_cls else None,
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Evaluate zero-action baseline vs trained PPO policy.")
    p.add_argument("--run-dir", required=True, help="Directory inside ai/policies/ containing final_model.zip")
    p.add_argument("--episodes", type=int, default=20)
    p.add_argument("--crosswind", type=float, default=0.0)
    p.add_argument("--seed", type=int, default=9000)
    args = p.parse_args()

    run_dir = Path(args.run_dir)
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    model_path = run_dir / "best_model.zip"
    vecnorm_path = run_dir / "best_vecnorm.pkl"
    if not model_path.exists():
        model_path = run_dir / "final_model.zip"
        vecnorm_path = run_dir / "vecnorm.pkl"
    elif not vecnorm_path.exists():
        vecnorm_path = run_dir / "vecnorm.pkl"
        print(
            f"[WARN] {run_dir.name}: best_vecnorm.pkl missing; falling back to final vecnorm.pkl "
            f"(obs_rms may differ from best_model.zip)."
        )

    slew_limited = bool(meta.get("slew_limited", False))
    base = _evaluate(meta["aircraft"], meta["task"], args.episodes, meta["max_steps"], args.crosswind, args.seed, None, None, slew_limited=slew_limited)
    trained = _evaluate(meta["aircraft"], meta["task"], args.episodes, meta["max_steps"], args.crosswind, args.seed, model_path, vecnorm_path, slew_limited=slew_limited)

    report = {"baseline": base, "trained": trained}
    out_json = run_dir / "eval_report.json"
    out_csv = run_dir / "eval_report.csv"
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(base.keys()))
        w.writeheader()
        w.writerow(base)
        w.writerow(trained)

    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
