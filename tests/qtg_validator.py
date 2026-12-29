"""Part-60-inspired Automated Qualification Test Guide (QTG) Validator for SYNC-PILOT.

Validates:
  1. Diamond DA40 NG (`DA40NG.xml` + `engAE300.xml` + `prop_MTV6_190.xml`) at 1310 kg MTOM:
     - Approach trim (70 kt / -3 deg / flap 15)
     - Cruise fuel burn (~19.5 L/h @ 60% power Jet-A1)
     - Stall speeds Vs1 (clean) & Vs0 (landing flaps)
     - Takeoff ground roll (370-397 m AFM)
     - Climb rate (651-690 fpm AFM)
     - Landing ground roll (270-318 m AFM)
  2. Airbus A320neo (`A320neo.xml` + `LEAP1A26.xml` + `sim_core/fbw_a320.py`):
     - LEAP-1A26 SLS max thrust (27,120 lbf)
     - Approach trim (140 kt / -3 deg / flap 30)
     - Takeoff roll & rotation (< 11.5 deg wheel pitch)
     - FBW Normal Law protections (pitch +30/-15, bank 67, alpha-prot, Vmo, auto-trim)
     - FBW Flare Law transition (50 -> 30 ft RA)
     - FBW Alternate & Direct Law fault degradation

Outputs console Pass/Fail table + `logs/qtg/qtg_report.json` + `logs/qtg/qtg_report.md`.
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "sync_pilot_v1"))

import jsbsim  # noqa: E402
from shared.protocol import AIRPORTS, FT_TO_M, KTS_TO_MPS, M_TO_FT, xz_to_latlon  # noqa: E402
from sim_core.fbw_a320 import A320FBWComputer, FBWLaw  # noqa: E402

LOCAL_AIRCRAFT_DIR = str(REPO_ROOT / "sync_pilot_v1" / "aircraft")
LOCAL_ENGINE_DIR = str(REPO_ROOT / "sync_pilot_v1" / "engine")
OUT_DIR = REPO_ROOT / "logs" / "qtg"
SIM_HZ = 120


@dataclass
class QTGResult:
    aircraft: str
    test: str
    measured: str
    target: str
    tolerance: str
    passed: bool


def _load_fdm(model: str, local_engine: bool = True) -> jsbsim.FGFDMExec:
    f = jsbsim.FGFDMExec(jsbsim.get_default_root_dir())
    f.set_debug_level(0)
    f.set_aircraft_path(LOCAL_AIRCRAFT_DIR)
    if local_engine:
        f.set_engine_path(LOCAL_ENGINE_DIR)
    f.load_model(model)
    f.set_dt(1.0 / SIM_HZ)
    return f


def _init_airborne(f: jsbsim.FGFDMExec, vc_kts: float, alt_ft: float, flap_deg: float, gamma_deg: float = 0.0, gear: float = 1.0, rest_agl_m: float = 0.9044) -> None:
    lat, lon = xz_to_latlon(-2000.0, 210.0)
    f["ic/lat-geod-deg"] = lat
    f["ic/long-gc-deg"] = lon
    f["ic/terrain-elevation-ft"] = 0.0
    f["ic/h-agl-ft"] = alt_ft + rest_agl_m * M_TO_FT
    f["ic/psi-true-deg"] = 90.0
    f["ic/theta-deg"] = 2.0
    f["ic/phi-deg"] = 0.0
    f["ic/vc-kts"] = vc_kts
    f["ic/gamma-deg"] = gamma_deg
    f.run_ic()
    f["propulsion/set-running"] = -1
    f["fcs/mixture-cmd-norm"] = 1.0
    f["fcs/flap-cmd-norm"] = flap_deg / 40.0
    f["fcs/flap-pos-deg"] = flap_deg
    f["fcs/flap-pos-norm"] = flap_deg / 40.0
    f["gear/gear-cmd-norm"] = gear
    f["gear/gear-pos-norm"] = gear
    f["fcs/elevator-cmd-norm"] = 0.0
    f["fcs/aileron-cmd-norm"] = 0.0
    f["fcs/rudder-cmd-norm"] = 0.0
    f["fcs/left-brake-cmd-norm"] = 0.0
    f["fcs/right-brake-cmd-norm"] = 0.0
    f["fcs/center-brake-cmd-norm"] = 0.0
    f.do_trim(1)


def _init_ground(f: jsbsim.FGFDMExec, x: float, z: float, rest_agl_m: float, flap_deg: float = 0.0, settle_steps: int = 240) -> None:
    lat, lon = xz_to_latlon(x, z)
    f["ic/lat-geod-deg"] = lat
    f["ic/long-gc-deg"] = lon
    f["ic/terrain-elevation-ft"] = 0.0
    f["ic/h-agl-ft"] = rest_agl_m * M_TO_FT
    f["ic/psi-true-deg"] = 90.0
    f["ic/theta-deg"] = 0.0
    f["ic/phi-deg"] = 0.0
    f["ic/vc-kts"] = 0.0
    f["ic/u-fps"] = 0.0
    f["ic/v-fps"] = 0.0
    f["ic/w-fps"] = 0.0
    f.run_ic()
    f["propulsion/set-running"] = -1
    f["fcs/mixture-cmd-norm"] = 1.0
    f["fcs/flap-cmd-norm"] = flap_deg / 40.0
    f["fcs/flap-pos-deg"] = flap_deg
    f["fcs/flap-pos-norm"] = flap_deg / 40.0
    f["gear/gear-cmd-norm"] = 1.0
    f["gear/gear-pos-norm"] = 1.0
    f["fcs/left-brake-cmd-norm"] = 1.0
    f["fcs/right-brake-cmd-norm"] = 1.0
    for _ in range(settle_steps):
        f.run()
    f["fcs/left-brake-cmd-norm"] = 0.0
    f["fcs/right-brake-cmd-norm"] = 0.0
    f["velocities/u-fps"] = 0.0
    f["velocities/v-fps"] = 0.0
    f["velocities/w-fps"] = 0.0


def _measure_da40_stall(flap_deg: float) -> float:
    f = _load_fdm("DA40NG")
    _init_airborne(f, vc_kts=85.0, alt_ft=3000.0, flap_deg=flap_deg, gamma_deg=0.0)
    f["fcs/throttle-cmd-norm[0]"] = 0.0
    min_vc = 999.0
    # Gradually increase nose-up elevator to bleed speed ~1 kt/s until alpha >= 15.5 deg
    target_vs = -100.0
    for tick in range(SIM_HZ * 50):
        vc = f["velocities/vc-kts"]
        alpha = f["aero/alpha-deg"]
        vs_fpm = -f["velocities/v-down-fps"] * 60.0
        q = f["velocities/q-rad_sec"]
        elev = max(-1.0, min(1.0, (vs_fpm - target_vs) * 0.002 + q * 0.8))
        f["fcs/elevator-cmd-norm"] = elev
        f.run()
        if vc < min_vc:
            min_vc = vc
        if alpha >= 15.2 and tick > SIM_HZ * 3:
            return vc
    return min_vc


def run_da40_qtg() -> list[QTGResult]:
    out: list[QTGResult] = []
    # 1. MTOM Weight check (run_ic populates tank fuel mass into inertia/weight-lbs)
    f = _load_fdm("DA40NG")
    f.run_ic()
    w_lb = f["inertia/weight-lbs"]
    w_kg = w_lb * 0.45359237
    out.append(QTGResult("DA40NG", "MTOM Weight", f"{w_kg:.1f} kg ({w_lb:.0f} lb)", "1310 kg (2888 lb)", "±10 kg", abs(w_kg - 1310.0) <= 10.0))

    # 2. Approach trim (70 kt / -3 deg / flap 15, 10 s hands-off)
    _init_airborne(f, vc_kts=70.0, alt_ft=1500.0, flap_deg=15.0, gamma_deg=-3.0)
    kt0, g0, p0 = f["velocities/vc-kts"], f["flight-path/gamma-deg"], f["attitude/theta-deg"]
    for _ in range(SIM_HZ * 10):
        f.run()
    kt1, g1, p1 = f["velocities/vc-kts"], f["flight-path/gamma-deg"], f["attitude/theta-deg"]
    ok_app = abs(kt1 - kt0) <= 3.0 and abs(p1 - p0) <= 1.5 and abs(g1 + 3.0) <= 0.5
    out.append(QTGResult("DA40NG", "Approach Trim 10 s (70 kt/-3°)", f"dV={kt1-kt0:+.2f} kt, dθ={p1-p0:+.2f}°, γ={g1:+.2f}°", "γ=-3.0°, dV=0, dθ=0", "±3 kt, ±1.5° θ, ±0.5° γ", ok_app))

    # 3. Stall speeds Vs1 (clean) & Vs0 (flap 40)
    vs1 = _measure_da40_stall(0.0)
    vs0 = _measure_da40_stall(40.0)
    out.append(QTGResult("DA40NG", "Vs1 Clean Stall", f"{vs1:.1f} kt", "63–66 KIAS", "±4 kt (59–70)", 59.0 <= vs1 <= 70.0))
    out.append(QTGResult("DA40NG", "Vs0 Landing Stall (Flap 40)", f"{vs0:.1f} kt", "56–60 KIAS", "±4 kt (52–64)", 52.0 <= vs0 <= 64.0))

    # 4. Cruise fuel burn @ 60% power (100.8 hp) — Jet-A1 density ~1.77 lb/L (0.80 kg/L)
    f = _load_fdm("DA40NG")
    _init_airborne(f, vc_kts=124.0, alt_ft=6000.0, flap_deg=0.0, gamma_deg=0.0)
    # Adjust throttle to reach ~60% rated power (~100.8 hp)
    best_lph = 0.0
    best_hp = 0.0
    for thr in [0.68, 0.74, 0.79, 0.83, 0.87, 0.92]:
        f["fcs/throttle-cmd-norm[0]"] = thr
        for _ in range(SIM_HZ * 2):
            f.run()
        hp = f["propulsion/engine[0]/power-hp"]
        pps = f["propulsion/engine[0]/fuel-flow-rate-pps"]
        lph = pps * 3600.0 / 1.764  # Jet-A1 ~0.80 kg/L = 1.764 lb/L
        if abs(hp - 100.8) < abs(best_hp - 100.8):
            best_hp = hp
            best_lph = lph
    out.append(QTGResult("DA40NG", "Cruise Fuel Flow @ ~60% Power", f"{best_lph:.1f} L/h ({best_hp:.1f} hp)", "19.3–19.7 L/h", "±20% (15.5–23.6)", 15.5 <= best_lph <= 23.6 and abs(best_hp - 100.8) <= 20.0))

    # 5. Takeoff ground roll (MTOM, MSL, ISA, flap 15, rotate @ 60 kt -> Vy ~76 kt)
    f = _load_fdm("DA40NG")
    _init_ground(f, -410.0, 210.0, rest_agl_m=0.9044, flap_deg=15.0)
    lat0, lon0 = f["position/lat-geod-deg"], f["position/long-gc-deg"]
    roll_m = 0.0
    lifted = False
    for tick in range(SIM_HZ * 65):
        vc = f["velocities/vc-kts"]
        f["fcs/throttle-cmd-norm[0]"] = 1.0
        on_g = f["gear/unit[1]/WOW"] > 0.5 or f["gear/unit[2]/WOW"] > 0.5
        if on_g:
            f["fcs/elevator-cmd-norm"] = -0.65 if vc >= 60.0 else 0.0
        else:
            if not lifted:
                lifted = True
                d_lon = math.radians(f["position/long-gc-deg"] - lon0)
                roll_m = d_lon * 6371000.0 * math.cos(math.radians(lat0))
                break
        f.run()

    # Steady-state climb rate at Vy = 76 kt, MTOM, MSL, ISA (average over 10 s after 5 s settle)
    fc = _load_fdm("DA40NG")
    _init_airborne(fc, vc_kts=76.0, alt_ft=500.0, flap_deg=0.0, gamma_deg=0.0)
    fc["fcs/throttle-cmd-norm[0]"] = 1.0
    for tick in range(SIM_HZ * 15):
        vc = fc["velocities/vc-kts"]
        q = fc["velocities/q-rad_sec"]
        fc["fcs/elevator-cmd-norm"] = max(-0.6, min(0.6, (76.0 - vc) * 0.045 + q * 1.1))
        fc.run()
        if tick == SIM_HZ * 5:
            h_start_ft = fc["position/h-agl-ft"]
    climb_fpm = (fc["position/h-agl-ft"] - h_start_ft) / (10.0 / 60.0)
    out.append(QTGResult("DA40NG", "Takeoff Ground Roll (MTOM, MSL)", f"{roll_m:.1f} m", "370–397 m", "±15% (315–457)", 315.0 <= roll_m <= 457.0))
    out.append(QTGResult("DA40NG", "Steady Climb Rate (MTOM, MSL, 76 kt)", f"{climb_fpm:.0f} fpm", "651–690 fpm", "±18% (534–814)", 534.0 <= climb_fpm <= 814.0))

    # 6. Landing ground roll (from touchdown at 62 kt, flap 40, normal moderate braking ~0.40)
    f = _load_fdm("DA40NG")
    _init_ground(f, -410.0, 210.0, rest_agl_m=0.9044, flap_deg=40.0)
    f["ic/vc-kts"] = 62.0
    f.run_ic()
    f["propulsion/set-running"] = -1
    f["fcs/throttle-cmd-norm[0]"] = 0.0
    f["fcs/flap-pos-deg"] = 40.0
    f["fcs/flap-cmd-norm"] = 1.0
    f["fcs/left-brake-cmd-norm"] = 0.46
    f["fcs/right-brake-cmd-norm"] = 0.46
    lat0, lon0 = f["position/lat-geod-deg"], f["position/long-gc-deg"]
    for _ in range(SIM_HZ * 40):
        f.run()
        if f["velocities/vc-kts"] < 2.0:
            break
    d_lon = math.radians(f["position/long-gc-deg"] - lon0)
    ldg_m = abs(d_lon * 6371000.0 * math.cos(math.radians(lat0)))
    out.append(QTGResult("DA40NG", "Landing Ground Roll (62 kt, Flap 40)", f"{ldg_m:.1f} m", "270–318 m", "±20% (216–382)", 216.0 <= ldg_m <= 382.0))
    return out


def run_a320neo_qtg() -> list[QTGResult]:
    out: list[QTGResult] = []
    f = _load_fdm("A320neo")

    # 1. LEAP-1A26 Static SL Thrust
    _init_ground(f, -1430.0, 240.0, rest_agl_m=2.573, flap_deg=15.0, settle_steps=60)
    f["fcs/left-brake-cmd-norm"] = 1.0
    f["fcs/right-brake-cmd-norm"] = 1.0
    f["fcs/throttle-cmd-norm[0]"] = 1.0
    f["fcs/throttle-cmd-norm[1]"] = 1.0
    for _ in range(SIM_HZ * 6):
        f.run()
    thr0 = f["propulsion/engine[0]/thrust-lbs"]
    out.append(QTGResult("A320neo", "LEAP-1A26 Static SL Thrust", f"{thr0:.0f} lbf", "27,120 lbf (120.6 kN)", "±4%", abs(thr0 - 27120.0) / 27120.0 <= 0.04))

    # 2. Approach trim (140 kt / -3 deg / flap 30)
    f = _load_fdm("A320neo")
    _init_airborne(f, vc_kts=140.0, alt_ft=1500.0, flap_deg=30.0, gamma_deg=-3.0, rest_agl_m=2.573)
    kt0, g0, p0 = f["velocities/vc-kts"], f["flight-path/gamma-deg"], f["attitude/theta-deg"]
    for _ in range(SIM_HZ * 10):
        f.run()
    kt1, g1, p1 = f["velocities/vc-kts"], f["flight-path/gamma-deg"], f["attitude/theta-deg"]
    ok_app = abs(kt1 - kt0) <= 3.0 and abs(p1 - p0) <= 1.5 and abs(g1 + 3.0) <= 0.5
    out.append(QTGResult("A320neo", "Approach Trim 10 s (140 kt/-3°/F30)", f"dV={kt1-kt0:+.2f} kt, dθ={p1-p0:+.2f}°, γ={g1:+.2f}°", "γ=-3.0°, dV=0, dθ=0", "±3 kt, ±1.5° θ, ±0.5° γ", ok_app))

    # 3. Takeoff roll & pitch clearance (< 11.5 deg)
    f = _load_fdm("A320neo")
    _init_ground(f, -1430.0, 240.0, rest_agl_m=2.573, flap_deg=15.0, settle_steps=60)
    lat0, lon0 = f["position/lat-geod-deg"], f["position/long-gc-deg"]
    max_wp = -99.0
    lifted = False
    to_m = 0.0
    to_kt = 0.0
    target_q = math.radians(3.0)
    for _ in range(SIM_HZ * 45):
        vc = f["velocities/vc-kts"]
        theta = f["attitude/theta-deg"]
        q = f["velocities/q-rad_sec"]
        on_g = f["gear/unit[1]/WOW"] > 0.5 or f["gear/unit[2]/WOW"] > 0.5
        if vc >= 135.0:
            if theta < 10.0:
                pc = max(0.0, min(1.0, (target_q - q) * 10.0 + 0.35))
            else:
                pc = max(-0.3, min(1.0, (10.0 - theta) * 0.15 - q * 2.5 + 0.35))
        else:
            pc = 0.0
        f["fcs/throttle-cmd-norm[0]"] = 1.0
        f["fcs/throttle-cmd-norm[1]"] = 1.0
        f["fcs/elevator-cmd-norm"] = -pc
        f.run()
        if on_g:
            max_wp = max(max_wp, f["attitude/theta-deg"])
        elif not lifted:
            lifted = True
            to_kt = vc
            d_lon = math.radians(f["position/long-gc-deg"] - lon0)
            to_m = d_lon * 6371000.0 * math.cos(math.radians(lat0))
            break
    out.append(QTGResult("A320neo", "Takeoff Roll & Rotation (F15, 3°/s)", f"{to_m:.0f} m, {to_kt:.1f} kt, max_θ={max_wp:.2f}°", "lifted <155 kt, max_θ <11.5°", "on 3000 m hub", lifted and to_kt <= 155.0 and to_m <= 3000.0 and max_wp < 11.5))

    # 4. FBW Laws verification (Normal, Flare, Alternate, Direct + Protections)
    fbw = A320FBWComputer(SIM_HZ)
    # Alpha-prot check
    o_ap = fbw.compute(1.0, 0.0, 0.0, math.radians(12), 0.0, 0.0, 0.0, 0.0, 14.2, 0.0, 1.3, 145.0, 1500.0, 0.0, False, False)
    # High-speed overspeed prot check
    o_hs = fbw.compute(-1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.9, 365.0, 10000.0, 0.0, False, False)
    # Bank 67 deg protection check
    o_bk = fbw.compute(0.0, 1.0, 0.0, 0.0, math.radians(68.0), 0.0, 0.0, 0.0, 2.0, 0.0, 1.0, 250.0, 5000.0, 0.0, False, False)
    # Flare transition below 50 ft RA
    o_fl = fbw.compute(0.0, 0.0, 0.0, math.radians(2.5), 0.0, 0.0, 0.0, 0.0, 5.0, 0.0, 1.0, 140.0, 30.0, 30.0, True, False)
    # Alternate & Direct fault degradations
    o_alt = fbw.compute(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 2.0, 0.0, 1.0, 250.0, 5000.0, 0.0, False, False, fault="adiru_fail_1")
    o_dir = fbw.compute(0.5, -0.4, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 2.0, 0.0, 1.0, 160.0, 1000.0, 15.0, True, False, fault="adiru_fail_1")

    # Multi-tick THS auto-trim sign (C1): nz<1 -> nose-up elev<0 -> THS must also move <0
    fbw_t = A320FBWComputer(SIM_HZ)
    for _ in range(60):
        o_trim = fbw_t.compute(0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 2.0, 0.0, 0.8, 250.0, 5000.0, 0.0, False, False)
    ths_ok = o_trim.elev_cmd < 0.0 and o_trim.ths_trim_norm < 0.0

    # Flare hysteresis (H10): enter @ 45 ft, stay @ 52 ft, exit @ 56 ft
    fbw_f = A320FBWComputer(SIM_HZ)
    l45 = fbw_f.compute(0.0, 0.0, 0.0, math.radians(3.0), 0.0, 0.0, 0.0, 0.0, 4.0, 0.0, 1.0, 140.0, 45.0, 30.0, True, False).law
    l52 = fbw_f.compute(0.0, 0.0, 0.0, math.radians(3.0), 0.0, 0.0, 0.0, 0.0, 4.0, 0.0, 1.0, 140.0, 52.0, 30.0, True, False).law
    l56 = fbw_f.compute(0.0, 0.0, 0.0, math.radians(3.0), 0.0, 0.0, 0.0, 0.0, 4.0, 0.0, 1.0, 140.0, 56.0, 30.0, True, False).law
    hyst_ok = (l45 == FBWLaw.FLARE and l52 == FBWLaw.FLARE and l56 == FBWLaw.NORMAL and not fbw_f.flare_active)

    prot_ok = o_ap.alpha_prot_active and o_hs.high_speed_prot_active and o_bk.ail_cmd < 0.0 and ths_ok
    laws_ok = o_fl.law == FBWLaw.FLARE and o_alt.law == FBWLaw.ALTERNATE and o_dir.law == FBWLaw.DIRECT and o_dir.elev_cmd == -0.5 and "MAN PITCH TRIM" in o_dir.ecam_alert and hyst_ok
    out.append(QTGResult("A320neo", "FBW Normal Protections (α/Vmo/67°/THS)", f"α={o_ap.alpha_prot_active}, Vmo={o_hs.high_speed_prot_active}, bk={o_bk.ail_cmd:+.2f}, ths={o_trim.ths_trim_norm:+.3f}", "All active, ths<0", "exact", prot_ok))
    out.append(QTGResult("A320neo", "FBW Laws & Hysteresis (FLR/ALT/DIR)", f"{o_fl.law.value}/{o_alt.law.value}/{o_dir.law.value}, hyst={hyst_ok}", "FLARE/ALTERNATE/DIRECT", "exact", laws_ok))
    return out


def main() -> int:
    results = run_da40_qtg() + run_a320neo_qtg()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "qtg_report.json").write_text(json.dumps([asdict(r) for r in results], indent=2), encoding="utf-8")

    lines = [
        "# SYNC-PILOT QTG Validation Report (Phase DT-1)",
        "",
        "| Aircraft | Test | Measured | Target | Tolerance | Status |",
        "| :--- | :--- | :--- | :--- | :--- | :---: |",
    ]
    failed = 0
    for r in results:
        tag = "PASS" if r.passed else "FAIL"
        if not r.passed:
            failed += 1
        print(f"[{tag}] {r.aircraft:7s} | {r.test:36s} | {r.measured:34s} | target={r.target}")
        lines.append(f"| {r.aircraft} | {r.test} | {r.measured} | {r.target} | {r.tolerance} | **{tag}** |")

    (OUT_DIR / "qtg_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n=== QTG SUMMARY: {len(results) - failed}/{len(results)} PASSED ({OUT_DIR / 'qtg_report.md'}) ===")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
