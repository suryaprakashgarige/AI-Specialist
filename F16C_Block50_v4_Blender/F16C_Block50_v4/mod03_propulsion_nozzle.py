"""
mod03_propulsion_nozzle.py — Photoreal GE F110-GE-129 convergent-divergent
turkey-feather exhaust nozzle (parked cold configuration — NO orange orb!):
  - 15 beveled carbon-titanium outer petals with stiffening ribs
  - 15 recessed heat-blued metallic seal flaps
  - 15 hydraulic actuator pushrods & articulated shroud collar
  - 30 corrugated soot-stained off-white ceramic afterburner liner staves
  - 3 concentric flameholder rings + 12 radial V-gutter spraybars + 24-blade turbine
  - Flight-sim Afterburner_Plume rig node parked cleanly scaled to 0.001
"""
from __future__ import annotations

import math
import bpy

import params as P
from blender_core import (
    create_pivot_empty,
    ensure_collection,
    group_with_origin,
    make_box,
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

    # 1. Smooth Oval-to-Round Aft Transition Collar (exact aft fuselage ellipse -> circular shroud, zero step!)
    wc_a, wl_a, zt_a, zb_a = P.fuselage_envelope_at(y0)
    z_mid_a = 0.5 * (zt_a + zb_a)
    lerx_a = max(0.0, wl_a - wc_a)
    # 1. Smooth Oval-to-Round Aft Transition Collar starting CLEANLY at y0=-6.34 (zero z-fighting overlap!)
    trans_rings = []
    for k_t, (yt, blend) in enumerate(((y0 + 0.002, 0.0), (y0 - 0.025, 0.28), (y0 - 0.055, 0.65), (y0 - 0.085, 0.92), (y0 - 0.11, 1.0))):
        wc_t, wl_t, zt_t, zb_t = P.fuselage_envelope_at(y0)
        zm_t = 0.5 * (zt_t + zb_t)
        lx_t = max(0.0, wl_t - wc_t)
        ring_t = []
        for i in range(64):
            theta = 2.0 * math.pi * i / 64
            st, ct = math.sin(theta), math.cos(theta)
            xf = wc_t * st + (math.copysign(lx_t * (abs(st) ** 4.8) * (1.0 - 0.25 * max(0.0, -ct)), st) if abs(st) > 1e-6 else 0.0)
            zf = zm_t + ((zt_t - zm_t) * (ct ** 0.92) if ct >= 0.0 else -(zm_t - zb_t) * ((-ct) ** 0.96))
            xc = (r0 + 0.006) * st
            zc_c = zc + (r0 + 0.006) * ct
            bs = blend * blend * (3.0 - 2.0 * blend)
            ring_t.append((xf * (1.0 - bs) + xc * bs, yt, zf * (1.0 - bs) + zc_c * bs))
        trans_rings.append(ring_t)
    make_loft_object(
        "F16_Nozzle_Transition_Collar", trans_rings, col, mats["nozzle_outer"], cap_start=False, cap_end=False, smooth=True
    )
    shroud_rings = []
    for y, r in [(y0 - 0.11, r0 + 0.006), (ym + 0.04, rm + 0.046), (ym, rm + 0.038)]:
        shroud_rings.append([
            (r * math.cos(2.0 * math.pi * i / 64), y, zc + r * math.sin(2.0 * math.pi * i / 64))
            for i in range(64)
        ])
    make_loft_object(
        "F16_Nozzle_Fixed_Shroud", shroud_rings, col, mats["nozzle_outer"], cap_start=False, cap_end=False, smooth=True
    )

    # 2. Deep Soot-Stained Afterburner Tunnel + 30 Corrugated Ceramic Liner Staves
    tunnel_rings = []
    for y, r in [(y0 + 1.35, rm * 0.84), (y0 + 0.25, rm * 0.85), (ym, r1 * 0.90), (y1 + 0.08, r1 * 0.87)]:
        tunnel_rings.append([
            (r * math.cos(2.0 * math.pi * i / 48), y, zc + r * math.sin(2.0 * math.pi * i / 48))
            for i in range(48)
        ])
    make_loft_object(
        "F16_Afterburner_Liner_Outer", tunnel_rings, col, mats["nozzle_soot"], cap_start=True, cap_end=False, smooth=True
    )

    # 30 ribbed off-white / dark-soot alternating GE F110 ceramic staves inside the pipe
    for ks in range(30):
        ang = 2.0 * math.pi * ks / 30
        a0, a1 = ang - 0.075, ang + 0.075
        r_f = rm * 0.835
        r_r = r1 * 0.865
        mat_stave = mats["nozzle_ceramic"] if (ks % 2 == 0) else mats["nozzle_soot"]
        stave_rings = [
            [(r_f * math.cos(a0), y0 + 1.20, zc + r_f * math.sin(a0)),
             (r_f * math.cos(a1), y0 + 1.20, zc + r_f * math.sin(a1)),
             ((r_f - 0.012) * math.cos(a1), y0 + 1.20, zc + (r_f - 0.012) * math.sin(a1)),
             ((r_f - 0.012) * math.cos(a0), y0 + 1.20, zc + (r_f - 0.012) * math.sin(a0))],
            [(r_r * math.cos(a0), y1 + 0.11, zc + r_r * math.sin(a0)),
             (r_r * math.cos(a1), y1 + 0.11, zc + r_r * math.sin(a1)),
             ((r_r - 0.012) * math.cos(a1), y1 + 0.11, zc + (r_r - 0.012) * math.sin(a1)),
             ((r_r - 0.012) * math.cos(a0), y1 + 0.11, zc + (r_r - 0.012) * math.sin(a0))],
        ]
        make_loft_object(f"F16_Ceramic_Stave_{ks+1:02d}", stave_rings, col, mat_stave, cap_start=True, cap_end=True, smooth=False)

    # Deep Turbine Centerbody Cone + 3 Concentric Flameholder Rings + 12 Radial Spraybars + 24 Turbine Blades
    make_tube_segment("F16_Turbine_Centerbody", (0.0, y0 + 1.25, zc), (0.0, y0 + 0.35, zc), 0.17, 0.035, col, mats["nozzle_soot"], segments=24)
    for r_fh in (0.19, 0.28, 0.36):
        fh_rings = []
        for dy in (0.72, 0.65):
            fh_rings.append([
                (r_fh * math.cos(2.0 * math.pi * i / 32), y0 + dy, zc + r_fh * math.sin(2.0 * math.pi * i / 32))
                for i in range(32)
            ])
        make_loft_object(f"F16_Flameholder_Ring_{int(r_fh*100)}", fh_rings, col, mats["nozzle_seal"], cap_start=False, cap_end=False, smooth=False)
    for kr in range(12):
        ang = 2.0 * math.pi * kr / 12
        make_tube_segment(
            f"F16_Spraybar_{kr+1:02d}",
            (0.11 * math.cos(ang), y0 + 0.68, zc + 0.11 * math.sin(ang)),
            (0.39 * math.cos(ang), y0 + 0.68, zc + 0.39 * math.sin(ang)),
            0.012,
            0.009,
            col,
            mats["nozzle_soot"],
            segments=8,
        )
    for kb in range(24):
        ang = 2.0 * math.pi * kb / 24
        make_box(
            f"F16_Turbine_Blade_{kb+1:02d}",
            (0.26 * math.cos(ang), y0 + 1.05, zc + 0.26 * math.sin(ang)),
            (0.010, 0.08, 0.19),
            col,
            mats["nozzle_seal"],
            rot_euler=(math.radians(28.0), ang, 0.0),
        )

    # 3. Articulated 15-Petal Beveled Turkey Feathers + Stiffening Ribs + Seals + Actuator Pushrods
    iris_piv = create_pivot_empty("Nozzle_Iris_Pivot", (0.0, ym, zc), col, size=0.25)
    petal_objs: list[bpy.types.Object] = []
    dtheta = 2.0 * math.pi / n_petals
    half_ang = 0.45 * dtheta

    for k in range(n_petals):
        ang = k * dtheta
        r_out_0, r_in_0 = rm + 0.036, rm + 0.018
        r_out_1, r_in_1 = r1 + 0.016, r1 + 0.005
        a0, a1 = ang - half_ang, ang + half_ang
        a0_m, a1_m = ang - 0.72 * half_ang, ang + 0.72 * half_ang
        a0_t, a1_t = ang - 0.80 * half_ang, ang + 0.80 * half_ang
        a0_tm, a1_tm = ang - 0.55 * half_ang, ang + 0.55 * half_ang

        # 6-point beveled outer carbon-titanium turkey feather profile
        ring_front = [
            ((r_out_0 - 0.006) * math.cos(a0), ym, zc + (r_out_0 - 0.006) * math.sin(a0)),
            (r_out_0 * math.cos(a0_m), ym, zc + r_out_0 * math.sin(a0_m)),
            (r_out_0 * math.cos(a1_m), ym, zc + r_out_0 * math.sin(a1_m)),
            ((r_out_0 - 0.006) * math.cos(a1), ym, zc + (r_out_0 - 0.006) * math.sin(a1)),
            (r_in_0 * math.cos(a1), ym, zc + r_in_0 * math.sin(a1)),
            (r_in_0 * math.cos(a0), ym, zc + r_in_0 * math.sin(a0)),
        ]
        ring_rear = [
            ((r_out_1 - 0.005) * math.cos(a0_t), y1, zc + (r_out_1 - 0.005) * math.sin(a0_t)),
            (r_out_1 * math.cos(a0_tm), y1, zc + r_out_1 * math.sin(a0_tm)),
            (r_out_1 * math.cos(a1_tm), y1, zc + r_out_1 * math.sin(a1_tm)),
            ((r_out_1 - 0.005) * math.cos(a1_t), y1, zc + (r_out_1 - 0.005) * math.sin(a1_t)),
            (r_in_1 * math.cos(a1_t), y1, zc + r_in_1 * math.sin(a1_t)),
            (r_in_1 * math.cos(a0_t), y1, zc + r_in_1 * math.sin(a0_t)),
        ]
        petal_objs.append(
            make_loft_object(
                f"F16_Nozzle_Petal_{k+1:02d}", [ring_front, ring_rear], col, mats["nozzle_outer"], cap_start=True, cap_end=True, smooth=False, uv_scale=1.6
            )
        )
        # Sleek tapered aerodynamic actuator fairing pods anchored cleanly onto shroud & petal
        r_act0 = r_out_0 + 0.016
        r_act1 = r_out_0 + 0.004
        petal_objs.append(
            make_tube_segment(
                f"F16_Nozzle_Clevis_{k+1:02d}",
                ((r_act0 - 0.005) * math.cos(ang), ym + 0.18, zc + (r_act0 - 0.005) * math.sin(ang)),
                ((r_act0 - 0.005) * math.cos(ang), ym + 0.09, zc + (r_act0 - 0.005) * math.sin(ang)),
                0.010,
                0.017,
                col,
                mats["nozzle_outer"],
                segments=12,
            )
        )
        petal_objs.append(
            make_tube_segment(
                f"F16_Nozzle_HingeLug_{k+1:02d}",
                ((r_act1 - 0.003) * math.cos(ang), ym - 0.21, zc + (r_act1 - 0.003) * math.sin(ang)),
                ((r_act1 - 0.003) * math.cos(ang), ym - 0.30, zc + (r_act1 - 0.003) * math.sin(ang)),
                0.013,
                0.006,
                col,
                mats["nozzle_outer"],
                segments=12,
            )
        )
        petal_objs.append(
            make_tube_segment(
                f"F16_Nozzle_Actuator_{k+1:02d}",
                (r_act0 * math.cos(ang), ym + 0.13, zc + r_act0 * math.sin(ang)),
                (r_act1 * math.cos(ang), ym - 0.24, zc + r_act1 * math.sin(ang)),
                0.011,
                0.008,
                col,
                mats["metal_alu"],
                segments=10,
            )
        )

        # Secondary recessed heat-blued seal flap bridging gap between outer feathers
        ang_s = ang + 0.5 * dtheta
        sa0, sa1 = ang_s - 0.26 * dtheta, ang_s + 0.26 * dtheta
        sr_out_0, sr_in_0 = rm + 0.014, rm - 0.002
        sr_out_1, sr_in_1 = r1 - 0.002, r1 - 0.014
        s_front = [
            (sr_out_0 * math.cos(sa0), ym - 0.01, zc + sr_out_0 * math.sin(sa0)),
            (sr_out_0 * math.cos(sa1), ym - 0.01, zc + sr_out_0 * math.sin(sa1)),
            (sr_in_0 * math.cos(sa1), ym - 0.01, zc + sr_in_0 * math.sin(sa1)),
            (sr_in_0 * math.cos(sa0), ym - 0.01, zc + sr_in_0 * math.sin(sa0)),
        ]
        s_rear = [
            (sr_out_1 * math.cos(sa0), y1 + 0.025, zc + sr_out_1 * math.sin(sa0)),
            (sr_out_1 * math.cos(sa1), y1 + 0.025, zc + sr_out_1 * math.sin(sa1)),
            (sr_in_1 * math.cos(sa1), y1 + 0.025, zc + sr_in_1 * math.sin(sa1)),
            (sr_in_1 * math.cos(sa0), y1 + 0.025, zc + sr_in_1 * math.sin(sa0)),
        ]
        petal_objs.append(
            make_loft_object(
                f"F16_Nozzle_Seal_{k+1:02d}", [s_front, s_rear], col, mats["nozzle_seal"], cap_start=True, cap_end=True, smooth=True, uv_scale=1.6
            )
        )

    group_with_origin(iris_piv, petal_objs)
    pivots["Nozzle_Iris_Pivot"] = iris_piv

    # 4. Flight-Sim Toggleable Afterburner Plume (Parked COLD -> scale 0.001 so zero orange orb!)
    ab_piv = create_pivot_empty("Afterburner_Plume", (0.0, y1 + 0.14, zc), col, size=0.20)
    plume_rings = []
    for y, r in [(y1 + 0.14, r1 * 0.65), (y1 + 0.04, r1 * 0.58), (y1 + 0.005, r1 * 0.10)]:
        plume_rings.append([
            (r * math.cos(2.0 * math.pi * i / 20), y, zc + r * math.sin(2.0 * math.pi * i / 20))
            for i in range(20)
        ])
    plume_mesh = make_loft_object(
        "F16_Afterburner_Plume_Mesh", plume_rings, col, mats["afterburner"], cap_start=False, cap_end=True, smooth=True, single_sided=True
    )
    group_with_origin(ab_piv, [plume_mesh])
    ab_piv.scale = (0.001, 0.001, 0.001)
    pivots["Afterburner_Plume"] = ab_piv

    return pivots
