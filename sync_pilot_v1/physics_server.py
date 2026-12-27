"""SYNC-PILOT — Python JSBSim 6-DOF WebSocket Bridge (Protocol v2).

Runs real JSBSim 6-DOF flight dynamics at 120 Hz (1.00x real-time) on ws://127.0.0.1:8765:
- DA40 NG: custom JSBSim `DA40NG.xml` + Austro AE300 168 hp turbo-diesel + MT 3-blade prop
- A320neo: local calibrated `A320.xml` (Conf 3 / FULL approach trim + THS)
- Airport-aware ILS localizer/glideslope + paved-vs-grass rolling friction
- Dynamic wind, gusts, Dryden-style turbulence & low-altitude wind shear
- Fault injection (`engine_fail_1`, `engine_fail_2`, `flap_jam`, `gear_jam`)
- Automatic landing quality grader & tailstrike/excursion/stall detection
- Black-box JSONL flight data recorder (`logs/flight_*.jsonl`)

Run:
    python sync_pilot_v1/physics_server.py
"""

from __future__ import annotations

import asyncio
import datetime as dt
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

import jsbsim
import websockets

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from shared.protocol import (  # noqa: E402
    AIRCRAFT_SPECS,
    AIRPORTS,
    DEG,
    FT_TO_M,
    KTS_TO_MPS,
    M_TO_FT,
    AutonomyMode,
    TelemetryFrame,
    clamp,
    latlon_to_xz,
    xz_to_latlon,
)

LOCAL_AIRCRAFT_DIR = str(SCRIPT_DIR / "aircraft")
LOCAL_ENGINE_DIR = str(SCRIPT_DIR / "engine")
LOGS_DIR = REPO_ROOT / "logs"

HOST = "127.0.0.1"
PORT = 8765
SIM_HZ = 120
STREAM_HZ = 60
GLIDESLOPE_DEG = 3.0
VALID_FAULTS = ("none", "engine_fail_1", "engine_fail_2", "flap_jam", "gear_jam")


class FlightRecorder:
    """Streams black-box JSONL telemetry/control/event logs at 10 Hz."""

    def __init__(self) -> None:
        self.fp = None
        self.path: Path | None = None
        self.last_write = 0.0

    @property
    def active(self) -> bool:
        return self.fp is not None

    def start(self, aircraft_id: str, airport_id: str) -> str:
        self.stop()
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
        self.path = LOGS_DIR / f"flight_{aircraft_id}_{airport_id}_{stamp}.jsonl"
        self.fp = self.path.open("w", encoding="utf-8")
        self.last_write = 0.0
        self.write_event("session_start", {"aircraft": aircraft_id, "airport": airport_id})
        return str(self.path)

    def write_sample(self, state: dict[str, Any], ctrl: dict[str, Any] | None = None, sim_time: float = 0.0, force: bool = False) -> None:
        if self.fp is None:
            return
        now = time.monotonic()
        if not force and (now - self.last_write) < 0.10:
            return
        self.last_write = now
        payload: dict[str, Any] = {"type": "telemetry", "simTime": round(sim_time, 3), "data": state}
        if ctrl is not None:
            payload["ctrl"] = dict(ctrl)
        self.fp.write(json.dumps(payload, allow_nan=False) + "\n")
        self.fp.flush()

    def write_event(self, event: str, payload: dict[str, Any]) -> None:
        if self.fp is None:
            return
        self.fp.write(json.dumps({"type": event, "t": time.time(), "data": payload}, allow_nan=False) + "\n")
        self.fp.flush()

    def stop(self) -> None:
        if self.fp is not None:
            self.write_event("session_stop", {})
            self.fp.close()
            self.fp = None


def _finite(v: float, default: float = 0.0) -> float:
    return v if math.isfinite(v) else default


class JSBSimRunner:
    def __init__(self) -> None:
        self.fdm: jsbsim.FGFDMExec | None = None
        self.aircraft_id = "da40"
        self.airport_id = AIRCRAFT_SPECS["da40"]["default_airport"]
        self.cfg = AIRCRAFT_SPECS["da40"]
        self.airport = AIRPORTS[self.airport_id]
        self.ground_y = float(self.airport["runway_top_y"])
        self.epoch = 0
        self.sim_time = 0.0
        self.sas_enabled = True
        self.hold_pitch_rad = 0.0
        self.pitch_trim = 0.0
        self.roll_trim = 0.0

        # Dynamic weather state (meteorological windDirDeg = FROM direction)
        self.weather = {
            "windSpeedMps": 0.0,
            "windDirDeg": 0.0,
            "gustMps": 0.0,
            "turbulence01": 0.0,
            "windShear01": 0.0,
        }
        self.active_wind_n_mps = 0.0
        self.active_wind_e_mps = 0.0

        # Fault & surface state
        self.active_fault = "none"
        self.surface_type = "PAVED"
        self.jammed_flap_deg = 0.0
        self.jammed_gear_pos = 1.0

        # Landing grader & crash state
        self.crashed = False
        self.last_safe_state: dict[str, Any] = {}
        self.was_airborne = False
        self.airborne_time_s = 0.0
        self.last_touchdown_t = -10.0
        self.last_landing: dict[str, Any] | None = None
        self.recorder = FlightRecorder()

        # Lazy-loaded RL autopilot manager (zero startup cost when unused)
        self.autonomy_mgr: Any = None
        self.autonomy_tick = 0
        self.autonomy_mode = AutonomyMode.MANUAL.value
        self.autonomy_alpha = 0.0
        self.autonomy_policy = ""
        self.autonomy_latency_ms = 0.0

        self.ctrl = {
            "throttle01": 0.0,
            "pitchCmd": 0.0,
            "rollCmd": 0.0,
            "yawCmd": 0.0,
            "brake": False,
            "leftBrake": 0.0,
            "rightBrake": 0.0,
            "flapDeg": 0.0,
            "gearTarget": 1.0,
        }
        self.load_aircraft(
            "da40",
            {
                "x": -410.0,
                "z": 210.0,
                "groundY": 0.105,
                "headingDeg": 90.0,
                "speedMps": 0.0,
                "airborne": False,
            },
            epoch=0,
            airport_id="modern_airport_v2",
        )

    def set_airport(self, airport_id: str) -> None:
        if airport_id in AIRPORTS:
            self.airport_id = airport_id
            self.airport = AIRPORTS[airport_id]

    def load_aircraft(
        self,
        aircraft_id: str,
        spawn: dict,
        epoch: int | None = None,
        airport_id: str | None = None,
    ) -> None:
        if aircraft_id not in AIRCRAFT_SPECS:
            aircraft_id = "da40"
        self.aircraft_id = aircraft_id
        self.cfg = AIRCRAFT_SPECS[aircraft_id]
        if airport_id:
            self.set_airport(airport_id)
        else:
            self.set_airport(self.cfg["default_airport"])

        fdm = jsbsim.FGFDMExec(jsbsim.get_default_root_dir())
        fdm.set_debug_level(0)
        if self.cfg.get("local_xml"):
            fdm.set_aircraft_path(LOCAL_AIRCRAFT_DIR)
        if self.cfg.get("local_engine"):
            fdm.set_engine_path(LOCAL_ENGINE_DIR)
        fdm.load_model(self.cfg["jsbsim_model"])
        fdm.set_dt(1.0 / SIM_HZ)
        self.fdm = fdm
        self.reset(spawn, epoch=epoch, airport_id=self.airport_id)

    def reset(self, spawn: dict, epoch: int | None = None, airport_id: str | None = None) -> None:
        fdm = self.fdm
        if fdm is None:
            return
        if airport_id:
            self.set_airport(airport_id)
        self.epoch = self.epoch + 1 if epoch is None else int(epoch)
        self.sim_time = 0.0
        self.crashed = False
        self.last_safe_state = {}
        self.active_fault = "none"
        self.last_landing = None
        self.last_touchdown_t = -10.0
        self._disable_autonomy("reset")

        rwy_z = float(self.airport["runway_center_xz"][1])
        rwy_start = float(self.airport["runway09_start_x"])
        x = _finite(float(spawn.get("x", rwy_start)), rwy_start)
        z = _finite(float(spawn.get("z", rwy_z)), rwy_z)
        self.ground_y = _finite(float(spawn.get("groundY", self.airport["runway_top_y"])), float(self.airport["runway_top_y"]))
        alt_offset = _finite(float(spawn.get("altOffset", 0.0)), 0.0)
        heading_deg = _finite(float(spawn.get("headingDeg", 90.0)), 90.0) % 360.0
        airborne = bool(spawn.get("airborne", False))
        speed_mps = _finite(float(spawn.get("speedMps", self.cfg["approach_mps"] if airborne else 0.0)), 0.0)
        if airborne:
            speed_mps = self.cfg["approach_mps"]

        lat, lon = xz_to_latlon(x, z)
        start_agl_m = self.cfg["rest_agl"] + (alt_offset if airborne else 0.0)

        fdm["ic/lat-geod-deg"] = lat
        fdm["ic/long-gc-deg"] = lon
        fdm["ic/terrain-elevation-ft"] = self.ground_y * M_TO_FT
        fdm["ic/h-agl-ft"] = start_agl_m * M_TO_FT
        fdm["ic/psi-true-deg"] = heading_deg
        fdm["ic/theta-deg"] = 1.5 if airborne else 0.0
        fdm["ic/phi-deg"] = 0.0
        if airborne:
            fdm["ic/vc-kts"] = speed_mps / KTS_TO_MPS
            fdm["ic/gamma-deg"] = -GLIDESLOPE_DEG
        else:
            fdm["ic/vc-kts"] = 0.0
            fdm["ic/u-fps"] = 0.0
            fdm["ic/v-fps"] = 0.0
            fdm["ic/w-fps"] = 0.0

        fdm.run_ic()

        fdm["propulsion/set-running"] = -1
        init_thr = 0.45 if airborne else 0.0
        init_flap = self.cfg["approach_flap_deg"] if airborne else 0.0
        for i in range(self.cfg["num_engines"]):
            fdm[f"fcs/throttle-cmd-norm[{i}]"] = init_thr
        fdm["fcs/mixture-cmd-norm"] = 1.0
        fdm["fcs/elevator-cmd-norm"] = 0.0
        fdm["fcs/aileron-cmd-norm"] = 0.0
        fdm["fcs/rudder-cmd-norm"] = 0.0
        fdm["fcs/steer-cmd-norm"] = 0.0
        fdm["fcs/pitch-trim-cmd-norm"] = 0.0
        fdm["fcs/roll-trim-cmd-norm"] = 0.0
        fdm["fcs/yaw-trim-cmd-norm"] = 0.0
        fdm["fcs/left-brake-cmd-norm"] = 0.0
        fdm["fcs/right-brake-cmd-norm"] = 0.0
        fdm["fcs/center-brake-cmd-norm"] = 0.0
        fdm["gear/gear-cmd-norm"] = 1.0
        fdm["gear/gear-pos-norm"] = 1.0
        fdm["fcs/flap-cmd-norm"] = init_flap / 40.0
        fdm["fcs/flap-pos-deg"] = init_flap
        fdm["fcs/flap-pos-norm"] = init_flap / 40.0
        self.jammed_flap_deg = init_flap
        self.jammed_gear_pos = 1.0
        self._apply_wind_vector(0.0)

        if airborne:
            try:
                fdm.do_trim(1)
                init_thr = clamp(fdm["fcs/throttle-cmd-norm[0]"], 0.0, 1.0)
            except Exception as exc:
                print(f"[JSBSim] Trim warning ({self.aircraft_id}): {exc}")
            self.hold_pitch_rad = fdm["attitude/theta-rad"]
            self.pitch_trim = 0.0
            self.roll_trim = 0.0
            self.was_airborne = True
            self.airborne_time_s = 1.0
        else:
            self.hold_pitch_rad = 0.0
            self.pitch_trim = 0.0
            self.roll_trim = 0.0
            self.was_airborne = False
            self.airborne_time_s = 0.0
            fdm["fcs/left-brake-cmd-norm"] = 1.0
            fdm["fcs/right-brake-cmd-norm"] = 1.0
            settle_steps = 360 if self.aircraft_id == "da40" else 60
            for _ in range(settle_steps):
                fdm.run()
            fdm["fcs/left-brake-cmd-norm"] = 0.0
            fdm["fcs/right-brake-cmd-norm"] = 0.0
            fdm["velocities/u-fps"] = 0.0
            fdm["velocities/v-fps"] = 0.0
            fdm["velocities/w-fps"] = 0.0

        self.ctrl = {
            "throttle01": init_thr,
            "pitchCmd": 0.0,
            "rollCmd": 0.0,
            "yawCmd": 0.0,
            "brake": False,
            "leftBrake": 0.0,
            "rightBrake": 0.0,
            "flapDeg": init_flap,
            "gearTarget": 1.0,
        }
        self._update_surface_friction(x, z)
        safe_spawn = {
            "x": x,
            "z": z,
            "groundY": self.ground_y,
            "altOffset": alt_offset,
            "headingDeg": heading_deg,
            "speedMps": speed_mps,
            "airborne": airborne,
        }
        self.recorder.write_event("reset", {"aircraft": self.aircraft_id, "airport": self.airport_id, "spawn": safe_spawn})

    def _disable_autonomy(self, reason: str = "") -> None:
        if self.autonomy_mgr is not None and self.autonomy_mgr.enabled:
            self.autonomy_mgr.disable(reason)
            fdm = self.fdm
            if fdm is not None:
                self.hold_pitch_rad = clamp(_finite(fdm["attitude/theta-rad"], 0.0), -22.0 * DEG, 22.0 * DEG)
            self.pitch_trim = 0.0
            self.roll_trim = 0.0
        self.autonomy_mode = AutonomyMode.MANUAL.value
        self.autonomy_alpha = 0.0
        self.autonomy_policy = ""
        self.autonomy_latency_ms = 0.0
        self.autonomy_tick = 0

    def apply_autonomy(self, msg: dict) -> None:
        mode_req = str(msg.get("mode", "MANUAL")).upper()
        task_req = str(msg.get("task", "ils_approach"))
        if mode_req in ("MANUAL", "OFF", "NONE"):
            self._disable_autonomy("client_toggle")
            self.recorder.write_event("autonomy", {"mode": "MANUAL"})
            return
        if self.crashed or self._is_on_ground():
            print("[AI][WARN] Ignoring autopilot enable while on ground or crashed")
            self._disable_autonomy("on_ground")
            return
        if self.autonomy_mgr is None:
            from ai.autonomy_server import AutonomyManager  # noqa: E402

            self.autonomy_mgr = AutonomyManager()
        ok = self.autonomy_mgr.enable(
            self.aircraft_id,
            task=task_req,
            init_throttle01=float(self.ctrl.get("throttle01", 0.45)),
        )
        if ok:
            self.autonomy_mode = self.autonomy_mgr.mode.value
            self.autonomy_alpha = self.autonomy_mgr.alpha
            self.autonomy_policy = self.autonomy_mgr.active_policy_name
            self.autonomy_tick = 0
            self.recorder.write_event("autonomy", {"mode": self.autonomy_mode, "policy": self.autonomy_policy})
        else:
            self._disable_autonomy("load_failed")

    def apply_controls(self, msg: dict) -> None:
        if self.autonomy_mgr is not None and self.autonomy_mgr.enabled:
            if self.autonomy_mgr.should_override(msg):
                self._disable_autonomy("pilot_override")
                self.recorder.write_event("autonomy_override", {"source": str(msg.get("source", "pilot"))})
            else:
                return
        self.ctrl["throttle01"] = clamp(float(msg.get("throttle01", self.ctrl["throttle01"])), 0.0, 1.0)
        self.ctrl["pitchCmd"] = clamp(float(msg.get("pitchCmd", 0.0)), -1.0, 1.0)
        self.ctrl["rollCmd"] = clamp(float(msg.get("rollCmd", 0.0)), -1.0, 1.0)
        self.ctrl["yawCmd"] = clamp(float(msg.get("yawCmd", 0.0)), -1.0, 1.0)
        self.ctrl["brake"] = bool(msg.get("brake", False))
        self.ctrl["leftBrake"] = clamp(float(msg.get("leftBrake", 0.0)), 0.0, 1.0)
        self.ctrl["rightBrake"] = clamp(float(msg.get("rightBrake", 0.0)), 0.0, 1.0)
        if self.active_fault != "flap_jam":
            self.ctrl["flapDeg"] = clamp(float(msg.get("flapDeg", self.ctrl["flapDeg"])), 0.0, 40.0)
        if self.active_fault != "gear_jam":
            self.ctrl["gearTarget"] = clamp(float(msg.get("gearTarget", self.ctrl["gearTarget"])), 0.0, 1.0)
        if "sas" in msg:
            self.sas_enabled = bool(msg["sas"])

    def apply_weather(self, msg: dict) -> None:
        for k, hi in (("windSpeedMps", 30.0), ("gustMps", 18.0), ("turbulence01", 1.0), ("windShear01", 1.0)):
            if k in msg:
                self.weather[k] = clamp(float(msg[k]), 0.0, hi)
        if "windDirDeg" in msg:
            self.weather["windDirDeg"] = _finite(float(msg["windDirDeg"]), self.weather["windDirDeg"]) % 360.0
        self.recorder.write_event("weather", dict(self.weather))

    def apply_fault(self, fault: str) -> None:
        if fault not in VALID_FAULTS:
            return
        if fault == "engine_fail_2" and self.cfg["num_engines"] < 2:
            print(f"[JSBSim] Ignoring {fault} on single-engine aircraft {self.aircraft_id}")
            return
        self.active_fault = fault
        fdm = self.fdm
        if fdm is None:
            return
        if fault == "none":
            for i in range(self.cfg["num_engines"]):
                fdm[f"propulsion/engine[{i}]/set-running"] = 1
        elif fault == "engine_fail_1":
            fdm["propulsion/engine[0]/set-running"] = 0
        elif fault == "engine_fail_2":
            fdm["propulsion/engine[1]/set-running"] = 0
        elif fault == "flap_jam":
            self.jammed_flap_deg = float(self.ctrl["flapDeg"])
        elif fault == "gear_jam":
            self.jammed_gear_pos = float(fdm["gear/gear-pos-norm"])
        self.recorder.write_event("fault", {"fault": fault})

    def _is_on_ground(self) -> bool:
        fdm = self.fdm
        if fdm is None:
            return True
        return (
            fdm["gear/unit[0]/WOW"] > 0.5
            or fdm["gear/unit[1]/WOW"] > 0.5
            or fdm["gear/unit[2]/WOW"] > 0.5
        )

    def _is_on_paved_surface(self, x: float, z: float) -> bool:
        is_hub = self.airport_id == "intl_hub_v1"
        half_l = float(self.airport["runway_length_m"]) * 0.5 + 60.0  # includes blast pads
        rwy_z = float(self.airport["runway_center_xz"][1])
        half_w = float(self.airport["runway_width_m"]) * 0.5 + 7.5  # includes shoulders
        if abs(x) <= half_l and abs(z - rwy_z) <= half_w:
            return True
        # Apron concrete slab (exact GLB bounds: [-390, 210] x [-20, 80])
        if -390.0 <= x <= 210.0 and -20.0 <= z <= 80.0:
            return True
        # Parallel taxiway strip (exact GLB bounds)
        twy_z0, twy_z1 = (106.0, 146.0) if is_hub else (95.0, 132.0)
        if abs(x) <= half_l and twy_z0 <= z <= twy_z1:
            return True
        # Apron-to-taxiway connectors (both airports: x = -340, -185, 0, +185 +- 22 m)
        if 80.0 <= z <= twy_z0 and any(abs(x - cx) <= 22.0 for cx in (-340.0, -185.0, 0.0, 185.0)):
            return True
        # Runway-to-taxiway turnoffs (exact GLB clusters)
        turnoffs = (
            ((-1500.0, -1455.0), (-545.0, -495.0), (495.0, 545.0), (1455.0, 1500.0))
            if is_hub
            else ((-480.0, -435.0), (-185.0, -135.0), (135.0, 185.0), (435.0, 480.0))
        )
        if twy_z1 <= z <= (rwy_z - half_w) and any(lo <= x <= hi for lo, hi in turnoffs):
            return True
        return False

    def _update_surface_friction(self, x: float, z: float) -> None:
        fdm = self.fdm
        if fdm is None:
            return
        paved = self._is_on_paved_surface(x, z)
        self.surface_type = "PAVED" if paved else "GRASS"
        roll_mu = (0.022 if self.aircraft_id == "da40" else 0.020) if paved else 0.095
        stat_mu = 0.80 if paved else 0.55
        dyn_mu = 0.55 if paved else 0.45
        for i in range(3):
            try:
                fdm[f"gear/unit[{i}]/rolling_friction_coeff"] = roll_mu
                fdm[f"gear/unit[{i}]/static_friction_coeff"] = stat_mu
                fdm[f"gear/unit[{i}]/dynamic_friction_coeff"] = dyn_mu
            except Exception:
                pass

    def _apply_wind_vector(self, agl_m: float) -> None:
        fdm = self.fdm
        if fdm is None:
            return
        w_spd = self.weather["windSpeedMps"]
        # Meteorological FROM direction -> TO vector (0 deg = from N => blowing South => -N)
        from_rad = self.weather["windDirDeg"] * DEG
        wn = -w_spd * math.cos(from_rad)
        we = -w_spd * math.sin(from_rad)
        wd = 0.0

        t = self.sim_time
        gust = self.weather["gustMps"]
        if gust > 0.01:
            g_env = 0.5 + 0.5 * math.sin(0.55 * t) * math.cos(0.23 * t + 0.7)
            wn += -gust * g_env * math.cos(from_rad)
            we += -gust * g_env * math.sin(from_rad)

        turb = self.weather["turbulence01"]
        if turb > 0.01:
            amp = turb * 4.5
            wn += amp * (0.55 * math.sin(1.9 * t) + 0.45 * math.cos(4.3 * t + 1.1))
            we += amp * (0.60 * math.cos(2.3 * t + 0.4) + 0.40 * math.sin(5.1 * t))
            wd += amp * 0.35 * (0.65 * math.sin(2.7 * t) + 0.35 * math.sin(6.1 * t + 0.9))

        shear = self.weather["windShear01"]
        if shear > 0.01 and agl_m < 140.0:
            # Smooth low-level microburst/headwind-to-tailwind shear between 140 m and 15 m AGL
            band = clamp((140.0 - agl_m) / 125.0, 0.0, 1.0)
            we += shear * 10.0 * math.sin(band * math.pi)
            wd += shear * 3.8 * math.sin(band * math.pi)

        self.active_wind_n_mps = wn
        self.active_wind_e_mps = we
        fdm["atmosphere/wind-north-fps"] = wn * M_TO_FT
        fdm["atmosphere/wind-east-fps"] = we * M_TO_FT
        fdm["atmosphere/wind-down-fps"] = wd * M_TO_FT

    def _active_tdz_x(self, heading_deg: float | None = None) -> float:
        tdz09 = float(self.airport["runway09_tdz_x"])
        if heading_deg is None and self.fdm is not None:
            heading_deg = _finite(self.fdm["attitude/psi-deg"], 90.0)
        hdg = (heading_deg or 90.0) % 360.0
        # Heading West (180..360) -> Runway 27 end (+|tdz09|); East (0..180) -> Runway 09 (-|tdz09|)
        return abs(tdz09) if 180.0 <= hdg < 360.0 else tdz09

    def _compute_ils_errors_deg(self, x: float, z: float, agl_m: float) -> tuple[float, float]:
        rwy_z = float(self.airport["runway_center_xz"][1])
        hdg = _finite(self.fdm["attitude/psi-deg"], 90.0) % 360.0 if self.fdm is not None else 90.0
        is_rwy27 = 180.0 <= hdg < 360.0
        tdz_x = self._active_tdz_x(hdg)
        if is_rwy27:
            dx = max(50.0, x - tdz_x)
            loc_rad = math.atan2(rwy_z - z, dx)
        else:
            dx = max(50.0, tdz_x - x)
            loc_rad = math.atan2(z - rwy_z, dx)
        gs_rad = math.atan2(max(0.0, agl_m), dx) - math.radians(GLIDESLOPE_DEG)
        return math.degrees(loc_rad), math.degrees(gs_rad)

    def _write_fcs_with_sas(self) -> None:
        fdm = self.fdm
        if fdm is None:
            return
        c = self.ctrl
        for i in range(self.cfg["num_engines"]):
            failed = (self.active_fault == "engine_fail_1" and i == 0) or (
                self.active_fault == "engine_fail_2" and i == 1
            )
            fdm[f"fcs/throttle-cmd-norm[{i}]"] = 0.0 if failed else c["throttle01"]
            if failed:
                fdm[f"propulsion/engine[{i}]/set-running"] = 0

        elev = -c["pitchCmd"]
        ail = c["rollCmd"]
        rud = -c["yawCmd"]

        if self.sas_enabled and self.autonomy_alpha < 0.99:
            p_rate = fdm["velocities/p-rad_sec"]
            q_rate = fdm["velocities/q-rad_sec"]
            r_rate = fdm["velocities/r-rad_sec"]
            beta = fdm["aero/beta-rad"]
            phi = fdm["attitude/phi-rad"]
            on_g = self._is_on_ground()

            if on_g:
                if abs(c["yawCmd"]) < 0.05 and abs(c["rollCmd"]) < 0.05:
                    rud += clamp(r_rate * 1.4, -0.35, 0.35)
                if abs(c["pitchCmd"]) < 0.05:
                    elev += clamp(q_rate * 0.6, -0.25, 0.25)
                self.hold_pitch_rad = clamp(fdm["attitude/theta-rad"], 0.0, 12.0 * DEG)
            else:
                theta = fdm["attitude/theta-rad"]
                if abs(c["pitchCmd"]) < 0.05:
                    pitch_err = self.hold_pitch_rad - theta
                    self.pitch_trim = clamp(self.pitch_trim - pitch_err * (0.40 / SIM_HZ), -0.65, 0.65)
                    elev += clamp(self.pitch_trim - pitch_err * 2.0 + q_rate * 1.15, -0.75, 0.75)
                else:
                    elev += clamp(self.pitch_trim + q_rate * 0.40, -0.75, 0.75)
                    self.hold_pitch_rad = clamp(theta, -22.0 * DEG, 22.0 * DEG)

                if abs(c["rollCmd"]) < 0.05:
                    if abs(phi) < 1.1:
                        self.roll_trim = clamp(self.roll_trim - phi * (0.35 / SIM_HZ), -0.45, 0.45)
                        ail += clamp(self.roll_trim - phi * 1.35 - p_rate * 0.85, -0.60, 0.60)
                    else:
                        ail += clamp(-p_rate * 0.65, -0.50, 0.50)
                else:
                    ail += clamp(self.roll_trim - p_rate * 0.25, -0.45, 0.45)

                rud += clamp(r_rate * 1.2 - beta * 1.8, -0.50, 0.50)

        fdm["fcs/elevator-cmd-norm"] = clamp(elev, -1.0, 1.0)
        fdm["fcs/aileron-cmd-norm"] = clamp(ail, -1.0, 1.0)
        fdm["fcs/rudder-cmd-norm"] = clamp(rud, -1.0, 1.0)
        fdm["fcs/steer-cmd-norm"] = c["yawCmd"]

        brk = 1.0 if c["brake"] else 0.0
        fdm["fcs/left-brake-cmd-norm"] = max(brk, float(c.get("leftBrake", 0.0)))
        fdm["fcs/right-brake-cmd-norm"] = max(brk, float(c.get("rightBrake", 0.0)))
        fdm["fcs/center-brake-cmd-norm"] = 0.0

        flap_cmd = self.jammed_flap_deg if self.active_fault == "flap_jam" else c["flapDeg"]
        gear_cmd = self.jammed_gear_pos if self.active_fault == "gear_jam" else c["gearTarget"]
        fdm["fcs/flap-cmd-norm"] = clamp(flap_cmd / 40.0, 0.0, 1.0)
        fdm["gear/gear-cmd-norm"] = gear_cmd

    def _check_landing_event(self, x: float, z: float, on_ground: bool, vs_fpm: float, pitch_deg: float, roll_deg: float) -> None:
        if not on_ground:
            self.was_airborne = True
            self.airborne_time_s += 1.0 / SIM_HZ
            return

        if self.was_airborne and self.airborne_time_s > 0.6 and (self.sim_time - self.last_touchdown_t) > 2.5:
            rwy_z = float(self.airport["runway_center_xz"][1])
            half_l = float(self.airport["runway_length_m"]) * 0.5
            half_w = float(self.airport["runway_width_m"]) * 0.5
            tdz_x = self._active_tdz_x()
            cl_err = z - rwy_z
            on_rwy = abs(x) <= half_l and abs(cl_err) <= half_w
            tail_limit = 11.5 if self.aircraft_id == "a320" else 14.0
            tailstrike = pitch_deg >= tail_limit
            sink_fpm = max(0.0, -vs_fpm)
            hard = sink_fpm >= 600.0
            if tailstrike:
                rating = "TAILSTRIKE"
            elif not on_rwy:
                rating = "EXCURSION"
            elif sink_fpm < 150.0:
                rating = "BUTTER"
            elif sink_fpm < 300.0:
                rating = "SMOOTH"
            elif sink_fpm < 500.0:
                rating = "FIRM"
            elif sink_fpm < 800.0:
                rating = "HARD"
            else:
                rating = "SEVERE"

            self.last_landing = {
                "rating": rating,
                "touchdownFpm": round(sink_fpm, 1),
                "centerlineErrM": round(cl_err, 2),
                "tdzDistM": round(x - tdz_x, 1),
                "pitchDeg": round(pitch_deg, 2),
                "rollDeg": round(roll_deg, 2),
                "onRunway": on_rwy,
                "tailstrike": tailstrike,
                "hardLanding": hard,
                "airport": self.airport_id,
                "aircraft": self.aircraft_id,
                "t": round(self.sim_time, 2),
            }
            self.last_touchdown_t = self.sim_time
            self.recorder.write_event("touchdown", self.last_landing)

        self.was_airborne = False
        self.airborne_time_s = 0.0

    def step_once(self) -> None:
        fdm = self.fdm
        if fdm is None or self.crashed:
            return
        self.sim_time += 1.0 / SIM_HZ
        x, z = latlon_to_xz(fdm["position/lat-geod-deg"], fdm["position/long-gc-deg"])
        agl_m = max(0.0, fdm["position/h-agl-ft"] * FT_TO_M - self.cfg["rest_agl"])
        self._update_surface_friction(x, z)
        self._apply_wind_vector(agl_m)
        if self.autonomy_mgr is not None and self.autonomy_mgr.enabled:
            if self.autonomy_tick % 6 == 0:  # 20 Hz policy rate matching DEFAULT_SUBSTEPS=6
                live_state = self.get_state(record=False)
                cf = self.autonomy_mgr.compute(live_state, self.aircraft_id, self.epoch)
                if cf is not None:
                    self.ctrl["throttle01"] = cf.throttle
                    self.ctrl["pitchCmd"] = cf.pitch
                    self.ctrl["rollCmd"] = cf.roll
                    self.ctrl["yawCmd"] = cf.yaw
                    self.ctrl["brake"] = False
                    self.ctrl["leftBrake"] = 0.0
                    self.ctrl["rightBrake"] = 0.0
                    if self.active_fault != "flap_jam":
                        self.ctrl["flapDeg"] = cf.flap_cmd
                    if self.active_fault != "gear_jam":
                        self.ctrl["gearTarget"] = cf.gear_cmd
                    self.autonomy_mode = self.autonomy_mgr.mode.value
                    self.autonomy_alpha = self.autonomy_mgr.alpha
                    self.autonomy_policy = self.autonomy_mgr.active_policy_name
                    self.autonomy_latency_ms = self.autonomy_mgr.last_latency_ms
                else:
                    self._disable_autonomy("compute_none")
            self.autonomy_tick += 1
        self._write_fcs_with_sas()
        fdm.run()

        # Recompute position & attitude strictly AFTER fdm.run()
        x, z = latlon_to_xz(fdm["position/lat-geod-deg"], fdm["position/long-gc-deg"])
        raw_agl_m = fdm["position/h-agl-ft"] * FT_TO_M - self.cfg["rest_agl"]
        phi_deg = fdm["attitude/phi-deg"]
        theta_deg = fdm["attitude/theta-deg"]
        vc_kts = fdm["velocities/vc-kts"]
        on_g = self._is_on_ground()
        vs_fpm = fdm["velocities/v-down-fps"] * -60.0

        # Stop JSBSim underground spring explosions on severe ground impact / inverted crash
        bad_num = not all(math.isfinite(v) for v in (x, z, raw_agl_m, phi_deg, theta_deg, vc_kts, vs_fpm))
        severe_impact = (
            raw_agl_m < -2.5
            or (on_g and self.was_airborne and (abs(phi_deg) > 45.0 or abs(theta_deg) > 35.0 or -vs_fpm > 1500.0))
            or vc_kts > 650.0
        )
        if bad_num or severe_impact:
            self._disable_autonomy("crash")
            self.crashed = True
            self.last_landing = {
                "rating": "CRASH",
                "touchdownFpm": round(_finite(max(0.0, -vs_fpm), 0.0), 1),
                "centerlineErrM": round(_finite(z - float(self.airport["runway_center_xz"][1]), 0.0), 2),
                "tdzDistM": round(_finite(x - self._active_tdz_x(_finite(fdm["attitude/psi-deg"], 90.0)), 0.0), 1),
                "pitchDeg": round(_finite(theta_deg, 0.0), 2),
                "rollDeg": round(_finite(phi_deg, 0.0), 2),
                "onRunway": False,
                "tailstrike": True,
                "hardLanding": True,
                "airport": self.airport_id,
                "aircraft": self.aircraft_id,
                "t": round(self.sim_time, 2),
            }
            if not self.last_safe_state:
                self.last_safe_state = TelemetryFrame(
                    source="jsbsim",
                    epoch=self.epoch,
                    aircraft_id=self.aircraft_id,
                    x=float(self.airport["runway09_start_x"]),
                    y=self.ground_y + float(self.cfg["gear_h"]),
                    z=float(self.airport["runway_center_xz"][1]),
                    on_ground=True,
                    active_fault="crash_press_R",
                ).to_legacy_dict()
                self.last_safe_state.update({
                    "airportId": self.airport_id,
                    "groundY": self.ground_y,
                    "aglM": 0.0,
                    "surfaceType": self.surface_type,
                    "stallWarning": False,
                    "engineStatus": [0.0] * self.cfg["num_engines"],
                    "weather": self.weather,
                })
            self.last_safe_state["lastLanding"] = self.last_landing
            self.last_safe_state["speedMps"] = 0.0
            self.last_safe_state["groundSpeedMps"] = 0.0
            self.last_safe_state["verticalSpeedFpm"] = 0.0
            self.last_safe_state["onGround"] = True
            self.last_safe_state["activeFault"] = "crash_press_R"
            self.recorder.write_event("crash", self.last_landing)
            return

        self._check_landing_event(x, z, on_g, vs_fpm, theta_deg, phi_deg)
        if on_g and self.autonomy_mgr is not None and self.autonomy_mgr.enabled:
            self._disable_autonomy("touchdown")

    def step(self, steps: int = 2) -> None:
        for _ in range(steps):
            self.step_once()

    def get_state(self, record: bool = True) -> dict[str, Any]:
        if self.crashed and self.last_safe_state:
            self.last_safe_state["epoch"] = self.epoch
            self.last_safe_state["recorderActive"] = self.recorder.active
            self.last_safe_state["recordPath"] = str(self.recorder.path) if self.recorder.path else ""
            return self.last_safe_state
        fdm = self.fdm
        if fdm is None:
            return {}
        x, z = latlon_to_xz(_finite(fdm["position/lat-geod-deg"], 28.5562), _finite(fdm["position/long-gc-deg"], 77.1))
        h_agl_m = _finite(fdm["position/h-agl-ft"], self.cfg["rest_agl"] * M_TO_FT) * FT_TO_M
        agl_m = max(0.0, h_agl_m - self.cfg["rest_agl"])
        y = self.ground_y + agl_m + self.cfg["gear_h"]

        heading_deg = _finite(fdm["attitude/psi-deg"], 90.0)
        pitch_rad = _finite(fdm["attitude/theta-rad"], 0.0)
        roll_rad = _finite(fdm["attitude/phi-rad"], 0.0)
        speed_mps = max(0.0, _finite(fdm["velocities/vc-kts"], 0.0) * KTS_TO_MPS)
        ground_speed_mps = max(0.0, _finite(fdm["velocities/vg-fps"], 0.0) * FT_TO_M)
        vs_fpm = _finite(fdm["velocities/v-down-fps"], 0.0) * -60.0
        aoa_deg = _finite(fdm["aero/alpha-deg"], 0.0)
        beta_deg = _finite(fdm["aero/beta-deg"], 0.0)
        on_ground = self._is_on_ground()
        gear_pos = clamp(_finite(fdm["gear/gear-pos-norm"], 1.0), 0.0, 1.0)
        loc_err_deg, gs_err_deg = self._compute_ils_errors_deg(x, z, agl_m)
        stall_aoa = 15.5
        stall_margin = clamp((stall_aoa - aoa_deg) / stall_aoa, 0.0, 1.5)
        stall_warning = (not on_ground) and (aoa_deg >= 13.5 or speed_mps < 1.05 * self.cfg["stall_mps"])

        if self.aircraft_id == "a320":
            n1 = _finite(fdm["propulsion/engine[0]/n1"], 0.0)
            n2 = _finite(fdm["propulsion/engine[1]/n1"], 0.0)
            prop_rpm = max(0.0, n1 * self.cfg["rpm_scale"])
            eng_status = [round(n1, 1), round(n2, 1)]
        else:
            prop_rpm = max(0.0, _finite(fdm["propulsion/engine[0]/engine-rpm"], 0.0))
            eng_status = [round(prop_rpm, 0)]

        tf = TelemetryFrame(
            source="jsbsim",
            epoch=self.epoch,
            aircraft_id=self.aircraft_id,
            x=_finite(x, 0.0),
            y=_finite(y, self.ground_y + self.cfg["gear_h"]),
            z=_finite(z, 0.0),
            heading_rad=-heading_deg * DEG,
            heading_deg=heading_deg,
            pitch_rad=pitch_rad,
            roll_rad=-roll_rad,  # Godot +Z aft: positive Z-rot lifts +X wing
            roll_deg=roll_rad / DEG,
            speed_mps=speed_mps,
            ground_speed_mps=ground_speed_mps if on_ground else 0.0,
            vertical_speed_fpm=vs_fpm,
            aoa_deg=aoa_deg,
            beta_deg=beta_deg,
            stall_margin=stall_margin,
            ils_loc_err_deg=_finite(loc_err_deg, 0.0),
            ils_gs_err_deg=_finite(gs_err_deg, 0.0),
            on_ground=on_ground,
            throttle01=clamp(_finite(fdm["fcs/throttle-cmd-norm[0]"], 0.0), 0.0, 1.0),
            aileron_left_rad=_finite(fdm["fcs/left-aileron-pos-rad"], 0.0),
            aileron_right_rad=_finite(fdm["fcs/right-aileron-pos-rad"], 0.0),
            elevator_rad=_finite(fdm["fcs/elevator-pos-rad"], 0.0),
            rudder_rad=_finite(fdm["fcs/rudder-pos-rad"], 0.0),
            flap_deg=self.jammed_flap_deg if self.active_fault == "flap_jam" else _finite(fdm["fcs/flap-pos-deg"], 0.0),
            flap_rad=(self.jammed_flap_deg if self.active_fault == "flap_jam" else _finite(fdm["fcs/flap-pos-deg"], 0.0)) * DEG,
            gear01=gear_pos,
            prop_rpm=prop_rpm,
            wind_north_mps=_finite(self.active_wind_n_mps, 0.0),
            wind_east_mps=_finite(self.active_wind_e_mps, 0.0),
            active_fault=self.active_fault,
            autonomy_mode=self.autonomy_mode,
            autonomy_alpha=self.autonomy_alpha,
            workload_score=0.0,
        )
        out = tf.to_legacy_dict()
        out.update(
            {
                "airportId": self.airport_id,
                "groundY": self.ground_y,
                "aglM": _finite(agl_m, 0.0),
                "pRadSec": _finite(fdm["velocities/p-rad_sec"], 0.0),
                "qRadSec": _finite(fdm["velocities/q-rad_sec"], 0.0),
                "rRadSec": _finite(fdm["velocities/r-rad_sec"], 0.0),
                "autonomyPolicy": self.autonomy_policy,
                "autonomyLatencyMs": round(_finite(self.autonomy_latency_ms, 0.0), 3),
                "surfaceType": self.surface_type,
                "stallWarning": stall_warning,
                "engineStatus": eng_status,
                "weather": self.weather,
                "recorderActive": self.recorder.active,
                "recordPath": str(self.recorder.path) if self.recorder.path else "",
                "lastLanding": self.last_landing,
            }
        )
        if record:
            self.last_safe_state = {k: (v.copy() if isinstance(v, (dict, list)) else v) for k, v in out.items()}
            self.recorder.write_sample(out, ctrl=self.ctrl, sim_time=self.sim_time)
        return out


async def handle_client(ws) -> None:
    runner = JSBSimRunner()
    print(f"[JSBSim] Client connected ({runner.cfg['jsbsim_model']} @ {runner.airport_id})")

    sim_dt = 1.0 / SIM_HZ
    stream_dt = 1.0 / STREAM_HZ
    acc = 0.0
    prev_wall = time.perf_counter()
    last_send = 0.0

    async def recv_loop() -> None:
        async for raw in ws:
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(msg, dict):
                continue
            try:
                mtype = msg.get("type")
                if mtype == "controls":
                    runner.apply_controls(msg)
                elif mtype == "reset":
                    runner.reset(msg.get("spawn", {}), epoch=msg.get("epoch"), airport_id=msg.get("airport"))
                elif mtype == "aircraft":
                    runner.load_aircraft(
                        msg.get("aircraft", "da40"),
                        msg.get("spawn", {}),
                        epoch=msg.get("epoch"),
                        airport_id=msg.get("airport"),
                    )
                elif mtype == "airport":
                    runner.set_airport(str(msg.get("airport", runner.airport_id)))
                    if "spawn" in msg:
                        runner.reset(msg["spawn"], epoch=msg.get("epoch"), airport_id=runner.airport_id)
                elif mtype == "weather":
                    runner.apply_weather(msg)
                elif mtype == "fault":
                    runner.apply_fault(str(msg.get("fault", "none")))
                elif mtype == "autonomy":
                    runner.apply_autonomy(msg)
                elif mtype == "record":
                    if bool(msg.get("enabled", not runner.recorder.active)):
                        path = runner.recorder.start(runner.aircraft_id, runner.airport_id)
                        print(f"[REC] Started {path}")
                    else:
                        runner.recorder.stop()
                        print("[REC] Stopped")
            except Exception as exc:
                mtype_dbg = msg.get("type") if isinstance(msg, dict) else type(msg).__name__
                print(f"[JSBSim] Ignoring malformed msg {mtype_dbg!r}: {exc}")

    recv_task = asyncio.create_task(recv_loop())
    try:
        while not recv_task.done():
            now = time.perf_counter()
            wall_dt = min(0.08, max(0.0, now - prev_wall))
            prev_wall = now
            acc += wall_dt

            steps = 0
            while acc >= sim_dt and steps < 12:
                runner.step_once()
                acc -= sim_dt
                steps += 1

            if now - last_send >= stream_dt:
                last_send = now
                await ws.send(json.dumps(runner.get_state(), allow_nan=False))

            await asyncio.sleep(0.004)
    except websockets.ConnectionClosed:
        pass
    finally:
        runner.recorder.stop()
        recv_task.cancel()
        print("[JSBSim] Client disconnected")


async def main() -> None:
    print(f"[JSBSim] Protocol v2 listening on ws://{HOST}:{PORT} (120 Hz | models: DA40NG, A320)")
    async with websockets.serve(handle_client, HOST, PORT):
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
