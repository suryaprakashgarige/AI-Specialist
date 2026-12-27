"""
mod03_propulsion_nozzle.py — GE F110-GE-129 convergent-divergent turkey-feather
exhaust nozzle (15 outer carbon-titanium petals + 15 recessed inner seal flaps),
recessed heat-tinted afterburner duct liner, flameholder rings, and flight-sim
controllable Afterburner_Plume node.
"""
from __future__ import annotations

import math
import bpy

import params as P
from blender_core import (
    create_pivot_empty,
    ensure_collection,
    group_with_origin,
    make_loft_object,
    make_tube_segment,
)


def build_propulsion_nozzle(mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    col = ensure_collection("03_Propulsion_Nozzle")
    y0 = P.PARAMS["nozzle_y_front"]
    y1 = P.PARAMS["nozzle_y_exit"]
    ym = y0 + 0.36 * (y1 - y0)
    zc = P.PARAMS["z_nozzle_cl"]
    r0 = P.PARAMS["nozzle_r_front"]
    rm = P.PARAMS["nozzle_r_throat"]
    r1 = P.PARAMS["nozzle_r_exit"]
    n_petals = P.PARAMS["nozzle_petal_count"]

    pivots: dict[str, bpy.types.Object] = {}

    # 1. Fixed Aft Engine Shroud Collar (y0 -> ym)
    shroud_rings = []
    for y, r in [(y0 + 0.06, r0 + 0.015), (y0, r0), (ym, rm + 0.036)]:
        shroud_rings.append([
            (r * math.cos(2.0 * math.pi * i / 36), y, zc + r * math.sin(2.0 * math.pi * i / 36))
            for i in range(36)
        ])
    make_loft_object(
        "F16_Nozzle_Fixed_Shroud", shroud_rings, col, mats["nozzle_outer"], cap_start=True, cap_end=False, smooth=True
    )

    # 2. Recessed Inner Afterburner Liner (stops cleanly INSIDE nozzle exit lip!)
    liner_rings = []
    for y, r in [(y0 + 0.90, rm * 0.85), (y0, rm * 0.85), (ym, r1 * 0.91), (y1 + 0.09, r1 * 0.88)]:
        liner_rings.append([
            (r * math.cos(2.0 * math.pi * i / 30), y, zc + r * math.sin(2.0 * math.pi * i / 30))
            for i in range(30)
        ])
    make_loft_object(
        "F16_Afterburner_Liner", liner_rings, col, mats["nozzle_inner"], cap_start=True, cap_end=False, smooth=True
    )

    # Central turbine exhaust bullet & dual flameholder rings
    make_tube_segment(
        "F16_Turbine_Centerbody",
        (0.0, y0 + 0.85, zc),
        (0.0, y0 + 0.12, zc),
        0.16,
        0.04,
        col,
        mats["nozzle_inner"],
        segments=18,
    )
    for r_fh in (0.22, 0.34):
        fh_rings = []
        for dy in (0.50, 0.44):
            fh_rings.append([
                (r_fh * math.cos(2.0 * math.pi * i / 24), y0 + dy, zc + r_fh * math.sin(2.0 * math.pi * i / 24))
                for i in range(24)
            ])
        make_loft_object(
            f"F16_Flameholder_{int(r_fh*100)}", fh_rings, col, mats["dark_trim"], cap_start=False, cap_end=False, smooth=False
        )

    # 3. Articulated 15-Petal Turkey-Feather Nozzle + 15 Recessed Seal Flaps
    iris_piv = create_pivot_empty("Nozzle_Iris_Pivot", (0.0, ym, zc), col, size=0.25)
    petal_objs: list[bpy.types.Object] = []
    dtheta = 2.0 * math.pi / n_petals
    half_ang = 0.44 * dtheta

    for k in range(n_petals):
        ang = k * dtheta
        # Primary outer carbon-titanium turkey feather
        r_out_start = rm + 0.036
        r_in_start = rm + 0.012
        r_out_end = r1 + 0.018
        r_in_end = r1 - 0.005
        a0, a1 = ang - half_ang, ang + half_ang
        a0_tip, a1_tip = ang - 0.80 * half_ang, ang + 0.80 * half_ang

        ring_front = [
            (r_out_start * math.cos(a0), ym, zc + r_out_start * math.sin(a0)),
            (r_out_start * math.cos(a1), ym, zc + r_out_start * math.sin(a1)),
            (r_in_start * math.cos(a1), ym, zc + r_in_start * math.sin(a1)),
            (r_in_start * math.cos(a0), ym, zc + r_in_start * math.sin(a0)),
        ]
        ring_rear = [
            (r_out_end * math.cos(a0_tip), y1, zc + r_out_end * math.sin(a0_tip)),
            (r_out_end * math.cos(a1_tip), y1, zc + r_out_end * math.sin(a1_tip)),
            (r_in_end * math.cos(a1_tip), y1, zc + r_in_end * math.sin(a1_tip)),
            (r_in_end * math.cos(a0_tip), y1, zc + r_in_end * math.sin(a0_tip)),
        ]
        petal = make_loft_object(
            f"F16_Nozzle_Petal_{k+1:02d}",
            [ring_front, ring_rear],
            col,
            mats["nozzle_outer"],
            cap_start=True,
            cap_end=True,
            smooth=False,
            uv_scale=1.5,
        )
        petal_objs.append(petal)

        # Secondary recessed titanium seal flap bridging the inter-petal gap
        ang_s = ang + 0.5 * dtheta
        sa0, sa1 = ang_s - 0.24 * dtheta, ang_s + 0.24 * dtheta
        sr_out_0, sr_in_0 = rm + 0.014, rm - 0.002
        sr_out_1, sr_in_1 = r1 - 0.002, r1 - 0.016
        s_front = [
            (sr_out_0 * math.cos(sa0), ym - 0.01, zc + sr_out_0 * math.sin(sa0)),
            (sr_out_0 * math.cos(sa1), ym - 0.01, zc + sr_out_0 * math.sin(sa1)),
            (sr_in_0 * math.cos(sa1), ym - 0.01, zc + sr_in_0 * math.sin(sa1)),
            (sr_in_0 * math.cos(sa0), ym - 0.01, zc + sr_in_0 * math.sin(sa0)),
        ]
        s_rear = [
            (sr_out_1 * math.cos(sa0), y1 + 0.02, zc + sr_out_1 * math.sin(sa0)),
            (sr_out_1 * math.cos(sa1), y1 + 0.02, zc + sr_out_1 * math.sin(sa1)),
            (sr_in_1 * math.cos(sa1), y1 + 0.02, zc + sr_in_1 * math.sin(sa1)),
            (sr_in_1 * math.cos(sa0), y1 + 0.02, zc + sr_in_1 * math.sin(sa0)),
        ]
        seal = make_loft_object(
            f"F16_Nozzle_Seal_{k+1:02d}",
            [s_front, s_rear],
            col,
            mats["nozzle_inner"],
            cap_start=True,
            cap_end=True,
            smooth=False,
            uv_scale=1.5,
        )
        petal_objs.append(seal)

    group_with_origin(iris_piv, petal_objs)
    pivots["Nozzle_Iris_Pivot"] = iris_piv

    # 4. Flight-Sim Toggleable Afterburner Plume Node (parked cleanly inside exit lip)
    ab_piv = create_pivot_empty("Afterburner_Plume", (0.0, y1 + 0.14, zc), col, size=0.20)
    plume_rings = []
    for y, r in [(y1 + 0.14, r1 * 0.68), (y1 + 0.05, r1 * 0.60), (y1 + 0.005, r1 * 0.12)]:
        plume_rings.append([
            (r * math.cos(2.0 * math.pi * i / 20), y, zc + r * math.sin(2.0 * math.pi * i / 20))
            for i in range(20)
        ])
    plume_mesh = make_loft_object(
        "F16_Afterburner_Plume_Mesh",
        plume_rings,
        col,
        mats["afterburner"],
        cap_start=False,
        cap_end=True,
        smooth=True,
        single_sided=True,
    )
    group_with_origin(ab_piv, [plume_mesh])
    pivots["Afterburner_Plume"] = ab_piv

    return pivots
