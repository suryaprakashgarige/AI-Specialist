"""Phase 6 Controlled Ablation Study & Report Generator for SYNC-PILOT (ACSD44).

Evaluates 5 control modes across identical seeded JSBSim scenarios (calm + crosswind
+ perturbed approach attitudes) and exports CSVs, JSON summary, and matplotlib plots
to `logs/ablation/`:
  1. Manual (sim_human_proxy) — noisy PD student-pilot proxy (explicitly labeled)
  2. AI-Only                  — PPO policy (auto-selects _cw in |wind| > 0.5 m/s)
  3. Fixed-Alpha Shared       — constant alpha=0.50 blend with override cooldown
  4. Cognitive Shared         — adaptive W(t) -> alpha(t) + AUTO_RECOVER safety net
  5. Cognitive Shared + HITL  — runs online HG-DAgger + 3-scenario safety gate

Usage:
    python ai/ablation.py --episodes 10
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai.autonomy_server import AutonomyManager, PolicyAutopilot  # noqa: E402
from ai.cognitive_estimator import CognitiveEstimator  # noqa: E402
from ai.envs import JSBSimFlightEnv  # noqa: E402
from ai.hitl_learner import InterventionBuffer, OnlineHITLLearner  # noqa: E402
from ai.shared_autonomy import SharedAutonomyArbiter  # noqa: E402
from shared.protocol import AIRCRAFT_SPECS, AutonomyMode, ControlFrame, clamp  # noqa: E402

OUT_DIR = REPO_ROOT / "logs" / "ablation"
MODES = [
    "Manual (Proxy)",
    "AI-Only",
    "Fixed-Alpha (0.5)",
    "Cognitive Shared",
    "Cog Shared + HITL",
]
CROSSWIND_SCHEDULE = (-3.0, -2.0, 0.0, 2.0, 3.0)


def _state_from_env(env: JSBSimFlightEnv) -> dict[str, Any]:
    f = env.fdm
    from shared.protocol import FT_TO_M, KTS_TO_MPS, latlon_to_xz

    x, z = latlon_to_xz(f["position/lat-geod-deg"], f["position/long-gc-deg"])
    agl_m = max(0.0, f["position/h-agl-ft"] * FT_TO_M - float(env.cfg["rest_agl"]))
    loc_deg, gs_deg = env._compute_ils_errors_deg(x, z, agl_m)
    aoa_deg = float(f["aero/alpha-deg"])
    return {
        "aircraftId": env.aircraft_id,
        "onGround": env._on_ground(),
        "x": float(x),
        "z": float(z),
        "aglM": float(agl_m),
        "speedMps": max(0.0, float(f["velocities/vc-kts"] * KTS_TO_MPS)),
        "verticalSpeedFpm": float(-f["velocities/v-down-fps"] * 60.0),
        "pitchRad": float(f["attitude/theta-rad"]),
        "rollDeg": float(f["attitude/phi-deg"]),
        "headingDeg": float(f["attitude/psi-deg"]),
        "pRadSec": float(f["velocities/p-rad_sec"]),
        "qRadSec": float(f["velocities/q-rad_sec"]),
        "rRadSec": float(f["velocities/r-rad_sec"]),
        "aoaDeg": aoa_deg,
        "betaDeg": float(f["aero/beta-deg"]),
        "stallMargin": clamp((15.5 - aoa_deg) / 15.5, 0.0, 1.5),
        "ilsGsErrDeg": float(gs_deg),
        "ilsLocErrDeg": float(loc_deg),
        "windNorthMps": float(env.active_crosswind_mps),
        "windEastMps": 0.0,
        "flapDeg": float(f["fcs/flap-pos-deg"]),
        "gear01": float(f["gear/gear-pos-norm"]),
    }


def _sim_human_proxy(
    st: dict[str, Any],
    rng: np.random.Generator,
    noise_std: float = 0.06,
    gain_scale: float = 1.0,
) -> dict[str, Any]:
    """Noisy PD student-pilot proxy (explicitly labeled; NOT human-subject data)."""
    aid = st["aircraftId"]
    v_ref = float(AIRCRAFT_SPECS[aid]["approach_mps"])
    # Mild tracking with realistic crosswind crab lag & jitter
    gs = float(st["ilsGsErrDeg"])
    loc = float(st["ilsLocErrDeg"])
    phi = float(st["rollDeg"])
    theta_deg = math.degrees(float(st["pitchRad"]))
    hdg_err = ((90.0 - float(st["headingDeg"]) + 180.0) % 360.0) - 180.0
    spd_err = float(st["speedMps"]) - v_ref

    tgt_theta = clamp(2.2 - 1.2 * gs, -6.0, 9.0)
    if st["aglM"] < (12.0 if aid in ("a320", "a320neo") else 8.0):
        tgt_theta = 6.5
    tgt_phi = clamp(-2.0 * loc + 0.45 * hdg_err, -20.0, 20.0)

    pitch = gain_scale * clamp((tgt_theta - theta_deg) * 0.06, -0.5, 0.5) + float(rng.normal(0.0, noise_std))
    roll = gain_scale * clamp((tgt_phi - phi) * 0.025, -0.5, 0.5) + float(rng.normal(0.0, noise_std))
    yaw = gain_scale * clamp(hdg_err * 0.015, -0.35, 0.35) + float(rng.normal(0.0, noise_std * 0.5))
    thr = clamp(0.36 - 0.03 * spd_err - 0.02 * gs + float(rng.normal(0.0, noise_std * 0.4)), 0.0, 1.0)
    return {
        "source": "sim_human_proxy",
        "pitchCmd": clamp(pitch, -1.0, 1.0),
        "rollCmd": clamp(roll, -1.0, 1.0),
        "yawCmd": clamp(yaw, -1.0, 1.0),
        "throttle01": thr,
        "flapDeg": float(AIRCRAFT_SPECS[aid]["approach_flap_deg"]),
        "gearTarget": 1.0,
        "override_flag": False,
    }


def _expert_crab_demo(st: dict[str, Any]) -> np.ndarray:
    """Clean PD crosswind-crabbing correction used strictly for automated HITL buffer demo."""
    aid = st["aircraftId"]
    v_ref = float(AIRCRAFT_SPECS[aid]["approach_mps"])
    loc = float(st["ilsLocErrDeg"])
    gs = float(st["ilsGsErrDeg"])
    phi = float(st["rollDeg"])
    th = math.degrees(float(st["pitchRad"]))
    hdg_err = ((90.0 - float(st["headingDeg"]) + 180.0) % 360.0) - 180.0
    tgt_hdg_err = clamp(-3.2 * loc, -14.0, 14.0)
    tgt_phi = clamp((tgt_hdg_err + hdg_err) * 0.55, -18.0, 18.0)
    tgt_th = 6.5 if st["aglM"] < (12.0 if aid in ("a320", "a320neo") else 8.0) else clamp(2.5 - 1.3 * gs, -5.0, 8.5)
    p = clamp((tgt_th - th) * 0.09, -0.5, 0.5)
    r = clamp((tgt_phi - phi) * 0.04, -0.5, 0.5)
    y = clamp((tgt_hdg_err) * 0.025, -0.4, 0.4)
    t = clamp(2.0 * (0.36 - 0.04 * (st["speedMps"] - v_ref)) - 1.0, -1.0, 1.0)
    return np.array([p, r, y, t], dtype=np.float32)


def run_mode(
    aircraft_id: str,
    mode_label: str,
    episodes: int,
    seed_base: int,
    mgr: AutonomyManager,
    override_pol: PolicyAutopilot | None = None,
    record_trace_cw: float | None = None,
    base_cw_pol: PolicyAutopilot | None = None,
) -> tuple[dict[str, Any], list[dict[str, float]]]:
    max_steps = 820 if aircraft_id == "da40" else 600
    gs_sq: list[float] = []
    loc_sq: list[float] = []
    td_fpms: list[float] = []
    td_cls: list[float] = []
    workloads: list[float] = []
    alphas: list[float] = []
    latencies: list[float] = []
    reversals = 0
    total_steps = 0
    override_steps = 0
    landed = 0
    on_rwy = 0
    unsafe = 0
    trace: list[dict[str, float]] = []

    for ep in range(episodes):
        cw = CROSSWIND_SCHEDULE[ep % len(CROSSWIND_SCHEDULE)]
        rng = np.random.default_rng(seed_base + ep * 37)
        env = JSBSimFlightEnv(
            aircraft_id=aircraft_id,
            task="ils_approach",
            max_steps=max_steps,
            crosswind_mps=cw,
            perturb_reset=True,
            slew_limited=True,
        )
        env.reset(seed=seed_base + ep)
        est = CognitiveEstimator(window_sec=3.0, rate_hz=20.0)
        arb = SharedAutonomyArbiter(fixed_alpha=0.50 if mode_label == "Fixed-Alpha (0.5)" else None)
        prev_applied = np.array([0.0, 0.0, 0.0, 2.0 * float(env.fdm["fcs/throttle-cmd-norm[0]"]) - 1.0], dtype=np.float32)
        prev_p_sign = 0

        capture_trace = (record_trace_cw is not None and not trace and abs(cw - record_trace_cw) < 1e-6)
        done = False
        info: dict[str, Any] = {}
        step_i = 0
        while not done:
            st = _state_from_env(env)
            hu = _sim_human_proxy(st, rng, noise_std=0.075 if mode_label != "AI-Only" else 0.0)
            hu_cf = ControlFrame.from_legacy_msg(hu, source="sim_human_proxy")
            w_est = est.update(st, hu, dt=0.05)

            if abs(hu["rollCmd"]) > 0.08:
                s = 1 if hu["rollCmd"] > 0 else -1
                if prev_p_sign != 0 and s != prev_p_sign:
                    reversals += 1
                prev_p_sign = s

            ai_cf = None
            lat_ms = 0.0
            if mode_label != "Manual (Proxy)":
                if override_pol is not None:
                    pol = override_pol
                elif base_cw_pol is not None:
                    pol = base_cw_pol
                else:
                    pol = mgr.get_policy(aircraft_id, "ils_approach", prefer_cw=True)
                if pol is not None:
                    # Feed actual previously applied action and let env enforce single slew limit
                    ai_cf, _, lat_ms = pol.predict(st, prev_applied, slew_limit=False)
                    latencies.append(lat_ms)

            if mode_label == "Manual (Proxy)":
                out_cf = hu_cf
                alpha = 0.0
                ov = False
            elif mode_label == "AI-Only":
                out_cf = ai_cf if ai_cf is not None else hu_cf
                alpha = 1.0
                ov = False
            elif mode_label == "Fixed-Alpha (0.5)":
                out_cf, dec = arb.blend(AutonomyMode.SHARED, hu_cf, ai_cf, w_est, dt=0.05, allow_auto_recover=False)
                alpha = dec.alpha
                ov = dec.override_active
            else:  # Cognitive Shared or Cog Shared + HITL
                out_cf, dec = arb.blend(AutonomyMode.SHARED, hu_cf, ai_cf, w_est, dt=0.05, allow_auto_recover=True)
                alpha = dec.alpha
                ov = dec.override_active

            act = np.array([out_cf.pitch, out_cf.roll, out_cf.yaw, 2.0 * out_cf.throttle - 1.0], dtype=np.float32)
            _, _, term, trunc, info = env.step(act)
            prev_applied = env.prev_action.copy()
            gs_sq.append(float(info["gs_deg"]) ** 2)
            loc_sq.append(float(info["loc_deg"]) ** 2)
            workloads.append(w_est.workload)
            alphas.append(alpha)
            if ov:
                override_steps += 1
            total_steps += 1
            step_i += 1
            if capture_trace:
                trace.append({
                    "t": round(step_i * 0.05, 2),
                    "alpha": round(alpha, 4),
                    "workload": round(w_est.workload, 4),
                    "risk": round(w_est.risk, 4),
                    "loc_deg": round(float(info["loc_deg"]), 3),
                })
            done = bool(term or trunc)

        env.close()
        if info.get("unsafe"):
            unsafe += 1
        if info.get("landed"):
            landed += 1
            td_fpms.append(float(info.get("td_fpm", 0.0)))
            td_cls.append(abs(float(info.get("cl_err_m", 0.0))))
            if info.get("on_rwy"):
                on_rwy += 1

    summary = {
        "aircraft": aircraft_id,
        "mode": mode_label,
        "episodes": episodes,
        "gs_rmse_deg": round(math.sqrt(float(np.mean(gs_sq))), 3),
        "loc_rmse_deg": round(math.sqrt(float(np.mean(loc_sq))), 3),
        "mean_td_fpm": round(float(np.mean(td_fpms)), 1) if td_fpms else 0.0,
        "max_td_fpm": round(float(np.max(td_fpms)), 1) if td_fpms else 0.0,
        "mean_abs_td_cl_m": round(float(np.mean(td_cls)), 2) if td_cls else 0.0,
        "landed_rate": round(landed / max(1, episodes), 3),
        "on_rwy_rate": round(on_rwy / max(1, episodes), 3),
        "unsafe_rate": round(unsafe / max(1, episodes), 3),
        "mean_workload": round(float(np.mean(workloads)), 3),
        "mean_alpha": round(float(np.mean(alphas)), 3),
        "reversal_rate_hz": round(reversals / max(1e-6, total_steps * 0.05), 3),
        "override_rate": round(override_steps / max(1, total_steps), 3),
        "mean_latency_ms": round(float(np.mean(latencies)), 3) if latencies else 0.0,
    }
    return summary, trace


def collect_hitl_and_update(aircraft_id: str, mgr: AutonomyManager) -> tuple[PolicyAutopilot | None, PolicyAutopilot | None, dict[str, Any]]:
    pol = mgr.get_policy(aircraft_id, "ils_approach", prefer_cw=True)
    if pol is None:
        return None, None, {}
    buf = InterventionBuffer(max_size=1000)
    max_steps = 820 if aircraft_id == "da40" else 600
    for cw in (-3.0, 3.0):
        env = JSBSimFlightEnv(aircraft_id, "ils_approach", max_steps=max_steps, crosswind_mps=cw, perturb_reset=False, slew_limited=True)
        obs, _ = env.reset(seed=8800)
        prev = env.prev_action.copy()
        for k in range(120):
            st = _state_from_env(env)
            _, ai_act, _ = pol.predict(st, prev, slew_limit=False)
            demo = _expert_crab_demo(st)
            if k % 3 == 0:
                buf.add(obs, demo, ai_act, risk_score=0.6, aircraft_id=aircraft_id, policy_name=pol.run_name)
            obs, _, term, trunc, _ = env.step(demo)
            prev = env.prev_action.copy()
            if term or trunc:
                break
        env.close()

    # Load a separate copy so base policy cache stays untouched
    cand_pol = PolicyAutopilot(pol.run_dir)
    res = OnlineHITLLearner(lr=2e-4, epochs=12, min_samples=16).update(cand_pol, buf, run_gate=True, save_history=False)
    return pol, cand_pol, {
        "aircraft": aircraft_id,
        "policy": pol.run_name,
        "samples": res.samples_used,
        "loss_before": res.loss_before,
        "loss_after": res.loss_after,
        "gate_old_reward": res.gate_old_reward,
        "gate_new_reward": res.gate_new_reward,
        "gate_old_unsafe": res.gate_old_unsafe,
        "gate_new_unsafe": res.gate_new_unsafe,
        "promoted": res.promoted,
        "reason": res.reason,
    }


def make_plots(rows: list[dict[str, Any]], hitl_stats: list[dict[str, Any]], trace_rows: list[dict[str, float]]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.25})

    short_labels = ["Manual\n(Proxy)", "AI-Only", "Fixed\n(α=0.5)", "Cog\nShared", "Cog +\nHITL"]
    aircrafts = sorted(set(r["aircraft"] for r in rows))
    colors = {"da40": "#1f77b4", "a320": "#ff7f0e"}

    fig, axes = plt.subplots(2, 3, figsize=(13.5, 7.6))
    fig.suptitle("SYNC-PILOT Phase 6 Ablation Study (Seeded Mixed Crosswind -3..+3 m/s)", fontsize=13, fontweight="bold")

    metrics = [
        ("gs_rmse_deg", "Glideslope RMSE (deg) ↓", None),
        ("loc_rmse_deg", "Localizer RMSE (deg) ↓", None),
        ("on_rwy_rate", "On-Runway Landing Rate (%) ↑", 100.0),
        ("mean_td_fpm", "Mean Touchdown Sink (fpm) ↓", None),
        ("mean_workload", "Cognitive Workload Proxy W(t) ↓", None),
        ("unsafe_rate", "Unsafe / Violation Rate (%) ↓", 100.0),
    ]
    x = np.arange(len(MODES))
    w = 0.36
    for ax, (key, title, scale) in zip(axes.flat, metrics):
        for i, aid in enumerate(aircrafts):
            vals = []
            for m in MODES:
                match = [r for r in rows if r["aircraft"] == aid and r["mode"] == m]
                v = float(match[0][key]) if match else 0.0
                vals.append(v * (scale if scale else 1.0))
            offset = (i - 0.5 * (len(aircrafts) - 1)) * w
            ax.bar(x + offset, vals, width=w, label=aid.upper(), color=colors.get(aid, None))
        if key == "mean_td_fpm":
            ax.axhline(300, color="#2ca02c", linestyle="--", linewidth=1.0, label="Smooth (300)")
            ax.axhline(600, color="#d62728", linestyle="--", linewidth=1.0, label="Hard (600)")
            ax.set_ylim(0, 680)
        elif key == "on_rwy_rate":
            ax.set_ylim(0, 122)
        elif key == "unsafe_rate":
            vmax_u = max((float(r[key]) * 100.0 for r in rows), default=0.0)
            ax.set_ylim(0, max(12.0, vmax_u * 1.25))
            if vmax_u == 0.0:
                total_eps = sum(int(r["episodes"]) for r in rows)
                ax.text(2.0, 5.5, f"0.0% unsafe\n(all {total_eps} episodes)", ha="center", va="center", fontsize=9, color="#2ca02c", fontweight="bold")
        else:
            vmax = max((float(r[key]) * (scale if scale else 1.0) for r in rows), default=1.0)
            ax.set_ylim(0, max(0.1, vmax * 1.25))
        ax.set_title(title, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels(short_labels)
        ax.legend(fontsize=7.5, ncol=2, loc="upper right", framealpha=0.9)

    plt.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(OUT_DIR / "ablation_comparison.png", dpi=150)
    plt.close(fig)

    # Secondary figure: HITL gate delta + live Cognitive Shared authority trace
    fig2, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.2))
    fig2.suptitle("SYNC-PILOT Online HITL Safety Gate & Adaptive Authority Trace", fontsize=12, fontweight="bold")
    if hitl_stats:
        hx = np.arange(len(hitl_stats))
        ax1.bar(hx - 0.18, [h["gate_old_reward"] for h in hitl_stats], width=0.35, label="Pre-HITL", color="#7f7f7f")
        ax1.bar(hx + 0.18, [h["gate_new_reward"] for h in hitl_stats], width=0.35, label="Post-HITL", color="#17becf")
        max_y = max(max(h["gate_old_reward"], h["gate_new_reward"]) for h in hitl_stats)
        ax1.set_ylim(0, max_y * 1.28)
        for i, h in enumerate(hitl_stats):
            tag = "PASS" if h["promoted"] else "BLOCKED"
            ax1.text(i, max(h["gate_old_reward"], h["gate_new_reward"]) + max_y * 0.03, f"{tag}\nloss {h['loss_before']:.2f}→{h['loss_after']:.2f}", ha="center", va="bottom", fontsize=8, fontweight="bold")
        ax1.set_xticks(hx)
        ax1.set_xticklabels([h["aircraft"].upper() for h in hitl_stats])
        ax1.set_ylabel("3-Scenario Gate Mean Reward")
        ax1.set_title("HG-DAgger 3-Scenario Safety Gate")
        ax1.legend(loc="lower right", framealpha=0.9)
    if trace_rows:
        ts = [r["t"] for r in trace_rows]
        ax2.plot(ts, [r["workload"] for r in trace_rows], label="Workload W(t)", color="#ff7f0e", linewidth=1.8)
        ax2.plot(ts, [r["risk"] for r in trace_rows], label="Risk Score", color="#d62728", linestyle="--", linewidth=1.2)
        ax2.plot(ts, [r["alpha"] for r in trace_rows], label="AI Authority α(t)", color="#17becf", linewidth=2.0)
        ax2.set_ylim(-0.05, 1.05)
        ax2.set_xlabel("Approach Time (s)")
        ax2.set_ylabel("Normalized [0, 1]")
        ax2.set_title("DA40NG Crosswind (-3.0 m/s) Adaptive α(t)")
        ax2.legend()
    plt.tight_layout(rect=(0, 0, 1, 0.92))
    fig2.savefig(OUT_DIR / "ablation_hitl_gate.png", dpi=150)
    plt.close(fig2)


def main() -> int:
    p = argparse.ArgumentParser(description="Run Phase 6 SYNC-PILOT ablation suite.")
    p.add_argument("--episodes", type=int, default=10, help="Seeded episodes per (aircraft, mode)")
    p.add_argument("--seed", type=int, default=9500)
    args = p.parse_args()

    t0 = time.perf_counter()
    mgr = AutonomyManager()
    rows: list[dict[str, Any]] = []
    hitl_stats: list[dict[str, Any]] = []
    trace_da40: list[dict[str, float]] = []

    for aid in ("da40", "a320"):
        base_pol, cand_pol, h_stat = collect_hitl_and_update(aid, mgr)
        if h_stat:
            hitl_stats.append(h_stat)
            print(f"[HITL] {aid.upper()}: {h_stat}")
        for m in MODES:
            pol_ov = cand_pol if m == "Cog Shared + HITL" else None
            rec_cw = -3.0 if (aid == "da40" and m == "Cognitive Shared") else None
            res, tr = run_mode(aid, m, args.episodes, args.seed, mgr, override_pol=pol_ov, record_trace_cw=rec_cw, base_cw_pol=base_pol)
            rows.append(res)
            if tr:
                trace_da40 = tr
            print(
                f"[{aid.upper():4s}] {m:18s} | GS={res['gs_rmse_deg']:.2f}° LOC={res['loc_rmse_deg']:.2f}° "
                f"| onRwy={res['on_rwy_rate']*100:5.1f}% unsafe={res['unsafe_rate']*100:4.1f}% "
                f"| td={res['mean_td_fpm']:5.1f}fpm | W={res['mean_workload']:.2f} α={res['mean_alpha']:.2f} lat={res['mean_latency_ms']:.2f}ms"
            )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    csv_path = OUT_DIR / "ablation_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    summary = {"episodes_per_mode": args.episodes, "crosswinds_mps": list(CROSSWIND_SCHEDULE), "rows": rows, "hitl": hitl_stats}
    (OUT_DIR / "ablation_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    make_plots(rows, hitl_stats, trace_da40)
    print(f"[DONE] Saved CSV, JSON, and 2 PNG plots in {OUT_DIR} ({time.perf_counter() - t0:.1f} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
