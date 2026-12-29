import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "sync_pilot_v1")]

import pytest
import physics_server as ps


def airborne(aircraft="a320neo"):
    r = ps.JSBSimRunner(auto_record=False)
    spec = ps.AIRCRAFT_SPECS[aircraft]
    r.load_aircraft(aircraft, {"x": 0, "z": 0, "groundY": 0.105, "headingDeg": 90, "airborne": True,
                               "altOffset": 500, "speedMps": spec["approach_mps"]})
    r.step(120)
    return r


def test_blocked_pitot_reaches_fbw_and_ai():
    r = airborne()
    r.apply_fault("pitot_block")
    r.step(2)
    frozen = r.get_state(False)["measuredSpeedMps"]
    r.apply_controls({"throttle01": 1.0})
    r.step(1200)
    state = r.get_state(False)
    assert abs(state["speedMps"] - frozen) > 3.0
    assert r._sensed_state(state)["speedMps"] == pytest.approx(frozen, abs=0.01)
    assert r._sensed_air_data()[3] * ps.KTS_TO_MPS == pytest.approx(frozen, abs=0.01)


def test_adiru_drift_reaches_attitude_feedback():
    r = airborne()
    r.apply_fault("adiru_fail_1")
    r.step(600)
    true_theta = float(r.fdm["attitude/theta-rad"])
    assert r._sensed_air_data()[0] - true_theta > 0.02


@pytest.mark.parametrize("aircraft", ["da40", "a320", "a320neo"])
def test_pitch_trim_direction(aircraft):
    def pitch_after(trim):
        r = airborne(aircraft)
        if aircraft == "a320neo":
            r.apply_fault("adiru_fail_2")  # Direct Law
        r.apply_controls({"pitchTrim": trim, "throttle01": 0.6})
        r.step(360)
        return r.get_state(False)["pitchRad"]

    assert pitch_after(1.0) > pitch_after(-1.0)


def test_turbulence_differs_by_seed():
    weather = {"turbulence01": 0.5}
    assert ps.compute_wind_vector(weather, 1.0, 100.0, 1) != ps.compute_wind_vector(weather, 1.0, 100.0, 2)
    assert ps.compute_wind_vector(weather, 1.0, 100.0, 7) == ps.compute_wind_vector(weather, 1.0, 100.0, 7)


def test_foreign_origin_rejected():
    import asyncio
    import websockets

    async def run():
        async def echo(ws):
            await ws.wait_closed()

        async with websockets.serve(echo, "127.0.0.1", 0, origins=ps.ALLOWED_ORIGINS) as server:
            url = f"ws://127.0.0.1:{server.sockets[0].getsockname()[1]}"
            async with websockets.connect(url):
                pass
            with pytest.raises(Exception):
                async with websockets.connect(url, origin="https://evil.example"):
                    pass

    asyncio.run(run())
