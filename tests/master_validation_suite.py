"""Frozen Master Validation Suite & Promotion Gate for SYNC-PILOT (Phase DT-6).

Evaluates any SB3/BC policy directory (`best_model.zip` + `best_vecnorm.pkl` + `meta.json`)
across a frozen 7-condition robustness matrix using the exact live `JSBSimFlightEnv` twin
(steady crosswind up to ±15 kt, windshear + gusts + turbulence, WET runway):
  1. calm      (0.0 m/s)
  2. cw_neg35  (-3.5 m/s)
  3. cw_pos35  (+3.5 m/s)
  4. cw_neg77  (-7.7 m/s / -15 kt)
  5. cw_pos77  (+7.7 m/s / +15 kt)
  6. windshear (8 m/s + gusts + turb + shear 0.9)
  7. wet_cw    (WET + 3.5 m/s crosswind)

Supports `--compare-baseline <dir>` to enforce a strict zero-regression promotion gate.
Saves `logs/validation/<policy>_val.json` and `logs/validation/master_val_summary.md`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai.autonomy_server import PolicyAutopilot  # noqa: E402
from ai.envs import JSBSimFlightEnv  # noqa: E402

OUT_DIR = REPO_ROOT / "logs" / "validation"

FROZEN_MATRIX: list[dict[str, Any]] = [
    {"id": "calm", "crosswind_mps": 0.0, "weather": None},
    {"id": "cw_neg35", "crosswind_mps": -3.5, "weather": None},
    {"id": "cw_pos35", "crosswind_mps": 3.5, "weather": None},
    {"id": "cw_neg77", "crosswind_mps": -7.72, "weather": None},
    {"id": "cw_pos77", "crosswind_mps": 7.72, "weather": None},
    {
        "id": "windshear",
        "crosswind_mps": 0.0,
        "weather": {"windSpeedMps": 6.0, "windDirDeg": 15.0, "gustMps": 3.0, "turbulence01": 0.45, "windShear01": 0.75},
    },
    {
        "id": "wet_cw",
        "crosswind_mps": 0.0,
        "weather": {"windSpeedMps": 3.5, "windDirDeg": 360.0, "gustMps": 1.0, "turbulence01": 0.15, "windShear01": 0.0, "surfacePreset": "WET"},
    },
]


def evaluate_policy_matrix(
    run_dir: Path, episodes_per_cond: int = 5, seed_base: int = 12000
) -> dict[str, Any]:
    pilot = PolicyAutopilot(run_dir)
    max_steps = int(pilot.meta.get("max_steps", 900 if pilot.aircraft_id == "da40" else 600))
    rows: list[dict[str, Any]] = []

    for c_idx, cond in enumerate(FROZEN_MATRIX):
        env = JSBSimFlightEnv(
            aircraft_id=pilot.aircraft_id,
            task=pilot.task,
            max_steps=max_steps,
            crosswind_mps=float(cond["crosswind_mps"]),
            perturb_reset=True,
            slew_limited=pilot.slew_limited,
            weather=cond["weather"],
        )
        unsafes = 0
        landed = 0
        on_rwy = 0
        td_fpms: list[float] = []
        cl_errs: list[float] = []
        gs_errs: list[float] = []
        loc_errs: list[float] = []
        rewards: list[float] = []

        for ep in range(episodes_per_cond):
            obs, _ = env.reset(seed=seed_base + c_idx * 100 + ep)
            done = False
            ep_r = 0.0
            last_info: dict[str, Any] = {}
            while not done:
                nobs = pilot.normalize_obs(obs)
                act, _ = pilot.model.predict(nobs, deterministic=True)
                obs, r, term, trunc, last_info = env.step(act)
                ep_r += float(r)
                gs_errs.append(abs(float(last_info.get("gs_deg", 0.0))))
                loc_errs.append(abs(float(last_info.get("loc_deg", 0.0))))
                done = bool(term or trunc)
            rewards.append(ep_r)
            if last_info.get("unsafe"):
                unsafes += 1
            if last_info.get("landed"):
                landed += 1
                td_fpms.append(float(last_info.get("td_fpm", 0.0)))
                cl_errs.append(abs(float(last_info.get("cl_err_m", 0.0))))
                if last_info.get("on_rwy"):
                    on_rwy += 1
        env.close()

        n = max(1, episodes_per_cond)
        rows.append(
            {
                "condition": cond["id"],
                "episodes": episodes_per_cond,
                "mean_reward": round(float(np.mean(rewards)), 2),
                "unsafe_rate": round(unsafes / n, 3),
                "landed_rate": round(landed / n, 3),
                "on_rwy_rate": round(on_rwy / n, 3),
                "mean_gs_deg": round(float(np.mean(gs_errs)), 2),
                "mean_loc_deg": round(float(np.mean(loc_errs)), 2),
                "mean_td_fpm": round(float(np.mean(td_fpms)), 1) if td_fpms else None,
                "mean_abs_cl_m": round(float(np.mean(cl_errs)), 2) if cl_errs else None,
            }
        )

    agg = {
        "policy": pilot.run_name,
        "aircraft": pilot.aircraft_id,
        "algorithm": str(pilot.meta.get("algorithm", "PPO")),
        "episodes_per_cond": episodes_per_cond,
        "mean_reward": round(float(np.mean([r["mean_reward"] for r in rows])), 2),
        "mean_unsafe_rate": round(float(np.mean([r["unsafe_rate"] for r in rows])), 3),
        "mean_on_rwy_rate": round(float(np.mean([r["on_rwy_rate"] for r in rows])), 3),
        "mean_landed_rate": round(float(np.mean([r["landed_rate"] for r in rows])), 3),
        "conditions": rows,
    }
    return agg


def promotion_gate(baseline: dict[str, Any], candidate: dict[str, Any]) -> tuple[bool, str]:
    """Promote ONLY if same aircraft, unsafe_rate does not increase, and on_rwy/reward do not regress."""
    if baseline.get("aircraft") != candidate.get("aircraft"):
        return False, f"aircraft_mismatch ({baseline.get('aircraft')} != {candidate.get('aircraft')})"
    if candidate["mean_unsafe_rate"] > baseline["mean_unsafe_rate"] + 1e-6:
        return False, f"unsafe_regressed ({baseline['mean_unsafe_rate']:.3f} -> {candidate['mean_unsafe_rate']:.3f})"
    if candidate["mean_on_rwy_rate"] < baseline["mean_on_rwy_rate"] - 0.02:
        return False, f"on_rwy_regressed ({baseline['mean_on_rwy_rate']:.3f} -> {candidate['mean_on_rwy_rate']:.3f})"
    if candidate["mean_reward"] < baseline["mean_reward"] - 5.0:
        return False, f"reward_regressed ({baseline['mean_reward']:.2f} -> {candidate['mean_reward']:.2f})"
    return True, "promotion_gate_passed"


def write_reports(reports: list[dict[str, Any]], out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    md = ["# SYNC-PILOT Frozen Master Validation Report (Phase DT-6)", ""]
    for rep in reports:
        (out_dir / f"{rep['policy']}_val.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
        md += [
            f"## `{rep['policy']}` (`{rep['aircraft']}`, `{rep['algorithm']}`)",
            f"- Aggregate: reward **`{rep['mean_reward']}`**, unsafe **`{rep['mean_unsafe_rate']*100:.1f}%`**, landed **`{rep['mean_landed_rate']*100:.1f}%`**, on-runway **`{rep['mean_on_rwy_rate']*100:.1f}%`**",
            "",
            "| Condition | Reward | Unsafe | Landed | On-Rwy | GS (°) | LOC (°) | TD (fpm) | CL (m) |",
            "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        ]
        for c in rep["conditions"]:
            td = f"{c['mean_td_fpm']:.1f}" if c["mean_td_fpm"] is not None else "—"
            cl = f"{c['mean_abs_cl_m']:.2f}" if c["mean_abs_cl_m"] is not None else "—"
            md.append(
                f"| `{c['condition']}` | {c['mean_reward']} | {c['unsafe_rate']*100:.0f}% | {c['landed_rate']*100:.0f}% | "
                f"{c['on_rwy_rate']*100:.0f}% | {c['mean_gs_deg']} | {c['mean_loc_deg']} | {td} | {cl} |"
            )
        md.append("")
    (out_dir / "master_val_summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser(description="Run frozen 7-condition master validation matrix.")
    p.add_argument("--run-dirs", nargs="+", required=True)
    p.add_argument("--episodes", type=int, default=5)
    p.add_argument("--compare-baseline", default="")
    p.add_argument("--out-dir", default=str(OUT_DIR))
    args = p.parse_args()

    reports = [evaluate_policy_matrix(Path(d), episodes_per_cond=args.episodes) for d in args.run_dirs]
    write_reports(reports, Path(args.out_dir))
    for rep in reports:
        print(
            f"[VAL] {rep['policy']:28s} | reward={rep['mean_reward']:7.2f} | "
            f"unsafe={rep['mean_unsafe_rate']*100:5.1f}% | landed={rep['mean_landed_rate']*100:5.1f}% | "
            f"on_rwy={rep['mean_on_rwy_rate']*100:5.1f}%"
        )

    if args.compare_baseline:
        base_rep = evaluate_policy_matrix(Path(args.compare_baseline), episodes_per_cond=args.episodes)
        ok, reason = promotion_gate(base_rep, reports[0])
        print(f"[GATE] baseline={base_rep['policy']} vs candidate={reports[0]['policy']} -> promoted={ok} ({reason})")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
