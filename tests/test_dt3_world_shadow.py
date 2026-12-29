"""Phase DT-3 Verification: OurAirports DB, Offline METAR Parser & Shadow-Mode Analyzer."""

from __future__ import annotations

import csv
import math
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "sync_pilot_v1"))

import physics_server as ps  # noqa: E402
from shared.protocol import AIRPORTS  # noqa: E402
from sim_core.airports_db import get_airport, load_from_ourairports_csv  # noqa: E402
from sim_core.env_physics import CONTROL_SUBSTEPS, SIM_HZ  # noqa: E402
from sim_core.weather_live import parse_metar  # noqa: E402
from tools.shadow_compare import run_shadow_compare  # noqa: E402


def test_airports_db() -> None:
    vidp = get_airport("vidp")
    assert vidp["icao"] == "VIDP" and vidp["runway_length_m"] > 2800.0
    assert abs(vidp["runway_top_y"] - 237.0) < 1.0

    # Parse synthetic OurAirports CSV pair offline
    with tempfile.TemporaryDirectory() as tmp:
        acsv = Path(tmp) / "airports.csv"
        rcsv = Path(tmp) / "runways.csv"
        with acsv.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["ident", "name", "latitude_deg", "longitude_deg", "elevation_ft"])
            w.writeheader()
            w.writerow({"ident": "VOBL", "name": "Kempegowda Intl", "latitude_deg": "13.1986", "longitude_deg": "77.7066", "elevation_ft": "3000"})
        with rcsv.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["airport_ident", "length_ft", "width_ft", "surface", "le_ident", "he_ident", "le_heading_degT"])
            w.writeheader()
            w.writerow({"airport_ident": "VOBL", "length_ft": "13123", "width_ft": "197", "surface": "ASP", "le_ident": "09R", "he_ident": "27L", "le_heading_degT": "90"})
        vobl = load_from_ourairports_csv(acsv, rcsv, "VOBL")
        assert abs(vobl["runway_length_m"] - 4000.0) < 5.0
        assert abs(vobl["runway_top_y"] - 914.4) < 1.0
        assert vobl["runway_ident"] == "09R/27L"
        vobl_abs = load_from_ourairports_csv(acsv, rcsv, "VOBL", recenter_local=False)
        assert vobl_abs["runway_center_xz"] != [0.0, 0.0]
        # Verify get_airport(cache_dir=...) honors recenter_local=False
        g_loc = get_airport("VOBL", cache_dir=Path(tmp), recenter_local=True)
        g_abs = get_airport("VOBL", cache_dir=Path(tmp), recenter_local=False)
        assert g_loc["runway_center_xz"] == [0.0, 0.0] and g_abs["runway_center_xz"] != [0.0, 0.0]
    print(f"[OK] OurAirports DB: VIDP={vidp['runway_length_m']} m, parsed CSV VOBL={vobl['runway_length_m']} m @ {vobl['runway_top_y']} m elev")


def test_metar_parser() -> None:
    w_rain = parse_metar("VIDP 270630Z 29012G22KT 3500 -RA BR BKN015 24/21 Q1008 WS ALL RWY")
    assert w_rain["windDirDeg"] == 290.0
    assert abs(w_rain["windSpeedMps"] - 6.173) < 0.05
    # Excess gust delta (22 kt - 12 kt = 10 kt = 5.144 m/s) because compute_wind_vector adds gustMps
    assert abs(w_rain["gustMps"] - 5.144) < 0.05
    assert w_rain["surfacePreset"] == "WET"
    assert w_rain["windShear01"] > 0.5
    assert w_rain["qnhHpa"] == 1008.0 and w_rain["tempC"] == 24.0 and w_rain["visM"] == 3500.0

    w_snow = parse_metar("KJFK 101200Z VRB08KT 1/2SM SN OVC005 M02/M04 A2972")
    assert w_snow["surfacePreset"] == "ICY"
    assert w_snow["tempC"] == -2.0 and w_snow["visM"] < 900.0 and 1005.0 < w_snow["qnhHpa"] < 1008.0

    # Regression checks for H11-H13 & M2
    assert parse_metar("KJFK 101200Z 27010KT M1/4SM +FZRA OVC002 M01/M02 A2990")["visM"] < 410.0
    assert parse_metar("KJFK 101200Z 27010KT M1/4SM +FZRA OVC002 M01/M02 A2990")["surfacePreset"] == "ICY"
    assert abs(parse_metar("KORD 101200Z 27010KT 1 1/2SM SHSN OVC004 M03/M04 A2990")["visM"] - 2414.0) < 5.0
    assert parse_metar("KDEN 101200Z 27010KT P6SM FEW050 15/02 A3010 RMK SLP1842 -RA")["visM"] >= 9600.0
    assert parse_metar("KDEN 101200Z 27010KT P6SM FEW050 15/02 A3010 RMK SLP1842 -RA")["surfacePreset"] == "PAVED"
    assert parse_metar("KLWS 101200Z 00000KT 9999 SKC 20/05 A3000 TEMPO 4000")["windShear01"] == 0.0
    assert parse_metar("KLWS 101200Z 00000KT 9999 SKC 20/05 A3000 TEMPO 4000")["visM"] == 10000.0
    assert parse_metar("VIDP 101200Z 24010KT 4000 RASN WS020/24045KT 02/01 Q1010")["windShear01"] > 0.5
    assert parse_metar("VIDP 101200Z 24010KT 4000 RASN WS020/24045KT 02/01 Q1010")["surfacePreset"] == "ICY"
    print(f"[OK] METAR parser: rain->WET/shear={w_rain['windShear01']}, snow->ICY/T={w_snow['tempC']}°C/QNH={w_snow['qnhHpa']} + H11-H13/M2 verified")


def test_shadow_compare() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_p = Path(tmp)
        orig_logs = ps.LOGS_DIR
        ps.LOGS_DIR = tmp_p
        try:
            r = ps.JSBSimRunner(auto_record=True)
            ap = AIRPORTS["modern_airport_v2"]
            r.load_aircraft(
                "da40",
                {"x": -1570.0, "z": float(ap["runway_center_xz"][1]), "groundY": 0.105, "altOffset": 65.0, "headingDeg": 90.0, "airborne": True},
                airport_id="modern_airport_v2",
            )
            r.apply_weather({"windSpeedMps": 2.5, "windDirDeg": 30.0, "gustMps": 0.8, "turbulence01": 0.15})
            rec_path = r.recorder.path
            for k in range(SIM_HZ * 8):
                if k % CONTROL_SUBSTEPS == 0:
                    t = k / SIM_HZ
                    r.apply_controls({"pitchCmd": 0.08 * math.sin(t), "rollCmd": 0.10 * math.cos(0.7 * t), "throttle01": 0.45, "flapDeg": 15.0, "gearTarget": 1.0})
                r.step_once()
            r.recorder.stop(outcome="SHADOW_TEST")

            out_dir = tmp_p / "shadow_out"
            rep_h = run_shadow_compare(rec_path, out_dir, mode="human_sas")
            assert rep_h["rmse_pos_m"] < 1e-4 and rep_h["rmse_pitch_deg"] < 1e-4
            rep_a = run_shadow_compare(rec_path, out_dir, mode="applied")
            assert rep_a["rmse_pos_m"] < 0.5 and rep_a["rmse_pitch_deg"] < 0.5
            assert (out_dir / "shadow_report.json").exists()
            assert (out_dir / "shadow_report.md").exists()
            assert (out_dir / "shadow_residuals.png").exists()
            print(f"[OK] Shadow mode: human_sas rmse_pos={rep_h['rmse_pos_m']:.6f} m, applied rmse_pos={rep_a['rmse_pos_m']:.4f} m, plot written")
        finally:
            ps.LOGS_DIR = orig_logs


if __name__ == "__main__":
    test_airports_db()
    test_metar_parser()
    test_shadow_compare()
    print("[PASS] Phase DT-3 world data, live METAR & shadow-mode verification PASSED.")
