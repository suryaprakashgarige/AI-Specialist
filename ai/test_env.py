"""Verification & throughput benchmark for headless JSBSimFlightEnv + SB3 CUDA."""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
import torch
from gymnasium.utils.env_checker import check_env
from stable_baselines3 import PPO

from ai.envs import JSBSimFlightEnv


def main() -> None:
    print(f"[INFO] torch={torch.__version__} cuda={torch.cuda.is_available()}")
    if torch.cuda.is_available():
        print(f"[INFO] GPU={torch.cuda.get_device_name(0)}")

    for aid in ("da40", "a320"):
        env = JSBSimFlightEnv(aircraft_id=aid, task="ils_approach")
        check_env(env, skip_render_check=True)
        obs, _ = env.reset(seed=42)
        assert obs.shape == (18,) and np.all(np.isfinite(obs))

        # Benchmark headless throughput (20 Hz agent steps => 1 sim-sec = 20 steps)
        n_steps = 400
        t0 = time.perf_counter()
        for _ in range(n_steps):
            _, _, term, trunc, _ = env.step(np.array([0.0, 0.0, 0.0, 0.0], dtype=np.float32))
            if term or trunc:
                env.reset(seed=42)
        dt = time.perf_counter() - t0
        sim_sec = n_steps * (env.substeps / 120.0)
        print(f"[BENCH] {aid:4s}: {n_steps} env steps in {dt:.3f} s ({n_steps/dt:.0f} steps/s, {sim_sec/dt:.1f}x real-time)")
        env.close()

    # Short SB3 PPO smoke test (256 steps on CPU/CUDA policy) to prove end-to-end RL loop works
    env = JSBSimFlightEnv(aircraft_id="da40", task="attitude_hold", max_steps=120)
    model = PPO("MlpPolicy", env, n_steps=128, batch_size=64, n_epochs=2, verbose=0, device="cuda" if torch.cuda.is_available() else "cpu")
    model.learn(total_timesteps=256)
    obs, _ = env.reset(seed=7)
    action, _ = model.predict(obs, deterministic=True)
    assert action.shape == (4,) and np.all(np.isfinite(action))
    env.close()
    print("[PASS] Gymnasium check_env + headless throughput + SB3 PPO smoke test PASSED.")


if __name__ == "__main__":
    main()
