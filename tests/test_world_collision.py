"""
test_world_collision.py — End-to-end verification of 3D solid obstacle, forest,
terrain & mountain collisions across Modern_Airport_v2 and Intl_Hub_v1.
"""
from __future__ import annotations

import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "sync_pilot_v1"))

from shared.protocol import AIRCRAFT_SPECS, AIRPORTS
from sim_core.world_collision import get_airport_collider
from physics_server import JSBSimRunner


def test_geometry_and_spawns() -> None:
    for aid in ("modern_airport_v2", "intl_hub_v1"):
        col = get_airport_collider(aid)
        assert col.loaded and len(col.boxes) > 1000 and len(col.trees) > 5000
        is_hub = aid == "intl_hub_v1"
        rz = 240.0 if is_hub else 210.0
        rwy_start = -1430.0 if is_hub else -410.0
        tdz_x = -1220.0 if is_hub else -380.0
        app_x = -2460.0 if is_hub else -1570.0

        spawns = {
            "runway09": (rwy_start, 0.105, rz, 90.0),
            "runway27": (-rwy_start, 0.105, rz, 270.0),
            "gate3": (0.0, 0.052, 34.5, 0.0),
            "approach": (app_x, 65.105, rz, 90.0),
        }
        for sp_name, (sx, gy, sz, hdg) in spawns.items():
            for ac, spec in AIRCRAFT_SPECS.items():
                gh = float(spec["gear_h"])
                h = col.check_motion(ac, (sx, gy + gh, sz), (sx, gy + gh, sz), 0.0, -math.radians(hdg), 0.0, 1.0)
                assert h is None, f"Spawn blocked: {aid}/{sp_name}/{ac} -> {h}"

        # Full runway sweep clear for all aircraft
        rx = 1400.0 if is_hub else 450.0
        for ac, spec in AIRCRAFT_SPECS.items():
            gh = float(spec["gear_h"])
            h = col.check_motion(ac, (-rx, 0.105 + gh, rz), (rx, 0.105 + gh, rz), 0.0, -math.pi / 2, 0.0, 1.0)
            assert h is None, f"Runway blocked: {aid}/{ac} -> {h}"

        # 3-degree final approach clear
        for k in range(100):
            u0, u1 = k / 100.0, (k + 1) / 100.0
            x0 = app_x + (tdz_x - app_x) * u0
            x1 = app_x + (tdz_x - app_x) * u1
            y0 = 0.105 + 4.05 + (tdz_x - x0) * math.tan(math.radians(3.0))
            y1 = 0.105 + 4.05 + (tdz_x - x1) * math.tan(math.radians(3.0))
            h = col.check_motion("a320", (x0, y0, rz), (x1, y1, rz), math.radians(2.0), -math.pi / 2, 0.0, 1.0)
            assert h is None, f"Approach blocked: {aid} @ x={x0:.1f} -> {h}"

        # Solid obstacle hits
        h_atc = col.check_motion("f16", (220.0, 20.0, -35.0), (280.0, 20.0, -35.0), 0.0, -math.pi / 2, 0.0, 0.0)
        assert h_atc and h_atc.category == "tower", f"Expected ATC hit on {aid}, got {h_atc}"

        fz = 398.0 if is_hub else 300.0
        h_fence = col.check_motion("da40", (200.0, 1.6, fz - 30.0), (200.0, 1.6, fz + 30.0), 0.0, math.pi, 0.0, 1.0)
        assert h_fence and h_fence.category == "fence", f"Expected fence hit on {aid}, got {h_fence}"

        # Open hangar doorway lets plane enter inside, then stops against back wall (~z=-71)
        h_hangar = col.check_motion("da40", (-340.0, 5.0, -10.0), (-340.0, 5.0, -100.0), 0.0, 0.0, 0.0, 1.0)
        assert h_hangar and h_hangar.category == "hangar" and h_hangar.impact_point[2] < -60.0, f"Unexpected hangar hit: {h_hangar}"

        # Wingtip clip on terminal/jetbridge wall
        h_term = col.check_motion("a320", (0.0, 10.0, -20.0), (0.0, 10.0, -90.0), 0.0, 0.0, 0.0, 0.0)
        assert h_term and h_term.category == "building", f"Expected terminal hit on {aid}, got {h_term}"

        # Real tree collision (skip_terrain so we isolate the tree trunk/canopy hit on sloped hillside)
        tx, tz, rt, rc, th, kind = col.trees[0]
        h_tree = col.check_motion("da40", (tx - 15.0, th * 0.5, tz), (tx + 15.0, th * 0.5, tz), 0.0, -math.pi / 2, 0.0, 0.0, skip_terrain=True)
        assert h_tree and h_tree.category == "tree", f"Expected tree hit on {aid}, got {h_tree}"

        # Mountain terrain hit
        mz = -5500.0 if is_hub else -2550.0
        h_mtn = col.check_motion("f16", (0.0, 20.0, mz + 500.0), (0.0, 20.0, mz - 500.0), 0.0, 0.0, 0.0, 0.0)
        assert h_mtn and h_mtn.category in ("mountain", "terrain"), f"Expected mountain hit on {aid}, got {h_mtn}"

        # Speed benchmark (1000 ticks along runway & apron)
        t0 = time.perf_counter()
        for k in range(1000):
            x = -400.0 + (k % 800)
            col.check_motion("f16", (x, 2.0, rz), (x + 2.0, 2.0, rz), 0.0, -math.pi / 2, 0.0, 1.0)
        ms_per_step = (time.perf_counter() - t0)
        print(f"[PASS] {aid}: 32/32 spawns clear, runway & ILS clear, ATC/fence/hangar-backwall/terminal/tree/mountain hits OK ({ms_per_step:.3f} ms/step)")


def test_live_jsbsim_fence_and_tower_crash() -> None:
    r = JSBSimRunner(auto_record=False)
    # 1. Taxi DA40 straight south toward Modern_Airport_v2 perimeter fence (z=298)
    spawn = {"x": 200.0, "z": 265.0, "groundY": 0.105, "headingDeg": 180.0, "speedMps": 0.0, "airborne": False}
    r.load_aircraft("da40", spawn, epoch=1, airport_id="modern_airport_v2")
    r.ctrl["throttle01"] = 1.0
    for _ in range(900):
        r.step(2)
        if r.crashed:
            break
    st = r.get_state(record=False)
    assert r.crashed, f"DA40 drove straight through the perimeter fence without crashing! z={st['z']:.2f}"
    ll = st["lastLanding"]
    assert ll["rating"] == "CRASH" and ll["hitObstacle"] == "Perimeter Fence", f"Unexpected crash info: {ll}"
    assert st["z"] < 298.5 and st["speedMps"] == 0.0 and st["activeFault"] == "crash_press_R"
    print(f"[PASS] Live JSBSim DA40 -> Perimeter Fence stopped at z={st['z']:.2f} m ({ll['hitObstacle']} / {ll['hitPart']} @ {ll['impactSpeedKts']} kt)")

    # 2. Reset cleanly clears crash and spawns free of obstacles
    r.reset(spawn, epoch=2, airport_id="modern_airport_v2")
    assert not r.crashed and r.get_state(record=False)["activeFault"] == "none"

    # 3. Fly F-16 straight into ATC tower on Intl_Hub_v1 (start at x=185, east of Main Terminal roof at x=166)
    spawn_f16 = {"x": 185.0, "z": -35.0, "groundY": 0.105, "altOffset": 20.0, "headingDeg": 90.0, "speedMps": 120.0, "airborne": True}
    r.load_aircraft("f16", spawn_f16, epoch=3, airport_id="intl_hub_v1")
    r.ctrl["throttle01"] = 0.7
    for _ in range(300):
        r.step(2)
        if r.crashed:
            break
    st2 = r.get_state(record=False)
    assert r.crashed, f"F-16 flew straight through the ATC tower! x={st2['x']:.2f}"
    ll2 = st2["lastLanding"]
    assert ll2["rating"] == "CRASH" and ll2["hitObstacle"] == "ATC Tower", f"Unexpected F-16 crash info: {ll2}"
    print(f"[PASS] Live JSBSim F-16 -> ATC Tower stopped at x={st2['x']:.2f} m ({ll2['hitObstacle']} / {ll2['hitPart']} @ {ll2['impactSpeedKts']} kt)")


if __name__ == "__main__":
    test_geometry_and_spawns()
    test_live_jsbsim_fence_and_tower_crash()
    print("[PASS] ALL world collision tests PASSED.")
