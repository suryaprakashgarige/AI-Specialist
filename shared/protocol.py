"""SYNC-PILOT Protocol v2 — Single source of truth for control, telemetry & specs.

Every input device (keyboard, gamepad/HOTAS, ESP32 smart glove, webcam fallback),
AI policy (PPO/SAC/HITL), and renderer (Godot 4.8 / Three.js) exchanges these
normalized contracts so subsystems stay decoupled across the entire project.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

PROTOCOL_VERSION = "2.0.0"

# Canonical 20 Hz actuator slew limits [pitch, roll, yaw, throttle_norm] shared
# by headless RL env (`jsbsim_env.py`) and live autopilot (`autonomy_server.py`).
ACTUATOR_SLEW_PER_STEP = (0.15, 0.15, 0.15, 0.04)

# Local flat-Earth tangent origin (sea-level reference airport)
REF_LAT_DEG = 28.5562
REF_LON_DEG = 77.1000
EARTH_R_M = 6371000.0

DEG = math.pi / 180.0
FT_TO_M = 0.3048
M_TO_FT = 1.0 / FT_TO_M
KTS_TO_MPS = 0.514444


def clamp(v: float, lo: float, hi: float) -> float:
    if math.isnan(v):
        return 0.0 if lo <= 0.0 <= hi else lo
    return lo if v < lo else hi if v > hi else v


def latlon_to_xz(lat_deg: float, lon_deg: float) -> tuple[float, float]:
    """Convert geodetic lat/lon to local Godot/Three.js (x=East, z=South)."""
    d_lat = math.radians(lat_deg - REF_LAT_DEG)
    d_lon = math.radians(lon_deg - REF_LON_DEG)
    x = d_lon * EARTH_R_M * math.cos(math.radians(REF_LAT_DEG))
    z = -d_lat * EARTH_R_M
    return x, z


def xz_to_latlon(x: float, z: float) -> tuple[float, float]:
    """Convert local Godot/Three.js (x=East, z=South) to geodetic lat/lon."""
    lat_deg = REF_LAT_DEG + math.degrees(-z / EARTH_R_M)
    lon_deg = REF_LON_DEG + math.degrees(x / (EARTH_R_M * math.cos(math.radians(REF_LAT_DEG))))
    return lat_deg, lon_deg


class AutonomyMode(str, Enum):
    MANUAL = "MANUAL"
    ASSIST = "ASSIST"
    SHARED = "SHARED"
    AUTO_RECOVER = "AUTO_RECOVER"


# Canonical aircraft specifications shared by physics server, RL envs, and frontends.
AIRCRAFT_SPECS: dict[str, dict[str, Any]] = {
    "da40": {
        "name": "Diamond DA40 NG",
        "jsbsim_model": "DA40NG",
        "local_xml": True,
        "local_engine": True,
        "gear_h": 1.02,
        "rest_agl": 0.9282,
        "num_engines": 1,
        "rpm_scale": 1.0,
        "retractable_gear": False,
        "approach_mps": 36.01,  # 70 kt
        "approach_flap_deg": 15.0,
        "stall_mps": 30.4,      # Vs0 ~59.1 KIAS @ 1310 kg MTOM (AFM)
        "max_mps": 88.5,        # Vne 172 KIAS (revised DA40 NG AFM)
        "default_airport": "modern_airport_v2",
    },
    "a320": {
        "name": "Airbus A320 (Legacy FM / neo mesh)",
        "jsbsim_model": "A320",
        "local_xml": True,
        "local_engine": False,
        "gear_h": 4.05,
        "rest_agl": 2.573,
        "num_engines": 2,
        "rpm_scale": 32.0,
        "retractable_gear": True,
        "approach_mps": 72.02,  # 140 kt (Conf 3 / 30 deg flap)
        "approach_flap_deg": 30.0,
        "stall_mps": 56.0,
        "max_mps": 160.0,
        "default_airport": "intl_hub_v1",
    },
    "a320neo": {
        "name": "Airbus A320neo (LEAP-1A26 + FBW)",
        "jsbsim_model": "A320neo",
        "local_xml": True,
        "local_engine": True,
        "gear_h": 4.05,
        "rest_agl": 2.573,
        "num_engines": 2,
        "rpm_scale": 32.0,
        "retractable_gear": True,
        "fbw": True,
        "approach_mps": 72.02,  # 140 kt (Conf 3 / 30 deg flap)
        "approach_flap_deg": 30.0,
        "stall_mps": 56.0,
        "max_mps": 180.0,       # Vmo 350 KIAS
        "default_airport": "intl_hub_v1",
    },
    "f16": {
        "name": "Lockheed Martin F-16C Block 50",
        "jsbsim_model": "f16",
        "local_xml": False,
        "local_engine": False,
        "gear_h": 0.0,          # GLB tires sit directly at Y = 0.000 m
        "rest_agl": 1.6606,     # Verified JSBSim f16 settled CG height AGL
        "num_engines": 1,
        "rpm_scale": 32.0,
        "retractable_gear": True,
        "approach_mps": 79.74,  # 155 kt final approach (NASA TP-1538)
        "approach_flap_deg": 0.0,
        "stall_mps": 62.0,      # ~120 kt clean
        "max_mps": 340.0,       # ~660 kt SL / Mach 1.0+
        "default_airport": "intl_hub_v1",
    },
}

# Canonical airport registry so physics, AI envs, and renderers share exact coordinates.
AIRPORTS: dict[str, dict[str, Any]] = {
    "modern_airport_v2": {
        "name": "Modern Airport v2 (Compact GA / Training)",
        "glb_path": "Modern_Airport_v2/Modern_Airport_v2/output/Modern_Airport_v2.glb",
        "runway_length_m": 960.0,
        "runway_width_m": 45.0,
        "runway_center_xz": [0.0, 210.0],
        "runway_top_y": 0.105,
        "runway09_start_x": -410.0,
        "runway09_tdz_x": -380.0,
        "surroundings_m": 6400.0,
    },
    "intl_hub_v1": {
        "name": "International Hub v1 (Full-Scale A320neo / ILS)",
        "glb_path": "Intl_Hub_v1/output/Intl_Hub_v1.glb",
        "runway_length_m": 3000.0,
        "runway_width_m": 45.0,
        "runway_center_xz": [0.0, 240.0],
        "runway_top_y": 0.105,
        "runway_heading_deg": 90.0,
        "runway09_start_x": -1430.0,
        "runway09_tdz_x": -1220.0,
        "surroundings_m": 25600.0,
    },
    "challenge_strip_v1": {
        "name": "Challenge Strip v1 (Coastal Cliff / 1600 m)",
        "glb_path": "Challenge_Strip_v1/output/Challenge_Strip_v1.glb",
        "runway_length_m": 1600.0,
        "runway_width_m": 30.0,
        "runway_center_xz": [0.0, 0.0],
        "runway_top_y": 0.105,
        "runway_heading_deg": 90.0,
        "runway09_start_x": -715.0,
        "runway09_tdz_x": -650.0,
        "surroundings_m": 24000.0,
    },
}

# Canonical spawns aligned with Modern_Airport_v2 (runway top = 0.105 m, apron = 0.052 m).
SPAWNS: dict[str, dict[str, Any]] = {
    "runway09": {
        "label": "Runway 09",
        "x": -410.0,
        "z": 210.0,
        "groundY": 0.105,
        "altOffset": 0.0,
        "headingDeg": 90.0,
        "speedMps": 0.0,
        "airborne": False,
    },
    "runway27": {
        "label": "Runway 27",
        "x": 410.0,
        "z": 210.0,
        "groundY": 0.105,
        "altOffset": 0.0,
        "headingDeg": 270.0,
        "speedMps": 0.0,
        "airborne": False,
    },
    "gate3": {
        "label": "Gate 3 (Apron)",
        "x": 0.0,
        "z": 34.5,
        "groundY": 0.052,
        "altOffset": 0.0,
        "headingDeg": 0.0,
        "speedMps": 0.0,
        "airborne": False,
    },
    "approach": {
        "label": "Final Approach (09)",
        "x": -1570.0,
        "z": 210.0,
        "groundY": 0.105,
        "altOffset": 65.0,
        "headingDeg": 90.0,
        "speedMps": 36.01,
        "airborne": True,
    },
}


@dataclass
class ControlFrame:
    """Normalized flight control command emitted by any human/glove/AI source."""

    source: str = "keyboard"
    epoch: int = 0
    pitch: float = 0.0          # [-1, +1] (+1 = pull nose up)
    roll: float = 0.0           # [-1, +1] (+1 = right wing down)
    yaw: float = 0.0            # [-1, +1] (+1 = nose right)
    throttle: float = 0.0       # [0, 1]
    flap_cmd: float = 0.0       # degrees [0, 40]
    gear_cmd: float = 1.0       # 0 = up, 1 = down
    brake: bool = False
    left_brake: float = 0.0     # [0, 1] differential left toe brake
    right_brake: float = 0.0    # [0, 1] differential right toe brake
    clutch: bool = True         # True = active pilot control (smart-glove deadman)
    override_flag: bool = False # True = intentional human override of AI
    sas_enabled: bool = True
    timestamp: float = field(default_factory=time.time)

    def clamped(self) -> ControlFrame:
        return ControlFrame(
            source=str(self.source),
            epoch=int(self.epoch),
            pitch=clamp(float(self.pitch), -1.0, 1.0),
            roll=clamp(float(self.roll), -1.0, 1.0),
            yaw=clamp(float(self.yaw), -1.0, 1.0),
            throttle=clamp(float(self.throttle), 0.0, 1.0),
            flap_cmd=clamp(float(self.flap_cmd), 0.0, 40.0),
            gear_cmd=clamp(float(self.gear_cmd), 0.0, 1.0),
            brake=bool(self.brake),
            left_brake=clamp(float(self.left_brake), 0.0, 1.0),
            right_brake=clamp(float(self.right_brake), 0.0, 1.0),
            clutch=bool(self.clutch),
            override_flag=bool(self.override_flag),
            sas_enabled=bool(self.sas_enabled),
            timestamp=float(self.timestamp),
        )

    def to_legacy_msg(self) -> dict[str, Any]:
        """Convert to physics_server.py WebSocket 'controls' payload."""
        c = self.clamped()
        return {
            "type": "controls",
            "source": c.source,
            "epoch": c.epoch,
            "throttle01": c.throttle,
            "pitchCmd": c.pitch,
            "rollCmd": c.roll,
            "yawCmd": c.yaw,
            "brake": c.brake,
            "leftBrake": c.left_brake,
            "rightBrake": c.right_brake,
            "flapDeg": c.flap_cmd,
            "gearTarget": c.gear_cmd,
            "clutch": c.clutch,
            "override_flag": c.override_flag,
            "sas": c.sas_enabled,
            "timestamp": c.timestamp,
        }

    @classmethod
    def from_legacy_msg(cls, msg: dict[str, Any], source: str = "legacy") -> ControlFrame:
        return cls(
            source=str(msg.get("source", source)),
            epoch=int(msg.get("epoch", 0)),
            pitch=float(msg.get("pitchCmd", msg.get("pitch", 0.0))),
            roll=float(msg.get("rollCmd", msg.get("roll", 0.0))),
            yaw=float(msg.get("yawCmd", msg.get("yaw", 0.0))),
            throttle=float(msg.get("throttle01", msg.get("throttle", 0.0))),
            flap_cmd=float(msg.get("flapDeg", msg.get("flap_cmd", 0.0))),
            gear_cmd=float(msg.get("gearTarget", msg.get("gear_cmd", 1.0))),
            brake=bool(msg.get("brake", False)),
            left_brake=float(msg.get("leftBrake", msg.get("left_brake", 0.0))),
            right_brake=float(msg.get("rightBrake", msg.get("right_brake", 0.0))),
            clutch=bool(msg.get("clutch", True)),
            override_flag=bool(msg.get("override_flag", False)),
            sas_enabled=bool(msg.get("sas", msg.get("sas_enabled", True))),
            timestamp=float(msg.get("timestamp", time.time())),
        ).clamped()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self.clamped())

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ControlFrame:
        return cls.from_legacy_msg(data, source=str(data.get("source", "unknown")))


@dataclass
class TelemetryFrame:
    """Canonical simulator state broadcast to renderers, loggers, and AI modules."""

    protocol_version: str = PROTOCOL_VERSION
    source: str = "jsbsim"
    epoch: int = 0
    aircraft_id: str = "da40"
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0
    heading_rad: float = 0.0
    heading_deg: float = 0.0
    pitch_rad: float = 0.0
    roll_rad: float = 0.0
    roll_deg: float = 0.0
    speed_mps: float = 0.0
    ground_speed_mps: float = 0.0
    vertical_speed_fpm: float = 0.0
    aoa_deg: float = 0.0
    beta_deg: float = 0.0
    stall_margin: float = 1.0
    ils_loc_err_deg: float = 0.0
    ils_gs_err_deg: float = 0.0
    on_ground: bool = True
    throttle01: float = 0.0
    aileron_left_rad: float = 0.0
    aileron_right_rad: float = 0.0
    elevator_rad: float = 0.0
    rudder_rad: float = 0.0
    flap_deg: float = 0.0
    flap_rad: float = 0.0
    gear01: float = 1.0
    prop_rpm: float = 650.0
    wind_north_mps: float = 0.0
    wind_east_mps: float = 0.0
    active_fault: str = ""
    autonomy_mode: str = AutonomyMode.MANUAL.value
    autonomy_alpha: float = 0.0
    workload_score: float = 0.0
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_legacy_dict(self) -> dict[str, Any]:
        """Convert to camelCase dict expected by current Three.js & Godot clients."""
        return {
            "protocolVersion": self.protocol_version,
            "source": self.source,
            "epoch": self.epoch,
            "aircraftId": self.aircraft_id,
            "x": self.x,
            "y": self.y,
            "z": self.z,
            "headingRad": self.heading_rad,
            "headingDeg": self.heading_deg,
            "pitchRad": self.pitch_rad,
            "rollRad": self.roll_rad,
            "rollDeg": self.roll_deg,
            "speedMps": self.speed_mps,
            "groundSpeedMps": self.ground_speed_mps,
            "verticalSpeedFpm": self.vertical_speed_fpm,
            "aoaDeg": self.aoa_deg,
            "betaDeg": self.beta_deg,
            "stallMargin": self.stall_margin,
            "ilsLocErrDeg": self.ils_loc_err_deg,
            "ilsGsErrDeg": self.ils_gs_err_deg,
            "onGround": self.on_ground,
            "throttle01": self.throttle01,
            "aileronLeftRad": self.aileron_left_rad,
            "aileronRightRad": self.aileron_right_rad,
            "elevatorRad": self.elevator_rad,
            "rudderRad": self.rudder_rad,
            "flapDeg": self.flap_deg,
            "flapRad": self.flap_rad,
            "gear01": self.gear01,
            "propRpm": self.prop_rpm,
            "windNorthMps": self.wind_north_mps,
            "windEastMps": self.wind_east_mps,
            "activeFault": self.active_fault,
            "autonomyMode": self.autonomy_mode,
            "autonomyAlpha": self.autonomy_alpha,
            "workloadScore": self.workload_score,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_legacy_dict(cls, d: dict[str, Any]) -> TelemetryFrame:
        return cls(
            protocol_version=str(d.get("protocolVersion", PROTOCOL_VERSION)),
            source=str(d.get("source", "jsbsim")),
            epoch=int(d.get("epoch", 0)),
            aircraft_id=str(d.get("aircraftId", "da40")),
            x=float(d.get("x", 0.0)),
            y=float(d.get("y", 0.0)),
            z=float(d.get("z", 0.0)),
            heading_rad=float(d.get("headingRad", 0.0)),
            heading_deg=float(d.get("headingDeg", 0.0)),
            pitch_rad=float(d.get("pitchRad", 0.0)),
            roll_rad=float(d.get("rollRad", 0.0)),
            roll_deg=float(d.get("rollDeg", 0.0)),
            speed_mps=float(d.get("speedMps", 0.0)),
            ground_speed_mps=float(d.get("groundSpeedMps", 0.0)),
            vertical_speed_fpm=float(d.get("verticalSpeedFpm", 0.0)),
            aoa_deg=float(d.get("aoaDeg", 0.0)),
            beta_deg=float(d.get("betaDeg", 0.0)),
            stall_margin=float(d.get("stallMargin", 1.0)),
            ils_loc_err_deg=float(d.get("ilsLocErrDeg", 0.0)),
            ils_gs_err_deg=float(d.get("ilsGsErrDeg", 0.0)),
            on_ground=bool(d.get("onGround", True)),
            throttle01=float(d.get("throttle01", 0.0)),
            aileron_left_rad=float(d.get("aileronLeftRad", 0.0)),
            aileron_right_rad=float(d.get("aileronRightRad", 0.0)),
            elevator_rad=float(d.get("elevatorRad", 0.0)),
            rudder_rad=float(d.get("rudderRad", 0.0)),
            flap_deg=float(d.get("flapDeg", 0.0)),
            flap_rad=float(d.get("flapRad", 0.0)),
            gear01=float(d.get("gear01", 1.0)),
            prop_rpm=float(d.get("propRpm", 650.0)),
            wind_north_mps=float(d.get("windNorthMps", 0.0)),
            wind_east_mps=float(d.get("windEastMps", 0.0)),
            active_fault=str(d.get("activeFault", "")),
            autonomy_mode=str(d.get("autonomyMode", AutonomyMode.MANUAL.value)),
            autonomy_alpha=float(d.get("autonomyAlpha", 0.0)),
            workload_score=float(d.get("workloadScore", 0.0)),
            timestamp=float(d.get("timestamp", time.time())),
        )


def export_schema_manifest(out_path: str | Path) -> Path:
    """Export canonical Protocol v2 JSON schema & specs manifest for Godot/Web clients."""
    manifest = {
        "protocol_version": PROTOCOL_VERSION,
        "reference_origin": {"lat_deg": REF_LAT_DEG, "lon_deg": REF_LON_DEG},
        "autonomy_modes": [m.value for m in AutonomyMode],
        "aircraft_specs": AIRCRAFT_SPECS,
        "airports": AIRPORTS,
        "spawns": SPAWNS,
        "control_frame_fields": list(ControlFrame().to_dict().keys()),
        "telemetry_frame_fields": list(TelemetryFrame().to_dict().keys()),
    }
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return path


if __name__ == "__main__":
    out = export_schema_manifest(Path(__file__).resolve().parent / "protocol_v2.json")
    print(f"[OK] Exported {out}")
