"""Headless JSBSim checks with strict assertions for local A320 override & DA40 baseline."""

from __future__ import annotations

import pytest
import math

import physics_server as ps


@pytest.mark.parametrize("aircraft_id", ["da40", "a320"])
def test_ground_steering(aircraft_id: str) -> None:
    r = ps.JSBSimRunner()
    r.load_aircraft(
        aircraft_id,
        {"x": -410.0, "z": 210.0, "groundY": 0.105, "headingDeg": 90.0, "speedMps": 0.0, "airborne": False},
    )
    assert abs(r.fdm.get_delta_t() - (1.0 / 120.0)) < 1e-7, f"Physics dt drifted: {r.fdm.get_delta_t()}"
    r.apply_controls({"throttle01": 0.6, "pitchCmd": 0.0, "rollCmd": 0.0, "yawCmd": 0.0, "brake": False, "flapDeg": 0.0, "gearTarget": 1.0})
    r.step(120 * 3)
    h0 = r.fdm["attitude/psi-deg"]
    r.apply_controls({"throttle01": 0.6, "pitchCmd": 0.0, "rollCmd": 0.0, "yawCmd": 1.0, "brake": False, "flapDeg": 0.0, "gearTarget": 1.0})
    r.step(120 * 3)
    h1 = r.fdm["attitude/psi-deg"]
    delta = (h1 - h0 + 180.0) % 360.0 - 180.0
    print(
        f"[STEER] {aircraft_id:4s}: hdg {h0:6.2f} -> {h1:6.2f} deg "
        f"(delta={delta:+6.2f} deg, steer_pos={r.fdm['fcs/steer-pos-deg']:+5.2f} deg, vc={r.fdm['velocities/vc-kts']:.1f} kt)"
    )


def test_da40_takeoff() -> None:
    r = ps.JSBSimRunner()
    x0 = -410.0
    r.load_aircraft(
        "da40",
        {"x": x0, "z": 210.0, "groundY": 0.105, "headingDeg": 90.0, "speedMps": 0.0, "airborne": False},
    )
    for tick in range(120 * 45):
        vc = r.fdm["velocities/vc-kts"]
        pitch_cmd = 0.65 if vc >= 55.0 else 0.0
        r.apply_controls({"throttle01": 1.0, "pitchCmd": pitch_cmd, "rollCmd": 0.0, "yawCmd": 0.0, "brake": False, "flapDeg": 15.0, "gearTarget": 1.0})
        r.step_once()
        if not r._is_on_ground():
            st = r.get_state()
            print(f"[TAKEOFF] da40: liftoff at t={(tick+1)/120:5.2f} s, dist={st['x']-x0:7.1f} m, vc={vc:5.1f} kt")
            return
    raise AssertionError("DA40 did not lift off within 45 s")


def test_a320_takeoff_3dps() -> dict:
    r = ps.JSBSimRunner()
    x0 = -1430.0
    r.load_aircraft(
        "a320",
        {"x": x0, "z": 240.0, "groundY": 0.105, "headingDeg": 90.0, "speedMps": 0.0, "airborne": False},
        airport_id="intl_hub_v1",
    )
    f = r.fdm
    assert "fcs/ths-pos-rad" in [p.split()[0] for p in f.get_property_catalog()], (
        "Local A320 override was NOT loaded (missing fcs/ths-pos-rad)!"
    )

    rotating = False
    lifted_off = False
    liftoff_kts = None
    liftoff_dist = None
    liftoff_t = None
    max_wheel_pitch = -99.0
    touchdown_after_liftoff = False
    target_q = math.radians(3.0)  # 3 deg/s rotation rate

    for tick in range(120 * 45):
        vc = f["velocities/vc-kts"]
        theta_deg = f["attitude/theta-deg"]
        q = f["velocities/q-rad_sec"]
        on_g = r._is_on_ground()

        if not rotating and vc >= 135.0:
            rotating = True

        if rotating:
            if theta_deg < 10.0:
                q_err = target_q - q
                pitch_cmd = max(0.0, min(1.0, q_err * 10.0 + 0.35))
            else:
                pitch_err = 10.0 - theta_deg
                pitch_cmd = max(-0.3, min(1.0, pitch_err * 0.15 - q * 2.5 + 0.35))
        else:
            pitch_cmd = 0.0

        r.apply_controls({"throttle01": 1.0, "pitchCmd": pitch_cmd, "rollCmd": 0.0, "yawCmd": 0.0, "brake": False, "flapDeg": 15.0, "gearTarget": 1.0})
        r.step_once()

        if on_g:
            max_wheel_pitch = max(max_wheel_pitch, f["attitude/theta-deg"])
            if lifted_off:
                touchdown_after_liftoff = True
        elif not lifted_off:
            lifted_off = True
            st = r.get_state()
            liftoff_t = (tick + 1) / 120.0
            liftoff_dist = st["x"] - x0
            liftoff_kts = vc

        if lifted_off and (tick + 1) / 120.0 >= liftoff_t + 8.0:
            break

    dist_str = f"{liftoff_dist:.1f}m" if liftoff_dist is not None else "None"
    kts_str = f"{liftoff_kts:.1f}kt" if liftoff_kts is not None else "None"
    print(
        f"[TAKEOFF 3deg/s] a320: lifted={lifted_off} t={liftoff_t}s "
        f"dist={dist_str} vc={kts_str} "
        f"max_wheel_pitch={max_wheel_pitch:.2f}deg touchdown_after_liftoff={touchdown_after_liftoff} "
        f"ths_pos={math.degrees(f['fcs/ths-pos-rad']):+.2f}deg"
    )
    return {
        "lifted_off": lifted_off,
        "liftoff_kts": liftoff_kts,
        "liftoff_dist": liftoff_dist,
        "max_wheel_pitch": max_wheel_pitch,
        "touchdown_after_liftoff": touchdown_after_liftoff,
    }


@pytest.mark.parametrize("aircraft_id", ["da40", "a320"])
def test_hands_off_approach(aircraft_id: str) -> dict:
    r = ps.JSBSimRunner()
    ap_id = ps.AIRCRAFT_SPECS[aircraft_id]["default_airport"]
    rwy_z = float(ps.AIRPORTS[ap_id]["runway_center_xz"][1])
    app_x = -2460.0 if ap_id == "intl_hub_v1" else -1570.0
    spawn = {"x": app_x, "z": rwy_z, "groundY": 0.105, "altOffset": 65.0, "headingDeg": 90.0, "airborne": True}
    r.load_aircraft(aircraft_id, spawn, airport_id=ap_id)
    st0 = r.get_state()
    gamma0 = r.fdm["flight-path/gamma-deg"]
    ptrim0 = r.fdm["fcs/pitch-trim-cmd-norm"]
    ths0 = math.degrees(r.fdm["fcs/ths-pos-rad"]) if aircraft_id == "a320" else 0.0
    elev0 = math.degrees(r.fdm["fcs/elevator-pos-rad"])
    touched_ground = False
    for _ in range(120 * 10):
        r.step_once()
        if r._is_on_ground():
            touched_ground = True
    st1 = r.get_state()
    gamma1 = r.fdm["flight-path/gamma-deg"]
    print(
        f"[APPROACH 10s] {aircraft_id:4s}: "
        f"x {st0['x']:7.1f}->{st1['x']:7.1f} m | "
        f"y {st0['y']:5.2f}->{st1['y']:5.2f} m | "
        f"kt {st0['speedMps']*1.94384:5.1f}->{st1['speedMps']*1.94384:5.1f} | "
        f"gamma {gamma0:+5.2f}->{gamma1:+5.2f} deg | "
        f"pitch {st0['pitchRad']*57.2958:+5.2f}->{st1['pitchRad']*57.2958:+5.2f} deg | "
        f"ptrim={ptrim0:+.3f} ths={ths0:+.2f}deg elev0={elev0:+.2f}deg | "
        f"roll {st1['rollDeg']:+5.2f} deg | onG={touched_ground}"
    )
    return {
        "kt0": st0["speedMps"] * 1.94384,
        "kt1": st1["speedMps"] * 1.94384,
        "gamma0": gamma0,
        "gamma1": gamma1,
        "touched_ground": touched_ground,
    }


if __name__ == "__main__":
    failures: list[str] = []

    print("=== DA40 NG (sync_pilot_v1/aircraft/DA40NG/DA40NG.xml + AE300) ===")
    test_ground_steering("da40")
    test_da40_takeoff()
    d_app = test_hands_off_approach("da40")
    if abs(d_app["gamma0"] + 3.0) > 0.25 or d_app["touched_ground"]:
        failures.append(f"DA40 approach failed: {d_app}")

    print("\n=== A320 LOCAL OVERRIDE (sync_pilot_v1/aircraft/A320/A320.xml) ===")
    test_ground_steering("a320")
    a_to = test_a320_takeoff_3dps()
    a_app = test_hands_off_approach("a320")

    # Strict assertions (do NOT loosen)
    if not (abs(a_app["kt0"] - 140.0) <= 1.0 and abs(a_app["gamma0"] + 3.0) <= 0.25 and not a_app["touched_ground"]):
        failures.append(f"A320 140 kt 3-deg flap-30 approach trim target FAILED: {a_app}")
    if not a_to["lifted_off"] or a_to["liftoff_kts"] > 155.0:
        failures.append(f"A320 liftoff <= 155 kt (flap 15, 3 deg/s) FAILED: {a_to['liftoff_kts']} kt")
    if a_to["max_wheel_pitch"] >= 11.5:
        failures.append(f"A320 pitch < 11.5 deg on wheels FAILED: {a_to['max_wheel_pitch']:.2f} deg")
    if a_to["touchdown_after_liftoff"]:
        failures.append("A320 no touchdown after liftoff FAILED")

    print("\n=== ASSERTIONS ===")
    if failures:
        for msg in failures:
            print("  FAIL:", msg)
        raise SystemExit(1)
    print("  ALL TARGETS PASSED")
