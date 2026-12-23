"""
mod09_gse_props.py - Section 09 (NEW MODULE v2.0): High-LOD Living Airport GSE Fleet.
Every vehicle and prop sits strictly flush on Z = apron_top (verified in audit_pass1.py):
- Aircraft Pushback Tugs (low-profile armored chassis, glazed cab, towbar, warning beacon, heavy wheels/rims)
- Conveyor Belt Loaders (angled belt boom, black rubber belt, safety side rails, chassis/cab)
- Baggage Tractor + 3-Cart Covered Luggage Dolly Trains with tow hitches
- Jet-A1 Fuel Tanker Trucks (cab, stainless/white cylindrical tank, red hazard stripe, twin rear axles)
- Mobile Passenger Airstairs (stepped staircase ramp, yellow rails, upper canopy, truck chassis)
- Apron Passenger Shuttle Buses (wide-body low-floor bus, wraparound tinted glass, roof AC pods)
- Striped Orange/White Safety Cones & Yellow Rubber Wheel Chocks at every stand G1..G5.
"""
from __future__ import annotations

import math

import bmesh

from blender_core import (
    add_box_to_bm,
    add_cylinder_to_bm,
    add_staircase_to_bm,
    add_tube_between,
    add_wheel_with_rim,
    finalize_bm,
    get_or_reset_collection,
)
from params import Z_LAYERS, ZONES

COLLECTION_NAME = "09_GSE_Props"


def _xf(cx: float, cy: float, yaw: float, lx: float, ly: float) -> tuple[float, float]:
    c, s = math.cos(yaw), math.sin(yaw)
    return (cx + lx * c - ly * s, cy + lx * s + ly * c)


def _add_pushback_tug(bms, cx: float, cy: float, z0: float, yaw: float) -> None:
    """Low-profile wide-body aircraft pushback tractor with towbar and beacon."""
    # Heavy low-slung yellow armored chassis + beveled engine deck
    add_box_to_bm(bms["yellow"], (4.6, 2.35, 0.78), (*_xf(cx, cy, yaw, 0.0, 0.0), z0 + 0.45 + 0.39), (0.0, 0.0, yaw))
    # Forward recessed low operator cab + dark tinted windshield
    add_box_to_bm(bms["steel"], (1.55, 2.05, 0.58), (*_xf(cx, cy, yaw, 1.15, 0.0), z0 + 1.23 + 0.29), (0.0, 0.0, yaw))
    add_box_to_bm(bms["glass"], (1.62, 1.92, 0.44), (*_xf(cx, cy, yaw, 1.18, 0.0), z0 + 1.26 + 0.22), (0.0, 0.0, yaw))
    # Roof amber strobe beacon + front towbar hitch extending toward aircraft nose gear
    add_cylinder_to_bm(bms["amber"], 0.11, 0.09, 0.18, (*_xf(cx, cy, yaw, 0.9, 0.0), z0 + 1.90), segments=8)
    add_box_to_bm(bms["yellow"], (2.1, 0.16, 0.14), (*_xf(cx, cy, yaw, 3.2, 0.0), z0 + 0.44), (0.0, 0.0, yaw))
    add_box_to_bm(bms["steel"], (0.35, 0.55, 0.24), (*_xf(cx, cy, yaw, 4.25, 0.0), z0 + 0.44), (0.0, 0.0, yaw))
    # 4 heavy industrial tires with steel rims grounded at z0
    for lx in (-1.45, 1.45):
        for ly in (-1.08, 1.08):
            add_wheel_with_rim(bms["rubber"], bms["galv"], (*_xf(cx, cy, yaw, lx, ly), z0 + 0.45), radius=0.45, width=0.36, yaw=yaw, segments=14)


def _add_belt_loader(bms, cx: float, cy: float, z0: float, yaw: float) -> None:
    """Self-propelled baggage conveyor belt loader with angled boom and safety rails."""
    # Low truck chassis + open side operator cab
    add_box_to_bm(bms["white"], (4.6, 1.95, 0.65), (*_xf(cx, cy, yaw, 0.0, 0.0), z0 + 0.34 + 0.325), (0.0, 0.0, yaw))
    add_box_to_bm(bms["yellow"], (1.35, 0.85, 0.92), (*_xf(cx, cy, yaw, 0.95, 0.52), z0 + 0.99 + 0.46), (0.0, 0.0, yaw))
    # Angled 7.2m conveyor boom rising smoothly from rear (+0.85m) to forward cargo hold height (+2.75m)
    boom_pitch = -math.radians(16.0)
    add_box_to_bm(bms["steel"], (7.2, 0.96, 0.24), (*_xf(cx, cy, yaw, 0.35, -0.35), z0 + 1.85), (0.0, boom_pitch, yaw))
    add_box_to_bm(bms["rubber"], (7.1, 0.78, 0.08), (*_xf(cx, cy, yaw, 0.35, -0.35), z0 + 1.98), (0.0, boom_pitch, yaw))
    # Twin yellow conveyor guard rails + hydraulic lift strut
    for s_side in (-0.48, 0.48):
        add_box_to_bm(bms["yellow"], (7.1, 0.06, 0.28), (*_xf(cx, cy, yaw, 0.35, -0.35 + s_side), z0 + 2.12), (0.0, boom_pitch, yaw))
    add_cylinder_to_bm(bms["galv"], 0.07, 0.07, 1.35, (*_xf(cx, cy, yaw, 1.6, -0.35), z0 + 1.45), segments=8)
    for lx in (-1.55, 1.55):
        for ly in (-0.95, 0.95):
            add_wheel_with_rim(bms["rubber"], bms["galv"], (*_xf(cx, cy, yaw, lx, ly), z0 + 0.34), radius=0.34, width=0.24, yaw=yaw, segments=12)


def _add_baggage_train(bms, cx: float, cy: float, z0: float, yaw: float) -> None:
    """Baggage tow tractor pulling 3 covered aluminum luggage dollies."""
    # Tow tractor at front (+5.2m local X)
    tx = 5.2
    add_box_to_bm(bms["yellow"], (2.9, 1.50, 0.72), (*_xf(cx, cy, yaw, tx, 0.0), z0 + 0.32 + 0.36), (0.0, 0.0, yaw))
    add_box_to_bm(bms["white"], (1.35, 1.42, 0.88), (*_xf(cx, cy, yaw, tx - 0.15, 0.0), z0 + 1.04 + 0.44), (0.0, 0.0, yaw))
    add_box_to_bm(bms["glass"], (1.40, 1.34, 0.52), (*_xf(cx, cy, yaw, tx - 0.15, 0.0), z0 + 1.36), (0.0, 0.0, yaw))
    add_cylinder_to_bm(bms["amber"], 0.08, 0.07, 0.14, (*_xf(cx, cy, yaw, tx - 0.15, 0.0), z0 + 1.98), segments=8)
    for lx in (-0.95, 0.95):
        for ly in (-0.76, 0.76):
            add_wheel_with_rim(bms["rubber"], bms["galv"], (*_xf(cx, cy, yaw, tx + lx, ly), z0 + 0.32), radius=0.32, width=0.22, yaw=yaw, segments=10)

    # 3 trailing covered baggage dollies + steel drawbars
    for d in range(3):
        dx = 1.6 - d * 3.7
        add_box_to_bm(bms["steel"], (0.95, 0.10, 0.08), (*_xf(cx, cy, yaw, dx + 1.85, 0.0), z0 + 0.42), (0.0, 0.0, yaw))
        add_box_to_bm(bms["steel"], (2.8, 1.52, 0.16), (*_xf(cx, cy, yaw, dx, 0.0), z0 + 0.42), (0.0, 0.0, yaw))
        add_box_to_bm(bms["galv"], (2.65, 1.44, 1.32), (*_xf(cx, cy, yaw, dx, 0.0), z0 + 0.50 + 0.66), (0.0, 0.0, yaw))
        add_box_to_bm(bms["blue"], (2.72, 1.50, 0.24), (*_xf(cx, cy, yaw, dx, 0.0), z0 + 1.72), (0.0, 0.0, yaw))  # curtain valence
        for lx in (-0.95, 0.95):
            for ly in (-0.74, 0.74):
                add_wheel_with_rim(bms["rubber"], bms["galv"], (*_xf(cx, cy, yaw, dx + lx, ly), z0 + 0.24), radius=0.24, width=0.18, yaw=yaw, segments=10)


def _add_fuel_tanker(bms, cx: float, cy: float, z0: float, yaw: float) -> None:
    """Jet-A1 Airport Refueler Tanker Truck with cab, cylindrical tank, red stripe & twin rear axles."""
    # Truck chassis frame
    add_box_to_bm(bms["steel"], (9.8, 2.25, 0.42), (*_xf(cx, cy, yaw, 0.0, 0.0), z0 + 0.50 + 0.21), (0.0, 0.0, yaw))
    # Forward cab (+3.9m local X)
    add_box_to_bm(bms["white"], (2.2, 2.35, 2.15), (*_xf(cx, cy, yaw, 3.85, 0.0), z0 + 0.72 + 1.075), (0.0, 0.0, yaw))
    add_box_to_bm(bms["red"], (2.26, 2.38, 0.36), (*_xf(cx, cy, yaw, 3.85, 0.0), z0 + 1.25), (0.0, 0.0, yaw))
    add_box_to_bm(bms["glass"], (2.28, 2.22, 0.78), (*_xf(cx, cy, yaw, 3.88, 0.0), z0 + 2.22), (0.0, 0.0, yaw))
    add_cylinder_to_bm(bms["amber"], 0.10, 0.08, 0.16, (*_xf(cx, cy, yaw, 3.85, 0.0), z0 + 2.95), segments=8)
    # Cylindrical aluminum Jet-A1 tank + red hazard band + top catwalk rail + pump cabinet
    add_cylinder_to_bm(bms["galv"], 1.15, 1.15, 6.8, (*_xf(cx, cy, yaw, -1.1, 0.0), z0 + 1.88), segments=18, rot_xyz=(0.0, 0.5 * math.pi, yaw))
    add_cylinder_to_bm(bms["red"], 1.18, 1.18, 1.4, (*_xf(cx, cy, yaw, -1.1, 0.0), z0 + 1.88), segments=18, rot_xyz=(0.0, 0.5 * math.pi, yaw))
    add_box_to_bm(bms["white"], (1.4, 2.25, 1.25), (*_xf(cx, cy, yaw, 2.0, 0.0), z0 + 1.35), (0.0, 0.0, yaw))  # hose reel cabinet
    # 3 axles (front steer + twin tandem rear axles) grounded at z0
    for lx in (-3.6, -2.2, 3.6):
        for ly in (-1.12, 1.12):
            add_wheel_with_rim(bms["rubber"], bms["galv"], (*_xf(cx, cy, yaw, lx, ly), z0 + 0.50), radius=0.50, width=0.34, yaw=yaw, segments=14)


def _add_airstairs(bms, cx: float, cy: float, z0: float, yaw: float) -> None:
    """Truck-mounted mobile passenger airstairs with multi-step ramp, railings & upper weather canopy."""
    add_box_to_bm(bms["white"], (6.2, 2.15, 0.62), (*_xf(cx, cy, yaw, 0.0, 0.0), z0 + 0.38 + 0.31), (0.0, 0.0, yaw))
    add_box_to_bm(bms["white"], (1.6, 2.05, 1.35), (*_xf(cx, cy, yaw, 2.2, 0.0), z0 + 1.00 + 0.675), (0.0, 0.0, yaw))
    add_box_to_bm(bms["glass"], (1.65, 1.92, 0.62), (*_xf(cx, cy, yaw, 2.22, 0.0), z0 + 1.85), (0.0, 0.0, yaw))
    # Actual multi-step staircase rising from rear (-2.8m) to upper platform (+2.2m, Z=3.8m)
    top_xy = _xf(cx, cy, yaw, 2.1, 0.0)
    run_dir = (-math.cos(yaw), -math.sin(yaw))
    add_staircase_to_bm(bms["galv"], bms["yellow"], (top_xy[0], top_xy[1], z0 + 3.75), run_dir, run_length=4.5, z_bottom=z0 + 0.72, width=1.45, num_steps=14)
    # Upper weather canopy roof over top platform
    add_box_to_bm(bms["blue"], (1.65, 1.70, 0.14), (*_xf(cx, cy, yaw, 2.1, 0.0), z0 + 5.95), (0.0, 0.0, yaw))
    for lx in (-2.0, 2.1):
        for ly in (-1.04, 1.04):
            add_wheel_with_rim(bms["rubber"], bms["galv"], (*_xf(cx, cy, yaw, lx, ly), z0 + 0.38), radius=0.38, width=0.28, yaw=yaw, segments=12)


def _add_shuttle_bus(bms, cx: float, cy: float, z0: float, yaw: float) -> None:
    """Wide-body low-floor apron passenger transfer shuttle bus (Cobus-class)."""
    add_box_to_bm(bms["white"], (12.0, 2.75, 2.55), (*_xf(cx, cy, yaw, 0.0, 0.0), z0 + 0.46 + 1.275), (0.0, 0.0, yaw))
    add_box_to_bm(bms["blue"], (12.06, 2.79, 0.58), (*_xf(cx, cy, yaw, 0.0, 0.0), z0 + 0.92), (0.0, 0.0, yaw))
    add_box_to_bm(bms["glass"], (12.08, 2.81, 1.15), (*_xf(cx, cy, yaw, 0.0, 0.0), z0 + 2.08), (0.0, 0.0, yaw))
    # Twin rooftop HVAC pods
    for ax in (-2.6, 2.6):
        add_box_to_bm(bms["galv"], (2.8, 1.85, 0.32), (*_xf(cx, cy, yaw, ax, 0.0), z0 + 3.17), (0.0, 0.0, yaw))
    for lx in (-3.8, 3.8):
        for ly in (-1.34, 1.34):
            add_wheel_with_rim(bms["rubber"], bms["galv"], (*_xf(cx, cy, yaw, lx, ly), z0 + 0.46), radius=0.46, width=0.32, yaw=yaw, segments=14)


def _add_cones_and_chocks(bms, z0: float) -> None:
    """Orange/white safety cones around stand wingtip/engine zones & yellow wheel chocks at stop bars."""
    ap = ZONES["apron"]
    y_nose = ap["stand_nose_wheel_y"]
    for gx in ap["stand_x_positions"]:
        # Pair of yellow rubber wheel chocks straddling the nose-gear stop line
        for cx_off in (-0.85, 0.85):
            add_box_to_bm(bms["yellow"], (0.48, 0.24, 0.20), (gx + cx_off, y_nose - 0.55, z0 + 0.10))
        # 6 striped safety cones outlining engine/wingtip protection buffer
        cone_pts = [
            (gx - 17.5, y_nose - 14.0), (gx + 17.5, y_nose - 14.0),
            (gx - 18.5, y_nose - 26.0), (gx + 18.5, y_nose - 26.0),
            (gx - 5.5, y_nose - 34.0), (gx + 5.5, y_nose - 34.0),
        ]
        for px, py in cone_pts:
            add_box_to_bm(bms["rubber"], (0.42, 0.42, 0.05), (px, py, z0 + 0.025))
            add_cylinder_to_bm(bms["orange"], 0.18, 0.05, 0.72, (px, py, z0 + 0.05 + 0.36), segments=10)
            add_cylinder_to_bm(bms["white"], 0.12, 0.09, 0.18, (px, py, z0 + 0.46), segments=10)


def build_section_09(mats):
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    z0 = Z_LAYERS["apron_top"]

    bms = {
        "yellow": bmesh.new(),
        "white": bmesh.new(),
        "blue": bmesh.new(),
        "red": bmesh.new(),
        "orange": bmesh.new(),
        "steel": bmesh.new(),
        "galv": bmesh.new(),
        "glass": bmesh.new(),
        "rubber": bmesh.new(),
        "amber": bmesh.new(),
    }

    builders = {
        "pushback_tug": _add_pushback_tug,
        "belt_loader": _add_belt_loader,
        "baggage_train": _add_baggage_train,
        "fuel_tanker": _add_fuel_tanker,
        "airstairs": _add_airstairs,
        "shuttle_bus": _add_shuttle_bus,
    }
    for item in ZONES["gse_placements"]:
        fn = builders.get(item["type"])
        if fn:
            fn(bms, item["x"], item["y"], z0, math.radians(item["yaw_deg"]))

    _add_cones_and_chocks(bms, z0)

    finalize_bm(bms["yellow"], "GSE_Fleet_SafetyYellow", mats["gse_yellow"], col, tile_m=2.0)
    finalize_bm(bms["white"], "GSE_Fleet_WhiteBody", mats["gse_white"], col, tile_m=2.0)
    finalize_bm(bms["blue"], "GSE_Fleet_AirlineBlue", mats["gse_blue"], col, tile_m=2.0)
    finalize_bm(bms["red"], "GSE_Fleet_FuelRed", mats["gse_red"], col, tile_m=2.0)
    finalize_bm(bms["orange"], "GSE_Safety_Cones_Orange", mats["paint_orange"], col, tile_m=1.0, smooth=True)
    finalize_bm(bms["steel"], "GSE_Fleet_SteelChassis", mats["steel_dark"], col, tile_m=2.0)
    finalize_bm(bms["galv"], "GSE_Fleet_Tanks_Rims_Metal", mats["steel_galv"], col, tile_m=2.0, smooth=True)
    finalize_bm(bms["glass"], "GSE_Fleet_TintedGlass", mats["glass_vehicle"], col, tile_m=2.0)
    finalize_bm(bms["rubber"], "GSE_Fleet_Tires_Belts", mats["rubber_black"], col, tile_m=1.0, smooth=True)
    finalize_bm(bms["amber"], "GSE_Fleet_Beacons", mats["emit_amber"], col, tile_m=1.0, smooth=True)

    print(f"[OK] {COLLECTION_NAME}: {len(col.objects)} objects")
    return col
