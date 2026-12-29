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
import copy
import os
import random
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
from sim_core.env_physics import (  # noqa: E402
    CONTROL_SUBSTEPS,
    GLIDESLOPE_DEG,
    SASController,
    SIM_HZ,
    active_tdz_x,
    compute_ils_errors_deg,
    compute_wind_vector,
    infer_flight_phase,
    is_on_paved_surface,
    surface_coeffs,
)

from sim_core.fbw_a320 import A320FBWComputer, FBWLaw  # noqa: E402
from sim_core.sensors_actuators import ActuatorDynamics, SensorSuite  # noqa: E402
from sim_core.world_collision import AirportCollider, get_airport_collider  # noqa: E402

LOCAL_AIRCRAFT_DIR = str(SCRIPT_DIR / "aircraft")
LOCAL_ENGINE_DIR = str(SCRIPT_DIR / "engine")
LOGS_DIR = REPO_ROOT / "logs"

HOST = "127.0.0.1"
PORT = 8765
STREAM_HZ = 60
VALID_FAULTS = (
    "none",
    "engine_fail_1",
    "engine_fail_2",
    "flap_jam",
    "gear_jam",
    "adiru_fail_1",
    "adiru_fail_2",
    "pitot_block",
    "hyd_loss",
    "dual_hyd_loss",
)


class FlightRecorder:
    """Deterministic 20 Hz sim-time black-box & ML dataset recorder (`logs/flight_*.jsonl`)."""

    def __init__(self, auto_record: bool = False) -> None:
        self.fp = None
        self.path: Path | None = None
        self.flight_id = ""
        self.sample_count = 0
        self.auto_record = bool(auto_record)
        self.user_disabled = False
        self._seq = 0

    @property
    def active(self) -> bool:
        return self.fp is not None

    def start(self, aircraft_id: str, airport_id: str, outcome_prev: str = "ABORTED", user_initiated: bool = False) -> str:
        if user_initiated:
            self.user_disabled = False
        self.stop(outcome=outcome_prev)
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        self._seq += 1
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        self.flight_id = f"{aircraft_id}_{airport_id}_{stamp}_f{self._seq:03d}"
        self.path = LOGS_DIR / f"flight_{self.flight_id}.jsonl"
        self.fp = self.path.open("w", encoding="utf-8")
        self.sample_count = 0
        self.write_event("session_start", {"flightId": self.flight_id, "aircraft": aircraft_id, "airport": airport_id, "hz": SIM_HZ // CONTROL_SUBSTEPS})
        return str(self.path)

    def write_sample(
        self,
        state: dict[str, Any],
        ctrl: dict[str, Any] | None = None,
        sim_time: float = 0.0,
        step_idx: int = 0,
        phase: str = "",
        human_ctrl: dict[str, Any] | None = None,
        ai_ctrl: dict[str, Any] | None = None,
        sas_delta: dict[str, Any] | None = None,
        applied_ctrl: dict[str, Any] | None = None,
        prev_action: list[float] | None = None,
        target_alt_m: float = 65.0,
        target_hdg_deg: float = 90.0,
        weather: dict[str, Any] | None = None,
    ) -> None:
        if self.fp is None:
            return
        self.sample_count += 1
        payload: dict[str, Any] = {
            "type": "telemetry",
            "flightId": self.flight_id,
            "step": int(step_idx),
            "simTime": round(sim_time, 4),
            "phase": phase,
            "data": state,
        }
        if ctrl is not None:
            payload["ctrl"] = dict(ctrl)
        if human_ctrl is not None:
            payload["humanCtrl"] = dict(human_ctrl)
        if ai_ctrl is not None:
            payload["aiCtrl"] = dict(ai_ctrl)
        if sas_delta is not None:
            payload["sasDelta"] = dict(sas_delta)
        if applied_ctrl is not None:
            payload["appliedCtrl"] = dict(applied_ctrl)
        if prev_action is not None:
            payload["prevAction"] = [round(float(x), 6) for x in prev_action]
        payload["targetAltM"] = round(float(target_alt_m), 2)
        payload["targetHdgDeg"] = round(float(target_hdg_deg), 2)
        if weather is not None:
            payload["weather"] = dict(weather)
        self.fp.write(json.dumps(payload, allow_nan=False) + "\n")
        if self.sample_count % 20 == 0:
            self.fp.flush()

    def write_event(self, event: str, payload: dict[str, Any]) -> None:
        if self.fp is None:
            return
        self.fp.write(json.dumps({"type": event, "flightId": self.flight_id, "t": time.time(), "data": payload}, allow_nan=False) + "\n")
        self.fp.flush()

    def stop(self, outcome: str = "ABORTED", user_initiated: bool = False) -> None:
        if user_initiated:
            self.user_disabled = True
        if self.fp is not None:
            old_path = self.path
            old_count = self.sample_count
            try:
                if old_count > 0:
                    self.write_event("session_stop", {"flightId": self.flight_id, "outcome": outcome, "samples": old_count})
            finally:
                try:
                    self.fp.close()
                finally:
                    self.fp = None
                    self.path = None
                    self.sample_count = 0
                    if old_count == 0 and old_path is not None and old_path.exists():
                        old_path.unlink(missing_ok=True)


def _finite(v: float, default: float = 0.0) -> float:
    return v if math.isfinite(v) else default


class JSBSimRunner:
    def __init__(self, auto_record: bool = False) -> None:
        self.fdm: jsbsim.FGFDMExec | None = None
        self.aircraft_id = "da40"
        self.airport_id = AIRCRAFT_SPECS["da40"]["default_airport"]
        self.cfg = AIRCRAFT_SPECS["da40"]
        self.airport = AIRPORTS[self.airport_id]
        self.collider: AirportCollider = get_airport_collider(self.airport_id)
        self.ground_y = float(self.airport["runway_top_y"])
        self.epoch = 0
        self.sim_time = 0.0
        self.sim_step_idx = 0
        self.sas_enabled = True
        self.sas = SASController(SIM_HZ)
        self.fbw = A320FBWComputer(SIM_HZ)
        self.actuators = ActuatorDynamics("da40", SIM_HZ)
        self.sensors = SensorSuite(seed=42)
        self.last_sensor_alert = ""
        self.active_fbw_law = FBWLaw.NORMAL.value
        self.ecam_alert = ""
        self.hold_pitch_rad = 0.0
        self.pitch_trim = 0.0
        self.roll_trim = 0.0
        self.surface_override = ""
        self.target_alt_m = 65.0
        self.target_hdg_deg = 90.0
        self.prev_action = [0.0, 0.0, 0.0, -1.0]
        self.last_sas_delta: dict[str, Any] = {"elev": 0.0, "ail": 0.0, "rud": 0.0, "weight": 0.0, "holdPitchRad": 0.0}
        self.last_ai_ctrl: dict[str, Any] | None = None
        self.last_applied_ctrl: dict[str, Any] = {}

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
        self.failed_engines: set[int] = set()
        self.surface_type = "PAVED"
        self.jammed_flap_deg = 0.0
        self.jammed_gear_pos = 1.0
        self._last_meas: dict[str, Any] | None = None

        # Landing grader & crash state
        self.crashed = False
        self.last_safe_state: dict[str, Any] = {}
        self.was_airborne = False
        self.airborne_time_s = 0.0
        self.last_touchdown_t = -10.0
        self.last_landing: dict[str, Any] | None = None
        self.recorder = FlightRecorder(auto_record=auto_record)

        # Lazy-loaded RL autopilot manager (zero startup cost when unused)
        self.autonomy_mgr: Any = None
        self.autonomy_tick = 0
        self.autonomy_mode = AutonomyMode.MANUAL.value
        self.autonomy_alpha = 0.0
        self.autonomy_policy = ""
        self.autonomy_latency_ms = 0.0
        self.workload_score = 0.0
        self.risk_score = 0.0
        self.effort_score = 0.0
        self.override_active = False
        self.autonomy_reason = "manual"
        self.hitl_samples = 0
        self.human_ctrl: dict[str, Any] = {
            "throttle01": 0.0, "pitchCmd": 0.0, "rollCmd": 0.0, "yawCmd": 0.0,
            "brake": False, "leftBrake": 0.0, "rightBrake": 0.0, "flapDeg": 0.0, "gearTarget": 1.0,
            "override_flag": False, "source": "pilot",
        }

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
            self.collider = get_airport_collider(airport_id)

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
        prev_outcome = "CRASH" if self.crashed else (str(self.last_landing["rating"]) if self.last_landing else "ABORTED")
        self.epoch = self.epoch + 1 if epoch is None else int(epoch)
        self.sim_time = 0.0
        self.sim_step_idx = 0
        seed = spawn.get("turbSeed")
        self.turb_seed = int(seed) if seed is not None else random.randrange(1, 2**31)
        self.crashed = False
        self.last_safe_state = {}
        self.active_fault = "none"
        self.failed_engines.clear()
        self.surface_override = ""
        self.active_fbw_law = ""
        self.ecam_alert = ""
        self._last_meas = None
        self.last_landing = None
        self.last_touchdown_t = -10.0
        self.last_ai_ctrl = None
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
        if airborne and speed_mps <= 1.0:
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
            self.sas.reset(fdm["attitude/theta-rad"])
            self.fbw.reset(fdm["fcs/pitch-trim-cmd-norm"])
            self.hold_pitch_rad = self.sas.hold_pitch_rad
            self.pitch_trim = 0.0
            self.roll_trim = 0.0
            self.target_alt_m = alt_offset
            self.target_hdg_deg = heading_deg
            self.was_airborne = True
            self.airborne_time_s = 1.0
        else:
            self.sas.reset(0.0)
            self.fbw.reset(0.0)
            self.hold_pitch_rad = 0.0
            self.pitch_trim = 0.0
            self.roll_trim = 0.0
            self.target_alt_m = 300.0
            self.target_hdg_deg = heading_deg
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
        self.prev_action = [0.0, 0.0, 0.0, 2.0 * init_thr - 1.0]
        self.actuators.reset(self.aircraft_id, init_thr=init_thr)
        self.sensors.reset()
        self.last_sensor_alert = ""
        self.last_sas_delta = {"elev": 0.0, "ail": 0.0, "rud": 0.0, "weight": 0.0, "holdPitchRad": round(self.hold_pitch_rad, 6)}
        self.last_applied_ctrl = {}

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
        self.human_ctrl = dict(self.ctrl)
        self.human_ctrl["override_flag"] = False
        self.human_ctrl["source"] = "pilot"
        self._update_surface_friction(x, z)
        safe_spawn = {
            "x": x,
            "z": z,
            "groundY": self.ground_y,
            "altOffset": alt_offset,
            "headingDeg": heading_deg,
            "speedMps": speed_mps,
            "airborne": airborne,
            "turbSeed": self.turb_seed,
        }
        if self.recorder.auto_record and not self.recorder.user_disabled:
            self.recorder.start(self.aircraft_id, self.airport_id, outcome_prev=prev_outcome)
        init_trim = {
            "pitchTrimCmd": round(_finite(fdm["fcs/pitch-trim-cmd-norm"], 0.0), 8),
            "rollTrimCmd": round(_finite(fdm["fcs/roll-trim-cmd-norm"], 0.0), 8),
            "yawTrimCmd": round(_finite(fdm["fcs/yaw-trim-cmd-norm"], 0.0), 8),
            "throttle01": round(_finite(init_thr, 0.0), 8),
            "flapDeg": round(_finite(init_flap, 0.0), 3),
        }
        self.recorder.write_event("reset", {"aircraft": self.aircraft_id, "airport": self.airport_id, "turbSeed": self.turb_seed, "spawn": safe_spawn, "surfaceOverride": self.surface_override, "initTrim": init_trim})

    def _disable_autonomy(self, reason: str = "") -> None:
        if self.autonomy_mgr is not None and self.autonomy_mgr.enabled:
            self.autonomy_mgr.disable(reason)
            fdm = self.fdm
            if fdm is not None:
                self.sas.reset(fdm["attitude/theta-rad"])
                self.hold_pitch_rad = self.sas.hold_pitch_rad
            self.pitch_trim = 0.0
            self.roll_trim = 0.0
        self.last_ai_ctrl = None
        self.autonomy_mode = AutonomyMode.MANUAL.value
        self.autonomy_alpha = 0.0
        self.autonomy_policy = ""
        self.autonomy_latency_ms = 0.0
        self.workload_score = 0.0
        self.risk_score = 0.0
        self.effort_score = 0.0
        self.override_active = False
        self.autonomy_reason = reason or "manual"
        self.autonomy_tick = 0

    def apply_autonomy(self, msg: dict) -> None:
        mode_req = str(msg.get("mode", "MANUAL")).upper()
        task_req = str(msg.get("task", "ils_approach"))
        if mode_req in ("MANUAL", "OFF", "NONE"):
            self._disable_autonomy("client_toggle")
            self.recorder.write_event("autonomy", {"mode": "MANUAL"})
            return
        if self.crashed or self._is_on_ground():
            print("[AI][WARN] Ignoring autonomy enable while on ground or crashed")
            self._disable_autonomy("on_ground")
            return
        if self.autonomy_mgr is None:
            from ai.autonomy_server import AutonomyManager  # noqa: E402

            self.autonomy_mgr = AutonomyManager()
        ok = self.autonomy_mgr.enable(
            self.aircraft_id,
            task=task_req,
            init_throttle01=float(self.ctrl.get("throttle01", 0.45)),
            requested_mode=mode_req,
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
        self.human_ctrl["throttle01"] = clamp(float(msg.get("throttle01", self.human_ctrl["throttle01"])), 0.0, 1.0)
        self.human_ctrl["pitchCmd"] = clamp(float(msg.get("pitchCmd", 0.0)), -1.0, 1.0)
        self.human_ctrl["rollCmd"] = clamp(float(msg.get("rollCmd", 0.0)), -1.0, 1.0)
        self.human_ctrl["yawCmd"] = clamp(float(msg.get("yawCmd", 0.0)), -1.0, 1.0)
        self.human_ctrl["brake"] = bool(msg.get("brake", False))
        self.human_ctrl["leftBrake"] = clamp(float(msg.get("leftBrake", 0.0)), 0.0, 1.0)
        self.human_ctrl["rightBrake"] = clamp(float(msg.get("rightBrake", 0.0)), 0.0, 1.0)
        self.human_ctrl["pitchTrim"] = clamp(float(msg.get("pitchTrim", 0.0)), -1.0, 1.0)
        self.ctrl["pitchTrim"] = 0.0
        self.human_ctrl["override_flag"] = bool(msg.get("override_flag", False))
        self.human_ctrl["source"] = str(msg.get("source", "pilot"))
        if self.active_fault != "flap_jam":
            self.human_ctrl["flapDeg"] = clamp(float(msg.get("flapDeg", self.human_ctrl["flapDeg"])), 0.0, 40.0)
        if self.active_fault != "gear_jam":
            self.human_ctrl["gearTarget"] = clamp(float(msg.get("gearTarget", self.human_ctrl["gearTarget"])), 0.0, 1.0)

        if self.autonomy_mgr is not None and self.autonomy_mgr.enabled:
            if self.autonomy_mgr.should_override(msg):
                self._disable_autonomy("pilot_override")
                self.recorder.write_event("autonomy_override", {"source": str(msg.get("source", "pilot"))})
            elif self.autonomy_mgr.requested_mode in (AutonomyMode.SHARED, AutonomyMode.ASSIST):
                if "sas" in msg:
                    self.sas_enabled = bool(msg["sas"])
                return
            else:
                return
        self.ctrl["throttle01"] = self.human_ctrl["throttle01"]
        self.ctrl["pitchCmd"] = self.human_ctrl["pitchCmd"]
        self.ctrl["rollCmd"] = self.human_ctrl["rollCmd"]
        self.ctrl["yawCmd"] = self.human_ctrl["yawCmd"]
        self.ctrl["pitchTrim"] = self.human_ctrl["pitchTrim"]
        self.ctrl["brake"] = self.human_ctrl["brake"]
        self.ctrl["leftBrake"] = self.human_ctrl["leftBrake"]
        self.ctrl["rightBrake"] = self.human_ctrl["rightBrake"]
        if self.active_fault != "flap_jam":
            self.ctrl["flapDeg"] = self.human_ctrl["flapDeg"]
        if self.active_fault != "gear_jam":
            self.ctrl["gearTarget"] = self.human_ctrl["gearTarget"]
        if "sas" in msg:
            self.sas_enabled = bool(msg["sas"])

    def apply_weather(self, msg: dict) -> None:
        for k, hi in (("windSpeedMps", 30.0), ("gustMps", 18.0), ("turbulence01", 1.0), ("windShear01", 1.0)):
            if k in msg:
                self.weather[k] = clamp(float(msg[k]), 0.0, hi)
        if "windDirDeg" in msg:
            self.weather["windDirDeg"] = _finite(float(msg["windDirDeg"]), self.weather["windDirDeg"]) % 360.0
        if "surfacePreset" in msg:
            sp = str(msg["surfacePreset"]).upper()
            self.surface_override = sp if sp in ("WET", "ICY") else ""
        self.recorder.write_event("weather", {**dict(self.weather), "surfaceOverride": self.surface_override})

    def apply_fault(self, fault: str) -> None:
        if fault not in VALID_FAULTS:
            return
        if fault == "engine_fail_2" and self.cfg["num_engines"] < 2:
            print(f"[JSBSim] Ignoring {fault} on single-engine aircraft {self.aircraft_id}")
            return
        self.active_fault = fault
        self._last_meas = None
        fdm = self.fdm
        if fdm is None:
            return
        if fault == "none":
            self.failed_engines.clear()
            self.sensors.step_faults("none", 0.0)
            self._last_meas = None
            for i in range(self.cfg["num_engines"]):
                fdm[f"propulsion/engine[{i}]/set-running"] = 1
        elif fault == "engine_fail_1":
            self.failed_engines.add(0)
            fdm["propulsion/engine[0]/set-running"] = 0
        elif fault == "engine_fail_2":
            self.failed_engines.add(1)
            fdm["propulsion/engine[1]/set-running"] = 0
        elif fault == "flap_jam":
            self.jammed_flap_deg = float(fdm["fcs/flap-pos-deg"])
        elif fault == "gear_jam":
            self.jammed_gear_pos = float(fdm["gear/gear-pos-norm"])
        self.recorder.write_event("fault", {"fault": fault})

    def apply_sensor_config(self, msg: dict) -> None:
        if "noiseScale" in msg:
            self.sensors.noise_scale = clamp(float(msg["noiseScale"]), 0.0, 5.0)
        if "actuatorLag" in msg:
            self.actuators.enabled = bool(msg["actuatorLag"])
        self._last_meas = None
        self.recorder.write_event(
            "sensor_config",
            {"noiseScale": self.sensors.noise_scale, "actuatorLag": self.actuators.enabled},
        )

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
        return is_on_paved_surface(self.airport_id, self.airport, x, z)

    def _update_surface_friction(self, x: float, z: float) -> None:
        fdm = self.fdm
        if fdm is None:
            return
        paved = self._is_on_paved_surface(x, z)
        self.surface_type = (self.surface_override if self.surface_override in ("WET", "ICY") else "PAVED") if paved else "GRASS"
        roll_mu, stat_mu, dyn_mu = surface_coeffs(self.surface_type, self.aircraft_id)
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
        wn, we, wd = compute_wind_vector(self.weather, self.sim_time, agl_m, getattr(self, "turb_seed", 0))
        self.active_wind_n_mps = wn
        self.active_wind_e_mps = we
        fdm["atmosphere/wind-north-fps"] = wn * M_TO_FT
        fdm["atmosphere/wind-east-fps"] = we * M_TO_FT
        fdm["atmosphere/wind-down-fps"] = wd * M_TO_FT

    def _active_tdz_x(self, heading_deg: float | None = None) -> float:
        if heading_deg is None and self.fdm is not None:
            heading_deg = _finite(self.fdm["attitude/psi-deg"], 90.0)
        return active_tdz_x(self.airport, heading_deg or 90.0)

    def _compute_ils_errors_deg(self, x: float, z: float, agl_m: float) -> tuple[float, float]:
        hdg = _finite(self.fdm["attitude/psi-deg"], 90.0) % 360.0 if self.fdm is not None else 90.0
        return compute_ils_errors_deg(self.airport, x, z, agl_m, hdg)

    def _sensors_degraded(self) -> bool:
        return self.active_fault in ("pitot_block", "adiru_fail_1", "adiru_fail_2") or self.sensors.noise_scale > 0.0

    def _sensed_state(self, state: dict[str, Any]) -> dict[str, Any]:
        """Copy of telemetry as the avionics see it. AGL stays true: it stands in for the radio altimeter."""
        out = dict(state)
        for true_key in ("speedMps", "pitchRad", "rollDeg", "aoaDeg", "ilsGsErrDeg", "ilsLocErrDeg"):
            meas_key = "measured" + true_key[0].upper() + true_key[1:]
            out[true_key] = state.get(meas_key, state.get(true_key))
        return out

    def _sensed_air_data(self) -> tuple[float, float, float, float]:
        """(theta_rad, phi_rad, aoa_deg, vc_kts) as fed to the FBW / SAS."""
        fdm = self.fdm
        theta = float(fdm["attitude/theta-rad"])
        phi = float(fdm["attitude/phi-rad"])
        aoa = float(fdm["aero/alpha-deg"])
        vc = float(fdm["velocities/vc-kts"])
        if self._sensors_degraded():
            if self._last_meas is None:
                self.get_state(record=False)
            m = self._last_meas
            theta, phi = m["measuredPitchRad"], m["measuredRollDeg"] * DEG
            aoa, vc = m["measuredAoaDeg"], m["measuredSpeedMps"] / KTS_TO_MPS
        return theta, phi, aoa, vc

    def _apply_manual_trim(self, c: dict) -> None:
        """pitchTrim: +1 trims nose-up, -1 nose-down (held switch, 0.1 of full travel per second)."""
        rate = clamp(float(c.get("pitchTrim", 0.0)), -1.0, 1.0)
        if rate == 0.0:
            return
        delta = -rate * 0.10 / SIM_HZ  # JSBSim: negative trim = nose-up
        if self.cfg.get("fbw"):
            self.fbw.ths_trim = clamp(self.fbw.ths_trim + delta, -1.0, 1.0)
        else:
            cur = float(self.fdm["fcs/pitch-trim-cmd-norm"])
            self.fdm["fcs/pitch-trim-cmd-norm"] = clamp(cur + delta, -1.0, 1.0)

    def _write_fcs_with_sas(self) -> None:
        fdm = self.fdm
        if fdm is None:
            return
        c = self.ctrl
        thrs: list[float] = []
        for i in range(self.cfg["num_engines"]):
            failed = i in self.failed_engines
            t_val = 0.0 if failed else float(c["throttle01"])
            fdm[f"fcs/throttle-cmd-norm[{i}]"] = t_val
            thrs.append(t_val)
            if failed:
                fdm[f"propulsion/engine[{i}]/set-running"] = 0

        # Smooth linear SAS/FBW fade instead of discontinuous alpha=0.80 cliff:
        # 1.0 in MANUAL, 0.0 in AUTO_RECOVER (matches SAS-free JSBSimFlightEnv training).
        sas_weight = 0.0 if not self.sas_enabled else clamp(1.0 - self.autonomy_alpha, 0.0, 1.0)
        flap_cmd = self.jammed_flap_deg if self.active_fault == "flap_jam" else c["flapDeg"]
        gear_cmd = self.jammed_gear_pos if self.active_fault == "gear_jam" else c["gearTarget"]
        theta_s, phi_s, aoa_s, vc_s = self._sensed_air_data()
        self._apply_manual_trim(c)
        if self.cfg.get("fbw"):
            agl_ft_now = max(0.0, float(fdm["position/h-agl-ft"]) - float(self.cfg["rest_agl"]) * M_TO_FT)
            nz_g = clamp(-_finite(fdm["accelerations/n-pilot-z-norm"], -1.0), -3.0, 5.0)
            fbw_out = self.fbw.compute(
                pitch_cmd=float(c["pitchCmd"]),
                roll_cmd=float(c["rollCmd"]),
                yaw_cmd=float(c["yawCmd"]),
                theta_rad=theta_s,
                phi_rad=phi_s,
                p_rate=float(fdm["velocities/p-rad_sec"]),
                q_rate=float(fdm["velocities/q-rad_sec"]),
                r_rate=float(fdm["velocities/r-rad_sec"]),
                aoa_deg=aoa_s,
                beta_rad=float(fdm["aero/beta-rad"]),
                nz_g=nz_g,
                vc_kts=vc_s,
                agl_ft=agl_ft_now,
                flap_deg=float(flap_cmd),
                gear_down=float(gear_cmd) > 0.5,
                on_ground=self._is_on_ground(),
                fault=self.active_fault,
                weight=sas_weight,
            )
            elev, ail, rud = fbw_out.elev_cmd, fbw_out.ail_cmd, fbw_out.rud_cmd
            fdm["fcs/pitch-trim-cmd-norm"] = fbw_out.ths_trim_norm
            self.active_fbw_law = fbw_out.law.value
            self.ecam_alert = fbw_out.ecam_alert
            self.last_sas_delta = {
                "elev": round(elev + float(c["pitchCmd"]), 6),
                "ail": round(ail - float(c["rollCmd"]), 6),
                "rud": round(rud + float(c["yawCmd"]), 6),
                "weight": round(sas_weight, 4),
                "fbwLaw": self.active_fbw_law,
                "ecamAlert": self.ecam_alert,
            }
        else:
            elev, ail, rud, sas_delta = self.sas.compute(
                pitch_cmd=float(c["pitchCmd"]),
                roll_cmd=float(c["rollCmd"]),
                yaw_cmd=float(c["yawCmd"]),
                theta_rad=theta_s,
                phi_rad=phi_s,
                p_rate=float(fdm["velocities/p-rad_sec"]),
                q_rate=float(fdm["velocities/q-rad_sec"]),
                r_rate=float(fdm["velocities/r-rad_sec"]),
                beta_rad=float(fdm["aero/beta-rad"]),
                on_ground=self._is_on_ground(),
                weight=sas_weight,
            )
            self.active_fbw_law = ""
            self.ecam_alert = ""
            self.hold_pitch_rad = self.sas.hold_pitch_rad
            self.pitch_trim = self.sas.pitch_trim
            self.roll_trim = self.sas.roll_trim
            self.last_sas_delta = sas_delta

        elev, ail, rud, thr_act = self.actuators.step(elev, ail, rud, float(c["throttle01"]), fault=self.active_fault)
        if self.actuators.enabled:
            for i in range(self.cfg["num_engines"]):
                failed = i in self.failed_engines
                t_val = 0.0 if failed else thr_act
                fdm[f"fcs/throttle-cmd-norm[{i}]"] = t_val
                thrs[i] = t_val

        fdm["fcs/elevator-cmd-norm"] = elev
        fdm["fcs/aileron-cmd-norm"] = ail
        fdm["fcs/rudder-cmd-norm"] = rud
        # Speed-dependent nosewheel steering (full authority <=10 m/s taxi, tapered at takeoff speed
        # so high-speed steering never flips narrow-track jets like F-16C onto their canopy)
        vg_mps = max(0.0, _finite(fdm["velocities/vg-fps"], 0.0) * FT_TO_M)
        steer_scale = 1.0 if vg_mps <= 10.0 else clamp(1.0 - (vg_mps - 10.0) / 35.0 * 0.85, 0.15, 1.0)
        fdm["fcs/steer-cmd-norm"] = float(c["yawCmd"]) * steer_scale

        brk = 1.0 if c["brake"] else 0.0
        lb = max(brk, float(c.get("leftBrake", 0.0)))
        rb = max(brk, float(c.get("rightBrake", 0.0)))
        fdm["fcs/left-brake-cmd-norm"] = lb
        fdm["fcs/right-brake-cmd-norm"] = rb
        fdm["fcs/center-brake-cmd-norm"] = 0.0

        fdm["fcs/flap-cmd-norm"] = clamp(flap_cmd / 40.0, 0.0, 1.0)
        fdm["gear/gear-cmd-norm"] = gear_cmd

        eff_thr = thr_act if self.actuators.enabled else float(c["throttle01"])
        self.last_applied_ctrl = {
            "elevatorCmd": round(elev, 6),
            "aileronCmd": round(ail, 6),
            "rudderCmd": round(rud, 6),
            "steerCmd": round(float(c["yawCmd"]), 6),
            "throttle01": round(eff_thr, 6),
            "throttles": [round(t, 6) for t in thrs],
            "leftBrake": round(lb, 6),
            "rightBrake": round(rb, 6),
            "flapDeg": round(float(flap_cmd), 3),
            "gearTarget": round(float(gear_cmd), 4),
            "pitchCmd": round(float(c["pitchCmd"]), 6),
            "rollCmd": round(float(c["rollCmd"]), 6),
            "yawCmd": round(float(c["yawCmd"]), 6),
            "brake": bool(c["brake"]),
            "pitchTrim": round(float(c.get("pitchTrim", 0.0)), 6),
        }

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
            tail_limit = 11.5 if self.aircraft_id in ("a320", "a320neo") else (12.7 if self.aircraft_id == "f16" else 14.0)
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
        step_idx = self.sim_step_idx
        sample_time = self.sim_time
        self.sim_time += 1.0 / SIM_HZ
        x, z = latlon_to_xz(fdm["position/lat-geod-deg"], fdm["position/long-gc-deg"])
        agl_m = max(0.0, fdm["position/h-agl-ft"] * FT_TO_M - self.cfg["rest_agl"])
        self._update_surface_friction(x, z)
        self._apply_wind_vector(agl_m)
        self.last_ai_ctrl = None
        if self.autonomy_mgr is not None and self.autonomy_mgr.enabled:
            if self.autonomy_tick % CONTROL_SUBSTEPS == 0:  # 20 Hz policy rate matching DEFAULT_SUBSTEPS=6
                live_state = self._sensed_state(self.get_state(record=False))
                if self.autonomy_mgr.requested_mode in (AutonomyMode.SHARED, AutonomyMode.ASSIST):
                    cf, dec = self.autonomy_mgr.compute_blended(
                        live_state, self.human_ctrl, self.aircraft_id, self.epoch, dt=0.05
                    )
                    self.workload_score = dec.workload
                    self.risk_score = dec.risk
                    self.effort_score = dec.effort
                    self.override_active = dec.override_active
                    self.autonomy_reason = dec.reason
                    self.hitl_samples = len(self.autonomy_mgr.hitl_buffer)
                else:
                    cf = self.autonomy_mgr.compute(live_state, self.aircraft_id, self.epoch)
                    self.override_active = False
                    self.autonomy_reason = "full_autopilot"
                if cf is not None and self.autonomy_mgr.enabled:
                    self.last_ai_ctrl = cf.to_dict()
                    self.ctrl["throttle01"] = cf.throttle
                    self.ctrl["pitchCmd"] = cf.pitch
                    self.ctrl["rollCmd"] = cf.roll
                    self.ctrl["yawCmd"] = cf.yaw
                    self.ctrl["brake"] = cf.brake
                    self.ctrl["leftBrake"] = cf.left_brake
                    self.ctrl["rightBrake"] = cf.right_brake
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

        # Causal 20 Hz twin log: record (s_k, humanCtrl, aiCtrl, sasDelta, appliedCtrl) BEFORE fdm.run()
        if self.recorder.active and (step_idx % CONTROL_SUBSTEPS == 0):
            pre_state = self.get_state(record=False)
            phase = infer_flight_phase(
                bool(pre_state.get("onGround", True)),
                float(pre_state.get("aglM", 0.0)),
                float(pre_state.get("speedMps", 0.0)),
                float(pre_state.get("verticalSpeedFpm", 0.0)),
                float(pre_state.get("ilsGsErrDeg", 0.0)),
                float(pre_state.get("ilsLocErrDeg", 0.0)),
            )
            self.recorder.write_sample(
                pre_state,
                ctrl=self.last_applied_ctrl,
                sim_time=sample_time,
                step_idx=step_idx,
                phase=phase,
                human_ctrl=self.human_ctrl,
                ai_ctrl=self.last_ai_ctrl,
                sas_delta=self.last_sas_delta,
                applied_ctrl=self.last_applied_ctrl,
                prev_action=self.prev_action,
                target_alt_m=self.target_alt_m,
                target_hdg_deg=self.target_hdg_deg,
                weather=self.weather,
            )
            self.prev_action = [
                float(self.last_applied_ctrl["pitchCmd"]),
                float(self.last_applied_ctrl["rollCmd"]),
                float(self.last_applied_ctrl["yawCmd"]),
                2.0 * float(self.last_applied_ctrl["throttle01"]) - 1.0,
            ]

        # Track pre-step world position for swept collision (prevents wall/pole tunneling)
        prev_agl_m = max(0.0, fdm["position/h-agl-ft"] * FT_TO_M - self.cfg["rest_agl"])
        prev_pos = (x, self.ground_y + prev_agl_m + self.cfg["gear_h"], z)

        fdm.run()
        self.sensors.step_faults(self.active_fault, 1.0 / SIM_HZ)
        self._last_meas = None
        self.sim_step_idx += 1

        # Recompute position & attitude strictly AFTER fdm.run()
        x, z = latlon_to_xz(fdm["position/lat-geod-deg"], fdm["position/long-gc-deg"])
        raw_agl_m = fdm["position/h-agl-ft"] * FT_TO_M - self.cfg["rest_agl"]
        phi_deg = fdm["attitude/phi-deg"]
        theta_deg = fdm["attitude/theta-deg"]
        psi_deg = fdm["attitude/psi-deg"]
        vc_kts = fdm["velocities/vc-kts"]
        on_g = self._is_on_ground()
        vs_fpm = fdm["velocities/v-down-fps"] * -60.0
        cur_agl_m = max(0.0, raw_agl_m)
        cur_pos = (x, self.ground_y + cur_agl_m + self.cfg["gear_h"], z)
        gear_pos = clamp(_finite(fdm["gear/gear-pos-norm"], 1.0), 0.0, 1.0)

        # Authoritative 3D solid world collision (buildings, walls, fences, hangars, tower, poles, vehicles, trees, terrain/mountains)
        col_hit = None
        min_floor_y = self.ground_y + float(self.cfg["gear_h"])
        if all(math.isfinite(v) for v in (x, z, raw_agl_m, phi_deg, theta_deg, psi_deg)):
            pitch_r = math.radians(theta_deg)
            heading_r = -math.radians(psi_deg)
            roll_r = -math.radians(phi_deg)
            col_hit = self.collider.check_motion(
                self.aircraft_id,
                prev_pos,
                cur_pos,
                pitch_r,
                heading_r,
                roll_r,
                gear01=gear_pos,
            )
            # Physical ground non-penetration + wing/canopy/nose/belly/rollover strike check
            # (prevents inverted or steep-banked aircraft from sinking underground even when gear WOW=0)
            local_gy = self.ground_y
            if not self.collider.is_on_flat_pad(x, z):
                ty, _ = self.collider.terrain_height(x, z)
                local_gy = max(local_gy, ty)
            min_floor_y, ground_hit = self.collider.check_ground_contact(
                self.aircraft_id,
                cur_pos,
                pitch_r,
                heading_r,
                roll_r,
                local_gy,
                gear01=gear_pos,
            )
            if col_hit is None and ground_hit is not None:
                col_hit = ground_hit
            elif col_hit is None and (raw_agl_m <= 1.2 or on_g) and (abs(phi_deg) > 55.0 or abs(theta_deg) > 40.0):
                min_floor_y, forced_hit = self.collider.check_ground_contact(
                    self.aircraft_id,
                    (x, min_floor_y, z),
                    pitch_r,
                    heading_r,
                    roll_r,
                    local_gy,
                    gear01=gear_pos,
                )
                col_hit = forced_hit if forced_hit is not None else ground_hit

        # Stop JSBSim underground spring explosions on severe ground impact / inverted crash
        bad_num = not all(math.isfinite(v) for v in (x, z, raw_agl_m, phi_deg, theta_deg, vc_kts, vs_fpm))
        max_safe_kts = 1600.0 if self.aircraft_id == "f16" else 650.0
        num_overspeed = math.isfinite(vc_kts) and vc_kts > max_safe_kts
        ground_impact = (
            raw_agl_m < -2.5
            or (on_g and self.was_airborne and (abs(phi_deg) > 45.0 or abs(theta_deg) > 35.0 or -vs_fpm > 1500.0))
        )
        severe_impact = ground_impact or num_overspeed
        if bad_num or severe_impact or col_hit is not None:
            self._disable_autonomy("crash")
            self.crashed = True
            crash_cause = "GROUND_IMPACT"
            hit_obstacle = "Ground / Runway"
            hit_part = "FUSELAGE"
            impact_pt = [round(_finite(cur_pos[0], 0.0), 2), round(_finite(cur_pos[1], 0.0), 2), round(_finite(cur_pos[2], 0.0), 2)]
            stop_pos = cur_pos
            ended_on_ground = bool(on_g or col_hit is not None or ground_impact)
            if col_hit is not None:
                crash_cause = col_hit.category.upper()
                hit_obstacle = col_hit.obstacle_name
                hit_part = col_hit.part
                impact_pt = [round(v, 2) for v in col_hit.impact_point]
                stop_pos = (col_hit.safe_pos[0], max(col_hit.safe_pos[1], min_floor_y), col_hit.safe_pos[2])
                print(f"[COLLISION] {self.aircraft_id} struck {hit_obstacle} ({hit_part}) @ {_finite(vc_kts, 0.0):.1f} kt at {impact_pt}")
            elif bad_num or (num_overspeed and not ground_impact):
                crash_cause = "NUMERICAL"
                hit_obstacle = "Simulation Instability"
                hit_part = "AIRFRAME"
            elif ground_impact:
                stop_pos = (stop_pos[0], max(stop_pos[1], min_floor_y), stop_pos[2])
            self.last_landing = {
                "rating": "CRASH",
                "crashCause": crash_cause,
                "hitObstacle": hit_obstacle,
                "hitPart": hit_part,
                "impactSpeedKts": round(_finite(max(0.0, vc_kts), 0.0), 1),
                "impactPoint": impact_pt,
                "touchdownFpm": round(_finite(max(0.0, -vs_fpm), 0.0), 1),
                "centerlineErrM": round(_finite(stop_pos[2] - float(self.airport["runway_center_xz"][1]), 0.0), 2),
                "tdzDistM": round(_finite(stop_pos[0] - self._active_tdz_x(_finite(psi_deg, 90.0)), 0.0), 1),
                "pitchDeg": round(_finite(theta_deg, 0.0), 2),
                "rollDeg": round(_finite(phi_deg, 0.0), 2),
                "onRunway": False,
                "tailstrike": ended_on_ground,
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
                    x=stop_pos[0],
                    y=stop_pos[1],
                    z=stop_pos[2],
                    on_ground=ended_on_ground,
                    active_fault="crash_press_R",
                ).to_legacy_dict()
                self.last_safe_state.update({
                    "airportId": self.airport_id,
                    "groundY": self.ground_y,
                    "aglM": max(0.0, stop_pos[1] - self.ground_y - float(self.cfg["gear_h"])),
                    "surfaceType": self.surface_type if ended_on_ground else "AIR",
                    "stallWarning": False,
                    "engineStatus": [0.0] * self.cfg["num_engines"],
                    "weather": self.weather,
                })
            elif col_hit is not None:
                self.last_safe_state["x"] = stop_pos[0]
                self.last_safe_state["y"] = stop_pos[1]
                self.last_safe_state["z"] = stop_pos[2]
                self.last_safe_state["headingRad"] = -math.radians(_finite(psi_deg, 90.0))
                self.last_safe_state["headingDeg"] = _finite(psi_deg, 90.0) % 360.0
                self.last_safe_state["aglM"] = max(0.0, stop_pos[1] - self.ground_y - float(self.cfg["gear_h"]))
            self.last_safe_state["lastLanding"] = self.last_landing
            self.last_safe_state["speedMps"] = 0.0
            self.last_safe_state["groundSpeedMps"] = 0.0
            self.last_safe_state["verticalSpeedFpm"] = 0.0
            self.last_safe_state["propRpm"] = 0.0
            self.last_safe_state["engineStatus"] = [0.0] * self.cfg["num_engines"]
            self.last_safe_state["pitchRad"] = 0.0 if col_hit is None else _finite(math.radians(theta_deg), 0.0)
            self.last_safe_state["rollRad"] = 0.0 if col_hit is None else -_finite(math.radians(phi_deg), 0.0)
            self.last_safe_state["rollDeg"] = 0.0 if col_hit is None else _finite(phi_deg, 0.0)
            self.last_safe_state["pRadSec"] = 0.0
            self.last_safe_state["qRadSec"] = 0.0
            self.last_safe_state["rRadSec"] = 0.0
            self.last_safe_state["throttle01"] = 0.0
            self.last_safe_state["autonomyMode"] = AutonomyMode.MANUAL.value
            self.last_safe_state["autonomyAlpha"] = 0.0
            self.last_safe_state["overrideActive"] = False
            self.last_safe_state["onGround"] = ended_on_ground
            if not ended_on_ground:
                self.last_safe_state["surfaceType"] = "AIR"
            self.last_safe_state["activeFault"] = "crash_press_R"
            # the wreck reports its final values on the measured channels too
            for key in ("speedMps", "pitchRad", "rollDeg", "aoaDeg", "aglM", "ilsGsErrDeg", "ilsLocErrDeg"):
                self.last_safe_state["measured" + key[0].upper() + key[1:]] = self.last_safe_state.get(key, 0.0)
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
        gear_pos = clamp(_finite(fdm["gear/gear-pos-norm"], 1.0), 0.0, 1.0)
        # Hard visual non-penetration floor: lowest rotated airframe sphere never sinks below ground
        local_gy = self.ground_y
        if not self.collider.is_on_flat_pad(x, z):
            ty, _ = self.collider.terrain_height(x, z)
            local_gy = max(local_gy, ty)
        min_floor_y, _ = self.collider.check_ground_contact(
            self.aircraft_id, (x, y, z), pitch_rad, -heading_deg * DEG, -roll_rad, local_gy, gear01=gear_pos
        )
        y = max(y, min_floor_y)
        agl_m = max(0.0, y - self.ground_y - float(self.cfg["gear_h"]))
        speed_mps = max(0.0, _finite(fdm["velocities/vc-kts"], 0.0) * KTS_TO_MPS)
        ground_speed_mps = max(0.0, _finite(fdm["velocities/vg-fps"], 0.0) * FT_TO_M)
        vs_fpm = _finite(fdm["velocities/v-down-fps"], 0.0) * -60.0
        aoa_deg = _finite(fdm["aero/alpha-deg"], 0.0)
        beta_deg = _finite(fdm["aero/beta-deg"], 0.0)
        on_ground = self._is_on_ground()
        loc_err_deg, gs_err_deg = self._compute_ils_errors_deg(x, z, agl_m)
        stall_aoa = 15.5
        stall_margin = clamp((stall_aoa - aoa_deg) / stall_aoa, 0.0, 1.5)
        stall_warning = (not on_ground) and (aoa_deg >= 13.5 or speed_mps < 1.05 * self.cfg["stall_mps"])

        if self.aircraft_id in ("a320", "a320neo"):
            n1 = _finite(fdm["propulsion/engine[0]/n1"], 0.0)
            n2 = _finite(fdm["propulsion/engine[1]/n1"], 0.0)
            prop_rpm = max(0.0, n1 * self.cfg["rpm_scale"])
            eng_status = [round(n1, 1), round(n2, 1)]
        elif self.aircraft_id == "f16":
            n1 = _finite(fdm["propulsion/engine[0]/n1"], 0.0)
            prop_rpm = max(0.0, n1 * self.cfg["rpm_scale"])
            eng_status = [round(n1, 1)]
        else:
            prop_rpm = max(0.0, _finite(fdm["propulsion/engine[0]/engine-rpm"], 0.0))
            eng_status = [round(prop_rpm, 0)]

        active_engs = [i for i in range(self.cfg["num_engines"]) if i not in self.failed_engines]
        rep_thr = clamp(_finite(fdm[f"fcs/throttle-cmd-norm[{active_engs[0]}]"], 0.0), 0.0, 1.0) if active_engs else 0.0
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
            throttle01=rep_thr,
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
            workload_score=self.workload_score,
        )
        out = tf.to_legacy_dict()
        # Real physical feel signals (G-loads, Mach, dynamic pressure, buffet, gear strut compression)
        nz_g = clamp(-_finite(fdm["accelerations/n-pilot-z-norm"], -1.0), -6.0, 12.0)
        nx_g = clamp(_finite(fdm["accelerations/n-pilot-x-norm"], 0.0), -4.0, 4.0)
        ny_g = clamp(_finite(fdm["accelerations/n-pilot-y-norm"], 0.0), -4.0, 4.0)
        mach = max(0.0, _finite(fdm["velocities/mach"], 0.0))
        qbar_psf = max(0.0, _finite(fdm["aero/qbar-psf"], 0.0))
        sb_rad = _finite(fdm["fcs/speedbrake-pos-rad"], 0.0) if self.aircraft_id == "f16" else 0.0
        aoa_buf = clamp((abs(aoa_deg) - 10.5) / 5.5, 0.0, 1.0) if (not on_ground and speed_mps > 18.0) else 0.0
        mach_buf = clamp((mach - 0.78) / 0.18, 0.0, 1.0) if not on_ground else 0.0
        sb_buf = clamp(abs(sb_rad) * 1.1, 0.0, 0.6) * clamp(qbar_psf / 120.0, 0.0, 1.0)
        gear_buf = 0.25 * gear_pos * clamp((speed_mps - 90.0) / 50.0, 0.0, 1.0) if not on_ground else 0.0
        buffet01 = clamp(max(aoa_buf, mach_buf, sb_buf, gear_buf), 0.0, 1.0)
        g_comp = max(
            _finite(fdm["gear/unit[0]/compression-ft"], 0.0),
            _finite(fdm["gear/unit[1]/compression-ft"], 0.0),
            _finite(fdm["gear/unit[2]/compression-ft"], 0.0),
        )
        gear_compress01 = clamp(g_comp / 0.9, 0.0, 1.0)
        out.update(
            {
                "airportId": self.airport_id,
                "groundY": self.ground_y,
                "aglM": _finite(agl_m, 0.0),
                "pRadSec": _finite(fdm["velocities/p-rad_sec"], 0.0),
                "qRadSec": _finite(fdm["velocities/q-rad_sec"], 0.0),
                "rRadSec": _finite(fdm["velocities/r-rad_sec"], 0.0),
                "nz_g": round(nz_g, 4),
                "nzG": round(nz_g, 4),
                "nxG": round(nx_g, 4),
                "nyG": round(ny_g, 4),
                "mach": round(mach, 4),
                "qbarPsf": round(qbar_psf, 2),
                "buffet01": round(buffet01, 4),
                "gearCompress01": round(gear_compress01, 4),
                "turbIntensity01": round(clamp(float(self.weather.get("turbulence01", 0.0)), 0.0, 1.0), 4),
                "autonomyPolicy": self.autonomy_policy,
                "autonomyLatencyMs": round(_finite(self.autonomy_latency_ms, 0.0), 3),
                "riskScore": round(_finite(self.risk_score, 0.0), 3),
                "effortScore": round(_finite(self.effort_score, 0.0), 3),
                "overrideActive": self.override_active,
                "autonomyReason": self.autonomy_reason,
                "hitlSamples": self.hitl_samples,
                "surfaceType": self.surface_type,
                "fbwLaw": self.active_fbw_law,
                "ecamAlert": self.ecam_alert,
                "stallWarning": stall_warning,
                "engineStatus": eng_status,
                "lefRad": _finite(fdm["fcs/lef-pos-rad"], 0.0) if self.aircraft_id == "f16" else 0.0,
                "speedbrakeRad": _finite(fdm["fcs/speedbrake-pos-rad"], 0.0) if self.aircraft_id == "f16" else 0.0,
                "steerRad": _finite(fdm["fcs/steer-pos-deg"], 0.0) * DEG if self.aircraft_id == "f16" else 0.0,
                "weather": self.weather,
                "recorderActive": self.recorder.active,
                "recordPath": str(self.recorder.path) if self.recorder.path else "",
                "lastLanding": self.last_landing,
            }
        )
        if self._last_meas is None:
            self._last_meas = self.sensors.measure(out, self.active_fault)
        meas = self._last_meas
        out.update(meas)
        if meas["sensorAlert"] and not out["ecamAlert"]:
            out["ecamAlert"] = meas["sensorAlert"]
        elif meas["sensorAlert"] and meas["sensorAlert"] not in out["ecamAlert"]:
            out["ecamAlert"] = f"{out['ecamAlert']} | {meas['sensorAlert']}"
        if record:
            self.last_safe_state = {k: (v.copy() if isinstance(v, (dict, list)) else v) for k, v in out.items()}
        return out


async def handle_client(ws) -> None:
    runner = JSBSimRunner(auto_record=True)
    print(f"[JSBSim] Client connected ({runner.cfg['jsbsim_model']} @ {runner.airport_id})")

    sim_dt = 1.0 / SIM_HZ
    stream_dt = 1.0 / STREAM_HZ
    acc = 0.0
    prev_wall = time.perf_counter()
    last_send = 0.0

    hitl_task: asyncio.Task | None = None

    async def run_hitl(mgr, aircraft_id: str, run_gate: bool, samples) -> None:
        try:
            res = await asyncio.to_thread(mgr.trigger_hitl_update, aircraft_id, run_gate, samples)
            if res is not None:
                runner.recorder.write_event("hitl_update", res.__dict__)
        except Exception as exc:
            print(f"[HITL][ERROR] Update failed: {exc}")

    async def recv_loop() -> None:
        nonlocal hitl_task
        async for raw in ws:
            try:
                msg = json.loads(raw)
            except (json.JSONDecodeError, UnicodeDecodeError):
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
                    new_ap = str(msg.get("airport", runner.airport_id))
                    changed = new_ap != runner.airport_id
                    runner.set_airport(new_ap)
                    if "spawn" in msg:
                        runner.reset(msg["spawn"], epoch=msg.get("epoch"), airport_id=runner.airport_id)
                    elif changed:
                        ap_cfg = AIRPORTS[runner.airport_id]
                        runner.reset(
                            {
                                "x": float(ap_cfg["runway09_start_x"]),
                                "z": float(ap_cfg["runway_center_xz"][1]),
                                "groundY": float(ap_cfg["runway_top_y"]),
                                "headingDeg": 90.0,
                                "speedMps": 0.0,
                                "airborne": False,
                            },
                            epoch=msg.get("epoch"),
                            airport_id=runner.airport_id,
                        )
                elif mtype == "weather":
                    runner.apply_weather(msg)
                elif mtype == "fault":
                    runner.apply_fault(str(msg.get("fault", "none")))
                elif mtype == "sensor_config":
                    runner.apply_sensor_config(msg)
                elif mtype == "autonomy":
                    runner.apply_autonomy(msg)
                elif mtype == "hitl_update":
                    mgr = runner.autonomy_mgr
                    if mgr is not None and (hitl_task is None or hitl_task.done()):
                        samples = copy.deepcopy(mgr.hitl_buffer)
                        hitl_task = asyncio.create_task(
                            run_hitl(mgr, runner.aircraft_id, bool(msg.get("run_gate", True)), samples)
                        )
                elif mtype == "record":
                    if bool(msg.get("enabled", not runner.recorder.active)):
                        path = runner.recorder.start(runner.aircraft_id, runner.airport_id, user_initiated=True)
                        print(f"[REC] Started {path}")
                    else:
                        runner.recorder.stop(user_initiated=True)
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
        await asyncio.gather(recv_task, return_exceptions=True)
        print("[JSBSim] Client disconnected")


ALLOWED_ORIGINS: list[str | None] = [
    None,  # native clients (Godot desktop, Python) send no Origin header
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    *[o.strip() for o in os.environ.get("SYNCPILOT_ORIGINS", "").split(",") if o.strip()],
]


async def main() -> None:
    for airport_id in AIRPORTS:
        try:
            get_airport_collider(airport_id)
        except FileNotFoundError as exc:
            print(f"[COLLISION][ERROR] {airport_id} cannot be flown: {exc}")
    print(f"[JSBSim] Protocol v2 listening on ws://{HOST}:{PORT} (120 Hz | models: DA40NG, A320, A320neo, F16)")
    async with websockets.serve(handle_client, HOST, PORT, origins=ALLOWED_ORIGINS):
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
