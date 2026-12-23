"""
mod01_fuselage_empennage.py (v3 True 4-Seat Diamond DA40 NG) -
- Exterior Fuselage_Monocoque with clean topological openings for:
  1. Forward bubble canopy bay (leaving a real structural composite B-pillar roll arch!)
  2. Left & right rear passenger teardrop side windows (intact dorsal composite spine)
  3. True recessed Austro AE300 lower-chin radiator intake mouth (NO glued bumps!)
  4. True recessed asymmetric upper-left turbo/intercooler scoop
- Side-profile orthographic UVs -> laser-straight cobalt/silver cheatlines with ZERO sill sawtooth!
- Flush stainless exhaust stub exiting a sculpted lower-cowl recess (NO dangling black drum)
- Seamless Karman wing-root fillets, tubular boarding stirrup steps, NACA vents,
  dorsal fin fillet, swept T-tail fin & horizontal stab, hinged rudder (full depth to tail cone)
  + sculpted ventral fin/skid + tie-down ring, hinged elevator, VHF & transponder blades.
"""
from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Vector

from blender_core import (
    build_bishop_pipe,
    ensure_collection,
    finalize_bm,
    loft_rings,
    rebase_object_to_frame,
)
from params import (
    PARAMS as P,
    airfoil_z_offsets,
    canopy_z_top_at,
    fuselage_half_width_at,
    fuselage_side_uv,
    fuselage_surface_point,
    fuselage_z_bot_at,
    fuselage_z_top_at,
    htail_planform_at,
    vtail_planform_at,
    wing_surface_point,
)


def _is_front_canopy_opening(y: float, z: float) -> bool:
    """True if quad center lies inside the forward bubble canopy cutout (in front of B-pillar)."""
    if not (P["y_bpillar_front"] < y < P["y_canopy_front"]):
        return False
    return z > fuselage_z_top_at(y) + 0.008


def _is_rear_window_opening(y: float, x: float, z: float) -> bool:
    """True if quad center lies inside the left or right rear passenger teardrop window cutout."""
    y0 = P["y_bpillar_rear"]
    y1 = P["y_rear_win_rear"]
    if not (y1 < y < y0):
        return False
    # Teardrop taper: window height tapers smoothly toward y1 while keeping composite roof crown intact
    t = (y0 - y) / (y0 - y1)  # 0 at B-pillar -> 1 at rear tip
    hw = fuselage_half_width_at(y)
    z_bot_win = fuselage_z_top_at(y) + 0.018 + 0.080 * (t ** 1.6)
    z_top_win = canopy_z_top_at(y) - 0.055 - 0.040 * (t ** 1.3)
    if z_top_win <= z_bot_win + 0.03:
        return False
    return (z_bot_win < z < z_top_win) and (abs(x) > hw * 0.34)


def _is_chin_intake_opening(y: float, theta: float) -> bool:
    """True for the wide sculpted Austro AE300 lower-chin radiator intake mouth on the nose cowl."""
    if not (1.960 < y < 2.165):
        return False
    # theta in [0, 2*pi): bottom centerline is 1.5*pi
    return (1.28 * math.pi) < theta < (1.72 * math.pi)


def _is_port_turbo_opening(y: float, theta: float) -> bool:
    """True for the asymmetric upper-left (port) turbo/intercooler scoop on the nose cowl."""
    if not (1.985 < y < 2.155):
        return False
    # Port cheek is near theta = pi; upper-left quadrant is [0.76*pi, 0.96*pi]
    return (0.76 * math.pi) < theta < (0.95 * math.pi)


def _extract_ordered_boundary_loop(
    coord_rings: list[list[tuple[float, float, float]]],
    r_start: int,
    r_end: int,
    i_start: int,
    i_end: int,
    n_seg: int,
) -> list[tuple[float, float, float]]:
    """
    Walk the exact topological perimeter of a rectangular quad cutout on the fuselage loft grid:
    r_start (front edge) -> i_end (side) -> r_end (rear edge) -> i_start (side).
    Guaranteed untangled, zero-gap 3D boundary loop matching Fuselage_Monocoque vertices 1:1!
    """
    loop: list[tuple[float, float, float]] = []
    for i in range(i_start, i_end + 1):
        loop.append(coord_rings[r_start][i % n_seg])
    for r in range(r_start + 1, r_end + 1):
        loop.append(coord_rings[r][i_end % n_seg])
    for i in range(i_end - 1, i_start - 1, -1):
        loop.append(coord_rings[r_end][i % n_seg])
    for r in range(r_end - 1, r_start, -1):
        loop.append(coord_rings[r][i_start % n_seg])
    return loop


def _extrude_cutout_throat(
    bm_duct: bmesh.types.BMesh,
    bm_core: bmesh.types.BMesh,
    ordered_loop: list[tuple[float, float, float]],
    depth_y: float,
    inward_dir: tuple[float, float, float] = (0.0, -1.0, 0.15),
    shrink: float = 0.78,
    n_fins: int = 4,
) -> None:
    """Loft an exact ordered topological intake loop smoothly inward into a deep carbon duct + metallic finned radiator core."""
    if len(ordered_loop) < 4:
        return
    center = sum((Vector(p) for p in ordered_loop), Vector((0.0, 0.0, 0.0))) / len(ordered_loop)
    idir = Vector(inward_dir).normalized()

    # Smooth carbon lip curling slightly proud (+3 mm) then sweeping cleanly inward along idir
    rings = []
    for dist, sc in ((-0.004, 1.01), (0.000, 1.00), (0.025, 0.94), (0.085, 0.86), (depth_y, shrink)):
        ring = []
        for p in ordered_loop:
            v = Vector(p)
            rel = v - center
            pt = center + rel * sc + idir * dist
            ring.append(tuple(pt))
        rings.append(ring)
    loft_rings(bm_duct, rings, closed_ring=True, cap_start=False, cap_end=False)

    # Recessed dark metallic heat-exchanger core + crisp horizontal louvre fins visible through the mouth
    back_ring = rings[-1]
    back_ring2 = [tuple(Vector(p) + idir * 0.024) for p in back_ring]
    loft_rings(bm_core, [back_ring, back_ring2], closed_ring=True, cap_start=True, cap_end=True)

    # Place horizontal radiator core slats cleanly recessed ~65 mm inside the mouth
    fin_ring = rings[3]
    xs = [p[0] for p in fin_ring]
    ys = [p[1] for p in fin_ring]
    zs = [p[2] for p in fin_ring]
    y_fin = sum(ys) / len(ys)
    x_min, x_max = min(xs), max(xs)
    z_min, z_max = min(zs), max(zs)
    for k in range(1, n_fins + 1):
        zf = z_min + (z_max - z_min) * k / (n_fins + 1)
        build_bishop_pipe(bm_core, [(x_min + 0.006, y_fin, zf), (x_max - 0.006, y_fin, zf)], radii=0.0024, segments=8)


def _build_fuselage_and_recessed_intakes(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """
    Build exterior Fuselage_Monocoque with clean topological openings (front canopy, rear teardrop windows,
    chin radiator mouth, port turbo scoop), composite edge-thickness return flanges, and orthographic side UVs!
    """
    bm = bmesh.new()
    bm_duct = bmesh.new()
    bm_core = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    # Stations aligned precisely to cowl intakes, canopy sill, B-pillar, rear windows, and tail boom
    y_stations = [
        2.205, 2.185, 2.165, 2.130, 2.085, 2.035, 1.985, 1.960, 1.900, 1.820,
        1.720, 1.600, 1.460, 1.320, 1.180, 1.060, 1.000, 0.960, 0.900, 0.800,
        0.680, 0.560, 0.420, 0.260, 0.100, -0.060, -0.220, -0.380, -0.520,
        -0.600, -0.680, -0.820, -0.980, -1.140, -1.300, -1.420, -1.520, -1.620,
        -1.800, -2.050, -2.350, -2.680, -3.020, -3.380, -3.740, -4.080, -4.400,
        -4.700, -4.950, -5.140,
    ]
    n_seg = 64

    vert_rings: list[list[bmesh.types.BMVert]] = []
    coord_rings: list[list[tuple[float, float, float]]] = []
    for y in y_stations:
        c_ring = [fuselage_surface_point(y, 2.0 * math.pi * i / n_seg, use_canopy_oml=True) for i in range(n_seg)]
        coord_rings.append(c_ring)
        vert_rings.append([bm.verts.new(p) for p in c_ring])

    chin_rs, chin_is = [], []
    turbo_rs, turbo_is = [], []
    cabin_rim_edges: list[tuple[bmesh.types.BMVert, bmesh.types.BMVert]] = []

    for r in range(len(y_stations) - 1):
        y_mid = 0.5 * (y_stations[r] + y_stations[r + 1])
        for i in range(n_seg):
            j = (i + 1) % n_seg
            th_mid = 2.0 * math.pi * (i + 0.5) / n_seg
            p00, p01 = coord_rings[r][i], coord_rings[r][j]
            p10, p11 = coord_rings[r + 1][i], coord_rings[r + 1][j]
            xc = 0.25 * (p00[0] + p01[0] + p10[0] + p11[0])
            zc = 0.25 * (p00[2] + p01[2] + p10[2] + p11[2])

            if _is_front_canopy_opening(y_mid, zc) or _is_rear_window_opening(y_mid, xc, zc):
                continue
            if _is_chin_intake_opening(y_mid, th_mid):
                chin_rs.append(r)
                chin_is.append(i)
                continue
            if _is_port_turbo_opening(y_mid, th_mid):
                turbo_rs.append(r)
                turbo_is.append(i)
                continue

            quad = (vert_rings[r][i], vert_rings[r][j], vert_rings[r + 1][j], vert_rings[r + 1][i])
            try:
                f = bm.faces.new(quad)
                for loop in f.loops:
                    co = loop.vert.co
                    loop[uv_layer].uv = fuselage_side_uv(co.y, co.z)
            except ValueError:
                pass

    # Cap nose cowl front ring (behind spinner) & tail cone end cleanly
    vc_nose = bm.verts.new((0.0, y_stations[0], P["z_thrust"]))
    for i in range(n_seg):
        j = (i + 1) % n_seg
        try:
            f = bm.faces.new((vc_nose, vert_rings[0][j], vert_rings[0][i]))
            for loop in f.loops:
                loop[uv_layer].uv = fuselage_side_uv(loop.vert.co.y, loop.vert.co.z)
        except ValueError:
            pass
    vc_tail = bm.verts.new((0.0, y_stations[-1], 0.055))
    for i in range(n_seg):
        j = (i + 1) % n_seg
        try:
            f = bm.faces.new((vc_tail, vert_rings[-1][i], vert_rings[-1][j]))
            for loop in f.loops:
                loop[uv_layer].uv = fuselage_side_uv(loop.vert.co.y, loop.vert.co.z)
        except ValueError:
            pass

    # Collect exact cabin cutout rim edges for 16 mm composite wall return flange
    bm.edges.ensure_lookup_table()
    for e in bm.edges:
        if len(e.link_faces) == 1:
            mid = 0.5 * (e.verts[0].co + e.verts[1].co)
            if -1.58 < mid.y < 1.00:
                cabin_rim_edges.append((e.verts[0], e.verts[1]))

    # Add 16 mm composite wall thickness return flange along all canopy & rear window cutout rims
    # so zero paper-thin edges exist in VR close-ups!
    rim_map: dict[bmesh.types.BMVert, bmesh.types.BMVert] = {}
    for v0, v1 in cabin_rim_edges:
        for v in (v0, v1):
            if v not in rim_map:
                # Offset inward toward cabin centerline (0, y, -0.05) by 16 mm
                inward = (Vector((0.0, v.co.y, -0.05)) - v.co).normalized() * 0.016
                rim_map[v] = bm.verts.new(v.co + inward)
        try:
            f = bm.faces.new((v0, v1, rim_map[v1], rim_map[v0]))
            for loop in f.loops:
                loop[uv_layer].uv = fuselage_side_uv(loop.vert.co.y, loop.vert.co.z)
        except ValueError:
            pass

    # Remove unused vertices from skipped openings
    unused = [v for v in bm.verts if len(v.link_faces) == 0]
    if unused:
        bmesh.ops.delete(bm, geom=unused, context="VERTS")

    # Extrude deep carbon intake throats + metallic finned cores using EXACT topological ordered grid loops!
    if chin_rs and chin_is:
        chin_loop = _extract_ordered_boundary_loop(coord_rings, min(chin_rs), max(chin_rs) + 1, min(chin_is), max(chin_is) + 1, n_seg)
        _extrude_cutout_throat(bm_duct, bm_core, chin_loop, depth_y=0.22, inward_dir=(0.0, -1.0, 0.22), shrink=0.76, n_fins=5)
    if turbo_rs and turbo_is:
        turbo_loop = _extract_ordered_boundary_loop(coord_rings, min(turbo_rs), max(turbo_rs) + 1, min(turbo_is), max(turbo_is) + 1, n_seg)
        _extrude_cutout_throat(bm_duct, bm_core, turbo_loop, depth_y=0.19, inward_dir=(0.24, -1.0, -0.05), shrink=0.75, n_fins=3)

    objs = [
        finalize_bm(bm, "Fuselage_Monocoque", col, mats["fuselage_livery"], smooth=True, sharp_angle_deg=44.0, uv_scale=None),
        finalize_bm(bm_duct, "Cowl_Intake_CarbonThroats", col, mats["carbon"], smooth=True, sharp_angle_deg=45.0, uv_scale=6.0),
        finalize_bm(bm_core, "Cowl_Intake_RadiatorCores", col, mats["intake_dark"], smooth=False, sharp_angle_deg=35.0),
    ]
    return objs


def _build_exhaust_stub(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """Sleek hollow brushed stainless exhaust pipe exiting cleanly from a flush recessed lower-cowl plate (no dangling drum!)."""
    ex, ey = P["exhaust_x"], P["exhaust_y"]
    zb = fuselage_z_bot_at(ey)

    # Flush curved thin stainless heat-shield scuff plate hugging lower cowling skin
    bm_pl = bmesh.new()
    pl_rings = [
        [(ex * 0.90 + 0.042 * math.cos(2 * math.pi * i / 20), ey - 0.02 + 0.068 * math.sin(2 * math.pi * i / 20), zb + 0.018) for i in range(20)],
        [(ex * 0.92 + 0.040 * math.cos(2 * math.pi * i / 20), ey - 0.02 + 0.065 * math.sin(2 * math.pi * i / 20), zb + 0.008) for i in range(20)],
    ]
    loft_rings(bm_pl, pl_rings, closed_ring=True, cap_start=True, cap_end=True)

    # Smooth thin-walled hollow brushed stainless exhaust pipe
    bm_pipe = bmesh.new()
    path = [
        (ex * 0.78, ey + 0.10, zb + 0.11),
        (ex * 0.90, ey + 0.02, zb + 0.02),
        (ex * 0.98, ey - 0.07, zb - 0.032),
        (ex * 1.03, ey - 0.17, zb - 0.052),
        (ex * 1.05, ey - 0.25, zb - 0.058),
    ]
    build_bishop_pipe(bm_pipe, path, radii=[0.023, 0.023, 0.022, 0.022, 0.0215], segments=24, hollow_inner_ratio=0.86)
    return [
        finalize_bm(bm_pl, "Exhaust_Scuff_Plate", col, mats["stainless"], smooth=True, sharp_angle_deg=42.0),
        finalize_bm(bm_pipe, "Exhaust_Stub_Stainless", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0, uv_scale=6.0),
    ]


def _build_wing_root_fillets(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """Zero-z-fighting Karman wing-root fillets blending constant-chord wing smoothly into teardrop fuselage."""
    objs = []
    n_u = 36
    stations = [
        (0.40, 0.095, 0.028, 0.105, 0.135),
        (0.47, 0.072, 0.022, 0.080, 0.110),
        (0.54, 0.048, 0.016, 0.052, 0.078),
        (0.61, 0.026, 0.011, 0.026, 0.045),
        (0.67, 0.011, 0.006, 0.009, 0.020),
        (0.710, 0.004, 0.004, 0.003, 0.006),
        (0.720, -0.004, -0.004, -0.002, -0.002),
    ]
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        bm = bmesh.new()
        rings = []
        for xs, ul, ld, le_e, te_e in stations:
            ring = []
            for i in range(n_u):
                ang = 2.0 * math.pi * i / n_u
                u = 0.5 * (1.0 - math.cos(ang))
                upper = ang <= math.pi
                px, py, pz = wing_surface_point(side * xs, u, upper=upper)
                env = math.sin(math.pi * u) ** 0.75
                pz += (ul * env + (0.003 if ul > 0 else -0.003)) if upper else -(ld * env + (0.003 if ld > 0 else -0.003))
                py += le_e * ((1.0 - u) ** 3) - te_e * (u ** 3)
                ring.append((px, py, pz))
            rings.append(ring)
        loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True, flip_winding=(side < 0.0))
        objs.append(finalize_bm(bm, f"Wing_Root_Fillet_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=46.0, uv_scale=1.5))
    return objs


def _build_empennage_and_controls(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """Swept DA40 NG vertical fin w/ curved dorsal strake, full-depth rudder, ventral fin/skid, T-tail stab & elevator."""
    objs = []

    # 1. Vertical Stabilizer Fixed Fin
    bm_fin = bmesh.new()
    z_vals = [P["vtail_root_z"] - 0.04, 0.04, 0.16, 0.30, 0.45, 0.60, 0.74, 0.865, P["vtail_tip_z"]]
    n_af = 32
    rings = []
    for z in z_vals:
        y_le, chord, tc = vtail_planform_at(z)
        u_max = (1.0 - P["rudder_chord_frac"] - 0.014) if (P["rudder_z_bot"] <= z <= P["rudder_z_top"]) else 1.0
        ring = []
        for i in range(n_af):
            ang = 2.0 * math.pi * i / n_af
            u = u_max * 0.5 * (1.0 - math.cos(ang))
            xu, _ = airfoil_z_offsets(u, tc, camber=0.0)
            sx = xu * chord * (1.0 if ang <= math.pi else -1.0)
            ring.append((sx, y_le - u * chord, z))
        rings.append(ring)
    loft_rings(bm_fin, rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_fin, "Vertical_Stabilizer", col, mats["pearl_white"], smooth=True, sharp_angle_deg=44.0, uv_scale=1.5))

    # Graceful Curved Dorsal Fin Strake fairing boom seamlessly into swept vertical fin
    bm_dors = bmesh.new()
    d_specs = [
        (-3.20, 0.016, 0.04, canopy_z_top_at(-3.20) - 0.025),
        (-3.55, 0.032, 0.08, canopy_z_top_at(-3.55) - 0.005),
        (-3.88, 0.044, 0.14, canopy_z_top_at(-3.88) + 0.035),
        (-4.16, 0.048, 0.18, 0.240),
    ]
    d_rings = [
        [(rx * math.cos(2 * math.pi * i / 18), yd + ry * math.sin(2 * math.pi * i / 18), zd) for i in range(18)]
        for yd, rx, ry, zd in d_specs
    ]
    loft_rings(bm_dors, d_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_dors, "Vertical_Fin_DorsalFillet", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # Sculpted Composite Ventral Fin + Tail-Skid Fairing under Aft Tail Boom (authentic DA40 NG feature!)
    bm_vent = bmesh.new()
    v_specs = [
        (-3.92, 0.012, 0.05, fuselage_z_bot_at(-3.92) + 0.015),
        (-4.22, 0.028, 0.12, fuselage_z_bot_at(-4.22) - 0.045),
        (-4.58, 0.028, 0.14, fuselage_z_bot_at(-4.58) - 0.072),
        (-4.92, 0.020, 0.12, fuselage_z_bot_at(-4.92) - 0.062),
        (-5.12, 0.008, 0.04, fuselage_z_bot_at(-5.12) - 0.015),
    ]
    v_rings = [
        [(rx * math.cos(2 * math.pi * i / 16), yv + ry * math.sin(2 * math.pi * i / 16), zv) for i in range(16)]
        for yv, rx, ry, zv in v_specs
    ]
    loft_rings(bm_vent, v_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_vent, "Empennage_VentralFin_Skid", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # Subtle Pearl-White T-Tail Junction Fairing (replaces weird blue cigar!)
    bm_bul = bmesh.new()
    bul_y = [-4.48, -4.58, -4.78, -5.04, -5.24, -5.36]
    bul_r = [0.008, 0.036, 0.052, 0.048, 0.032, 0.012]
    bul_rings = [
        [(br * math.cos(2 * math.pi * i / 22), by, P["htail_z"] + 0.008 + br * 0.72 * math.sin(2 * math.pi * i / 22)) for i in range(22)]
        for by, br in zip(bul_y, bul_r)
    ]
    loft_rings(bm_bul, bul_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_bul, "TTail_Junction_Fairing", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # 2. Full-Depth Rudder (`rudder` under `pivot_rudder`, Three.js rotation.y)
    bm_rud = bmesh.new()
    z_rud = [P["rudder_z_bot"], 0.12, 0.30, 0.50, 0.68, P["rudder_z_top"]]
    u_h = 1.0 - P["rudder_chord_frac"]
    r_rings = []
    for z in z_rud:
        y_le, chord, tc = vtail_planform_at(z)
        y_hinge = y_le - u_h * chord
        c_rud = chord * P["rudder_chord_frac"]
        t_h, _ = airfoil_z_offsets(u_h, tc, camber=0.0)
        half_t = t_h * chord
        ring = []
        for i in range(22):
            ang = 2.0 * math.pi * i / 22
            if ang <= math.pi * 0.5 or ang >= math.pi * 1.5:
                sx = half_t * math.sin(ang)
                py = y_hinge + half_t * 0.88 * math.cos(ang)
            else:
                frac = (ang - math.pi * 0.5) / math.pi
                s_side = 1.0 - 2.0 * frac
                dist_te = 1.0 - abs(s_side)
                py = y_hinge - dist_te * c_rud
                sx = s_side * half_t * (0.10 + 0.90 * (1.0 - dist_te))
            ring.append((sx, py, z))
        r_rings.append(ring)
    loft_rings(bm_rud, r_rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_rud = finalize_bm(bm_rud, "rudder", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5)

    yle_b, cb, _ = vtail_planform_at(P["rudder_z_bot"])
    yle_t, ct, _ = vtail_planform_at(P["rudder_z_top"])
    p_bot = Vector((0.0, yle_b - u_h * cb, P["rudder_z_bot"]))
    p_top = Vector((0.0, yle_t - u_h * ct, P["rudder_z_top"]))
    z_hinge = (p_top - p_bot).normalized()
    x_hinge = Vector((1.0, 0.0, 0.0))
    y_hinge_dir = z_hinge.cross(x_hinge).normalized()
    piv_rud = rebase_object_to_frame(obj_rud, tuple(0.5 * (p_bot + p_top)), tuple(x_hinge), tuple(y_hinge_dir), tuple(z_hinge), col=col, pivot_name="pivot_rudder")
    objs.extend([piv_rud, obj_rud])

    # 3. Horizontal T-Tail Stabilizer (clean constant-profile tips — no ugly notch!)
    bm_ht = bmesh.new()
    x_ht = [-P["htail_half_span"], -1.40, -1.05, -0.65, -0.25, 0.0, 0.25, 0.65, 1.05, 1.40, P["htail_half_span"]]
    u_eh = 1.0 - P["elevator_chord_frac"]
    ht_rings = []
    for x in x_ht:
        y_le, chord, tc = htail_planform_at(abs(x))
        u_max = (u_eh - 0.014) if abs(x) <= P["elevator_x_out"] else 1.0
        tip_taper = 0.28 if abs(x) >= P["htail_half_span"] - 0.005 else 1.0
        ring = []
        for i in range(28):
            ang = 2.0 * math.pi * i / 28
            u = u_max * 0.5 * (1.0 - math.cos(ang))
            zu, _ = airfoil_z_offsets(u, tc * tip_taper, camber=0.0)
            sz = zu * chord * (1.0 if ang <= math.pi else -1.0)
            ring.append((x, y_le - u * chord, P["htail_z"] + sz))
        ht_rings.append(ring)
    loft_rings(bm_ht, ht_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_ht, "Horizontal_Stabilizer_TTail", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5))

    # 4. Full-Span Elevator (`elevator` under `pivot_elevator`, Three.js rotation.x)
    bm_el = bmesh.new()
    x_el = [-P["elevator_x_out"], -1.10, -0.70, -0.30, 0.0, 0.30, 0.70, 1.10, P["elevator_x_out"]]
    y_el_hinge = P["htail_root_y_le"] - u_eh * P["htail_root_chord"]
    el_rings = []
    for x in x_el:
        y_le, chord, tc = htail_planform_at(abs(x))
        y_te = y_le - chord
        c_el = max(0.18, y_el_hinge - y_te)
        tu, _ = airfoil_z_offsets(u_eh, tc, camber=0.0)
        half_t = tu * chord
        ring = []
        for i in range(22):
            ang = 2.0 * math.pi * i / 22
            if ang <= math.pi * 0.5 or ang >= math.pi * 1.5:
                sz = half_t * math.sin(ang)
                py = y_el_hinge + half_t * 0.85 * math.cos(ang)
            else:
                frac = (ang - math.pi * 0.5) / math.pi
                s_side = 1.0 - 2.0 * frac
                dist_te = 1.0 - abs(s_side)
                py = y_el_hinge - dist_te * c_el
                sz = s_side * half_t * (0.08 + 0.92 * (1.0 - dist_te))
            ring.append((x, py, P["htail_z"] + sz))
        el_rings.append(ring)
    loft_rings(bm_el, el_rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_el = finalize_bm(bm_el, "elevator", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5)
    piv_el = rebase_object_to_frame(obj_el, (0.0, y_el_hinge, P["htail_z"]), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name="pivot_elevator")
    objs.extend([piv_el, obj_el])

    return objs


def _build_antennas_steps_and_hardware(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    """VHF spine blade, belly XPDR blade, tail rubber skid pad + tie-down ring, stainless boarding stirrup steps, NACA vents & cowl latches."""
    objs = []

    # 1. VHF Spine Blade Antenna w/ flush teardrop pad
    bm_vhf = bmesh.new()
    y0 = P["vhf_antenna_y"]
    z0 = canopy_z_top_at(y0) - 0.008
    vhf_rings = [
        [(0.017 * math.sin(2 * math.pi * i / 16), y0 + 0.052 * math.cos(2 * math.pi * i / 16), z0) for i in range(16)],
        [(0.014 * math.sin(2 * math.pi * i / 16), y0 + 0.044 * math.cos(2 * math.pi * i / 16), z0 + 0.013) for i in range(16)],
        [(0.006 * math.sin(2 * math.pi * i / 16), y0 - 0.014 + 0.034 * math.cos(2 * math.pi * i / 16), z0 + 0.030) for i in range(16)],
        [(0.004 * math.sin(2 * math.pi * i / 16), y0 - 0.130 + 0.017 * math.cos(2 * math.pi * i / 16), z0 + 0.265) for i in range(16)],
    ]
    loft_rings(bm_vhf, vhf_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_vhf, "Antenna_VHF_Spine", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # 2. Belly Transponder Blade Antenna
    bm_xp = bmesh.new()
    yx = P["xpdr_antenna_y"]
    zx = fuselage_z_bot_at(yx) + 0.006
    xp_rings = [
        [(0.011 * math.sin(2 * math.pi * i / 14), yx + 0.032 * math.cos(2 * math.pi * i / 14), zx) for i in range(14)],
        [(0.005 * math.sin(2 * math.pi * i / 14), yx - 0.008 + 0.024 * math.cos(2 * math.pi * i / 14), zx - 0.014) for i in range(14)],
        [(0.003 * math.sin(2 * math.pi * i / 14), yx - 0.036 + 0.012 * math.cos(2 * math.pi * i / 14), zx - 0.092) for i in range(14)],
    ]
    loft_rings(bm_xp, xp_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_xp, "Antenna_Transponder_Belly", col, mats["dark_metal"], smooth=True, sharp_angle_deg=45.0))

    # 3. Rubber Bumper Pad on Ventral Fin + Stainless Tie-Down Eye Ring
    bm_skid = bmesh.new()
    ys = P["tail_skid_y"]
    zs = fuselage_z_bot_at(ys) - 0.068
    build_bishop_pipe(bm_skid, [(0.0, ys + 0.16, zs + 0.020), (0.0, ys, zs - 0.006), (0.0, ys - 0.18, zs + 0.002)], radii=[0.011, 0.014, 0.011], segments=14)
    objs.append(finalize_bm(bm_skid, "Tail_Skid_Bumper", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0))

    bm_tie = bmesh.new()
    yt = ys - 0.34
    zt = fuselage_z_bot_at(yt) - 0.070
    ring_path = [(0.0, yt + 0.022 * math.cos(2 * math.pi * i / 20), zt + 0.022 * math.sin(2 * math.pi * i / 20)) for i in range(21)]
    build_bishop_pipe(bm_tie, ring_path, radii=0.005, segments=10, cap_start=False, cap_end=False)
    objs.append(finalize_bm(bm_tie, "Tail_TieDown_Ring", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 4. Tubular Stainless Boarding Stirrup Steps (L & R aft of wing trailing edge)
    bm_step = bmesh.new()
    y_st = -1.12
    zb_st = fuselage_z_bot_at(y_st)
    hw_st = fuselage_half_width_at(y_st)
    for side in (-1.0, 1.0):
        step_path = [
            (side * (hw_st * 0.65), y_st + 0.07, zb_st + 0.03),
            (side * (hw_st * 0.88), y_st + 0.06, zb_st - 0.20),
            (side * (hw_st * 0.88), y_st - 0.07, zb_st - 0.20),
            (side * (hw_st * 0.65), y_st - 0.08, zb_st + 0.03),
        ]
        build_bishop_pipe(bm_step, step_path, radii=0.0095, segments=12)
    objs.append(finalize_bm(bm_step, "Boarding_Stirrup_Steps", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 5. Flush Stainless Cowling Camloc Fasteners along upper/lower cowl split
    bm_cam = bmesh.new()
    for side in (-1.0, 1.0):
        for yc in (1.94, 1.72, 1.48, 1.24, 1.08):
            ang = 0.04 if side > 0 else math.pi - 0.04
            px, py, pz = fuselage_surface_point(yc, ang, use_canopy_oml=True)
            build_bishop_pipe(bm_cam, [(px - side * 0.004, py, pz), (px + side * 0.002, py, pz)], radii=0.0052, segments=12)
    objs.append(finalize_bm(bm_cam, "Cowl_Fastener_Latches", col, mats["stainless"], smooth=True, sharp_angle_deg=42.0))

    return objs


def build_fuselage_empennage(mats: dict) -> list[bpy.types.Object]:
    col = ensure_collection("01_Fuselage_Empennage")
    objs = _build_fuselage_and_recessed_intakes(col, mats)
    objs.extend(_build_exhaust_stub(col, mats))
    objs.extend(_build_wing_root_fillets(col, mats))
    objs.extend(_build_empennage_and_controls(col, mats))
    objs.extend(_build_antennas_steps_and_hardware(col, mats))
    return objs
