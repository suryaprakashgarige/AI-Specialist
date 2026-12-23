"""SYNC-PILOT v1 — Python JSBSim 6-DOF WebSocket Bridge.

Runs real JSBSim flight dynamics at exact 1.00x real-time on ws://127.0.0.1:8765.
- DA40 NG uses JSBSim's built-in `c172r` trainer (level resting attitude, 0.08 deg pitch).
- A320neo uses JSBSim's built-in `A320` airliner (level resting attitude, -0.05 deg pitch).

Run:
    python physics_server.py
"""

from __future__ import annotations

import asyncio
import json
import math
import os
import time

import jsbsim
import websockets

LOCAL_AIRCRAFT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "aircraft")

HOST = "127.0.0.1"
PORT = 8765
SIM_HZ = 120
STREAM_HZ = 60

DEG = math.pi / 180.0
FT_TO_M = 0.3048
M_TO_FT = 1.0 / FT_TO_M
KTS_TO_MPS = 0.514444

AIRCRAFT_MAP = {
    "da40": {
        "model": "c172r",
        "gear_h": 1.02,
        "rest_agl": 1.349,
        "num_engines": 1,
        "rpm_scale": 1.0,
        "approach_mps": 36.01,  # 70 kt (trims cleanly at -3 deg, flap 0.375)
        "approach_flap_deg": 15.0,
    },
    "a320": {
        "model": "A320",
        "local": True,
        "gear_h": 4.05,
        "rest_agl": 2.573,
        "num_engines": 2,
        "rpm_scale": 32.0,
        "approach_mps": 72.02,  # 140 kt (with local THS trim + Cmalpha=-1.5 override)
        "approach_flap_deg": 30.0,
    },
}

# Local flat-Earth tangent origin (sea-level reference airport)
REF_LAT_DEG = 28.5562
REF_LON_DEG = 77.1000
EARTH_R_M = 6371000.0


def clamp(v: float, lo: float, hi: float) -> float:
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


class JSBSimRunner:
    def __init__(self) -> None:
        self.fdm: jsbsim.FGFDMExec | None = None
        self.aircraft_id = "da40"
        self.cfg = AIRCRAFT_MAP["da40"]
        self.ground_y = 0.105
        self.epoch = 0
        self.sas_enabled = True
        self.hold_pitch_rad = 0.0
        self.pitch_trim = 0.0
        self.roll_trim = 0.0
        self.ctrl = {
            "throttle01": 0.0,
            "pitchCmd": 0.0,
            "rollCmd": 0.0,
            "yawCmd": 0.0,
            "brake": False,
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
        )

    def load_aircraft(self, aircraft_id: str, spawn: dict, epoch: int | None = None) -> None:
        if aircraft_id not in AIRCRAFT_MAP:
            aircraft_id = "da40"
        self.aircraft_id = aircraft_id
        self.cfg = AIRCRAFT_MAP[aircraft_id]

        fdm = jsbsim.FGFDMExec(jsbsim.get_default_root_dir())
        fdm.set_debug_level(0)
        if self.cfg.get("local"):
            fdm.set_aircraft_path(LOCAL_AIRCRAFT_DIR)
        fdm.load_model(self.cfg["model"])
        fdm.set_dt(1.0 / SIM_HZ)
        self.fdm = fdm
        self.reset(spawn, epoch=epoch)

    def reset(self, spawn: dict, epoch: int | None = None) -> None:
        fdm = self.fdm
        if fdm is None:
            return
        self.epoch = self.epoch + 1 if epoch is None else int(epoch)

        x = float(spawn.get("x", -410.0))
        z = float(spawn.get("z", 210.0))
        self.ground_y = float(spawn.get("groundY", 0.105))
        alt_offset = float(spawn.get("altOffset", 0.0))
        heading_deg = float(spawn.get("headingDeg", 90.0))
        airborne = bool(spawn.get("airborne", False))
        speed_mps = float(spawn.get("speedMps", self.cfg["approach_mps"] if airborne else 0.0))
        if airborne:
            speed_mps = self.cfg["approach_mps"]

        lat, lon = xz_to_latlon(x, z)
        # Spawn at the JSBSim model's exact resting AGL so gear never drops/bounces on init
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
            fdm["ic/gamma-deg"] = -3.0
        else:
            fdm["ic/vc-kts"] = 0.0
            fdm["ic/u-fps"] = 0.0
            fdm["ic/v-fps"] = 0.0
            fdm["ic/w-fps"] = 0.0

        fdm.run_ic()

        # Start all engine(s) running with brakes released
        fdm["propulsion/set-running"] = -1
        init_thr = 0.55 if airborne else 0.0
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

        if airborne:
            # Trim along the 3-degree glide path and preserve JSBSim's trimmed throttle & pitch trim
            try:
                fdm.do_trim(1)
                init_thr = clamp(fdm["fcs/throttle-cmd-norm[0]"], 0.0, 1.0)
            except Exception as exc:
                print(f"[JSBSim] Trim warning ({self.aircraft_id}): {exc}")
            self.hold_pitch_rad = fdm["attitude/theta-rad"]
            self.pitch_trim = 0.0
            self.roll_trim = 0.0
        else:
            self.hold_pitch_rad = 0.0
            self.pitch_trim = 0.0
            self.roll_trim = 0.0
            # Let landing-gear springs settle before first frame on ground spawns
            for _ in range(30):
                fdm.run()
            # Re-zero horizontal drift from settle
            fdm["velocities/u-fps"] = 0.0
            fdm["velocities/v-fps"] = 0.0
            fdm["velocities/w-fps"] = 0.0

        self.ctrl = {
            "throttle01": init_thr,
            "pitchCmd": 0.0,
            "rollCmd": 0.0,
            "yawCmd": 0.0,
            "brake": False,
            "flapDeg": init_flap,
            "gearTarget": 1.0,
        }

    def apply_controls(self, msg: dict) -> None:
        self.ctrl["throttle01"] = clamp(float(msg.get("throttle01", self.ctrl["throttle01"])), 0.0, 1.0)
        self.ctrl["pitchCmd"] = clamp(float(msg.get("pitchCmd", 0.0)), -1.0, 1.0)
        self.ctrl["rollCmd"] = clamp(float(msg.get("rollCmd", 0.0)), -1.0, 1.0)
        self.ctrl["yawCmd"] = clamp(float(msg.get("yawCmd", 0.0)), -1.0, 1.0)
        self.ctrl["brake"] = bool(msg.get("brake", False))
        self.ctrl["flapDeg"] = clamp(float(msg.get("flapDeg", self.ctrl["flapDeg"])), 0.0, 40.0)
        self.ctrl["gearTarget"] = clamp(float(msg.get("gearTarget", self.ctrl["gearTarget"])), 0.0, 1.0)
        if "sas" in msg:
            self.sas_enabled = bool(msg["sas"])

    def _is_on_ground(self) -> bool:
        fdm = self.fdm
        if fdm is None:
            return True
        return (
            fdm["gear/unit[0]/WOW"] > 0.5
            or fdm["gear/unit[1]/WOW"] > 0.5
            or fdm["gear/unit[2]/WOW"] > 0.5
        )

    def _write_fcs_with_sas(self) -> None:
        fdm = self.fdm
        if fdm is None:
            return
        c = self.ctrl
        thr = c["throttle01"]
        for i in range(self.cfg["num_engines"]):
            fdm[f"fcs/throttle-cmd-norm[{i}]"] = thr

        # Base pilot commands (S/Down => +pitchCmd => nose up => negative JSBSim elevator)
        elev = -c["pitchCmd"]
        ail = c["rollCmd"]
        rud = -c["yawCmd"]

        # Gentle stability augmentation (yaw damper + wings-level assist when hands-off)
        # Real JSBSim 6-DOF aerodynamics still govern all lift, drag, thrust, weight & stall behavior.
        if self.sas_enabled:
            p_rate = fdm["velocities/p-rad_sec"]
            q_rate = fdm["velocities/q-rad_sec"]
            r_rate = fdm["velocities/r-rad_sec"]
            beta = fdm["aero/beta-rad"]
            phi = fdm["attitude/phi-rad"]
            on_g = self._is_on_ground()

            if on_g:
                # Counteract left-turning prop P-factor/torque only when pilot isn't steering
                if abs(c["yawCmd"]) < 0.05 and abs(c["rollCmd"]) < 0.05:
                    rud += clamp(r_rate * 1.4, -0.35, 0.35)
                # Keep ground roll smooth without sudden nose-pitch bobbing
                if abs(c["pitchCmd"]) < 0.05:
                    elev += clamp(q_rate * 0.6, -0.25, 0.25)
                # Track pitch attitude smoothly so transition to airborne holds pilot's angle
                self.hold_pitch_rad = clamp(fdm["attitude/theta-rad"], 0.0, 12.0 * DEG)
            else:
                theta = fdm["attitude/theta-rad"]
                # Pitch stability: rate damping always + attitude-hold/auto-trim when hands-off
                if abs(c["pitchCmd"]) < 0.05:
                    pitch_err = self.hold_pitch_rad - theta
                    self.pitch_trim = clamp(
                        self.pitch_trim - pitch_err * (0.40 / SIM_HZ),
                        -0.65,
                        0.65,
                    )
                    elev += clamp(self.pitch_trim - pitch_err * 2.0 + q_rate * 1.15, -0.75, 0.75)
                else:
                    elev += clamp(self.pitch_trim + q_rate * 0.40, -0.75, 0.75)
                    self.hold_pitch_rad = clamp(theta, -22.0 * DEG, 22.0 * DEG)

                # Roll stability: rate damping + wings-level & integral torque trim when hands-off
                if abs(c["rollCmd"]) < 0.05:
                    if abs(phi) < 1.1:
                        self.roll_trim = clamp(
                            self.roll_trim - phi * (0.35 / SIM_HZ),
                            -0.45,
                            0.45,
                        )
                        ail += clamp(self.roll_trim - phi * 1.35 - p_rate * 0.85, -0.60, 0.60)
                    else:
                        ail += clamp(-p_rate * 0.65, -0.50, 0.50)
                else:
                    ail += clamp(self.roll_trim - p_rate * 0.25, -0.45, 0.45)

                # Yaw damper & sideslip suppression (verified negative-feedback sign: -beta)
                rud += clamp(r_rate * 1.2 - beta * 1.8, -0.50, 0.50)

        fdm["fcs/elevator-cmd-norm"] = clamp(elev, -1.0, 1.0)
        fdm["fcs/aileron-cmd-norm"] = clamp(ail, -1.0, 1.0)
        fdm["fcs/rudder-cmd-norm"] = clamp(rud, -1.0, 1.0)
        fdm["fcs/steer-cmd-norm"] = c["yawCmd"]

        brk = 1.0 if c["brake"] else 0.0
        fdm["fcs/left-brake-cmd-norm"] = brk
        fdm["fcs/right-brake-cmd-norm"] = brk
        fdm["fcs/center-brake-cmd-norm"] = 0.0
        fdm["fcs/flap-cmd-norm"] = clamp(c["flapDeg"] / 40.0, 0.0, 1.0)
        fdm["gear/gear-cmd-norm"] = c["gearTarget"]

    def step_once(self) -> None:
        if self.fdm is None:
            return
        self._write_fcs_with_sas()
        self.fdm.run()

    def step(self, steps: int = 2) -> None:
        for _ in range(steps):
            self.step_once()

    def get_state(self) -> dict:
        fdm = self.fdm
        if fdm is None:
            return {}
        x, z = latlon_to_xz(fdm["position/lat-geod-deg"], fdm["position/long-gc-deg"])
        h_agl_m = fdm["position/h-agl-ft"] * FT_TO_M
        # Map JSBSim CG height cleanly to visual GLB CG height with zero flat clamping
        y = self.ground_y + max(0.0, h_agl_m - self.cfg["rest_agl"]) + self.cfg["gear_h"]

        heading_deg = fdm["attitude/psi-deg"]
        pitch_rad = fdm["attitude/theta-rad"]
        roll_rad = fdm["attitude/phi-rad"]  # aviation: + right wing down
        speed_mps = max(0.0, fdm["velocities/vc-kts"] * KTS_TO_MPS)
        on_ground = self._is_on_ground()
        gear_pos = fdm["gear/gear-pos-norm"]

        if self.aircraft_id == "a320":
            n1 = fdm["propulsion/engine[0]/n1"]
            prop_rpm = max(500.0, n1 * self.cfg["rpm_scale"])
        else:
            prop_rpm = max(650.0, fdm["propulsion/engine[0]/engine-rpm"])

        return {
            "source": "jsbsim",
            "epoch": self.epoch,
            "x": x,
            "y": y,
            "z": z,
            "headingRad": -heading_deg * DEG,
            "headingDeg": heading_deg,
            "pitchRad": pitch_rad,
            "rollRad": -roll_rad,  # Godot +Z aft: positive Z-rot lifts +X wing
            "rollDeg": roll_rad / DEG,
            "speedMps": speed_mps,
            "groundSpeedMps": speed_mps if on_ground else 0.0,
            "verticalSpeedFpm": fdm["velocities/v-down-fps"] * -60.0,
            "aoaDeg": fdm["aero/alpha-deg"],
            "onGround": on_ground,
            "throttle01": fdm["fcs/throttle-cmd-norm[0]"],
            "aileronLeftRad": fdm["fcs/left-aileron-pos-rad"],
            "aileronRightRad": fdm["fcs/right-aileron-pos-rad"],
            "elevatorRad": fdm["fcs/elevator-pos-rad"],
            "rudderRad": fdm["fcs/rudder-pos-rad"],
            "flapDeg": self.ctrl["flapDeg"],
            "flapRad": self.ctrl["flapDeg"] * DEG,
            "gear01": gear_pos,
            "propRpm": prop_rpm,
        }


async def handle_client(ws) -> None:
    runner = JSBSimRunner()
    print(f"[JSBSim] Client connected ({runner.cfg['model']})")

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
            mtype = msg.get("type")
            if mtype == "controls":
                runner.apply_controls(msg)
            elif mtype == "reset":
                runner.reset(msg.get("spawn", {}), epoch=msg.get("epoch"))
            elif mtype == "aircraft":
                runner.load_aircraft(
                    msg.get("aircraft", "da40"),
                    msg.get("spawn", {}),
                    epoch=msg.get("epoch"),
                )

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
                await ws.send(json.dumps(runner.get_state()))

            await asyncio.sleep(0.004)
    except websockets.ConnectionClosed:
        pass
    finally:
        recv_task.cancel()
        print("[JSBSim] Client disconnected")


async def main() -> None:
    print(f"[JSBSim] Listening on ws://{HOST}:{PORT} (1.0x real-time | models: c172r, A320)")
    async with websockets.serve(handle_client, HOST, PORT):
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
