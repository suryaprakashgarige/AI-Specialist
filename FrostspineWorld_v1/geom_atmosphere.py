"""
geom_atmosphere.py - Frostspine World v2.0 soft particles, volumetric volcano plume,
waterfall mist, Ember Desert dust veil, and high-altitude cloud layer:
  - Volcano Plume: REAL Cycles Principled Volume density cloud (zero solid grey spheres!)
    + GLB soft-alpha puff fallback when exporting to Unity.
  - Waterfall Mist: soft Gaussian alpha cards hovering at each floating isle fall base.
  - Ember Desert Dust Veil: subtle drifting warm haze hugging the SE canyon basin.
  - Cloud Layer: high-altitude soft cloud banks prefixed Studio_Clouds_ so they cast
    real soft shadows onto terrain without affecting specs.json bbox or leaking into GLB.
"""
from __future__ import annotations

import math

import bmesh
import bpy

from geom_utils import add_uv_sphere, create_pivot, ensure_collection, finalize_bm
from params import PARAMS, abs_pos, world_pos


def _add_billboard_card(
    bm: bmesh.types.BMesh,
    uv_layer,
    center: tuple[float, float, float],
    width: float,
    height: float,
    rot_z: float = 0.0,
    tilt_x: float = 0.0,
) -> None:
    cx, cy, cz = center
    hw, hh = width * 0.5, height * 0.5
    cz_a, sz_a = math.cos(rot_z), math.sin(rot_z)
    tx, st = math.cos(tilt_x), math.sin(tilt_x)
    corners = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
    vs = []
    for u_x, u_z in corners:
        ly = -u_z * st
        lz = u_z * tx
        px = cx + u_x * cz_a - ly * sz_a
        py = cy + u_x * sz_a + ly * cz_a
        pz = cz + lz
        vs.append(bm.verts.new((px, py, pz)))
    f = bm.faces.new(vs)
    f.material_index = 0
    for loop, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
        loop[uv_layer].uv = uv


def build_atmosphere(
    root_pivot: bpy.types.Object,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    col = ensure_collection("05_Atmosphere_FX")
    vol_pivot = bpy.data.objects.get("Pivot_Volcano") or create_pivot("Pivot_Atmosphere", location=(0.0, 0.0, 0.0), parent=root_pivot, col=col)

    # 1. Volcano Plume (REAL volumetric Principled Volume cloud lobes drifting downwind!)
    vol = PARAMS["volcano"]
    vol_obj = None
    n_lobes = 9
    for i in range(n_lobes):
        k = i / (n_lobes - 1)
        px = (k * k) * vol["plume_drift_x"] + math.sin(i * 2.1) * 0.24 * k
        py = math.cos(i * 1.8) * 0.22 * k + k * 0.55
        pz = 0.28 + k * vol["plume_height"]
        rad = 0.42 + k * 1.05
        bm_v = bmesh.new()
        add_uv_sphere(
            bm_v, radius=rad, center=(0.0, 0.0, 0.0),
            scale=(1.32, 1.02, 0.78), rot_euler=(0.0, 0.0, i * 0.5),
            u_segments=14, v_segments=10, mat_index=0,
        )
        lobe = finalize_bm(
            bm_v, name=f"FX_Volcano_Plume_{i}", col=col,
            materials=[mats["Mat_Volcano_Volume"]], parent=vol_pivot,
            location=(px, py, pz), smooth=True, uv_scale=0.5,
        )
        vol_obj = lobe
    # Soft particle alpha cards for Unity GLB export (hidden during Cycles renders)
    bm_c = bmesh.new()
    uv_c = bm_c.loops.layers.uv.verify()
    for i in range(12):
        k = i / 11.0
        px = (k * k) * vol["plume_drift_x"] + math.sin(i * 2.4) * 0.20 * k
        py = math.cos(i * 1.7) * 0.20 * k + k * 0.50
        pz = 0.22 + k * vol["plume_height"]
        sz = 0.95 + k * 2.10
        _add_billboard_card(bm_c, uv_c, (px, py, pz), sz, sz * 0.85, rot_z=0.55 + i * 0.4, tilt_x=0.45)
    cards_obj = finalize_bm(
        bm_c, name="FX_Volcano_Plume_Cards", col=col,
        materials=[mats["Mat_Volcano_Plume"]], parent=vol_pivot,
        smooth=True, recalc_normals=False, auto_uv=False,
    )
    cards_obj.hide_render = True
    cards_obj.hide_viewport = True

    # 2. Soft mist puffs under each Floating Isle waterfall
    bm_m = bmesh.new()
    uv_m = bm_m.loops.layers.uv.verify()
    for isle in PARAMS["floating_isles"]:
        ix, iy, iz = abs_pos(isle["e"], isle["n"], isle["abs_y"])
        wf_h = isle["waterfall_h"] * 0.88
        r = isle["radius"]
        for m_i in range(4):
            off_z = m_i * 0.26 - 0.15
            off_x = r * 1.05 + math.sin(m_i * 2.1) * 0.18
            off_y = math.cos(m_i * 1.7) * 0.20
            sz = 0.85 + m_i * 0.35
            _add_billboard_card(bm_m, uv_m, (ix + off_x, iy + off_y, iz - wf_h + off_z), sz, sz * 0.65, rot_z=m_i * 0.8, tilt_x=0.5)
    finalize_bm(
        bm_m, name="FX_Waterfall_Mist", col=col,
        materials=[mats["Mat_Mist_Puff"]], parent=root_pivot,
        smooth=True, recalc_normals=False, auto_uv=False,
    )

    # 3. Ember Desert subtle warm drifting dust veil (SE canyon basin)
    bm_d = bmesh.new()
    uv_d = bm_d.loops.layers.uv.verify()
    for d_i, (de, dn, w, h) in enumerate(((46.0, 17.0, 10.0, 7.0), (52.0, 14.0, 11.0, 8.0), (49.0, 21.0, 9.0, 6.5))):
        dx, dy, dz = world_pos(de, dn, lift=0.55 + d_i * 0.18, clamp_sea=True)
        _add_billboard_card(bm_d, uv_d, (dx, dy, dz), w, h, rot_z=d_i * 0.9, tilt_x=1.42)
    dust_obj = finalize_bm(
        bm_d, name="FX_Desert_Dust", col=col,
        materials=[mats["Mat_Desert_Dust"]], parent=root_pivot,
        smooth=True, recalc_normals=False, auto_uv=False,
    )
    dust_obj.visible_shadow = False

    # 4. High-altitude scattered cloud layer (Studio_Clouds_ prefix: casts real soft shadows, excluded from bbox/GLB!)
    cloud_col = ensure_collection("99_Studio")
    bm_cl = bmesh.new()
    uv_cl = bm_cl.loops.layers.uv.verify()
    cloud_banks = (
        (-25.0, 22.0, 16.4, 13.0, 9.0),
        (24.0, 24.0, 16.8, 13.0, 9.0),
        (27.0, -24.0, 16.0, 12.0, 8.5),
    )
    for c_i, (cx, cy, cz, cw, ch) in enumerate(cloud_banks):
        for p_i in range(3):
            ox = (p_i - 1) * cw * 0.24
            oy = math.sin(c_i + p_i * 2.0) * ch * 0.18
            oz = p_i * 0.22
            _add_billboard_card(bm_cl, uv_cl, (cx + ox, cy + oy, cz + oz), cw * (0.72 + 0.12 * p_i), ch * 0.78, rot_z=c_i * 0.65 + p_i * 0.3, tilt_x=1.52)
    cl_obj = finalize_bm(
        bm_cl, name="Studio_Clouds_Layer", col=cloud_col,
        materials=[mats["Mat_Cloud_Soft"]], smooth=True, recalc_normals=False, auto_uv=False,
    )
    cl_obj.visible_camera = True
    cl_obj.visible_shadow = True

    return vol_obj
