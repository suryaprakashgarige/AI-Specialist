"""Unit tests for shared/protocol.py (Protocol v2 contract)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from shared.protocol import (
    AIRCRAFT_SPECS,
    PROTOCOL_VERSION,
    SPAWNS,
    AutonomyMode,
    ControlFrame,
    TelemetryFrame,
    latlon_to_xz,
    xz_to_latlon,
)


def main() -> None:
    # 1. Coordinate round-trip (< 1e-4 m error across airfield scale)
    for x, z in [(0.0, 0.0), (-410.0, 210.0), (-1570.0, 210.0), (1500.0, -800.0)]:
        lat, lon = xz_to_latlon(x, z)
        rx, rz = latlon_to_xz(lat, lon)
        assert math.hypot(rx - x, rz - z) < 1e-4, f"Round-trip drift for {(x, z)}: {(rx, rz)}"

    # 2. ControlFrame clamping & legacy conversion
    cf = ControlFrame(
        source="smart_glove",
        epoch=7,
        pitch=2.5,
        roll=-3.0,
        yaw=0.4,
        throttle=1.8,
        flap_cmd=55.0,
        gear_cmd=-0.2,
        brake=True,
        left_brake=1.4,
        right_brake=-0.3,
        clutch=True,
        override_flag=True,
    ).clamped()
    assert cf.pitch == 1.0 and cf.roll == -1.0 and cf.throttle == 1.0
    assert cf.flap_cmd == 40.0 and cf.gear_cmd == 0.0
    assert cf.left_brake == 1.0 and cf.right_brake == 0.0
    legacy = cf.to_legacy_msg()
    assert legacy["type"] == "controls" and legacy["epoch"] == 7 and legacy["pitchCmd"] == 1.0
    assert legacy["leftBrake"] == 1.0 and legacy["rightBrake"] == 0.0
    back = ControlFrame.from_legacy_msg(legacy, source="smart_glove")
    assert back.pitch == cf.pitch and back.roll == cf.roll and back.throttle == cf.throttle
    assert back.left_brake == cf.left_brake and back.right_brake == cf.right_brake

    # 3. TelemetryFrame round-trip
    tf = TelemetryFrame(
        epoch=42,
        aircraft_id="a320",
        x=-1570.0,
        y=69.16,
        z=210.0,
        speed_mps=72.02,
        autonomy_mode=AutonomyMode.SHARED.value,
        autonomy_alpha=0.35,
        workload_score=0.62,
    )
    tf2 = TelemetryFrame.from_legacy_dict(tf.to_legacy_dict())
    assert tf2.protocol_version == PROTOCOL_VERSION
    assert tf2.epoch == 42 and tf2.aircraft_id == "a320"
    assert abs(tf2.autonomy_alpha - 0.35) < 1e-9
    assert abs(tf2.workload_score - 0.62) < 1e-9

    # 4. NaN/Inf clamping safety
    from shared.protocol import clamp

    assert clamp(float("nan"), -1.0, 1.0) == 0.0
    assert clamp(float("nan"), 0.0, 1.0) == 0.0
    assert clamp(float("nan"), 5.0, 10.0) == 5.0
    assert clamp(float("inf"), 0.0, 1.0) == 1.0
    assert clamp(float("-inf"), -1.0, 1.0) == -1.0

    # 5. Specs consistency
    assert AIRCRAFT_SPECS["da40"]["gear_h"] == 1.02
    assert AIRCRAFT_SPECS["a320"]["approach_mps"] == 72.02
    assert SPAWNS["approach"]["x"] == -1570.0
    print("[PASS] shared/protocol.py round-trip, clamping, coords, and specs verified.")


if __name__ == "__main__":
    main()
