"""Curate 20 Hz SYNC-PILOT flight JSONL logs into leak-free ML datasets (Phase DT-4).

Pipeline:
  logs/flight_*.jsonl -> filter (drop idle, crashes, pure AI frames, NaN/Inf)
                      -> build exact 18-D obs matching `ai/autonomy_server.py`
                      -> map `appliedCtrl` (default) or `humanCtrl` -> [-1, 1]^4 action
                      -> split strictly by `flight_id` (train / val / test)
                      -> compute train-only normalization stats (VecNormalize-compatible)
                      -> save train.npz, val.npz, test.npz, stats.json, report.md, summary.png

Usage:
    python ai/build_dataset.py --input-dir logs --out-dir data/da40_bc --aircraft da40
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai.autonomy_server import build_obs_from_state  # noqa: E402
from shared.protocol import clamp  # noqa: E402


def _extract_action(sample: dict[str, Any], action_source: str) -> tuple[np.ndarray, np.ndarray] | None:
    """Return (4-D action [-1,1], 4-D aux [flap_norm, gear01, left_brake, right_brake]) or None if invalid/NaN."""
    if action_source == "applied":
        c = sample.get("appliedCtrl")
        if not isinstance(c, dict):
            return None
        req = ("elevatorCmd", "aileronCmd", "rudderCmd", "throttle01")
        if not all(k in c for k in req):
            return None
        raw_vals = [float(c["elevatorCmd"]), float(c["aileronCmd"]), float(c["rudderCmd"]), float(c["throttle01"])]
        if not all(math.isfinite(v) for v in raw_vals):
            return None
        pitch, roll, yaw, thr = -raw_vals[0], raw_vals[1], -raw_vals[2], raw_vals[3]
    else:
        c = sample.get("humanCtrl") or sample.get("ctrl")
        if not isinstance(c, dict):
            return None
        raw_vals = [
            float(c.get("pitchCmd", 0.0)),
            float(c.get("rollCmd", 0.0)),
            float(c.get("yawCmd", 0.0)),
            float(c.get("throttle01", 0.0)),
        ]
        if not all(math.isfinite(v) for v in raw_vals):
            return None
        pitch, roll, yaw, thr = raw_vals

    aux_raw = [
        float(c.get("flapDeg", 0.0)),
        float(c.get("gearTarget", 1.0)),
        float(c.get("leftBrake", 0.0)),
        float(c.get("rightBrake", 0.0)),
    ]
    if not all(math.isfinite(v) for v in aux_raw):
        return None

    act = np.array(
        [
            clamp(pitch, -1.0, 1.0),
            clamp(roll, -1.0, 1.0),
            clamp(yaw, -1.0, 1.0),
            clamp(2.0 * thr - 1.0, -1.0, 1.0),
        ],
        dtype=np.float32,
    )
    aux = np.array(
        [
            clamp(aux_raw[0] / 40.0, 0.0, 1.0),
            clamp(aux_raw[1], 0.0, 1.0),
            clamp(aux_raw[2], 0.0, 1.0),
            clamp(aux_raw[3], 0.0, 1.0),
        ],
        dtype=np.float32,
    )
    return act, aux


def _parse_flight_file(
    path: Path,
    aircraft: str,
    task: str,
    action_source: str,
    include_ground: bool,
    include_crashed: bool,
    include_ai: bool,
    allowed_phases: set[str] | None,
) -> tuple[str, dict[str, Any] | None]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue

    saw_crash = any(r.get("type") == "crash" for r in rows)
    outcome = "CRASH" if saw_crash else "UNKNOWN"
    for r in rows:
        if r.get("type") == "session_stop" and not saw_crash:
            outcome = str(r.get("data", {}).get("outcome", "UNKNOWN"))
    if (not include_crashed) and outcome == "CRASH":
        return path.stem, None

    obs_list: list[np.ndarray] = []
    act_list: list[np.ndarray] = []
    aux_list: list[np.ndarray] = []
    step_list: list[int] = []
    phases: list[str] = []
    wind_n: list[float] = []
    agl_m: list[float] = []
    flight_id = path.stem
    prev_action = np.zeros(4, dtype=np.float32)
    _state_req = ("pitchRad", "rollDeg", "speedMps", "aglM", "verticalSpeedFpm", "aoaDeg", "betaDeg", "headingDeg", "pRadSec", "qRadSec", "rRadSec")

    for r in rows:
        if r.get("type") != "telemetry" or not isinstance(r.get("data"), dict):
            continue
        st = r["data"]
        if str(st.get("aircraftId", "")) != aircraft:
            continue
        flight_id = str(r.get("flightId", flight_id))
        phase = str(r.get("phase", "")).upper()
        if (not include_ground) and (phase == "GROUND_IDLE" or bool(st.get("onGround", False))):
            continue
        if allowed_phases is not None and phase not in allowed_phases:
            continue
        mode_s = str(st.get("autonomyMode", "MANUAL")).upper()
        alpha_s = float(st.get("autonomyAlpha", 0.0))
        if (not include_ai) and (mode_s == "AUTO_RECOVER" or (mode_s in ("SHARED", "ASSIST") and alpha_s > 0.0 and not bool(st.get("overrideActive", False)))):
            continue

        # Validate raw state finiteness BEFORE build_obs_from_state() calls nan_to_num
        if not all(isinstance(st.get(k), (int, float)) and math.isfinite(float(st[k])) for k in _state_req if k in st):
            continue
        extracted = _extract_action(r, action_source)
        if extracted is None:
            continue
        act, aux = extracted

        pa = r.get("prevAction")
        if isinstance(pa, list) and len(pa) == 4 and all(isinstance(x, (int, float)) and math.isfinite(float(x)) for x in pa):
            prev_action = np.clip(np.asarray(pa, dtype=np.float32), -1.0, 1.0)

        t_alt_raw = r.get("targetAltM")
        t_alt = float(t_alt_raw) if isinstance(t_alt_raw, (int, float)) and math.isfinite(float(t_alt_raw)) else (65.0 if task == "ils_approach" else 300.0)
        t_hdg_raw = r.get("targetHdgDeg")
        t_hdg = float(t_hdg_raw) if isinstance(t_hdg_raw, (int, float)) and math.isfinite(float(t_hdg_raw)) else 90.0
        obs = build_obs_from_state(st, aircraft, task, prev_action, target_alt_m=t_alt, target_hdg_deg=t_hdg)
        if not (np.all(np.isfinite(obs)) and np.all(np.isfinite(act)) and np.all(np.isfinite(aux))):
            continue

        obs_list.append(obs)
        act_list.append(act)
        aux_list.append(aux)
        step_list.append(int(r.get("step", len(step_list) * 6)))
        phases.append(phase or "UNKNOWN")
        wind_n.append(float(st.get("windNorthMps", 0.0)))
        agl_m.append(float(st.get("aglM", 0.0)))
        prev_action = act

    if len(obs_list) < 10:
        return flight_id, None

    return flight_id, {
        "flight_id": flight_id,
        "outcome": outcome,
        "obs": np.stack(obs_list, axis=0),
        "actions": np.stack(act_list, axis=0),
        "aux": np.stack(aux_list, axis=0),
        "steps": np.asarray(step_list, dtype=np.int32),
        "phases": phases,
        "wind_n": np.asarray(wind_n, dtype=np.float32),
        "agl_m": np.asarray(agl_m, dtype=np.float32),
    }


def _pack_split(flights: list[dict[str, Any]]) -> dict[str, np.ndarray]:
    if not flights:
        return {
            "obs": np.zeros((0, 18), dtype=np.float32),
            "actions": np.zeros((0, 4), dtype=np.float32),
            "aux": np.zeros((0, 4), dtype=np.float32),
            "steps": np.zeros((0,), dtype=np.int32),
            "flight_idx": np.zeros((0,), dtype=np.int32),
        }
    obs = np.concatenate([f["obs"] for f in flights], axis=0)
    act = np.concatenate([f["actions"] for f in flights], axis=0)
    aux = np.concatenate([f["aux"] for f in flights], axis=0)
    steps = np.concatenate([f["steps"] for f in flights], axis=0)
    fidx = np.concatenate([np.full(len(f["obs"]), i, dtype=np.int32) for i, f in enumerate(flights)], axis=0)
    return {"obs": obs, "actions": act, "aux": aux, "steps": steps, "flight_idx": fidx}


def build_dataset(
    input_dir: Path,
    out_dir: Path,
    aircraft: str = "da40",
    task: str = "ils_approach",
    action_source: str = "applied",
    include_ground: bool = False,
    include_crashed: bool = False,
    include_ai: bool = False,
    phases: str = "",
    seed: int = 42,
) -> dict[str, Any]:
    allowed_phases = {p.strip().upper() for p in phases.split(",") if p.strip()} if phases.strip() else None
    files = sorted(Path(input_dir).glob("flight_*.jsonl"))
    flights: list[dict[str, Any]] = []
    phase_counts: Counter[str] = Counter()
    outcome_counts: Counter[str] = Counter()

    for fp in files:
        _, parsed = _parse_flight_file(
            fp, aircraft, task, action_source, include_ground, include_crashed, include_ai, allowed_phases
        )
        if parsed is None:
            continue
        flights.append(parsed)
        phase_counts.update(parsed["phases"])
        outcome_counts[parsed["outcome"]] += 1

    if not flights:
        raise RuntimeError(f"No usable {aircraft} flight logs found in {input_dir}")

    # Strict flight-level split (zero adjacent-frame leakage!)
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(flights)).tolist()
    ordered = [flights[i] for i in order]
    n_f = len(ordered)
    if n_f >= 4:
        n_val = max(1, int(round(0.15 * n_f)))
        n_test = max(1, int(round(0.15 * n_f)))
        n_train = max(1, n_f - n_val - n_test)
        tr_flights = ordered[:n_train]
        va_flights = ordered[n_train : n_train + n_val]
        te_flights = ordered[n_train + n_val :]
    elif n_f == 3:
        tr_flights, va_flights, te_flights = ordered[:1], ordered[1:2], ordered[2:3]
    else:
        # Small smoke-test fallback: split temporally by contiguous block within each flight
        tr_flights, va_flights, te_flights = [], [], []
        for f in ordered:
            n = len(f["obs"])
            i1, i2 = max(1, int(0.7 * n)), max(2, int(0.85 * n))
            for dst, lo, hi in ((tr_flights, 0, i1), (va_flights, i1, i2), (te_flights, i2, n)):
                if hi > lo:
                    dst.append({"obs": f["obs"][lo:hi], "actions": f["actions"][lo:hi], "aux": f["aux"][lo:hi], "steps": f["steps"][lo:hi]})

    tr = _pack_split(tr_flights)
    va = _pack_split(va_flights)
    te = _pack_split(te_flights)

    # Normalization stats computed ONLY on training split
    obs_mean = np.mean(tr["obs"], axis=0).astype(np.float32)
    obs_var = (np.var(tr["obs"], axis=0) + 1e-6).astype(np.float32)

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out_dir / "train.npz", **tr)
    np.savez_compressed(out_dir / "val.npz", **va)
    np.savez_compressed(out_dir / "test.npz", **te)

    total_samples = int(len(tr["obs"]) + len(va["obs"]) + len(te["obs"]))
    all_wind = np.concatenate([f["wind_n"] for f in flights])
    all_agl = np.concatenate([f["agl_m"] for f in flights])
    stats = {
        "aircraft": aircraft,
        "task": task,
        "action_source": action_source,
        "sample_hz": 20,
        "flights_total": n_f,
        "split_flights": {"train": len(tr_flights), "val": len(va_flights), "test": len(te_flights)},
        "split_samples": {"train": int(len(tr["obs"])), "val": int(len(va["obs"])), "test": int(len(te["obs"]))},
        "total_samples": total_samples,
        "total_minutes": round(total_samples / (20.0 * 60.0), 2),
        "phase_counts": dict(phase_counts),
        "outcome_counts": dict(outcome_counts),
        "wind_n_min_max": [round(float(np.min(all_wind)), 2), round(float(np.max(all_wind)), 2)],
        "agl_min_max_m": [round(float(np.min(all_agl)), 2), round(float(np.max(all_agl)), 2)],
        "obs_mean": obs_mean.tolist(),
        "obs_var": obs_var.tolist(),
        "epsilon": 1e-8,
        "clip_obs": 5.0,
    }
    (out_dir / "stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")

    md = [
        "# SYNC-PILOT Dataset Health Report",
        "",
        f"- **Aircraft / Task:** `{aircraft}` / `{task}` (`action_source={action_source}`)",
        f"- **Flights:** `{n_f}` (train `{len(tr_flights)}`, val `{len(va_flights)}`, test `{len(te_flights)}`)",
        f"- **Samples (`20 Hz`):** `{total_samples:,}` (**`{stats['total_minutes']:.2f} min`**)",
        f"- **Crosswind Range (m/s):** `{stats['wind_n_min_max']}`",
        f"- **AGL Range (m):** `{stats['agl_min_max_m']}`",
        f"- **Phases:** `{dict(phase_counts)}`",
        f"- **Outcomes:** `{dict(outcome_counts)}`",
    ]
    (out_dir / "dataset_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # Summary diagnostic plot
    fig, axes = plt.subplots(2, 2, figsize=(9, 6))
    for i, lbl in enumerate(("Pitch", "Roll", "Yaw", "Throttle")):
        ax = axes[i // 2][i % 2]
        ax.hist(tr["actions"][:, i], bins=30, alpha=0.8, color="tab:blue")
        ax.set_title(f"Train Action: {lbl}")
        ax.set_xlim(-1.05, 1.05)
        ax.grid(True, alpha=0.25)
    fig.suptitle(f"{aircraft.upper()} Dataset ({total_samples:,} frames, {n_f} flights)")
    fig.tight_layout()
    fig.savefig(out_dir / "dataset_summary.png", dpi=110)
    plt.close(fig)
    return stats


def main() -> int:
    p = argparse.ArgumentParser(description="Build leak-free ML dataset from recorded 20 Hz flight JSONLs.")
    p.add_argument("--input-dir", default=str(REPO_ROOT / "logs"))
    p.add_argument("--out-dir", required=True)
    p.add_argument("--aircraft", default="da40")
    p.add_argument("--task", default="ils_approach")
    p.add_argument("--action-source", default="applied", choices=["applied", "human"])
    p.add_argument("--include-ground", action="store_true")
    p.add_argument("--include-crashed", action="store_true")
    p.add_argument("--include-ai", action="store_true")
    p.add_argument("--phases", default="", help="Optional comma-separated phase filter (e.g. APPROACH,FLARE)")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()

    stats = build_dataset(
        Path(args.input_dir),
        Path(args.out_dir),
        aircraft=args.aircraft,
        task=args.task,
        action_source=args.action_source,
        include_ground=args.include_ground,
        include_crashed=args.include_crashed,
        include_ai=args.include_ai,
        phases=args.phases,
        seed=args.seed,
    )
    print(json.dumps({k: v for k, v in stats.items() if k not in ("obs_mean", "obs_var")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
