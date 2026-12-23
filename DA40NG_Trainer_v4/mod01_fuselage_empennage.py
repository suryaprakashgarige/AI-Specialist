"""
mod01_fuselage_empennage.py (v4 Production Photoreal DA40 NG) -
- Boundary-conformal 64-vertex fuselage loft: circumferential bands track exact front canopy sill
  and rear teardrop window contours 1:1 -> ZERO stair-stepped rear windows & ZERO windshield corner sawteeth!
- 3 True topological recessed Austro AE300 nose cowl intakes (strictly forward of nose gear strut):
  1. Wide lower-chin radiator intake mouth (5 horizontal fins)
  2. Asymmetric wider starboard cheek cooling intake (4 fins)
  3. Asymmetric narrower port turbo/intercooler scoop (3 fins)
- Side-profile orthographic UVs for laser-straight cobalt/silver cheatlines
- Karman wing-root fillets strictly outboard of Cockpit_Interior_Liner (ZERO white intrusion inside VR!)
- Tail cone terminates inside vertical fin spar (ZERO exposed tube cap behind rudder)
- Clean dorsal strake, seamless ventral fin/skid, T-tail fairing strictly ahead of elevator hinge,
  and compact aft-raked stainless boarding stirrup steps w/ grip pads.
"""
from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Vector

from blender_core import (
    add_beveled_box,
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
    fuselage_inner_half_width_at,
    fuselage_side_uv,
    fuselage_surface_point,
    fuselage_theta_for_z,
    fuselage_z_bot_at,
    fuselage_z_top_at,
    htail_planform_at,
    rear_window_z_bounds,
    vtail_planform_at,
    wing_surface_point,
)


def fuselage_band_thetas(y: float) -> list[float]:
    """
    Shared 64-vertex boundary-conformal circumferential angle layout used by BOTH
    Fuselage_Monocoque AND Cockpit_Interior_Liner so every opening matches 1:1 with zero stair-steps:
      - Band A (i=0..9,   10 segs): Starboard window/canopy side [th_sill_R -> th_top_R]
      - Band B (i=10..19, 10 segs): Roof crown                   [th_top_R  -> th_top_L]
      - Band C (i=20..29, 10 segs): Port window/canopy side      [th_top_L  -> th_sill_L]
      - Band D (i=30..63, 34 segs): Lower flank -> Belly (i=47) -> Starboard lower [th_sill_L -> 2*pi+th_sill_R]
    """
    yf = P["y_canopy_front"]
    ybf = P["y_bpillar_front"]
    ybr = P["y_bpillar_rear"]
    yrr = P["y_rear_win_rear"]

    # Determine smooth target (th_sill_R, th_top_R) at station y
    if ybf <= y <= yf:
        # Front bubble canopy sill exact angle
        th_sill_r = fuselage_theta_for_z(y, fuselage_z_top_at(y))
        th_top_r = 0.36 * math.pi
    elif yrr <= y <= ybr:
        # Rear passenger teardrop window exact bottom & top boundary angles!
        zb_w, zt_w = rear_window_z_bounds(y)
        th_sill_r = fuselage_theta_for_z(y, zb_w)
        th_top_r = fuselage_theta_for_z(y, zt_w)
        if th_top_r < th_sill_r + 0.04:
            th_top_r = th_sill_r + 0.04
    elif ybr < y < ybf:
        # Smooth transition across 160 mm B-pillar roll arch
        t = (ybf - y) / (ybf - ybr)
        t_s = t * t * (3.0 - 2.0 * t)
        th_s0 = fuselage_theta_for_z(ybf, fuselage_z_top_at(ybf))
        zb1, zt1 = rear_window_z_bounds(ybr)
        th_s1 = fuselage_theta_for_z(ybr, zb1)
        th_t1 = fuselage_theta_for_z(ybr, zt1)
        th_sill_r = th_s0 + (th_s1 - th_s0) * t_s
        th_top_r = 0.36 * math.pi + (th_t1 - 0.36 * math.pi) * t_s
    elif y > yf:
        # Smoothly relax forward onto nose cowl (keep Band A aligned to nose cheek intake height!)
        t = min(1.0, (y - yf) / 0.25)
        t_s = t * t * (3.0 - 2.0 * t)
        th0 = fuselage_theta_for_z(yf, fuselage_z_top_at(yf))
        th_sill_r = th0 * (1.0 - t_s) + (-0.06 * math.pi) * t_s
        th_top_r = (0.36 * math.pi) * (1.0 - t_s) + (0.28 * math.pi) * t_s
    else:
        # Smoothly relax aft along tail boom
        t = min(1.0, (yrr - y) / 0.35)
        t_s = t * t * (3.0 - 2.0 * t)
        zb1, zt1 = rear_window_z_bounds(yrr)
        th_s0 = fuselage_theta_for_z(yrr, zb1)
        th_t0 = fuselage_theta_for_z(yrr, zt1)
        th_sill_r = th_s0 * (1.0 - t_s) + (0.04 * math.pi) * t_s
        th_top_r = th_t0 * (1.0 - t_s) + (0.36 * math.pi) * t_s

    th_top_l = math.pi - th_top_r
    th_sill_l = math.pi - th_sill_r

    thetas: list[float] = []
    # Band A: 10 segs (i=0..9)
    for k in range(10):
        thetas.append(th_sill_r + (th_top_r - th_sill_r) * k / 10.0)
    # Band B: 10 segs (i=10..19)
    for k in range(10):
        thetas.append(th_top_r + (th_top_l - th_top_r) * k / 10.0)
    # Band C: 10 segs (i=20..29)
    for k in range(10):
        thetas.append(th_top_l + (th_sill_l - th_top_l) * k / 10.0)
    # Band D: 34 segs (i=30..63), midpoint i=47 sits strictly at 1.5*pi (belly keel)
    th_end = 2.0 * math.pi + th_sill_r
    for k in range(34):
        thetas.append(th_sill_l + (th_end - th_sill_l) * k / 34.0)
    return thetas


def _extract_ordered_boundary_loop(
    coord_rings: list[list[tuple[float, float, float]]],
    r_start: int,
    r_end: int,
    i_start: int,
    i_end: int,
    n_seg: int,
) -> list[tuple[float, float, float]]:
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
    inward_dir: tuple[float, float, float],
    shrink: float = 0.76,
    n_fins: int = 4,
) -> None:
    if len(ordered_loop) < 4:
        return
    center = sum((Vector(p) for p in ordered_loop), Vector((0.0, 0.0, 0.0))) / len(ordered_loop)
    idir = Vector(inward_dir).normalized()

    rings = []
    for dist, sc in ((-0.003, 1.01), (0.000, 1.00), (0.024, 0.94), (0.080, 0.85), (depth_y, shrink)):
        rings.append([tuple(center + (Vector(p) - center) * sc + idir * dist) for p in ordered_loop])
    loft_rings(bm_duct, rings, closed_ring=True, cap_start=False, cap_end=False)

    back_ring = rings[-1]
    back_ring2 = [tuple(Vector(p) + idir * 0.024) for p in back_ring]
    loft_rings(bm_core, [back_ring, back_ring2], closed_ring=True, cap_start=True, cap_end=True)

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
    bm = bmesh.new()
    bm_duct = bmesh.new()
    bm_core = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    # Exact axial stations matching nose intakes (2.175..1.995), canopy (0.960..-0.520), B-pillar (-0.520..-0.680),
    # rear teardrop windows (-0.680..-1.520), and clean termination inside vertical fin (-4.860)!
    y_stations = [
        2.205, 2.190, 2.175, 2.165, 2.130, 2.085, 2.040, 2.005, 1.995, 1.930,
        1.840, 1.720, 1.600, 1.460, 1.320, 1.180, 1.060, 1.000,
        0.960, 0.880, 0.760, 0.620, 0.460, 0.280, 0.100, -0.080, -0.260, -0.400, -0.520,
        -0.600, -0.680,
        -0.780, -0.900, -1.040, -1.180, -1.300, -1.400, -1.470, -1.520,
        -1.620, -1.800, -2.050, -2.350, -2.680, -3.020, -3.380, -3.740, -4.080,
        -4.360, -4.580, -4.740,
    ]
    n_seg = 64

    vert_rings: list[list[bmesh.types.BMVert]] = []
    coord_rings: list[list[tuple[float, float, float]]] = []
    for y in y_stations:
        thetas = fuselage_band_thetas(y)
        c_ring = [fuselage_surface_point(y, th, use_canopy_oml=True) for th in thetas]
        coord_rings.append(c_ring)
        vert_rings.append([bm.verts.new(p) for p in c_ring])

    chin_rs, chin_is = [], []
    stbd_rs, stbd_is = [], []
    port_rs, port_is = [], []

    for r in range(len(y_stations) - 1):
        y_mid = 0.5 * (y_stations[r] + y_stations[r + 1])
        in_front_canopy = P["y_bpillar_front"] < y_mid < P["y_canopy_front"]
        in_rear_win = P["y_rear_win_rear"] < y_mid < P["y_bpillar_rear"]
        in_chin_y = P["y_chin_intake_rear"] < y_mid < P["y_chin_intake_front"]
        in_stbd_y = P["y_cheek_intake_rear"] < y_mid < P["y_cheek_intake_front"]
        in_port_y = (P["y_cheek_intake_rear"] + 0.010) < y_mid < (P["y_cheek_intake_front"] - 0.005)

        for i in range(n_seg):
            j = (i + 1) % n_seg
            # 1. Exact smooth boundary-conformal front canopy cutout (Bands A, B, C -> i in 0..29)
            if in_front_canopy and (0 <= i <= 29):
                continue
            # 2. Exact smooth boundary-conformal rear teardrop side windows (Band A: 0..9, Band C: 20..29; Band B crown intact!)
            if in_rear_win and ((0 <= i <= 9) or (20 <= i <= 29)):
                continue
            # 3. Wide lower-chin AE300 radiator mouth (strictly forward of nose gear strut!)
            if in_chin_y and (41 <= i <= 52):
                chin_rs.append(r)
                chin_is.append(i)
                continue
            # 4. Asymmetric wider starboard cooling cheek intake (Band A lower cheek: i in 1..6)
            if in_stbd_y and (1 <= i <= 6):
                stbd_rs.append(r)
                stbd_is.append(i)
                continue
            # 5. Asymmetric narrower port turbo/intercooler scoop (Band C lower cheek: i in 24..28)
            if in_port_y and (24 <= i <= 28):
                port_rs.append(r)
                port_is.append(i)
                continue

            quad = (vert_rings[r][i], vert_rings[r][j], vert_rings[r + 1][j], vert_rings[r + 1][i])
            try:
                f = bm.faces.new(quad)
                for loop in f.loops:
                    co = loop.vert.co
                    loop[uv_layer].uv = fuselage_side_uv(co.y, co.z)
            except ValueError:
                pass

    # Cap nose cowl front ring (behind spinner) & tail cone end cleanly (buried inside vertical fin)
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

    # Add 16 mm composite wall thickness return flange along smooth canopy & rear teardrop window rims
    bm.edges.ensure_lookup_table()
    cabin_rim_edges = [
        (e.verts[0], e.verts[1])
        for e in bm.edges
        if len(e.link_faces) == 1 and (-1.58 < 0.5 * (e.verts[0].co.y + e.verts[1].co.y) < 1.00)
    ]
    rim_map: dict[bmesh.types.BMVert, bmesh.types.BMVert] = {}
    for v0, v1 in cabin_rim_edges:
        for v in (v0, v1):
            if v not in rim_map:
                inward = (Vector((0.0, v.co.y, -0.05)) - v.co).normalized() * 0.016
                rim_map[v] = bm.verts.new(v.co + inward)
        try:
            f = bm.faces.new((v0, v1, rim_map[v1], rim_map[v0]))
            for loop in f.loops:
                loop[uv_layer].uv = fuselage_side_uv(loop.vert.co.y, loop.vert.co.z)
        except ValueError:
            pass

    unused = [v for v in bm.verts if len(v.link_faces) == 0]
    if unused:
        bmesh.ops.delete(bm, geom=unused, context="VERTS")

    # Extrude all 3 recessed nose cowl intakes cleanly inward into carbon throats + finned radiator cores
    if chin_rs and chin_is:
        loop_c = _extract_ordered_boundary_loop(coord_rings, min(chin_rs), max(chin_rs) + 1, min(chin_is), max(chin_is) + 1, n_seg)
        _extrude_cutout_throat(bm_duct, bm_core, loop_c, depth_y=0.20, inward_dir=(0.0, -1.0, 0.24), shrink=0.76, n_fins=5)
    if stbd_rs and stbd_is:
        loop_s = _extract_ordered_boundary_loop(coord_rings, min(stbd_rs), max(stbd_rs) + 1, min(stbd_is), max(stbd_is) + 1, n_seg)
        _extrude_cutout_throat(bm_duct, bm_core, loop_s, depth_y=0.19, inward_dir=(-0.22, -1.0, -0.04), shrink=0.76, n_fins=4)
    if port_rs and port_is:
        loop_p = _extract_ordered_boundary_loop(coord_rings, min(port_rs), max(port_rs) + 1, min(port_is), max(port_is) + 1, n_seg)
        _extrude_cutout_throat(bm_duct, bm_core, loop_p, depth_y=0.18, inward_dir=(0.24, -1.0, -0.04), shrink=0.75, n_fins=3)

    return [
        finalize_bm(bm, "Fuselage_Monocoque", col, mats["fuselage_livery"], smooth=True, sharp_angle_deg=44.0, uv_scale=None),
        finalize_bm(bm_duct, "Cowl_Intake_CarbonThroats", col, mats["carbon"], smooth=True, sharp_angle_deg=45.0, uv_scale=6.0),
        finalize_bm(bm_core, "Cowl_Intake_RadiatorCores", col, mats["intake_dark"], smooth=False, sharp_angle_deg=35.0),
    ]


def _build_exhaust_stub(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    ex, ey = P["exhaust_x"], P["exhaust_y"]
    zb = fuselage_z_bot_at(ey)
    bm_pl = bmesh.new()
    pl_rings = [
        [(ex * 0.90 + 0.040 * math.cos(2 * math.pi * i / 20), ey - 0.02 + 0.064 * math.sin(2 * math.pi * i / 20), zb + 0.018) for i in range(20)],
        [(ex * 0.92 + 0.038 * math.cos(2 * math.pi * i / 20), ey - 0.02 + 0.062 * math.sin(2 * math.pi * i / 20), zb + 0.008) for i in range(20)],
    ]
    loft_rings(bm_pl, pl_rings, closed_ring=True, cap_start=True, cap_end=True)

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
    """
    Zero-z-fighting Karman wing-root fillets starting at x=0.532 m:
    Strictly OUTBOARD of Cockpit_Interior_Liner (ZERO white triangles inside VR cockpit!),
    while tucking cleanly into the exterior fuselage OML and wing skin!
    """
    objs = []
    n_u = 36
    stations = [
        (0.00, 0.072, 0.024, 0.088, 0.115),   # Station 0 conforms to exact fuselage OML - 8 mm (outside 16 mm liner!)
        (0.565, 0.048, 0.018, 0.058, 0.082),
        (0.605, 0.030, 0.013, 0.034, 0.052),
        (0.648, 0.015, 0.008, 0.015, 0.026),
        (0.688, 0.006, 0.005, 0.005, 0.010),
        (0.715, -0.004, -0.004, -0.002, -0.002),
    ]
    for side, tag in ((-1.0, "L"), (1.0, "R")):
        bm = bmesh.new()
        rings = []
        for idx_s, (xs, ul, ld, le_e, te_e) in enumerate(stations):
            ring = []
            eval_x = 0.520 if idx_s == 0 else xs
            for i in range(n_u):
                ang = 2.0 * math.pi * i / n_u
                u = 0.5 * (1.0 - math.cos(ang))
                upper = ang <= math.pi
                px, py, pz = wing_surface_point(side * eval_x, u, upper=upper)
                env = math.sin(math.pi * u) ** 0.75
                pz += (ul * env + (0.003 if ul > 0 else -0.003)) if upper else -(ld * env + (0.003 if ld > 0 else -0.003))
                py += le_e * ((1.0 - u) ** 3) - te_e * (u ** 3)
                # Keep every fillet vertex strictly outboard of Cockpit_Interior_Liner (wall_margin=0.008)!
                min_x = fuselage_inner_half_width_at(py, pz, wall_margin=0.008)
                if idx_s == 0:
                    px = side * min_x
                elif abs(px) < min_x:
                    px = side * min_x
                ring.append((px, py, pz))
            rings.append(ring)
        loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=True, flip_winding=(side < 0.0))
        objs.append(finalize_bm(bm, f"Wing_Root_Fillet_{tag}", col, mats["pearl_white"], smooth=True, sharp_angle_deg=46.0, uv_scale=1.5))
    return objs


def _build_empennage_and_controls(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # 1. Vertical Stabilizer Fixed Fin (extends cleanly down into tail boom keel so zero exposed tube behind rudder!)
    bm_fin = bmesh.new()
    z_vals = [P["vtail_root_z"] - 0.04, 0.04, 0.16, 0.30, 0.45, 0.60, 0.74, 0.865, P["vtail_tip_z"]]
    n_af = 32
    rings = []
    for z in z_vals:
        y_le, chord, tc = vtail_planform_at(z)
        u_max = (1.0 - P["rudder_chord_frac"] - 0.012) if (P["rudder_z_bot"] <= z <= P["rudder_z_top"]) else 1.0
        ring = []
        for i in range(n_af):
            ang = 2.0 * math.pi * i / n_af
            u = u_max * 0.5 * (1.0 - math.cos(ang))
            xu, _ = airfoil_z_offsets(u, tc, camber=0.0)
            ring.append((xu * chord * (1.0 if ang <= math.pi else -1.0), y_le - u * chord, z))
        rings.append(ring)
    loft_rings(bm_fin, rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_fin, "Vertical_Stabilizer", col, mats["pearl_white"], smooth=True, sharp_angle_deg=44.0, uv_scale=1.5))

    # Flush Swept Dorsal Fin Strake (embedded deeply into both boom and fin leading edge — zero floating sliver!)
    bm_dors = bmesh.new()
    d_rings = []
    for yd, z_top_d, half_w in [(-3.35, canopy_z_top_at(-3.35) - 0.012, 0.012), (-3.68, canopy_z_top_at(-3.68) + 0.025, 0.028), (-3.96, 0.160, 0.040), (-4.24, 0.340, 0.044)]:
        z_bot_d = canopy_z_top_at(yd) - 0.045
        d_rings.append([
            (0.0, yd, z_top_d),
            (half_w, yd, 0.5 * (z_top_d + z_bot_d)),
            (half_w * 0.85, yd, z_bot_d),
            (-half_w * 0.85, yd, z_bot_d),
            (-half_w, yd, 0.5 * (z_top_d + z_bot_d)),
        ])
    loft_rings(bm_dors, d_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_dors, "Vertical_Fin_DorsalFillet", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # Solid Seamless Composite Ventral Fin Strake under Aft Boom (zero bottom split!)
    bm_vent = bmesh.new()
    v_rings = []
    for yv, z_drop, half_w in [(-3.95, 0.005, 0.010), (-4.25, 0.055, 0.024), (-4.58, 0.072, 0.024), (-4.82, 0.052, 0.018), (-4.92, 0.012, 0.008)]:
        z_top_v = fuselage_z_bot_at(yv) + 0.035
        z_bot_v = fuselage_z_bot_at(yv) - z_drop
        v_rings.append([
            (0.0, yv, z_bot_v),
            (half_w, yv, 0.5 * (z_top_v + z_bot_v)),
            (half_w * 0.9, yv, z_top_v),
            (-half_w * 0.9, yv, z_top_v),
            (-half_w, yv, 0.5 * (z_top_v + z_bot_v)),
        ])
    loft_rings(bm_vent, v_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_vent, "Empennage_VentralFin_Skid", col, mats["pearl_white"], smooth=True, sharp_angle_deg=45.0))

    # Clean T-Tail Junction Fairing strictly forward of the elevator hinge (y = -4.50..-5.06 m -> ZERO elevator overlap!)
    bm_bul = bmesh.new()
    bul_y = [-4.50, -4.60, -4.76, -4.92, -5.04]
    bul_r = [0.008, 0.034, 0.048, 0.038, 0.012]
    bul_rings = [
        [(br * math.cos(2 * math.pi * i / 20), by, P["htail_z"] + 0.006 + br * 0.65 * math.sin(2 * math.pi * i / 20)) for i in range(20)]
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
                sx, py = half_t * math.sin(ang), y_hinge + half_t * 0.88 * math.cos(ang)
            else:
                s_side = 1.0 - 2.0 * ((ang - math.pi * 0.5) / math.pi)
                dist_te = 1.0 - abs(s_side)
                py, sx = y_hinge - dist_te * c_rud, s_side * half_t * (0.10 + 0.90 * (1.0 - dist_te))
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
    piv_rud = rebase_object_to_frame(obj_rud, tuple(0.5 * (p_bot + p_top)), tuple(x_hinge), tuple(z_hinge.cross(x_hinge).normalized()), tuple(z_hinge), col=col, pivot_name="pivot_rudder")
    objs.extend([piv_rud, obj_rud])

    # 3. Horizontal T-Tail Stabilizer (clean constant-profile tips)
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
            ring.append((x, y_le - u * chord, P["htail_z"] + zu * chord * (1.0 if ang <= math.pi else -1.0)))
        ht_rings.append(ring)
    loft_rings(bm_ht, ht_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_ht, "Horizontal_Stabilizer_TTail", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5))

    # 4. Full-Span Elevator (`elevator` under `pivot_elevator`)
    bm_el = bmesh.new()
    x_el = [-P["elevator_x_out"], -1.10, -0.70, -0.30, 0.0, 0.30, 0.70, 1.10, P["elevator_x_out"]]
    y_el_hinge = P["htail_root_y_le"] - u_eh * P["htail_root_chord"]
    el_rings = []
    for x in x_el:
        y_le, chord, tc = htail_planform_at(abs(x))
        c_el = max(0.18, y_el_hinge - (y_le - chord))
        tu, _ = airfoil_z_offsets(u_eh, tc, camber=0.0)
        half_t = tu * chord
        ring = []
        for i in range(22):
            ang = 2.0 * math.pi * i / 22
            if ang <= math.pi * 0.5 or ang >= math.pi * 1.5:
                sz, py = half_t * math.sin(ang), y_el_hinge + half_t * 0.85 * math.cos(ang)
            else:
                s_side = 1.0 - 2.0 * ((ang - math.pi * 0.5) / math.pi)
                dist_te = 1.0 - abs(s_side)
                py, sz = y_el_hinge - dist_te * c_el, s_side * half_t * (0.08 + 0.92 * (1.0 - dist_te))
            ring.append((x, py, P["htail_z"] + sz))
        el_rings.append(ring)
    loft_rings(bm_el, el_rings, closed_ring=True, cap_start=True, cap_end=True)
    obj_el = finalize_bm(bm_el, "elevator", col, mats["pearl_white"], smooth=True, sharp_angle_deg=42.0, uv_scale=1.5)
    piv_el = rebase_object_to_frame(obj_el, (0.0, y_el_hinge, P["htail_z"]), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), col=col, pivot_name="pivot_elevator")
    objs.extend([piv_el, obj_el])

    return objs


def _build_antennas_steps_and_hardware(col: bpy.types.Collection, mats: dict) -> list[bpy.types.Object]:
    objs = []

    # 1. VHF Spine Blade Antenna
    bm_vhf = bmesh.new()
    y0, z0 = P["vhf_antenna_y"], canopy_z_top_at(P["vhf_antenna_y"]) - 0.008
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
    yx, zx = P["xpdr_antenna_y"], fuselage_z_bot_at(P["xpdr_antenna_y"]) + 0.006
    xp_rings = [
        [(0.011 * math.sin(2 * math.pi * i / 14), yx + 0.032 * math.cos(2 * math.pi * i / 14), zx) for i in range(14)],
        [(0.005 * math.sin(2 * math.pi * i / 14), yx - 0.008 + 0.024 * math.cos(2 * math.pi * i / 14), zx - 0.014) for i in range(14)],
        [(0.003 * math.sin(2 * math.pi * i / 14), yx - 0.036 + 0.012 * math.cos(2 * math.pi * i / 14), zx - 0.092) for i in range(14)],
    ]
    loft_rings(bm_xp, xp_rings, closed_ring=True, cap_start=True, cap_end=True)
    objs.append(finalize_bm(bm_xp, "Antenna_Transponder_Belly", col, mats["dark_metal"], smooth=True, sharp_angle_deg=45.0))

    # 3. Flush Rubber Bumper Pad bonded cleanly along Ventral Fin keel + Stainless Tie-Down Eye Ring
    bm_skid = bmesh.new()
    ys = P["tail_skid_y"]
    zs = fuselage_z_bot_at(ys) - 0.070
    build_bishop_pipe(bm_skid, [(0.0, ys + 0.14, zs + 0.012), (0.0, ys - 0.02, zs - 0.002), (0.0, ys - 0.18, zs + 0.006)], radii=[0.009, 0.012, 0.009], segments=14)
    objs.append(finalize_bm(bm_skid, "Tail_Skid_Bumper", col, mats["rubber_seal"], smooth=True, sharp_angle_deg=45.0))

    bm_tie = bmesh.new()
    yt = ys - 0.30
    zt = fuselage_z_bot_at(yt) - 0.068
    ring_path = [(0.0, yt + 0.020 * math.cos(2 * math.pi * i / 20), zt + 0.020 * math.sin(2 * math.pi * i / 20)) for i in range(21)]
    build_bishop_pipe(bm_tie, ring_path, radii=0.0048, segments=10, cap_start=False, cap_end=False)
    objs.append(finalize_bm(bm_tie, "Tail_TieDown_Ring", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 4. Compact Aft-Raked Stainless Boarding Stirrup Steps (L & R)
    bm_step = bmesh.new()
    y_st = -1.16
    zb_st = fuselage_z_bot_at(y_st)
    hw_st = fuselage_half_width_at(y_st)
    for side in (-1.0, 1.0):
        step_path = [
            (side * (hw_st * 0.58), y_st + 0.055, zb_st + 0.025),
            (side * (hw_st * 0.78), y_st + 0.020, zb_st - 0.145),
            (side * (hw_st * 0.78), y_st - 0.075, zb_st - 0.145),
            (side * (hw_st * 0.58), y_st - 0.055, zb_st + 0.025),
        ]
        build_bishop_pipe(bm_step, step_path, radii=0.008, segments=12)
    objs.append(finalize_bm(bm_step, "Boarding_Stirrup_Steps", col, mats["stainless"], smooth=True, sharp_angle_deg=45.0))

    # 5. Flush Stainless Cowling Camloc Fasteners
    bm_cam = bmesh.new()
    for side in (-1.0, 1.0):
        for yc in (1.92, 1.70, 1.48, 1.24, 1.08):
            ang = 0.04 if side > 0 else math.pi - 0.04
            px, py, pz = fuselage_surface_point(yc, ang, use_canopy_oml=True)
            build_bishop_pipe(bm_cam, [(px - side * 0.004, py, pz), (px + side * 0.002, py, pz)], radii=0.0048, segments=12)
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
