"""OurAirports CSV importer converting real ICAO runways into SYNC-PILOT `AIRPORTS` entries.

Works 100% offline using built-in reference hubs (or any downloaded OurAirports
`airports.csv` + `runways.csv`). Optionally downloads official public-domain CSVs
when `fetch_ourairports()` is explicitly called.
"""

from __future__ import annotations

import csv
import math
import urllib.request
from pathlib import Path
from typing import Any

from shared.protocol import FT_TO_M, latlon_to_xz

OURAIRPORTS_BASE = "https://davidmegginson.github.io/ourairports-data"

# Built-in offline seed (publicly published airport/runway data)
BUILTIN_AIRPORTS: dict[str, dict[str, Any]] = {
    "VIDP": {
        "name": "Indira Gandhi International Airport (Delhi)",
        "lat_deg": 28.5562,
        "lon_deg": 77.1000,
        "elev_m": 237.0,
        "runway_ident": "09/27",
        "runway_length_m": 2816.0,
        "runway_width_m": 45.0,
        "heading_deg": 90.0,
        "surface": "ASP",
    },
    "VABB": {
        "name": "Chhatrapati Shivaji Maharaj Intl (Mumbai)",
        "lat_deg": 19.0896,
        "lon_deg": 72.8656,
        "elev_m": 11.9,
        "runway_ident": "09/27",
        "runway_length_m": 3448.0,
        "runway_width_m": 60.0,
        "heading_deg": 86.0,
        "surface": "ASP",
    },
    "EGLL": {
        "name": "London Heathrow Airport",
        "lat_deg": 51.4700,
        "lon_deg": -0.4543,
        "elev_m": 25.3,
        "runway_ident": "09L/27R",
        "runway_length_m": 3902.0,
        "runway_width_m": 50.0,
        "heading_deg": 90.0,
        "surface": "ASP",
    },
    "KJFK": {
        "name": "John F. Kennedy International Airport",
        "lat_deg": 40.6413,
        "lon_deg": -73.7781,
        "elev_m": 4.0,
        "runway_ident": "13R/31L",
        "runway_length_m": 4423.0,
        "runway_width_m": 61.0,
        "heading_deg": 121.0,
        "surface": "CON",
    },
}


def to_sim_airport_dict(icao: str, rec: dict[str, Any], recenter_local: bool = True) -> dict[str, Any]:
    """Convert an airport/runway record into a `shared.protocol.AIRPORTS`-compatible dict."""
    rwy_len = float(rec["runway_length_m"])
    rwy_w = float(rec["runway_width_m"])
    if recenter_local:
        cx, cz = 0.0, 0.0
    else:
        cx, cz = latlon_to_xz(float(rec["lat_deg"]), float(rec["lon_deg"]))
    tdz_offset = rwy_len * 0.5 - min(300.0, rwy_len * 0.12)
    return {
        "icao": icao.upper(),
        "name": str(rec["name"]),
        "lat_deg": float(rec["lat_deg"]),
        "lon_deg": float(rec["lon_deg"]),
        "runway_ident": str(rec.get("runway_ident", "09/27")),
        "runway_length_m": round(rwy_len, 1),
        "runway_width_m": round(rwy_w, 1),
        "runway_center_xz": [round(cx, 2), round(cz, 2)],
        "runway_top_y": round(float(rec.get("elev_m", 0.0)), 2),
        "runway09_start_x": round(cx - rwy_len * 0.5 + 70.0, 1),
        "runway09_tdz_x": round(cx - tdz_offset, 1),
        "heading_deg": float(rec.get("heading_deg", 90.0)),
        "surface": str(rec.get("surface", "ASP")).upper(),
        "surroundings_m": round(max(12800.0, rwy_len * 8.0), 1),
    }


def load_from_ourairports_csv(
    airports_csv: Path, runways_csv: Path, icao: str, recenter_local: bool = True
) -> dict[str, Any]:
    """Parse local OurAirports `airports.csv` and `runways.csv` for the longest open land runway."""
    code = icao.strip().upper()
    ap_row: dict[str, str] | None = None
    with Path(airports_csv).open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("ident", "").strip().upper() == code:
                ap_row = row
                break
    if ap_row is None:
        raise KeyError(f"ICAO {code!r} not found in {airports_csv}")

    best_rwy: dict[str, str] | None = None
    best_len_ft = -1.0
    with Path(runways_csv).open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("airport_ident", "").strip().upper() != code:
                continue
            if str(row.get("closed", "0")).strip() == "1":
                continue
            sfc = str(row.get("surface", "")).strip().upper()
            if sfc in ("WATER", "WTR"):
                continue
            try:
                l_ft = float(row.get("length_ft") or 0.0)
            except ValueError:
                continue
            if l_ft <= 0.0:
                continue
            if l_ft > best_len_ft:
                best_len_ft = l_ft
                best_rwy = row
    if best_rwy is None:
        raise ValueError(f"No open land runways found for {code!r} in {runways_csv}")

    elev_ft = float(ap_row.get("elevation_ft") or 0.0)
    w_ft = float(best_rwy.get("width_ft") or 148.0)
    hdg = float(best_rwy.get("le_heading_degT") or 90.0)
    ident = f"{best_rwy.get('le_ident', '09')}/{best_rwy.get('he_ident', '27')}"
    rec = {
        "name": ap_row.get("name", code),
        "lat_deg": float(ap_row["latitude_deg"]),
        "lon_deg": float(ap_row["longitude_deg"]),
        "elev_m": elev_ft * FT_TO_M,
        "runway_ident": ident,
        "runway_length_m": best_len_ft * FT_TO_M,
        "runway_width_m": w_ft * FT_TO_M,
        "heading_deg": hdg if math.isfinite(hdg) else 90.0,
        "surface": best_rwy.get("surface", "ASP"),
    }
    return to_sim_airport_dict(code, rec, recenter_local=recenter_local)


def get_airport(icao: str, cache_dir: Path | None = None, recenter_local: bool = True) -> dict[str, Any]:
    """Return airport dict from local OurAirports cache if present, else built-in offline DB."""
    code = icao.strip().upper()
    if cache_dir is not None:
        acsv = Path(cache_dir) / "airports.csv"
        rcsv = Path(cache_dir) / "runways.csv"
        if acsv.exists() and rcsv.exists():
            return load_from_ourairports_csv(acsv, rcsv, code, recenter_local=recenter_local)
    if code in BUILTIN_AIRPORTS:
        return to_sim_airport_dict(code, BUILTIN_AIRPORTS[code], recenter_local=recenter_local)
    raise KeyError(f"Unknown ICAO {code!r}; download OurAirports CSVs or pick one of {sorted(BUILTIN_AIRPORTS)}")


def fetch_ourairports(out_dir: Path, timeout_s: float = 15.0) -> tuple[Path, Path]:
    """Download public-domain OurAirports `airports.csv` and `runways.csv` to `out_dir`."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for fname in ("airports.csv", "runways.csv"):
        dst = out_dir / fname
        req = urllib.request.Request(f"{OURAIRPORTS_BASE}/{fname}", headers={"User-Agent": "SYNC-PILOT/2.0"})
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            dst.write_bytes(resp.read())
        paths.append(dst)
    return paths[0], paths[1]
