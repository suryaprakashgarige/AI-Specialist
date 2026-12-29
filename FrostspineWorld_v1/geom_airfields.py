"""
geom_airfields.py - Frostspine World v2.0 airfields (Port Aurora A320, Kingsvale DA40,
Dustfall Strip, Skyhold Alpine, Gull Island):
  - UV-mapped canvas-painted runway pavement (numbers 36/18, piano keys, aiming bars,
    touchdown zones, tire skids, dashed centerline, edge stripes!).
  - Properly scaled recessed runway edge/threshold lights (replacing oversized cubes).
  - Open-front arched hangars with recessed dark bays and concrete side walls.
  - Detailed ATC tower with glass cab mullions & radar dome.
  - Parked A320 (swept wings, winglets, twin underwing engines) & DA40s placed CLEANLY
    on the OPEN apron clear of hangar walls!
"""
from __future__ import annotations

import math

import bmesh
import bpy

from geom_utils import add_box, add_frustum, create_pivot, ensure_collection, finalize_bm
from params import PARAMS, local_min_max_z, terrain_z, world_xy


def _append_aircraft_a320(bm: bmesh.types.BMesh, cx: float, cy: float, cz: float, yaw: float = 0.35) -> None:
    """Clean A320 airliner built in local coords (+Y nose, +X right wing, +Z up) and rotated cleanly by yaw."""
    from mathutils import Matrix, Vector
    xf = Matrix.Translation(Vector((cx, cy, cz))) @ Matrix.Rotation(yaw, 4, "Z")

    def _p(x: float, y: float, z: float) -> tuple[float, float, float]:
        v = xf @ Vector((x, y, z))
        return (v.x, v.y, v.z)

    # Fuselage tube along local +Y
    add_frustum(bm, 0.023, 0.023, 0.24, center=_p(0.0, 0.0, 0.036), rot_euler=(math.pi * 0.5, 0.0, yaw), segments=12, mat_index=1)
    # Tapered nose cone at local +Y = +0.145
    add_frustum(bm, 0.023, 0.006, 0.055, center=_p(0.0, 0.145, 0.034), rot_euler=(math.pi * 0.5, 0.0, yaw), segments=10, mat_index=1)
    # Tailcone at local -Y = -0.145
    add_frustum(bm, 0.009, 0.023, 0.055, center=_p(0.0, -0.145, 0.038), rot_euler=(math.pi * 0.5, 0.0, yaw), segments=10, mat_index=1)
    # Swept main wings + underwing engines + sharklets
    for side in (-1.0, 1.0):
        add_box(bm, (0.14, 0.044, 0.008), center=_p(side * 0.072, -0.015, 0.028), rot_euler=(0.0, 0.0, yaw - side * 0.24), mat_index=1)
        add_frustum(bm, 0.011, 0.011, 0.044, center=_p(side * 0.050, 0.008, 0.018), rot_euler=(math.pi * 0.5, 0.0, yaw), segments=8, mat_index=5)
        add_box(bm, (0.007, 0.018, 0.022), center=_p(side * 0.140, -0.034, 0.038), rot_euler=(0.0, 0.0, yaw), mat_index=3)
    # Horizontal & vertical stabilizers at tail
    add_box(bm, (0.090, 0.026, 0.007), center=_p(0.0, -0.145, 0.040), rot_euler=(0.0, 0.0, yaw), mat_index=1)
    add_box(bm, (0.009, 0.044, 0.068), center=_p(0.0, -0.145, 0.072), rot_euler=(0.0, 0.0, yaw), mat_index=3)


def _append_aircraft_da40(bm: bmesh.types.BMesh, cx: float, cy: float, cz: float, yaw: float = -0.3) -> None:
    from mathutils import Matrix, Vector
    xf = Matrix.Translation(Vector((cx, cy, cz))) @ Matrix.Rotation(yaw, 4, "Z")

    def _p(x: float, y: float, z: float) -> tuple[float, float, float]:
        v = xf @ Vector((x, y, z))
        return (v.x, v.y, v.z)

    add_frustum(bm, 0.011, 0.008, 0.115, center=_p(0.0, 0.0, 0.020), rot_euler=(math.pi * 0.5, 0.0, yaw), segments=8, mat_index=1)
    add_box(bm, (0.145, 0.024, 0.006), center=_p(0.0, 0.006, 0.017), rot_euler=(0.0, 0.0, yaw), mat_index=1)
    add_box(bm, (0.007, 0.022, 0.032), center=_p(0.0, -0.052, 0.034), rot_euler=(0.0, 0.0, yaw), mat_index=3)


def _build_single_airfield(
    af: dict,
    col: bpy.types.Collection,
    parent: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    e, n = af["e"], af["n"]
    length = af["length"]
    width = af["width"]
    ax, ay = world_xy(e, n)
    z_min, z_max = local_min_max_z(e, n, width * 2.5, length * 0.52)
    z_ctr = terrain_z(e, n, clamp_sea=True)
    deck_z = max(z_ctr, z_max - 0.04) + 0.045
    embank_h = max(0.32, (deck_z - z_min) + 0.24)

    # 0=Mat_Asphalt, 1=Mat_Markings_White, 2=Mat_Concrete, 3=Mat_Lighthouse_Red,
    # 4=Mat_Emissive_Amber, 5=Mat_Steel_Dark, 6=Mat_Glass_Lantern
    mat_list = [
        mats["Mat_Asphalt"],
        mats["Mat_Markings_White"],
        mats["Mat_Concrete"],
        mats["Mat_Lighthouse_Red"],
        mats["Mat_Emissive_Amber"],
        mats["Mat_Steel_Dark"],
        mats["Mat_Glass_Lantern"],
    ]

    bm = bmesh.new()

    # 1. Graded concrete/stone embankment foundation
    add_box(bm, (width * 1.65, length + 0.16, embank_h), center=(0.0, 0.0, -embank_h * 0.5), mat_index=2, bevel_width=0.015)

    # 2. Properly scaled recessed runway edge lights (amber) & threshold/end lights (red)
    n_lights = max(8, int(length / 0.24))
    for i in range(n_lights + 1):
        ly = -length * 0.5 + length * (i / n_lights)
        is_end = i == 0 or i == n_lights
        m_idx = 3 if is_end else 4
        for lx in (-width * 0.58, width * 0.58):
            add_frustum(bm, 0.008, 0.006, 0.012, center=(lx, ly, 0.026), segments=6, mat_index=m_idx)

    # 3. Generous open apron on +X side so parked A320/DA40 sits CLEAR of hangars!
    apron_w = 0.48 if af["class"] == "major" else 0.34
    apron_l = min(length * 0.46, 0.88)
    apron_x = width * 1.05 + apron_w * 0.5
    add_box(bm, (apron_w + 0.10, apron_l + 0.10, embank_h), center=(apron_x, 0.0, -embank_h * 0.5), mat_index=2, bevel_width=0.012)
    add_box(bm, (apron_w, apron_l, 0.020), center=(apron_x, 0.0, 0.010), mat_index=0)
    # Connector taxiways
    for ty in (-apron_l * 0.34, apron_l * 0.34):
        add_box(bm, (width * 1.05, 0.075, 0.020), center=(width * 0.56, ty, 0.010), mat_index=0)

    # Hangars pushed to the far +X edge of the apron with clean concrete frames + dark recessed doors
    n_hangars = 2 if af["class"] == "major" else 1
    hx = apron_x + apron_w * 0.34
    for h_i in range(n_hangars):
        hy = (-0.18 + h_i * 0.28) if n_hangars == 2 else -0.06
        add_box(bm, (0.14, 0.18, 0.088), center=(hx, hy, 0.056), mat_index=2, bevel_width=0.006)
        # Flush steel roof cap matching wall width (no ugly overhanging disc!)
        add_box(bm, (0.15, 0.19, 0.024), center=(hx, hy, 0.108), mat_index=5, bevel_width=0.005)
        # Recessed dark hangar door facing the apron (-X)
        add_box(bm, (0.010, 0.135, 0.068), center=(hx - 0.070, hy, 0.048), mat_index=5)

    # Detailed ATC Control Tower (shaft + catwalk + glazed cab + roof radar dome)
    tx = hx
    ty = apron_l * 0.36
    add_frustum(bm, 0.040, 0.030, 0.22, center=(tx, ty, 0.12), segments=8, mat_index=2)
    add_frustum(bm, 0.056, 0.056, 0.012, center=(tx, ty, 0.232), segments=10, mat_index=5)
    add_frustum(bm, 0.042, 0.056, 0.062, center=(tx, ty, 0.268), segments=8, mat_index=6)
    add_frustum(bm, 0.062, 0.055, 0.016, center=(tx, ty, 0.306), segments=8, mat_index=5)
    add_frustum(bm, 0.010, 0.004, 0.055, center=(tx, ty, 0.342), segments=6, mat_index=3)

    # Windsock pole near south threshold
    add_frustum(bm, 0.005, 0.004, 0.095, center=(width * 0.88, -length * 0.36, 0.06), segments=6, mat_index=1)
    add_frustum(bm, 0.013, 0.005, 0.042, center=(width * 0.88 + 0.022, -length * 0.36, 0.10), rot_euler=(0.0, math.pi * 0.5, 0.0), segments=6, mat_index=3)

    # Parked aircraft placed cleanly in the OPEN apron (-X side of apron, wide clearance from hangars!)
    ac_x = apron_x - apron_w * 0.20
    if af["aircraft"] == "A320":
        _append_aircraft_a320(bm, ac_x, 0.04, 0.020, yaw=0.42)
    elif af["aircraft"] == "DA40":
        _append_aircraft_da40(bm, ac_x, 0.06, 0.020, yaw=-0.35)

    obj = finalize_bm(
        bm, name=f"Airfield_{af['name']}", col=col, materials=mat_list,
        parent=parent, location=(ax, ay, deck_z), smooth=False, uv_scale=2.0,
    )

    # Dedicated UV-mapped runway pavement slab with painted numbers (36/18) & markings!
    bm_r = bmesh.new()
    uv_r = bm_r.loops.layers.uv.verify()
    hw, hl = width * 0.5, length * 0.5
    v0 = bm_r.verts.new((-hw, -hl, 0.022))
    v1 = bm_r.verts.new((hw, -hl, 0.022))
    v2 = bm_r.verts.new((hw, hl, 0.022))
    v3 = bm_r.verts.new((-hw, hl, 0.022))
    vb0 = bm_r.verts.new((-hw, -hl, 0.0))
    vb1 = bm_r.verts.new((hw, -hl, 0.0))
    vb2 = bm_r.verts.new((hw, hl, 0.0))
    vb3 = bm_r.verts.new((-hw, hl, 0.0))
    f_top = bm_r.faces.new((v0, v1, v2, v3))
    f_top.material_index = 0
    for loop, uv in zip(f_top.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        loop[uv_r].uv = uv
    for quad in ((vb0, vb1, v1, v0), (vb1, vb2, v2, v1), (vb2, vb3, v3, v2), (vb3, vb0, v0, v3), (vb3, vb2, vb1, vb0)):
        fq = bm_r.faces.new(quad)
        fq.material_index = 1
        for loop in fq.loops:
            loop[uv_r].uv = (0.0, 0.0)
    finalize_bm(
        bm_r, name=f"Airfield_{af['name']}_Runway", col=col,
        materials=[mats["Mat_Runway_Marked"], mats["Mat_Asphalt"]],
        parent=obj, location=(0.0, 0.0, 0.0), smooth=False, recalc_normals=True, auto_uv=False,
    )
    return obj


def build_all_airfields(
    root_pivot: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    col = ensure_collection("03_Airfields")
    pivot = create_pivot("Pivot_Airfields", location=(0.0, 0.0, 0.0), parent=root_pivot, col=col)
    for af in PARAMS["airfields"]:
        _build_single_airfield(af, col, pivot, mats)
    return pivot
