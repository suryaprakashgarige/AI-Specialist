"""Headless JSBSim checks for steering, takeoff distance, and 10 s hands-off approach."""

from __future__ import annotations

import physics_server as ps


def test_ground_steering(aircraft_id: str) -> None:
    r = ps.JSBSimRunner()
    r.load_aircraft(
        aircraft_id,
        {"x": -410.0, "z": 210.0, "groundY": 0.105, "headingDeg": 90.0, "speedMps": 0.0, "airborne": False},
    )
    # Roll forward 3 s to build taxi speed, then hold full right yaw/steer for 3 s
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


def test_takeoff_distance(aircraft_id: str) -> None:
    r = ps.JSBSimRunner()
    x0 = -410.0
    r.load_aircraft(
        aircraft_id,
        {"x": x0, "z": 210.0, "groundY": 0.105, "headingDeg": 90.0, "speedMps": 0.0, "airborne": False},
    )
    vr_kts = 55.0 if aircraft_id == "da40" else 135.0
    flap_deg = 10.0 if aircraft_id == "da40" else 15.0
    liftoff_t = None
    liftoff_dist = None
    liftoff_kts = None
    for tick in range(120 * 45):
        vc = r.fdm["velocities/vc-kts"]
        pitch_cmd = 0.65 if vc >= vr_kts else 0.0
        r.apply_controls({"throttle01": 1.0, "pitchCmd": pitch_cmd, "rollCmd": 0.0, "yawCmd": 0.0, "brake": False, "flapDeg": flap_deg, "gearTarget": 1.0})
        r.step_once()
        if not r._is_on_ground():
            st = r.get_state()
            liftoff_t = (tick + 1) / 120.0
            liftoff_dist = st["x"] - x0
            liftoff_kts = vc
            break
    if liftoff_t is not None:
        print(f"[TAKEOFF] {aircraft_id:4s}: liftoff at t={liftoff_t:5.2f} s, dist={liftoff_dist:7.1f} m, vc={liftoff_kts:5.1f} kt")
    else:
        st = r.get_state()
        print(f"[TAKEOFF] {aircraft_id:4s}: did not lift off within 45 s (dist={st['x'] - x0:.1f} m, vc={r.fdm['velocities/vc-kts']:.1f} kt)")


def test_hands_off_approach(aircraft_id: str) -> None:
    r = ps.JSBSimRunner()
    spawn = {"x": -1570.0, "z": 210.0, "groundY": 0.105, "altOffset": 65.0, "headingDeg": 90.0, "airborne": True}
    r.load_aircraft(aircraft_id, spawn)
    st0 = r.get_state()
    gamma0 = r.fdm["flight-path/gamma-deg"]
    for _ in range(120 * 10):
        r.step_once()
    st1 = r.get_state()
    gamma1 = r.fdm["flight-path/gamma-deg"]
    min_on_ground = r._is_on_ground()
    print(
        f"[APPROACH 10s] {aircraft_id:4s}: "
        f"x {st0['x']:7.1f}->{st1['x']:7.1f} m | "
        f"y {st0['y']:5.2f}->{st1['y']:5.2f} m | "
        f"kt {st0['speedMps']*1.94384:5.1f}->{st1['speedMps']*1.94384:5.1f} | "
        f"gamma {gamma0:+5.2f}->{gamma1:+5.2f} deg | "
        f"pitch {st0['pitchRad']*57.2958:+5.2f}->{st1['pitchRad']*57.2958:+5.2f} deg | "
        f"roll {st1['rollDeg']:+5.2f} deg | onG={min_on_ground}"
    )


if __name__ == "__main__":
    for aid in ("da40", "a320"):
        test_ground_steering(aid)
        test_takeoff_distance(aid)
        test_hands_off_approach(aid)
