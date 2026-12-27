"""NOAA Aviation Weather Center METAR client & offline raw-METAR parser.

Converts live or archived METAR strings into `SYNC-PILOT` weather payloads
(`windSpeedMps`, `windDirDeg`, `gustMps`, `turbulence01`, `surfacePreset`,
plus `tempC`, `qnhHpa`, `visM`) with disk caching and offline fallback.
"""

from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path
from typing import Any

from shared.protocol import KTS_TO_MPS, clamp

NOAA_METAR_URL = "https://aviationweather.gov/api/data/metar?ids={icao}&format=json"

_WIND_RE = re.compile(r"\b(VRB|\d{3})(\d{2,3})(?:G(\d{2,3}))?(KT|MPS)\b")
_VIS_M_RE = re.compile(r"\b(\d{4})\b")
_VIS_SM_RE = re.compile(r"(?<!\S)(?:(P|M)?(?:(\d+)\s+)?(\d+/\d+|\d+))SM(?=\s|$)")
_TEMP_RE = re.compile(r"\b(M?\d{2})/(M?\d{2})\b")
_QNH_RE = re.compile(r"\bQ(\d{4})\b")
_ALT_INHG_RE = re.compile(r"\bA(\d{4})\b")
_TRUNC_RE = re.compile(r"\b(?:RMK|TEMPO|BECMG|FM\d{6})\b")
_WS_RE = re.compile(r"\bWS(?:\s+(?:ALL\s+RWY|R\d{2}[LCR]?)|\d{3}/\d{5}(?:KT|MPS))\b")
_ICY_RE = re.compile(r"(?<!\S)[-+]?(?:FZ(?:RA|DZ|FG|PL)|(?:SH|BL|DR)?SN|RASN|SNRA|TSRAGR|PL|GR|GS|SG|IC)(?=\s|$)")
_WET_RE = re.compile(r"(?<!\S)[-+]?(?:TS|SH)?(?:RA|DZ)(?=\s|$)")


def _parse_temp(tok: str) -> float:
    return -float(tok[1:]) if tok.startswith("M") else float(tok)


def parse_metar(raw_metar: str) -> dict[str, Any]:
    """Parse a raw ICAO METAR string into a SYNC-PILOT weather dict."""
    text = raw_metar.strip().upper()
    m_tr = _TRUNC_RE.search(text)
    body = text[: m_tr.start()].strip() if m_tr else text
    out: dict[str, Any] = {
        "raw": text,
        "windDirDeg": 0.0,
        "windSpeedMps": 0.0,
        "gustMps": 0.0,
        "turbulence01": 0.0,
        "windShear01": 0.0,
        "surfacePreset": "PAVED",
        "tempC": 15.0,
        "qnhHpa": 1013.25,
        "visM": 10000.0,
    }

    m_wind = _WIND_RE.search(body)
    if m_wind:
        d_tok, spd_tok, gst_tok, unit = m_wind.groups()
        scale = 1.0 if unit == "MPS" else KTS_TO_MPS
        out["windDirDeg"] = 0.0 if d_tok == "VRB" else (float(d_tok) % 360.0)
        out["windSpeedMps"] = round(float(spd_tok) * scale, 3)
        gust_total = float(gst_tok) * scale if gst_tok else 0.0
        # Store EXCESS gust delta because compute_wind_vector() adds gustMps onto windSpeedMps
        out["gustMps"] = round(max(0.0, gust_total - out["windSpeedMps"]), 3)
        turb = clamp(out["gustMps"] / 10.0 + (0.15 if (d_tok == "VRB" and out["windSpeedMps"] > 0.5) else 0.0), 0.0, 0.85)
        out["turbulence01"] = round(turb, 3)

    if _WS_RE.search(body):
        out["windShear01"] = 0.75

    # Precipitation / runway contamination on current body (excludes RMK/TEMPO)
    if _ICY_RE.search(body):
        out["surfacePreset"] = "ICY"
    elif _WET_RE.search(body):
        out["surfacePreset"] = "WET"

    m_sm = _VIS_SM_RE.search(body)
    if m_sm:
        _, whole, frac = m_sm.groups()
        val = float(whole) if whole else 0.0
        if "/" in frac:
            num, den = frac.split("/", 1)
            val += float(num) / max(1.0, float(den))
        else:
            val += float(frac)
        out["visM"] = round(val * 1609.34, 1)
    elif "CAVOK" in body.split():
        out["visM"] = 10000.0
    else:
        for tok in body.split()[2:]:
            if tok == "9999":
                out["visM"] = 10000.0
                break
            if _VIS_M_RE.fullmatch(tok):
                out["visM"] = float(tok)
                break

    m_temp = _TEMP_RE.search(body)
    if m_temp:
        out["tempC"] = _parse_temp(m_temp.group(1))

    m_qnh = _QNH_RE.search(body)
    if m_qnh:
        out["qnhHpa"] = float(m_qnh.group(1))
    else:
        m_alt = _ALT_INHG_RE.search(body)
        if m_alt:
            out["qnhHpa"] = round(float(m_alt.group(1)) / 100.0 * 33.8639, 2)

    return out


def fetch_live_metar(
    icao: str, cache_dir: Path | None = None, timeout_s: float = 4.0
) -> dict[str, Any]:
    """Fetch live METAR from NOAA AWC API, falling back to cache on network failure."""
    code = icao.strip().upper()
    cache_file = (Path(cache_dir) / f"{code}.json") if cache_dir is not None else None
    url = NOAA_METAR_URL.format(icao=code)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SYNC-PILOT/2.0"})
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if isinstance(data, list) and data and data[0].get("rawOb"):
            parsed = parse_metar(str(data[0]["rawOb"]))
            parsed["source"] = "noaa_live"
            if cache_file is not None:
                cache_file.parent.mkdir(parents=True, exist_ok=True)
                cache_file.write_text(json.dumps(parsed, indent=2), encoding="utf-8")
            return parsed
    except Exception:
        pass

    if cache_file is not None and cache_file.exists():
        cached = json.loads(cache_file.read_text(encoding="utf-8"))
        cached["source"] = "cache"
        return cached
    raise RuntimeError(f"Live METAR unavailable for {code} and no cache found.")
