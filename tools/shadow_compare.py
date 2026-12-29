"""Shadow-Mode Residual Analyzer for SYNC-PILOT Digital Twin (Phase DT-3 -> DT-5).

Replays a recorded flight JSONL (or external OpenSky/DASHlink-style log) through a
fresh `JSBSimRunner` twin, computes synchronized state residuals (Δx, Δz, Δagl, Δspeed,
Δpitch, Δroll), and writes:
  - `shadow_report.json`
  - `shadow_report.md`
  - `shadow_residuals.png`

Usage:
    python tools/shadow_compare.py --log logs/flight_xxx.jsonl --out logs/shadow
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "sync_pilot_v1"))

import physics_server as ps  # noqa: E402
from sim_core.env_physics import CONTROL_SUBSTEPS  # noqa: E402


def _rmse(arr: list[float]) -> float:
    return float(np.sqrt(np.mean(np.square(arr)))) if arr else 0.0


def run_shadow_compare(log_path: Path, out_dir: Path, mode: str = "human_sas") -> dict[str, Any]:
    rows = [
        json.loads(line)
        for line in Path(log_path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    resets = [r for r in rows if r.get("type") == "reset"]
    samples = [r for r in rows if r.get("type") == "telemetry"]
    if not resets or len(samples) < 2:
        raise ValueError(f"Log {log_path} needs a reset event and >= 2 telemetry samples.")

    rv = resets[0]["data"]
    runner = ps.JSBSimRunner(auto_record=False)
    runner.load_aircraft(rv["aircraft"], {"turbSeed": 0, **rv["spawn"]}, airport_id=rv["airport"])
    if rv.get("surfaceOverride"):
        runner.surface_override = str(rv["surfaceOverride"])
    runner.sas_enabled = (mode == "human_sas")

    times: list[float] = []
    dx_list: list[float] = []
    dz_list: list[float] = []
    dagl_list: list[float] = []
    dspd_list: list[float] = []
    dpitch_list: list[float] = []
    droll_list: list[float] = []

    for i in range(len(samples) - 1):
        s = samples[i]
        if "weather" in s and isinstance(s["weather"], dict):
            runner.apply_weather(s["weather"])
        if mode == "human_sas" and "humanCtrl" in s:
            runner.apply_controls(s["humanCtrl"])
        elif "appliedCtrl" in s:
            app = s["appliedCtrl"]
            runner.ctrl.update({
                "throttle01": app["throttle01"],
                "pitchCmd": -app["elevatorCmd"],
                "rollCmd": app["aileronCmd"],
                "yawCmd": -app["rudderCmd"],
                "pitchTrim": app.get("pitchTrim", 0.0),
                "flapDeg": app["flapDeg"],
                "gearTarget": app["gearTarget"],
                "brake": app.get("brake", False),
                "leftBrake": app.get("leftBrake", 0.0),
                "rightBrake": app.get("rightBrake", 0.0),
            })
        elif "ctrl" in s:
            runner.apply_controls(s["ctrl"])
        runner.step(CONTROL_SUBSTEPS)

        ref = samples[i + 1]["data"]
        cur = runner.get_state(record=False)
        times.append(float(samples[i + 1].get("simTime", (i + 1) * 0.05)))
        dx_list.append(cur["x"] - ref["x"])
        dz_list.append(cur["z"] - ref["z"])
        dagl_list.append(cur["aglM"] - ref["aglM"])
        dspd_list.append(cur["speedMps"] - ref["speedMps"])
        dpitch_list.append(math.degrees(cur["pitchRad"] - ref["pitchRad"]))
        droll_raw = cur["rollDeg"] - ref["rollDeg"]
        droll_list.append((droll_raw + 180.0) % 360.0 - 180.0)

    pos_errs = [math.hypot(a, b) for a, b in zip(dx_list, dz_list)]
    summary = {
        "log": str(log_path),
        "aircraft": rv["aircraft"],
        "airport": rv["airport"],
        "mode": mode,
        "samples_compared": len(times),
        "duration_s": round(times[-1] - times[0], 2) if times else 0.0,
        "rmse_pos_m": round(_rmse(pos_errs), 5),
        "max_pos_m": round(max(pos_errs), 5),
        "rmse_agl_m": round(_rmse(dagl_list), 5),
        "rmse_speed_mps": round(_rmse(dspd_list), 5),
        "rmse_pitch_deg": round(_rmse(dpitch_list), 5),
        "rmse_roll_deg": round(_rmse(droll_list), 5),
    }

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "shadow_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    md = [
        "# SYNC-PILOT Shadow-Mode Residual Report",
        "",
        f"- **Log:** `{log_path}`",
        f"- **Aircraft / Airport:** `{summary['aircraft']}` @ `{summary['airport']}` (`mode={mode}`)",
        f"- **Samples:** `{summary['samples_compared']}` (`{summary['duration_s']} s`)",
        "",
        "| Metric | RMSE | Notes |",
        "| :--- | :---: | :--- |",
        f"| Horizontal Position (m) | `{summary['rmse_pos_m']:.5f}` | max `{summary['max_pos_m']:.5f} m` |",
        f"| Altitude AGL (m) | `{summary['rmse_agl_m']:.5f}` | |",
        f"| Airspeed (m/s) | `{summary['rmse_speed_mps']:.5f}` | |",
        f"| Pitch Angle (°) | `{summary['rmse_pitch_deg']:.5f}` | |",
        f"| Roll Angle (°) | `{summary['rmse_roll_deg']:.5f}` | |",
    ]
    (out_dir / "shadow_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    fig, axes = plt.subplots(3, 1, figsize=(9, 6), sharex=True)
    axes[0].plot(times, pos_errs, label="Horizontal err (m)")
    axes[0].plot(times, dagl_list, label="ΔAGL (m)")
    axes[0].set_ylabel("Meters")
    axes[0].legend(loc="upper left")
    axes[0].grid(True, alpha=0.3)

    axes[1].plot(times, dspd_list, color="tab:green", label="ΔIAS (m/s)")
    axes[1].set_ylabel("m/s")
    axes[1].legend(loc="upper left")
    axes[1].grid(True, alpha=0.3)

    axes[2].plot(times, dpitch_list, label="ΔPitch (°)")
    axes[2].plot(times, droll_list, label="ΔRoll (°)")
    axes[2].set_ylabel("Degrees")
    axes[2].set_xlabel("Sim Time (s)")
    axes[2].legend(loc="upper left")
    axes[2].grid(True, alpha=0.3)

    fig.suptitle(f"Shadow-Mode Residuals: {summary['aircraft']} ({mode})")
    fig.tight_layout()
    fig.savefig(out_dir / "shadow_residuals.png", dpi=120)
    plt.close(fig)
    return summary


def main() -> int:
    p = argparse.ArgumentParser(description="Shadow-mode residual comparison against a recorded flight JSONL.")
    p.add_argument("--log", required=True)
    p.add_argument("--out", default=str(REPO_ROOT / "logs" / "shadow"))
    p.add_argument("--mode", default="human_sas", choices=["human_sas", "applied"])
    args = p.parse_args()
    summary = run_shadow_compare(Path(args.log), Path(args.out), mode=args.mode)
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
