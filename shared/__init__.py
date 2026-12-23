"""SYNC-PILOT shared contracts, specs, and coordinate helpers."""

from .protocol import (
    AIRCRAFT_SPECS,
    AIRPORTS,
    PROTOCOL_VERSION,
    REF_LAT_DEG,
    REF_LON_DEG,
    SPAWNS,
    AutonomyMode,
    ControlFrame,
    TelemetryFrame,
    clamp,
    latlon_to_xz,
    xz_to_latlon,
)

__all__ = [
    "AIRCRAFT_SPECS",
    "AIRPORTS",
    "PROTOCOL_VERSION",
    "REF_LAT_DEG",
    "REF_LON_DEG",
    "SPAWNS",
    "AutonomyMode",
    "ControlFrame",
    "TelemetryFrame",
    "clamp",
    "latlon_to_xz",
    "xz_to_latlon",
]
