"""
mod04_cockpit_canopy.py - VR-ready cockpit interior (great at 1.2 m camera distance) +
forward-hinged frameless bubble canopy (canopy_front + canopy_glass).
Includes dual ergonomic bucket seats with 4-point harnesses, dark matte glare shield,
dual recessed G1000 bezel frames + live-projectable screen quads, center console with
throttle_lever, flap selector, knurled trim wheel, circuit breaker strip, curved dual
control sticks (control_stick, control_stick_copilot), rudder pedals, armrests, and map pockets.
"""
from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Matrix, Vector

from blender_core import (
    build_bishop_pipe,
    ensure_collection,
    finalize_bm,
    loft_rings,
    orient_normals_away_from,
    rebase_object_to_frame,
)
from params import (
    PARAMS as P,
    canopy_z_top_at,
    fuselage_half_width_at,
    fuselage_surface_point,
    fuselage_z_top_at,
)


def _add_box(bm: bmesh.types.BMesh, center: tuple[float, float, float], size: tuple[float, float, float], rot_x_deg: float = 0.0) -> None:
    mat = Matrix.Translation(center) @ Matrix.Rotation(math.radians(rot_x_deg), 4, "X") @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def _build_cockpit_tub_and_console(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # 1. Cockpit Floorpan, Firewall Bulkhead, Rear Baggage Shelf, Side Armrests & Map Pockets
    bm_tub = bmesh.new()
    # Floorpan spanning footwell to rear seats
    _add_box(bm_tub, (0.0, -0.05, P["z_floor"] - 0.018), (0.98, 2.02, 0.036))
    # Firewall bulkhead closing front footwell
    _add_box(bm_tub, (0.0, P["y_firewall"] - 0.04, -0.04), (0.96, 0.04, 0.64))
    # Rear cabin bulkhead / baggage deck
    _add_box(bm_tub, (0.0, -1.18, -0.04), (0.86, 0.05, 0.60))
    _add_box(bm_tub, (0.0, -0.92, -0.18), (0.86, 0.52, 0.04))

    # Sculpted cabin side armrests & recessed map pockets (left & right sidewalls)
    for side in (-1.0, 1.0):
        # Armrest rail
        _add_box(bm_tub, (side * 0.495, -0.02, -0.04), (0.075, 0.72, 0.045))
        # Map pocket outer flange & lip
        _add_box(bm_tub, (side * 0.485, 0.14, -0.19), (0.042, 0.36, 0.14))
        _add_box(bm_tub, (side * 0.465, 0.14, -0.125), (0.015, 0.34, 0.018))

    # Center console tunnel (running from firewall between seats)
    _add_box(bm_tub, (0.0, 0.06, -0.23), (0.165, 1.38, 0.21))
    # Sloped upper quadrant housing around throttle & trim wheel
    _add_box(bm_tub, (0.0, 0.32, -0.135), (0.155, 0.42, 0.065), rot_x_deg=-10.0)
    objs.append(finalize_bm(bm_tub, "Cockpit_Tub_Armrests", col, mats["cockpit_charcoal"], smooth=True, sharp_angle_deg=35.0, uv_scale=4.0))

    # 2. Center Console Hardware: Flap Selector, Knurled Trim Wheel, Fuel Selector, Circuit Breaker Strip
    bm_hw = bmesh.new()
    # Knurled pitch trim wheel protruding through console slot
    ty = 0.14
    tz = -0.14
    tw_rings = [
        [(-0.014, ty + 0.062 * math.cos(2 * math.pi * i / 24), tz + 0.062 * math.sin(2 * math.pi * i / 24)) for i in range(24)],
        [( 0.014, ty + 0.062 * math.cos(2 * math.pi * i / 24), tz + 0.062 * math.sin(2 * math.pi * i / 24)) for i in range(24)],
    ]
    loft_rings(bm_hw, tw_rings, closed_ring=True, cap_start=True, cap_end=True)
    # Flap selector switch paddle (right side of console quadrant)
    _add_box(bm_hw, (0.045, 0.44, -0.095), (0.022, 0.042, 0.014))
    build_bishop_pipe(bm_hw, [(0.045, 0.44, -0.095), (0.045, 0.44, -0.062)], radii=0.005, segments=8)
    _add_box(bm_hw, (0.045, 0.44, -0.056), (0.028, 0.012, 0.014))

    # Circuit breaker strip (2 rows of 9 push-pull mini breakers on right lower subpanel)
    for row in range(2):
        for col_i in range(9):
            bx = 0.09 + col_i * 0.036
            bz = -0.095 - row * 0.032
            build_bishop_pipe(bm_hw, [(bx, P["panel_y"] - 0.01, bz), (bx, P["panel_y"] - 0.032, bz)], radii=0.006, segments=8)
    objs.append(finalize_bm(bm_hw, "Cockpit_Console_Hardware", col, mats["dark_metal"], smooth=True, sharp_angle_deg=38.0))

    # Red fuel selector valve on aft console
    bm_fuelv = bmesh.new()
    build_bishop_pipe(bm_fuelv, [(0.0, -0.08, -0.125), (0.0, -0.08, -0.095)], radii=0.014, segments=12)
    _add_box(bm_fuelv, (0.0, -0.065, -0.092), (0.012, 0.052, 0.012))
    objs.append(finalize_bm(bm_fuelv, "Cockpit_Fuel_Selector", col, mats["safety_red"], smooth=True, sharp_angle_deg=40.0))

    # 3. Movable throttle_lever (FADEC single power lever on center console, pivots around X)
    bm_thr = bmesh.new()
    tx, ty0, tz0 = P["throttle_x"], P["throttle_y"], P["throttle_z_base"]
    build_bishop_pipe(bm_thr, [(tx, ty0, tz0), (tx, ty0 + 0.02, tz0 + 0.145)], radii=0.0075, segments=12)
    # T-bar ergonomic throttle grip handle
    build_bishop_pipe(bm_thr, [(tx - 0.036, ty0 + 0.02, tz0 + 0.148), (tx + 0.036, ty0 + 0.02, tz0 + 0.148)], radii=0.014, segments=14)
    obj_thr = finalize_bm(bm_thr, "throttle_lever", col, mats["dark_metal"], smooth=True, sharp_angle_deg=45.0)
    piv_thr = rebase_object_to_frame(obj_thr, (tx, ty0, tz0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name="pivot_throttle_lever")
    objs.extend([piv_thr, obj_thr])

    return objs


def _build_ergonomic_seats_and_harnesses(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """Dual sculpted ergonomic bucket seats with side bolsters + 4-point dark fabric harnesses & metallic buckles."""
    objs = []
    bm_seats = bmesh.new()
    bm_harn = bmesh.new()
    bm_buck = bmesh.new()

    for side in (-1.0, 1.0):
        sx = side * P["seat_x"]
        sy = P["seat_y"]
        sz = P["seat_z"]

        # Seat pan + reclined backrest lofted with ergonomic side bolsters
        profile_pts = [
            # (dy_from_seat, dz_from_seat, width, bolster_lift)
            ( 0.25,  0.035, 0.41, 0.032),   # Front thigh bolster
            ( 0.08,  0.000, 0.42, 0.042),   # Mid cushion
            (-0.12,  0.015, 0.42, 0.052),   # Hip pocket
            (-0.22,  0.160, 0.41, 0.060),   # Lower lumbar
            (-0.30,  0.340, 0.39, 0.055),   # Upper thoracic
            (-0.36,  0.500, 0.34, 0.030),   # Shoulder taper
            (-0.39,  0.610, 0.23, 0.012),   # Integrated headrest
            (-0.40,  0.655, 0.18, 0.005),   # Headrest crown
        ]
        rings = []
        n_w = 14
        for dy, dz, w, bol in profile_pts:
            ring = []
            # Front cushioned face (curved concave bucket) + rear composite shell
            for i in range(n_w):
                ang = 2.0 * math.pi * i / n_w
                ca, sa = math.cos(ang), math.sin(ang)
                px = sx + 0.5 * w * ca
                if sa >= 0.0:
                    # Front cushion: concave middle + raised side bolsters
                    bolster = bol * (ca * ca)
                    py = sy + dy + 0.032 + bolster
                    pz = sz + dz + 0.025 * (1.0 - abs(ca)) + 0.025 * bolster
                else:
                    # Sculpted rear composite bucket back
                    py = sy + dy - 0.035 * abs(sa)
                    pz = sz + dz - 0.028 * abs(sa)
                ring.append((px, py, pz))
            rings.append(ring)
        loft_rings(bm_seats, rings, closed_ring=True, cap_start=True, cap_end=True)

        # 4-point dark fabric harness (dual shoulder straps + dual lap belts)
        for sh_side in (-1.0, 1.0):
            strap_path = [
                (sx + sh_side * 0.095, sy - 0.35, sz + 0.51),
                (sx + sh_side * 0.095, sy - 0.26, sz + 0.36),
                (sx + sh_side * 0.080, sy - 0.16, sz + 0.20),
                (sx + sh_side * 0.035, sy - 0.05, sz + 0.075),
            ]
            # Flat ribbon strap
            s_rings = []
            for sp in strap_path:
                s_rings.append([
                    (sp[0] - 0.020, sp[1] + 0.005, sp[2] + 0.004),
                    (sp[0] + 0.020, sp[1] + 0.005, sp[2] + 0.004),
                    (sp[0] + 0.020, sp[1] - 0.004, sp[2] - 0.004),
                    (sp[0] - 0.020, sp[1] - 0.004, sp[2] - 0.004),
                ])
            loft_rings(bm_harn, s_rings, closed_ring=True, cap_start=True, cap_end=True)

            # Lap strap
            lap_path = [
                (sx + sh_side * 0.185, sy - 0.06, sz + 0.03),
                (sx + sh_side * 0.095, sy - 0.02, sz + 0.068),
                (sx + sh_side * 0.025, sy - 0.03, sz + 0.072),
            ]
            l_rings = []
            for lp in lap_path:
                l_rings.append([
                    (lp[0], lp[1] + 0.018, lp[2] + 0.004),
                    (lp[0], lp[1] - 0.018, lp[2] + 0.004),
                    (lp[0], lp[1] - 0.018, lp[2] - 0.004),
                    (lp[0], lp[1] + 0.018, lp[2] - 0.004),
                ])
            loft_rings(bm_harn, l_rings, closed_ring=True, cap_start=True, cap_end=True)

        # Metallic 4-point rotary quick-release buckle
        build_bishop_pipe(bm_buck, [(sx, sy - 0.035, sz + 0.072), (sx, sy - 0.018, sz + 0.072)], radii=0.024, segments=14)

    objs.append(finalize_bm(bm_seats, "Cockpit_Bucket_Seats", col, mats["cockpit_charcoal"], smooth=True, sharp_angle_deg=45.0, uv_scale=4.0))
    objs.append(finalize_bm(bm_harn, "Cockpit_Harnesses_4Pt", col, mats["harness"], smooth=True, sharp_angle_deg=45.0))
    objs.append(finalize_bm(bm_buck, "Cockpit_Harness_Buckles", col, mats["stainless"], smooth=True, sharp_angle_deg=40.0))
    return objs


def _build_g1000_panel_and_glareshield(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    Ultra-matte curved glare shield + dual recessed G1000 PFD/MFD bezel frames with physical
    softkey strips, rotary knobs, backup instruments, and clean UV-mapped display quads
    (`screen_pfd_glass`, `screen_mfd_glass`) ready for live Three.js CanvasTexture projection.
    """
    objs = []
    py = P["panel_y"]
    gz = P["glare_z"]

    # 1. Dark Matte Glare Shield (curved hood overhanging instrument panel)
    bm_gs = bmesh.new()
    gs_rings = []
    for y_off, z_off in [(0.16, 0.012), (0.04, 0.016), (-0.08, 0.006), (-0.12, -0.014)]:
        hw = fuselage_half_width_at(py + y_off) - 0.045
        ring = []
        for i in range(18):
            t = -1.0 + 2.0 * i / 17.0
            px = t * hw
            # Subtle crown arch across top of glare shield
            pz = gz + z_off - 0.028 * (t * t)
            ring.append((px, py + y_off, pz))
        # Close thickness underside
        for i in range(17, -1, -1):
            t = -1.0 + 2.0 * i / 17.0
            px = t * hw
            pz = gz + z_off - 0.028 * (t * t) - 0.022
            ring.append((px, py + y_off, pz))
        gs_rings.append(ring)
    loft_rings(bm_gs, gs_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_gs, "Cockpit_Glare_Shield", col, mats["glare_shield"], smooth=True, sharp_angle_deg=40.0))

    # 2. Main Instrument Panel Faceplate
    bm_pan = bmesh.new()
    _add_box(bm_pan, (0.0, py + 0.018, 0.045), (0.98, 0.032, 0.295))
    objs.append(finalize_bm(bm_pan, "Cockpit_Instrument_Panel", col, mats["cockpit_charcoal"], smooth=False, sharp_angle_deg=35.0, uv_scale=4.0))

    # 3. Dual Recessed G1000 Display Bezel Frames (PFD left -X, MFD right +X) + Physical Knobs & Softkeys
    bm_bez = bmesh.new()
    bm_knobs = bmesh.new()
    scr_w, scr_h = 0.235, 0.165
    bez_t = 0.022

    for cx, scr_name, scr_mat in ((-0.255, "screen_pfd_glass", mats["g1000_pfd"]), (0.255, "screen_mfd_glass", mats["g1000_mfd"])):
        cz = 0.072
        # 4-sided raised bezel frame creating authentic 14 mm screen recess
        _add_box(bm_bez, (cx, py - 0.008, cz + 0.5 * scr_h + 0.5 * bez_t), (scr_w + 2 * bez_t, 0.022, bez_t))
        _add_box(bm_bez, (cx, py - 0.008, cz - 0.5 * scr_h - 0.5 * bez_t), (scr_w + 2 * bez_t, 0.022, bez_t))
        _add_box(bm_bez, (cx - 0.5 * scr_w - 0.5 * bez_t, py - 0.008, cz), (bez_t, 0.022, scr_h))
        _add_box(bm_bez, (cx + 0.5 * scr_w + 0.5 * bez_t, py - 0.008, cz), (bez_t, 0.022, scr_h))

        # 12 physical bottom softkeys
        for k in range(12):
            kx = cx - 0.46 * scr_w + (0.92 * scr_w) * k / 11.0
            _add_box(bm_knobs, (kx, py - 0.021, cz - 0.5 * scr_h - 0.5 * bez_t), (0.011, 0.008, 0.007))
        # Dual rotary encoders on left/right bezel edges (NAV/COM/HDG/ALT/FMS)
        for kx_side in (-1.0, 1.0):
            for kz_off in (0.055, 0.005, -0.050):
                bx = cx + kx_side * (0.5 * scr_w + 0.5 * bez_t)
                build_bishop_pipe(bm_knobs, [(bx, py - 0.016, cz + kz_off), (bx, py - 0.036, cz + kz_off)], radii=[0.0085, 0.0072], segments=12)

        # Clean UV-mapped Display Quad (facing -Y toward VR pilot eye, UV [0,1]x[0,1])
        bm_scr = bmesh.new()
        uv_layer = bm_scr.loops.layers.uv.verify()
        sy_scr = py - 0.001
        v0 = bm_scr.verts.new((cx - 0.5 * scr_w, sy_scr, cz - 0.5 * scr_h))
        v1 = bm_scr.verts.new((cx + 0.5 * scr_w, sy_scr, cz - 0.5 * scr_h))
        v2 = bm_scr.verts.new((cx + 0.5 * scr_w, sy_scr, cz + 0.5 * scr_h))
        v3 = bm_scr.verts.new((cx - 0.5 * scr_w, sy_scr, cz + 0.5 * scr_h))
        # Wind counter-clockwise as seen from -Y (pilot eye) -> normal points strictly -Y
        f = bm_scr.faces.new((v0, v1, v2, v3))
        f.loops[0][uv_layer].uv = (0.0, 0.0)
        f.loops[1][uv_layer].uv = (1.0, 0.0)
        f.loops[2][uv_layer].uv = (1.0, 1.0)
        f.loops[3][uv_layer].uv = (0.0, 1.0)
        objs.append(finalize_bm(bm_scr, scr_name, col, scr_mat, smooth=False, sharp_angle_deg=None, recalc_normals=False, uv_scale=None))

    # Center audio panel + 3 round standby backup gauges between PFD and MFD
    _add_box(bm_bez, (0.0, py - 0.008, 0.072), (0.095, 0.018, 0.205))
    for gz_b in (0.135, 0.072, 0.009):
        build_bishop_pipe(bm_knobs, [(0.0, py - 0.010, gz_b), (0.0, py - 0.022, gz_b)], radii=0.024, segments=16, hollow_inner_ratio=0.80)

    objs.append(finalize_bm(bm_bez, "Cockpit_G1000_Bezels", col, mats["dark_metal"], smooth=False, sharp_angle_deg=35.0))
    objs.append(finalize_bm(bm_knobs, "Cockpit_G1000_Knobs_Softkeys", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=40.0))
    return objs


def _build_sticks_and_pedals(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """Curved dual control sticks (control_stick + control_stick_copilot) + dual rudder pedals in footwell."""
    objs = []

    # 1. Curved Dual Control Sticks
    for side, name, piv_name in ((-1.0, "control_stick", "pivot_control_stick"), (1.0, "control_stick_copilot", "pivot_control_stick_copilot")):
        sx = side * P["stick_x"]
        sy = P["stick_y"]
        sz = P["stick_z_base"]

        # S-curved composite/steel shaft + textured rubber grip
        bm_st = bmesh.new()
        shaft = [
            (sx, sy,        sz),
            (sx, sy - 0.02, sz + 0.11),
            (sx, sy - 0.08, sz + 0.24),
            (sx, sy - 0.11, sz + 0.34),
            (sx, sy - 0.10, sz + 0.43),
        ]
        build_bishop_pipe(bm_st, shaft, radii=[0.012, 0.011, 0.011, 0.017, 0.016], segments=14)
        # Ergonomic grip crown & thumb rest
        _add_box(bm_st, (sx, sy - 0.10, sz + 0.44), (0.036, 0.038, 0.028))
        obj_st = finalize_bm(bm_st, name, col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0, uv_scale=8.0)
        piv = rebase_object_to_frame(obj_st, (sx, sy, sz), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name=piv_name)

        # Red PTT & trim hat switch on top of grip (child of stick)
        bm_ptt = bmesh.new()
        build_bishop_pipe(bm_ptt, [(sx, sy - 0.10, sz + 0.452), (sx, sy - 0.10, sz + 0.466)], radii=0.007, segments=10)
        obj_ptt = finalize_bm(bm_ptt, f"{name}_TrimHat", col, mats["safety_red"], smooth=True, sharp_angle_deg=45.0)
        rebase_object_to_frame(obj_ptt, (sx, sy, sz))
        obj_ptt.parent = obj_st
        obj_ptt.location = (0.0, 0.0, 0.0)

        # Pleated leather floor boot at gimbal base (fixed to floorpan)
        bm_boot = bmesh.new()
        b_rings = [
            [(sx + 0.048 * math.cos(2 * math.pi * i / 14), sy + 0.048 * math.sin(2 * math.pi * i / 14), sz - 0.01) for i in range(14)],
            [(sx + 0.036 * math.cos(2 * math.pi * i / 14), sy + 0.036 * math.sin(2 * math.pi * i / 14), sz + 0.025) for i in range(14)],
            [(sx + 0.022 * math.cos(2 * math.pi * i / 14), sy + 0.022 * math.sin(2 * math.pi * i / 14), sz + 0.065) for i in range(14)],
        ]
        loft_rings(bm_boot, b_rings, closed_ring=True, cap_start=True, cap_end=True)
        objs.extend([piv, obj_st, obj_ptt, finalize_bm(bm_boot, f"{name}_FloorBoot", col, mats["cockpit_charcoal"], smooth=True, sharp_angle_deg=45.0)])

    # 2. Dual Rudder Pedals in Footwell
    bm_ped = bmesh.new()
    py_p = P["pedal_y"]
    pz_p = P["pedal_z"]
    for side in (-1.0, 1.0):
        base_x = side * P["seat_x"]
        for foot in (-0.105, 0.105):
            px = base_x + foot
            # Pedal stem & machined toe-brake plate
            build_bishop_pipe(bm_ped, [(px, py_p + 0.08, pz_p - 0.10), (px, py_p, pz_p + 0.05)], radii=0.008, segments=10)
            _add_box(bm_ped, (px, py_p - 0.008, pz_p + 0.045), (0.072, 0.014, 0.135), rot_x_deg=18.0)
        # Cross torque tube
        build_bishop_pipe(bm_ped, [(base_x - 0.12, py_p + 0.08, pz_p - 0.10), (base_x + 0.12, py_p + 0.08, pz_p - 0.10)], radii=0.010, segments=10)
    objs.append(finalize_bm(bm_ped, "Cockpit_Rudder_Pedals", col, mats["stainless"], smooth=True, sharp_angle_deg=38.0))
    return objs


def _build_bubble_canopy(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    Forward-hinged wrap-around frameless bubble canopy group:
    - pivot_canopy_front at forward windshield hinge (0, y_canopy_front, z_hinge)
    - canopy_front (composite perimeter arch frame)
    - canopy_rubber_seal (subtle dark rubber gasket perimeter seal)
    - canopy_grab_handles (tiny anodized grab handles + stainless latch)
    - canopy_glass (single-sheet transparent alpha-only acrylic shell, outward normals guaranteed)
    """
    objs = []
    y_f = P["y_canopy_front"]
    y_r = P["y_canopy_rear"]
    hinge_pt = (0.0, y_f, fuselage_z_top_at(y_f) + 0.04)

    y_stations = [y_f - (y_f - y_r) * k / 18.0 for k in range(19)]
    n_arc = 20

    # 1. Single-Sheet Frameless Bubble Canopy Glass (`canopy_glass`)
    bm_glass = bmesh.new()
    glass_rings = []
    for y in y_stations:
        hw = fuselage_half_width_at(y)
        zt = canopy_z_top_at(y)
        zs = fuselage_z_top_at(y)
        ring = []
        for i in range(n_arc + 1):
            # Arc from starboard sill (theta=0.06*pi) over crown (0.5*pi) to port sill (0.94*pi)
            th = math.pi * (0.04 + 0.92 * i / n_arc)
            ct = math.cos(th)
            st = math.sin(th)
            px = math.copysign(abs(ct) ** 0.92, ct) * (hw - 0.008)
            pz = zs + (zt - zs) * math.pow(max(0.0, st), 0.88)
            ring.append((px, y, pz))
        glass_rings.append(ring)
    loft_rings(bm_glass, glass_rings, closed_ring=False, cap_start=False, cap_end=False)
    orient_normals_away_from(bm_glass, (0.0, -0.15, -0.10))
    obj_glass = finalize_bm(bm_glass, "canopy_glass", col, mats["canopy_glass"], smooth=True, sharp_angle_deg=None, recalc_normals=False, uv_scale=1.0)

    # 2. Composite Perimeter Frame (`canopy_front` parent mesh of canopy assembly)
    bm_frame = bmesh.new()
    # Left & Right lower sill rails + aft structural arch bow
    for side in (-1.0, 1.0):
        rail_path = []
        for y in y_stations:
            hw = fuselage_half_width_at(y) - 0.010
            zs = fuselage_z_top_at(y) + 0.012
            rail_path.append((side * hw, y, zs))
        build_bishop_pipe(bm_frame, rail_path, radii=0.018, segments=12)
    # Forward & Aft perimeter arches
    for y_arch in (y_f - 0.015, y_r + 0.015):
        hw = fuselage_half_width_at(y_arch) - 0.010
        zt = canopy_z_top_at(y_arch)
        zs = fuselage_z_top_at(y_arch) + 0.010
        arch_pts = [
            (
                math.copysign(abs(math.cos(th)) ** 0.92, math.cos(th)) * hw,
                y_arch,
                zs + (zt - zs) * math.pow(max(0.0, math.sin(th)), 0.88),
            )
            for th in [math.pi * (0.04 + 0.92 * i / 16) for i in range(17)]
        ]
        build_bishop_pipe(bm_frame, arch_pts, radii=0.020, segments=12)

    obj_canopy = finalize_bm(bm_frame, "canopy_front", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0)
    piv_can = rebase_object_to_frame(obj_canopy, hinge_pt, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name="pivot_canopy_front")

    # Parent canopy_glass under canopy_front
    rebase_object_to_frame(obj_glass, hinge_pt)
    obj_glass.parent = obj_canopy
    obj_glass.location = (0.0, 0.0, 0.0)

    # 3. Subtle Rubber Perimeter Seal (child of canopy_front)
    bm_seal = bmesh.new()
    for side in (-1.0, 1.0):
        seal_path = [(side * (fuselage_half_width_at(y) - 0.002), y, fuselage_z_top_at(y) + 0.002) for y in y_stations]
        build_bishop_pipe(bm_seal, seal_path, radii=0.009, segments=10)
    obj_seal = finalize_bm(bm_seal, "Canopy_Rubber_Seal", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0)
    rebase_object_to_frame(obj_seal, hinge_pt)
    obj_seal.parent = obj_canopy
    obj_seal.location = (0.0, 0.0, 0.0)

    # 4. Tiny Exterior & Interior Grab Handles + Latch (child of canopy_front)
    bm_grab = bmesh.new()
    for side in (-1.0, 1.0):
        yg = -0.58
        hw = fuselage_half_width_at(yg)
        zg = fuselage_z_top_at(yg) + 0.055
        # Exterior low-profile U grab handle
        h_path = [
            (side * (hw - 0.015), yg + 0.045, zg),
            (side * (hw + 0.018), yg + 0.040, zg),
            (side * (hw + 0.018), yg - 0.040, zg),
            (side * (hw - 0.015), yg - 0.045, zg),
        ]
        build_bishop_pipe(bm_grab, h_path, radii=0.0055, segments=10)
        # Interior pull-down grab handle on aft sill
        hi_path = [
            (side * (hw - 0.035), yg + 0.045, zg + 0.04),
            (side * (hw - 0.068), yg + 0.040, zg + 0.04),
            (side * (hw - 0.068), yg - 0.040, zg + 0.04),
            (side * (hw - 0.035), yg - 0.045, zg + 0.04),
        ]
        build_bishop_pipe(bm_grab, hi_path, radii=0.005, segments=10)
    obj_grab = finalize_bm(bm_grab, "Canopy_Grab_Handles", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0)
    rebase_object_to_frame(obj_grab, hinge_pt)
    obj_grab.parent = obj_canopy
    obj_grab.location = (0.0, 0.0, 0.0)

    objs.extend([piv_can, obj_canopy, obj_glass, obj_seal, obj_grab])
    return objs


def build_cockpit_canopy(mats: dict) -> list[bpy.types.Object]:
    col = ensure_collection("04_Cockpit_Canopy")
    objs = _build_cockpit_tub_and_console(col, mats)
    objs.extend(_build_ergonomic_seats_and_harnesses(col, mats))
    objs.extend(_build_g1000_panel_and_glareshield(col, mats))
    objs.extend(_build_sticks_and_pedals(col, mats))
    objs.extend(_build_bubble_canopy(col, mats))
    return objs
