"""
geom_landmarks.py - Frostspine World v2.0 hero landmark builders:
  1. Great Bridge - anchored cleanly on dry island bluff & mainland across strait,
     open roadway approach portals, Warren truss, riveted towers, catenary cables,
     suspenders, deck lamps.
  2. Floating Isles (3) - multi-octave displaced craggy rock undersides, lush overhanging
     grass caps, prominent glowing cyan crystal clusters, ruins, gnarled conifers,
     curved translucent ribbon waterfalls with flow UVs.
  3. Sky Temple - coursed ashlar marble, true 16-flute Doric columns, carved portal,
     cornice dentils, pediment, corner braziers firmly seated INSIDE stylobate.
  4. Lighthouse - craggy displaced sea-stack, coursed masonry tower with recessed door,
     keeper's cottage shifted cleanly clear, brass lantern mullions, soft SW sea beam.
  5. Mirror Lake Dam - curved arch-gravity concrete wall, spillway gates, flowing sheet,
     arched hydroelectric powerhouse.
  6. Airship Wreck - fractured ribbed hull, brass gondola, engine pods, tail fins, debris.
"""
from __future__ import annotations

import math

import bmesh
import bpy

from geom_utils import (
    add_box,
    add_cylinder_between,
    add_frustum,
    add_tube_along_points,
    add_uv_sphere,
    create_pivot,
    ensure_collection,
    finalize_bm,
)
from mathutils import Vector
from params import PARAMS, abs_pos, local_min_max_z, terrain_z, world_pos


def build_great_bridge(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    cfg = PARAMS["great_bridge"]
    bx, by, bz = abs_pos(cfg["e"], cfg["n"], 0.0)
    pivot = create_pivot("Pivot_GreatBridge", location=(bx, by, bz), parent=parent, col=col)

    span = cfg["span"]
    half_span = span * 0.5
    deck_z = cfg["deck_y"]
    deck_w = cfg["deck_width"]
    tx = cfg["tower_x"]
    th = cfg["tower_h"]

    # 0=Mat_Bridge_Steel, 1=Mat_Concrete, 2=Mat_Asphalt, 3=Mat_Markings_White, 4=Mat_Steel_Dark, 5=Mat_Emissive_Amber
    mat_list = [
        mats["Mat_Bridge_Steel"],
        mats["Mat_Concrete"],
        mats["Mat_Asphalt"],
        mats["Mat_Markings_White"],
        mats["Mat_Steel_Dark"],
        mats["Mat_Emissive_Amber"],
    ]
    bm = bmesh.new()

    # 1. Roadway deck & under-deck Warren stiffening truss
    add_box(bm, (span + 0.36, deck_w, 0.055), center=(0.0, 0.0, deck_z), mat_index=0, bevel_width=0.008)
    add_box(bm, (span + 0.36, deck_w * 0.72, 0.015), center=(0.0, 0.0, deck_z + 0.032), mat_index=2)
    n_dash = int(span / 0.22)
    for i in range(-n_dash // 2, n_dash // 2 + 1):
        add_box(bm, (0.10, 0.012, 0.006), center=(i * 0.22, 0.0, deck_z + 0.041), mat_index=3)

    # Guardrails, deck lamps, longitudinal chords & Warren diagonals
    for sy in (-deck_w * 0.46, deck_w * 0.46):
        add_box(bm, (span + 0.32, 0.018, 0.040), center=(0.0, sy, deck_z + 0.048), mat_index=0)
        add_box(bm, (span - 0.12, 0.022, 0.022), center=(0.0, sy * 0.92, deck_z - 0.068), mat_index=0)
        n_bays = 22
        bay_w = (span - 0.2) / n_bays
        for k in range(n_bays):
            x0 = -half_span + 0.1 + k * bay_w
            x1 = x0 + bay_w
            z_a = deck_z - 0.025 if k % 2 == 0 else deck_z - 0.068
            z_b = deck_z - 0.068 if k % 2 == 0 else deck_z - 0.025
            add_cylinder_between(bm, (x0, sy * 0.92, z_a), (x1, sy * 0.92, z_b), radius=0.0075, segments=6, mat_index=0)
        # Subtle bridge deck lamp posts
        for lp in range(-3, 4):
            lx = lp * 0.62
            add_frustum(bm, 0.005, 0.004, 0.095, center=(lx, sy, deck_z + 0.105), segments=6, mat_index=4)
            add_uv_sphere(bm, 0.010, center=(lx, sy, deck_z + 0.155), u_segments=6, v_segments=4, mat_index=5)

    # 2. Open-portal stone/concrete shore anchorages seated cleanly on dry island & mainland bluffs
    for sx in (-half_span, half_span):
        # Foundation plinth below roadway
        add_box(bm, (0.36, deck_w * 1.48, 0.92), center=(sx, 0.0, deck_z - 0.48), mat_index=1, bevel_width=0.018)
        # Flanking side cable-anchor buttresses (leaving center roadway OPEN!)
        for sy in (-deck_w * 0.56, deck_w * 0.56):
            add_box(bm, (0.32, 0.09, 0.26), center=(sx, sy, deck_z + 0.12), mat_index=1, bevel_width=0.012)
        # Approach ramp & solid stone abutment wedge descending onto bluff/mainland
        ramp_dir = -1.0 if sx < 0 else 1.0
        add_box(
            bm, (0.36, deck_w * 0.92, 0.06),
            center=(sx + ramp_dir * 0.28, 0.0, deck_z - 0.11),
            rot_euler=(0.0, ramp_dir * 0.42, 0.0),
            mat_index=2,
        )
        add_box(
            bm, (0.28, deck_w * 1.10, 0.72),
            center=(sx + ramp_dir * 0.26, 0.0, deck_z - 0.48),
            mat_index=1, bevel_width=0.014,
        )

    # 3. Twin Art-Deco H-Frame Towers & Concrete Caisson Piers
    for sx in (-tx, tx):
        add_box(bm, (0.30, deck_w * 1.78, 0.88), center=(sx, 0.0, -0.24), mat_index=1, bevel_width=0.02)
        add_box(bm, (0.24, deck_w * 1.56, 0.11), center=(sx, 0.0, 0.22), mat_index=1, bevel_width=0.012)

        leg_y = deck_w * 0.56
        for sy in (-leg_y, leg_y):
            add_box(bm, (0.115, 0.088, 0.68), center=(sx, sy, 0.54), mat_index=0, bevel_width=0.008)
            add_box(bm, (0.094, 0.074, 0.42), center=(sx, sy, 1.02), mat_index=0, bevel_width=0.007)
            add_box(bm, (0.078, 0.064, 0.24), center=(sx, sy, 1.29), mat_index=0, bevel_width=0.006)
            add_box(bm, (0.100, 0.080, 0.046), center=(sx, sy, th), mat_index=4, bevel_width=0.005)
        for cz, ch in ((0.32, 0.055), (0.78, 0.055), (1.06, 0.050), (1.32, 0.055)):
            add_box(bm, (0.075, leg_y * 2.0, ch), center=(sx, 0.0, cz), mat_index=0, bevel_width=0.006)
        add_cylinder_between(bm, (sx, -leg_y, 0.24), (sx, leg_y, 0.48), radius=0.012, segments=6, mat_index=0)
        add_cylinder_between(bm, (sx, leg_y, 0.24), (sx, -leg_y, 0.48), radius=0.012, segments=6, mat_index=0)

    # 4. Parabolic Main Suspension Cables + Collars + Vertical Suspenders
    def cable_z(x_val: float) -> float:
        ax = abs(x_val)
        if ax < tx:
            return cfg["cable_sag_y"] + (cfg["cable_peak_y"] - cfg["cable_sag_y"]) * ((x_val / tx) ** 2)
        return cfg["cable_peak_y"] - 0.68 * (ax - tx) / max(0.2, half_span - tx)

    cable_y = deck_w * 0.56
    for sy in (-cable_y, cable_y):
        pts = [(-half_span + span * (i / 44.0), sy, cable_z(-half_span + span * (i / 44.0))) for i in range(45)]
        add_tube_along_points(bm, pts, radius=0.018, segments=8, mat_index=4, cap_ends=True)
        for i in range(1, 24):
            x_val = -half_span + span * (i / 24.0)
            if abs(abs(x_val) - tx) < 0.09:
                continue
            cz = cable_z(x_val)
            if cz > deck_z + 0.06:
                add_cylinder_between(bm, (x_val, sy, deck_z + 0.02), (x_val, sy, cz), radius=0.0055, segments=6, mat_index=4)
                add_uv_sphere(bm, 0.019, center=(x_val, sy, cz), u_segments=6, v_segments=4, mat_index=4)

    finalize_bm(bm, "GreatBridge_Assembly", col, materials=mat_list, parent=pivot, smooth=False, uv_scale=2.0)
    return pivot


def build_floating_isles(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    main_cfg = PARAMS["floating_isles"][0]
    mx, my, mz = abs_pos(main_cfg["e"], main_cfg["n"], main_cfg["abs_y"])
    pivot = create_pivot("Pivot_FloatingIsles", location=(mx, my, mz), parent=parent, col=col)

    for idx, isle in enumerate(PARAMS["floating_isles"]):
        ix, iy, iz = abs_pos(isle["e"], isle["n"], isle["abs_y"])
        rel = (ix - mx, iy - my, iz - mz)
        r = isle["radius"]
        root_h = r * 1.48

        bm = bmesh.new()
        n_seg = 28
        # Multi-octave craggy displaced underside profile (smooth strata ledges + dramatic spire tip)
        tiers = [
            (0.11, r * 0.90),
            (0.05, r * 1.05),   # Overhanging mossy grass rim
            (-0.04, r * 1.03),
            (-root_h * 0.16, r * 0.88),
            (-root_h * 0.28, r * 0.92),  # Exposed strata ledge
            (-root_h * 0.44, r * 0.66),
            (-root_h * 0.60, r * 0.50),
            (-root_h * 0.78, r * 0.26),
            (-root_h * 0.93, r * 0.10),
        ]
        rings: list[list[bmesh.types.BMVert]] = []
        for t_i, (tz, tr) in enumerate(tiers):
            ring = []
            for s_i in range(n_seg):
                ang = 2.0 * math.pi * s_i / n_seg
                amp = 0.08 if t_i <= 1 else (0.20 if t_i >= 3 else 0.14)
                n_val = (
                    math.sin(ang * 3.0 + idx * 2.1 + t_i * 0.8) * 0.45
                    + math.cos(ang * 5.0 - t_i * 1.4 + idx * 1.3) * 0.35
                    + math.sin(ang * 9.0 + t_i * 2.2) * 0.20
                )
                rr = tr * (1.0 + amp * n_val)
                dz = math.cos(ang * 4.0 + t_i * 1.1 + idx) * (0.04 if t_i <= 1 else 0.10 * (r / 0.9))
                ring.append(bm.verts.new((math.cos(ang) * rr, math.sin(ang) * rr, tz + dz)))
            rings.append(ring)

        for t_i in range(len(rings) - 1):
            r0, r1 = rings[t_i], rings[t_i + 1]
            m_idx = 1 if t_i == 0 else 0  # Grass cap rim + craggy rock below
            for s_i in range(n_seg):
                sn = (s_i + 1) % n_seg
                f = bm.faces.new((r0[s_i], r0[sn], r1[sn], r1[s_i]))
                f.material_index = m_idx

        v_top = bm.verts.new((0.0, 0.0, 0.18 + r * 0.05))
        for s_i in range(n_seg):
            sn = (s_i + 1) % n_seg
            f = bm.faces.new((v_top, rings[0][s_i], rings[0][sn]))
            f.material_index = 1

        v_bot = bm.verts.new((0.0, 0.0, -root_h))
        for s_i in range(n_seg):
            sn = (s_i + 1) % n_seg
            f = bm.faces.new((v_bot, rings[-1][sn], rings[-1][s_i]))
            f.material_index = 0

        # Prominent sharply-tapered hexagonal quartz levitation crystals protruding from rock underside!
        sc_r = r / 0.85
        for c_i in range(6):
            ang = 2.0 * math.pi * (c_i + 0.25 * idx) / 6.0
            rad_c = r * 0.50
            c_len = (0.42 + 0.14 * (c_i % 2)) * sc_r
            cz_base = -root_h * (0.42 + 0.14 * (c_i % 3) * 0.5)
            p0 = (math.cos(ang) * (rad_c * 0.52), math.sin(ang) * (rad_c * 0.52), cz_base + 0.06)
            p1 = (math.cos(ang) * (rad_c + 0.26 * sc_r), math.sin(ang) * (rad_c + 0.26 * sc_r), cz_base - c_len)
            axis = (Vector(p1) - Vector(p0))
            ln = axis.length
            ax_n = axis.normalized()
            ref = Vector((0.0, 0.0, 1.0)) if abs(ax_n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            u_a = ax_n.cross(ref).normalized()
            v_a = ax_n.cross(u_a).normalized()
            cr_b, cr_m = 0.062 * sc_r, 0.048 * sc_r
            ring0, ring1 = [], []
            for s in range(6):
                ca, sa = math.cos(2.0 * math.pi * s / 6.0), math.sin(2.0 * math.pi * s / 6.0)
                d_v = u_a * ca + v_a * sa
                ring0.append(bm.verts.new(Vector(p0) + d_v * cr_b))
                ring1.append(bm.verts.new(Vector(p0) + ax_n * (ln * 0.68) + d_v * cr_m))
            v_tip = bm.verts.new(Vector(p1))
            f_cap = bm.faces.new(list(reversed(ring0)))
            f_cap.material_index = 2
            for s in range(6):
                sn = (s + 1) % 6
                f_side = bm.faces.new((ring0[s], ring0[sn], ring1[sn], ring1[s]))
                f_side.material_index = 2
                f_pt = bm.faces.new((ring1[s], ring1[sn], v_tip))
                f_pt.material_index = 2
        # Central hero tapered heart-crystal hanging off bottom tip
        add_frustum(bm, 0.004, 0.095 * sc_r, 0.54 * sc_r, center=(0.0, 0.0, -root_h - 0.14 * sc_r), segments=6, mat_index=2)

        # Mini stone ruins / arch + gnarled layered pine trees on top terrace
        if idx == 0:
            add_box(bm, (0.06, 0.06, 0.24), center=(-0.22, -0.18, 0.26), mat_index=5)
            add_box(bm, (0.06, 0.06, 0.24), center=(-0.02, -0.18, 0.26), mat_index=5)
            add_box(bm, (0.30, 0.08, 0.05), center=(-0.12, -0.18, 0.39), mat_index=5)

        for p_i in range(4 if idx == 0 else 2):
            pang = p_i * 1.65 + idx * 0.9 + 0.6
            pr = r * (0.32 + 0.18 * (p_i % 2))
            tx_p, ty_p = math.cos(pang) * pr, math.sin(pang) * pr
            sc = 0.85 + 0.25 * (p_i % 2)
            add_frustum(bm, 0.02 * sc, 0.01 * sc, 0.14 * sc, center=(tx_p, ty_p, 0.18), segments=5, mat_index=3)
            for tier_i, (rb, rt, h, z_o) in enumerate(((0.12, 0.03, 0.16, 0.24), (0.095, 0.02, 0.15, 0.33), (0.065, 0.005, 0.14, 0.42))):
                add_frustum(bm, rb * sc, rt * sc, h * sc, center=(tx_p, ty_p, z_o), rot_euler=(0.0, 0.0, tier_i * 0.6), segments=6, mat_index=4)

        finalize_bm(
            bm,
            name=f"FloatingIsle_{isle['name']}",
            col=col,
            materials=[
                mats["Mat_Isle_Rock"],
                mats["Mat_Isle_Grass"],
                mats["Mat_Magic_Crystal"],
                mats["Mat_Tree_Trunk"],
                mats["Mat_Tree_Foliage"],
                mats["Mat_Marble_Dark"],
            ],
            parent=pivot,
            location=rel,
            smooth=False,
            uv_scale=1.6,
        )

        # Curved translucent ribbon waterfall plunging smoothly off rim with proper flow UVs
        bm_w = bmesh.new()
        uv_w = bm_w.loops.layers.uv.verify()
        wf_h = isle["waterfall_h"] * 0.88  # Fade gracefully into mist before hitting terrain
        wx = r * 0.94
        n_v = 14
        n_u = 6
        wf_w = 0.22 * sc_r
        grid_w = []
        for iv in range(n_v + 1):
            tv = iv / n_v
            # Parabolic outward spill curve -> vertical sheet
            px = wx + math.sin(min(1.0, tv * 2.2) * math.pi * 0.5) * 0.28 * sc_r
            pz = 0.06 - (tv ** 1.15) * wf_h
            width_t = wf_w * (0.72 + tv * 0.78)
            row = []
            for iu in range(n_u + 1):
                tu = iu / n_u
                py = (tu - 0.5) * width_t
                # Slight convex billow curve
                px_b = px + (1.0 - (tu * 2.0 - 1.0) ** 2) * 0.05 * sc_r
                row.append(bm_w.verts.new((px_b, py, pz)))
            grid_w.append(row)
        for iv in range(n_v):
            for iu in range(n_u):
                f = bm_w.faces.new((grid_w[iv][iu], grid_w[iv][iu + 1], grid_w[iv + 1][iu + 1], grid_w[iv + 1][iu]))
                f.material_index = 0
                for loop, uv in zip(
                    f.loops,
                    (
                        (iu / n_u, 1.0 - iv / n_v),
                        ((iu + 1) / n_u, 1.0 - iv / n_v),
                        ((iu + 1) / n_u, 1.0 - (iv + 1) / n_v),
                        (iu / n_u, 1.0 - (iv + 1) / n_v),
                    ),
                ):
                    loop[uv_w].uv = uv
        finalize_bm(
            bm_w,
            name=f"FX_Waterfall_{isle['name']}",
            col=col,
            materials=[mats["Mat_Waterfall"]],
            parent=pivot,
            location=rel,
            smooth=True,
            recalc_normals=False,
            auto_uv=False,
        )

    return pivot


def _add_fluted_column(bm: bmesh.types.BMesh, cx: float, cy: float, z0: float, height: float, r_bot: float, r_top: float, mat_index: int) -> None:
    """Create a 16-flute Doric column shaft with slight entasis taper."""
    n_verts = 32  # 16 ridges + 16 concave flutes
    rings = []
    for iz in range(5):
        t = iz / 4.0
        entasis = 1.0 + 0.04 * math.sin(t * math.pi)
        r_cur = (r_bot + (r_top - r_bot) * t) * entasis
        z = z0 + t * height
        ring = []
        for s in range(n_verts):
            ang = 2.0 * math.pi * s / n_verts
            rr = r_cur * (0.90 if s % 2 == 1 else 1.0)
            ring.append(bm.verts.new((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr, z)))
        rings.append(ring)
    for iz in range(4):
        for s in range(n_verts):
            sn = (s + 1) % n_verts
            f = bm.faces.new((rings[iz][s], rings[iz][sn], rings[iz + 1][sn], rings[iz + 1][s]))
            f.material_index = mat_index
    f0 = bm.faces.new(list(reversed(rings[0])))
    f0.material_index = mat_index
    f1 = bm.faces.new(rings[-1])
    f1.material_index = mat_index


def build_sky_temple(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    cfg = PARAMS["sky_temple"]
    tx, ty, tz = world_pos(cfg["e"], cfg["n"], lift=0.0, clamp_sea=True)
    z_min, _ = local_min_max_z(cfg["e"], cfg["n"], cfg["base_w"] * 0.65, cfg["base_d"] * 0.65)
    skirt_depth = max(0.32, (tz - z_min) + 0.22)

    pivot = create_pivot("Pivot_SkyTemple", location=(tx, ty, tz), parent=parent, col=col)
    w = cfg["base_w"]
    d = cfg["base_d"]
    col_h = cfg["col_h"]

    mat_list = [mats["Mat_Marble"], mats["Mat_Marble_Dark"], mats["Mat_Bronze"], mats["Mat_Emissive_Fire"]]
    bm = bmesh.new()

    # Deep bedrock foundation skirt anchored into alpine ridge
    add_box(bm, (w * 1.14, d * 1.14, skirt_depth), center=(0.0, 0.0, -skirt_depth * 0.5 + 0.02), mat_index=1, bevel_width=0.02)
    # 3-step classical crepidoma / stylobate
    add_box(bm, (w * 1.08, d * 1.08, 0.07), center=(0.0, 0.0, 0.035), mat_index=0, bevel_width=0.008)
    add_box(bm, (w * 1.00, d * 1.00, 0.07), center=(0.0, 0.0, 0.105), mat_index=0, bevel_width=0.008)
    add_box(bm, (w * 0.92, d * 0.92, 0.07), center=(0.0, 0.0, 0.175), mat_index=0, bevel_width=0.008)
    deck_z = 0.21

    # Perimeter 16-flute Doric columns
    xs = [(-w * 0.36) + i * (w * 0.72 / (cfg["cols_x"] - 1)) for i in range(cfg["cols_x"])]
    ys = [(-d * 0.34) + j * (d * 0.68 / (cfg["cols_y"] - 1)) for j in range(cfg["cols_y"])]
    for ix, cx in enumerate(xs):
        for iy, cy in enumerate(ys):
            if 0 < ix < cfg["cols_x"] - 1 and 0 < iy < cfg["cols_y"] - 1:
                continue
            add_box(bm, (0.12, 0.12, 0.04), center=(cx, cy, deck_z + 0.02), mat_index=1)
            _add_fluted_column(bm, cx, cy, deck_z + 0.04, col_h, r_bot=0.052, r_top=0.042, mat_index=0)
            add_frustum(bm, 0.044, 0.068, 0.045, center=(cx, cy, deck_z + 0.04 + col_h + 0.022), segments=14, mat_index=0)
            add_box(bm, (0.13, 0.13, 0.035), center=(cx, cy, deck_z + 0.04 + col_h + 0.062), mat_index=0)

    # Inner sanctuary cella + recessed bronze portal frame + lintel
    add_box(bm, (w * 0.48, d * 0.42, col_h * 0.88), center=(0.0, 0.0, deck_z + col_h * 0.44), mat_index=1, bevel_width=0.01)
    for sx in (-w * 0.245, w * 0.245):
        add_box(bm, (0.04, 0.18, col_h * 0.62), center=(sx, 0.0, deck_z + col_h * 0.31), mat_index=2)
        add_box(bm, (0.055, 0.24, 0.045), center=(sx, 0.0, deck_z + col_h * 0.64), mat_index=0)

    # Entablature + dentil band + cornice
    ent_z = deck_z + 0.04 + col_h + 0.08
    add_box(bm, (w * 0.90, d * 0.88, 0.11), center=(0.0, 0.0, ent_z + 0.055), mat_index=0, bevel_width=0.01)
    for dx_i in range(-6, 7):
        for sy in (-d * 0.45, d * 0.45):
            add_box(bm, (0.04, 0.03, 0.035), center=(dx_i * 0.10, sy, ent_z + 0.115), mat_index=1)
    add_box(bm, (w * 0.98, d * 0.96, 0.055), center=(0.0, 0.0, ent_z + 0.145), mat_index=0, bevel_width=0.008)

    # Gabled classical pediment roof + recessed tympanum inset
    roof_base = ent_z + 0.172
    roof_peak = roof_base + 0.28
    rw, rd = w * 0.49, d * 0.48
    v0 = bm.verts.new((-rw, -rd, roof_base))
    v1 = bm.verts.new((rw, -rd, roof_base))
    v2 = bm.verts.new((rw, rd, roof_base))
    v3 = bm.verts.new((-rw, rd, roof_base))
    v4 = bm.verts.new((-rw, 0.0, roof_peak))
    v5 = bm.verts.new((rw, 0.0, roof_peak))
    for verts in ((v0, v1, v5, v4), (v2, v3, v4, v5), (v0, v4, v3), (v1, v2, v5), (v0, v3, v2, v1)):
        f = bm.faces.new(verts)
        f.material_index = 0

    # 4 corner bronze braziers firmly SEATED ON STONE PEDESTALS INSIDE the lower step (zero overhang!)
    for bx in (-w * 0.44, w * 0.44):
        for by in (-d * 0.42, d * 0.42):
            add_box(bm, (0.11, 0.11, 0.07), center=(bx, by, 0.175), mat_index=1)
            add_frustum(bm, 0.036, 0.062, 0.11, center=(bx, by, 0.265), segments=10, mat_index=2)
            add_uv_sphere(bm, 0.042, center=(bx, by, 0.34), scale=(1.0, 1.0, 1.35), u_segments=8, v_segments=6, mat_index=3)

    finalize_bm(bm, "SkyTemple_Sanctuary", col, materials=mat_list, parent=pivot, smooth=False, uv_scale=1.5)
    return pivot


def build_lighthouse(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    cfg = PARAMS["lighthouse"]
    lx, ly, lz = world_pos(cfg["e"], cfg["n"], lift=0.0, clamp_sea=True)
    pivot = create_pivot("Pivot_Lighthouse", location=(lx, ly, lz), parent=parent, col=col)

    mat_list = [
        mats["Mat_Plinth_Basalt"],
        mats["Mat_Lighthouse_White"],
        mats["Mat_Lighthouse_Red"],
        mats["Mat_Glass_Lantern"],
        mats["Mat_Emissive_Beacon"],
        mats["Mat_Steel_Dark"],
    ]
    bm = bmesh.new()

    # 1. Craggy displaced basalt sea-stack islet extending below seabed
    n_s = 20
    rings = []
    for z_lvl, rad in ((-0.45, cfg["islet_radius"] * 1.55), (-0.06, cfg["islet_radius"] * 1.25), (0.09, cfg["islet_radius"] * 1.05), (0.16, cfg["islet_radius"] * 0.90)):
        ring = []
        for s in range(n_s):
            ang = 2.0 * math.pi * s / n_s
            jag = 1.0 + 0.14 * math.sin(ang * 4.0 + z_lvl * 5.0) + 0.08 * math.cos(ang * 7.0)
            ring.append(bm.verts.new((math.cos(ang) * rad * jag, math.sin(ang) * rad * jag, z_lvl)))
        rings.append(ring)
    for ti in range(len(rings) - 1):
        for s in range(n_s):
            sn = (s + 1) % n_s
            f = bm.faces.new((rings[ti][s], rings[ti][sn], rings[ti + 1][sn], rings[ti + 1][s]))
            f.material_index = 0
    vt = bm.verts.new((0.0, 0.0, 0.175))
    vb = bm.verts.new((0.0, 0.0, -0.46))
    for s in range(n_s):
        sn = (s + 1) % n_s
        ft = bm.faces.new((vt, rings[-1][s], rings[-1][sn]))
        ft.material_index = 0
        fb = bm.faces.new((vb, rings[0][sn], rings[0][s]))
        fb.material_index = 0

    base_z = 0.16
    # 2. Tapered banded masonry tower + recessed dark entrance door & small porthole windows
    bands = 4
    th, rb, rt = cfg["tower_h"], cfg["tower_r_bot"], cfg["tower_r_top"]
    for i in range(bands):
        t0, t1 = i / bands, (i + 1) / bands
        r0 = rb + (rt - rb) * t0
        r1 = rb + (rt - rb) * t1
        cz = base_z + (t0 + t1) * 0.5 * th
        add_frustum(bm, r0, r1, th / bands, center=(0.0, 0.0, cz), segments=24, mat_index=1 if i % 2 == 0 else 2)
    add_box(bm, (0.04, 0.065, 0.11), center=(rb - 0.01, 0.0, base_z + 0.06), mat_index=5)
    for wz in (0.42, 0.66):
        add_box(bm, (0.03, 0.042, 0.055), center=(-(rb + (rt - rb) * ((wz - base_z) / th)), 0.0, wz), mat_index=5)

    # 3. Corbel cornice & railed gallery deck
    gal_z = base_z + th
    add_frustum(bm, rt * 1.02, rt * 1.48, 0.055, center=(0.0, 0.0, gal_z + 0.025), segments=20, mat_index=5)
    add_frustum(bm, rt * 1.50, rt * 1.50, 0.024, center=(0.0, 0.0, gal_z + 0.064), segments=20, mat_index=5)
    for i in range(10):
        ang = 2.0 * math.pi * i / 10.0
        rx, ry = math.cos(ang) * rt * 1.40, math.sin(ang) * rt * 1.40
        add_frustum(bm, 0.007, 0.007, 0.072, center=(rx, ry, gal_z + 0.11), segments=6, mat_index=5)

    # 4. Glass lantern room with brass mullions, Fresnel beacon core & red cupola dome
    lan_z = gal_z + 0.08
    add_frustum(bm, rt * 1.06, rt * 1.06, cfg["lantern_h"], center=(0.0, 0.0, lan_z + cfg["lantern_h"] * 0.5), segments=16, mat_index=3)
    for i in range(6):
        ang = 2.0 * math.pi * i / 6.0
        mx, my = math.cos(ang) * rt * 1.08, math.sin(ang) * rt * 1.08
        add_frustum(bm, 0.006, 0.006, cfg["lantern_h"], center=(mx, my, lan_z + cfg["lantern_h"] * 0.5), segments=6, mat_index=5)
    add_uv_sphere(bm, rt * 0.64, center=(0.0, 0.0, lan_z + cfg["lantern_h"] * 0.5), u_segments=12, v_segments=8, mat_index=4)
    cup_z = lan_z + cfg["lantern_h"]
    add_frustum(bm, rt * 1.20, rt * 0.22, 0.11, center=(0.0, 0.0, cup_z + 0.055), segments=16, mat_index=2)
    add_frustum(bm, 0.013, 0.004, 0.12, center=(0.0, 0.0, cup_z + 0.16), segments=6, mat_index=5)

    # 5. Keeper's cottage shifted cleanly CLEAR of the tower base (+0.30 X offset) + stone foundation plinth + chimney!
    add_box(bm, (0.28, 0.22, 0.36), center=(0.30, -0.06, base_z - 0.16), mat_index=0, bevel_width=0.010)
    add_box(bm, (0.24, 0.18, 0.15), center=(0.30, -0.06, base_z + 0.075), mat_index=1, bevel_width=0.008)
    add_frustum(bm, 0.175, 0.02, 0.09, center=(0.30, -0.06, base_z + 0.195), rot_euler=(0.0, 0.0, math.pi * 0.25), segments=4, mat_index=2)
    add_box(bm, (0.04, 0.04, 0.11), center=(0.36, -0.09, base_z + 0.22), mat_index=0)

    finalize_bm(bm, "Lighthouse_Tower", col, materials=mat_list, parent=pivot, smooth=False, uv_scale=2.0)

    # 6. Soft gradient light beam cone rotated OUT TO SEA (SW direction via beam_yaw_rad)
    bm_b = bmesh.new()
    uv_b = bm_b.loops.layers.uv.verify()
    beam_len = cfg["beam_len"]
    beam_r = cfg["beam_r"]
    yaw = cfg.get("beam_yaw_rad", -2.42)
    cy, sy = math.cos(yaw), math.sin(yaw)
    n_seg = 24
    r0_ring, r1_ring = [], []
    for s in range(n_seg):
        ang = 2.0 * math.pi * s / n_seg
        # Local cone starts at origin (0.08) along +X, then rotated by yaw
        ca, sa = math.cos(ang), math.sin(ang)
        lz0 = lan_z + cfg["lantern_h"] * 0.5
        p0 = (0.08 * cy - sa * 0.045 * sy, 0.08 * sy + sa * 0.045 * cy, lz0 + ca * 0.045)
        p1 = ((beam_len + 0.08) * cy - sa * beam_r * sy, (beam_len + 0.08) * sy + sa * beam_r * cy, lz0 + ca * beam_r)
        r0_ring.append(bm_b.verts.new(p0))
        r1_ring.append(bm_b.verts.new(p1))
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        f = bm_b.faces.new((r0_ring[s], r0_ring[sn], r1_ring[sn], r1_ring[s]))
        f.material_index = 0
        for loop, uv in zip(f.loops, ((s / n_seg, 0.0), ((s + 1) / n_seg, 0.0), ((s + 1) / n_seg, 1.0), (s / n_seg, 1.0))):
            loop[uv_b].uv = uv
    finalize_bm(
        bm_b, name="FX_Lighthouse_Beam", col=col, materials=[mats["Mat_Lighthouse_Beam"]],
        parent=pivot, smooth=True, recalc_normals=False, auto_uv=False,
    )
    return pivot


def build_dam(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    cfg = PARAMS["dam"]
    dx, dy, dz = world_pos(cfg["e"], cfg["n"], lift=cfg["lift"], clamp_sea=True)
    pivot = create_pivot("Pivot_Dam", location=(dx, dy, dz), parent=parent, col=col)

    span, h, thick, arch = cfg["span"], cfg["height"], cfg["thickness"], cfg["arch_depth"]
    mat_list = [mats["Mat_Concrete"], mats["Mat_Steel_Dark"], mats["Mat_Asphalt"], mats["Mat_Waterfall"]]
    bm = bmesh.new()

    n_seg = 14
    seg_w = span / n_seg
    for i in range(n_seg):
        u = (i + 0.5) / n_seg - 0.5
        sx = u * span
        sy = arch * (1.0 - 4.0 * u * u)
        slope_ang = math.atan2(-8.0 * arch * u, span)
        add_box(bm, (seg_w * 1.06, thick * 1.35, h + 0.38), center=(sx, sy, (h - 0.38) * 0.5), rot_euler=(0.0, 0.0, slope_ang), mat_index=0, bevel_width=0.01)
        add_box(bm, (seg_w * 1.06, thick * 0.96, 0.04), center=(sx, sy, h + 0.02), rot_euler=(0.0, 0.0, slope_ang), mat_index=2)
    for i in range(-2, 3):
        bx = i * (span * 0.16)
        u = bx / span
        by = arch * (1.0 - 4.0 * u * u) - thick * 0.85
        add_box(bm, (0.075, 0.24, h * 0.92), center=(bx, by, h * 0.36), mat_index=0, bevel_width=0.008)
        add_box(bm, (0.09, 0.09, 0.12), center=(bx, by + 0.14, h + 0.08), mat_index=1)
    add_box(bm, (0.58, 0.24, 0.22), center=(span * 0.28, -0.18, -0.02), mat_index=0, bevel_width=0.01)
    add_box(bm, (0.52, 0.04, 0.12), center=(span * 0.28, -0.29, 0.00), mat_index=1)
    finalize_bm(bm, "MirrorLake_Dam", col, materials=mat_list, parent=pivot, smooth=False, uv_scale=1.8)

    # Flowing frothy spillway sheet (FX_ prefix with proper UV flow)
    bm_sp = bmesh.new()
    uv_sp = bm_sp.loops.layers.uv.verify()
    sw = span * 0.42
    v0 = bm_sp.verts.new((-sw * 0.5, arch * 0.95 - thick * 0.72, h * 0.80))
    v1 = bm_sp.verts.new((sw * 0.5, arch * 0.95 - thick * 0.72, h * 0.80))
    v2 = bm_sp.verts.new((sw * 0.5, arch * 0.95 - thick * 0.72 - 0.24, -0.08))
    v3 = bm_sp.verts.new((-sw * 0.5, arch * 0.95 - thick * 0.72 - 0.24, -0.08))
    f = bm_sp.faces.new((v0, v1, v2, v3))
    for loop, uv in zip(f.loops, ((0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0))):
        loop[uv_sp].uv = uv
    finalize_bm(bm_sp, "FX_Dam_Spillway", col, materials=[mats["Mat_Waterfall"]], parent=pivot, smooth=True, recalc_normals=False, auto_uv=False)
    return pivot


def build_airship_wreck(
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    cfg = PARAMS["airship_wreck"]
    wx, wy, wz = world_pos(cfg["e"], cfg["n"], lift=cfg["lift"], clamp_sea=True)
    pivot = create_pivot("Pivot_AirshipWreck", location=(wx, wy, wz), parent=parent, col=col)

    mat_list = [mats["Mat_Wreck_Hull"], mats["Mat_Steel_Dark"], mats["Mat_Bronze"]]
    bm = bmesh.new()
    hl, hr, pitch, yaw = cfg["hull_length"], cfg["hull_radius"], cfg["pitch_rad"], cfg["yaw_rad"]

    add_uv_sphere(bm, radius=hr, center=(-0.22, 0.0, 0.08), scale=(hl * 0.42 / hr, 0.95, 0.95), rot_euler=(0.0, -pitch, yaw), u_segments=20, v_segments=12, mat_index=0)
    for i in range(-3, 5):
        lx = i * 0.24
        ring_r = hr * math.sqrt(max(0.18, 1.0 - (lx / (hl * 0.56)) ** 2))
        add_frustum(bm, ring_r * 1.03, ring_r * 1.03, 0.032, center=(lx * math.cos(yaw), lx * math.sin(yaw), 0.06 + lx * math.sin(pitch)), rot_euler=(0.0, math.pi * 0.5 - pitch, yaw), segments=16, mat_index=1)
    aft_x, aft_y, aft_z = 0.85 * math.cos(yaw), 0.85 * math.sin(yaw), 0.24
    add_frustum(bm, hr * 0.72, hr * 0.16, 0.92, center=(aft_x, aft_y, aft_z), rot_euler=(0.0, math.pi * 0.5 - pitch * 0.7, yaw), segments=14, mat_index=0)
    add_box(bm, (0.48, 0.045, 0.44), center=(aft_x + 0.18, aft_y - 0.06, aft_z + 0.24), rot_euler=(0.0, -0.2, yaw), mat_index=1, bevel_width=0.008)
    add_box(bm, (0.42, 0.62, 0.04), center=(aft_x + 0.16, aft_y - 0.05, aft_z + 0.04), rot_euler=(0.15, -0.2, yaw), mat_index=1, bevel_width=0.008)
    add_box(bm, (0.62, 0.22, 0.18), center=(-0.35, -0.28, -0.14), rot_euler=(0.18, 0.08, yaw + 0.3), mat_index=2, bevel_width=0.012)
    # Detached brass engine nacelle & debris
    add_frustum(bm, 0.09, 0.07, 0.28, center=(-0.75, 0.38, -0.10), rot_euler=(0.2, math.pi * 0.44, yaw + 0.7), segments=10, mat_index=2)
    for d_i, (dx_o, dy_o, sz) in enumerate([(-1.1, 0.45, 0.22), (0.35, -0.68, 0.18), (1.35, 0.35, 0.16)]):
        add_box(bm, (sz * 1.4, sz * 0.6, sz * 0.22), center=(dx_o, dy_o, -0.16), rot_euler=(0.2 * d_i, -0.15, d_i * 1.1), mat_index=1 if d_i % 2 == 0 else 0)

    finalize_bm(bm, "AirshipWreck_Dirigible", col, materials=mat_list, parent=pivot, smooth=False, uv_scale=1.5)
    return pivot


def build_all_landmarks(
    root_pivot: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    col = ensure_collection("02_Hero_Landmarks")
    landmarks_pivot = create_pivot("Pivot_Landmarks", location=(0.0, 0.0, 0.0), parent=root_pivot, col=col)
    build_great_bridge(col, landmarks_pivot, mats)
    build_floating_isles(col, landmarks_pivot, mats)
    build_sky_temple(col, landmarks_pivot, mats)
    build_lighthouse(col, landmarks_pivot, mats)
    build_dam(col, landmarks_pivot, mats)
    build_airship_wreck(col, landmarks_pivot, mats)
    return landmarks_pivot
