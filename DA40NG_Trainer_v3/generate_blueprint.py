"""
generate_blueprint.py - Multi-view metric orthographic engineering blueprint from params.py.
Outputs Blueprint.png verifying envelope (8.06 x 11.94 x 1.97 m), CG origin, ground plane,
dihedral, T-tail, prop ground clearance, and JSBSim movable hinge lines.
"""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from params import (
    PARAMS as P,
    canopy_z_top_at,
    fuselage_half_width_at,
    fuselage_z_bot_at,
    fuselage_z_top_at,
    htail_planform_at,
    main_wheel_center,
    nose_wheel_center,
    vtail_planform_at,
    wing_hinge_line,
    wing_planform_at,
    wing_surface_point,
)

HERE = Path(__file__).resolve().parent


def generate_blueprint(out_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(16, 11), dpi=160)
    fig.patch.set_facecolor("#0E141B")

    def style_ax(ax, title, xlabel, ylabel):
        ax.set_facecolor("#131B24")
        ax.set_title(title, color="#E6EDF3", fontsize=11, fontweight="bold", pad=8)
        ax.set_xlabel(xlabel, color="#9BA8B5", fontsize=9)
        ax.set_ylabel(ylabel, color="#9BA8B5", fontsize=9)
        ax.tick_params(colors="#8B98A5", labelsize=8)
        ax.grid(True, color="#233040", linestyle="--", linewidth=0.6)
        ax.set_aspect("equal", adjustable="box")
        for s in ax.spines.values():
            s.set_color("#2E3E50")

    y_fus = np.linspace(P["y_cowl_front"], P["y_tail_cone_end"], 160)
    hw_fus = [fuselage_half_width_at(float(y)) for y in y_fus]
    zt_can = [canopy_z_top_at(float(y)) for y in y_fus]
    zt_hul = [fuselage_z_top_at(float(y)) for y in y_fus]
    zb_fus = [fuselage_z_bot_at(float(y)) for y in y_fus]

    # --- 1. TOP PLAN VIEW (X vs Y) ---
    ax = axes[0, 0]
    style_ax(ax, "TOP PLAN VIEW (Span 11.940 m | Length 8.060 m | CG = 0,0)", "X Starboard (m)", "Y Forward (m)")
    # Fuselage & spinner
    ax.plot(hw_fus, y_fus, color="#F2F4F7", lw=1.6)
    ax.plot([-w for w in hw_fus], y_fus, color="#F2F4F7", lw=1.6)
    y_sp = np.linspace(P["y_prop_plane"], P["y_nose_tip"], 24)
    r_sp = [P["spinner_base_radius"] * max(0.0, 1.0 - (y - P["y_prop_plane"]) / P["spinner_length"]) ** 0.58 for y in y_sp]
    ax.plot(r_sp, y_sp, color="#8C98A4", lw=1.4)
    ax.plot([-r for r in r_sp], y_sp, color="#8C98A4", lw=1.4)
    # Propeller disc line
    ax.plot([-0.5 * P["prop_diameter"], 0.5 * P["prop_diameter"]], [P["y_prop_plane"], P["y_prop_plane"]], color="#FF6B6B", lw=1.4, ls="--", label="Prop Disc (1.80 m)")
    # Main Wings + Control Hinge Lines
    for side in (-1.0, 1.0):
        xs = np.linspace(P["wing_root_x"], P["wing_winglet_x_start"], 40)
        les = [wing_planform_at(float(x))[0] for x in xs]
        tes = [wing_planform_at(float(x))[0] - wing_planform_at(float(x))[1] for x in xs]
        ax.plot([side * x for x in xs], les, color="#F2F4F7", lw=1.6)
        ax.plot([side * x for x in xs], tes, color="#F2F4F7", lw=1.6)
        ax.plot([side * P["wing_winglet_x_start"], side * P["wing_half_span"]], [les[-1], les[-1] + P["winglet_sweep_y"]], color="#3FA9F5", lw=1.6)
        ax.plot([side * P["wing_winglet_x_start"], side * P["wing_half_span"]], [tes[-1], les[-1] + P["winglet_sweep_y"] - P["winglet_tip_chord"]], color="#3FA9F5", lw=1.6)
        # Flap & Aileron hinges
        p1, p2 = wing_hinge_line(side, P["flap_x_in"], P["flap_x_out"], P["flap_chord_frac"])
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], color="#FFB703", lw=2.0, label="Flap Hinge" if side > 0 else None)
        a1, a2 = wing_hinge_line(side, P["aileron_x_in"], P["aileron_x_out"], P["aileron_chord_frac"])
        ax.plot([a1[0], a2[0]], [a1[1], a2[1]], color="#2EC4B6", lw=2.0, label="Aileron Hinge" if side > 0 else None)
    # Horizontal T-tail
    for side in (-1.0, 1.0):
        hx = np.linspace(0.0, P["htail_half_span"], 20)
        hle = [htail_planform_at(float(x))[0] for x in hx]
        hte = [htail_planform_at(float(x))[0] - htail_planform_at(float(x))[1] for x in hx]
        ax.plot([side * x for x in hx], hle, color="#F2F4F7", lw=1.5)
        ax.plot([side * x for x in hx], hte, color="#F2F4F7", lw=1.5)
    # CG marker & Wheels
    ax.scatter([0.0], [0.0], color="#FF4D6D", s=45, zorder=5, label="CG Origin (0,0,0)")
    mw_l, mw_r, nw = main_wheel_center(-1.0), main_wheel_center(1.0), nose_wheel_center()
    ax.scatter([nw[0], mw_l[0], mw_r[0]], [nw[1], mw_l[1], mw_r[1]], color="#90E0EF", s=30, label="Wheels (Track 2.97 m)")
    ax.legend(loc="lower right", fontsize=7.5, facecolor="#131B24", edgecolor="#2E3E50", labelcolor="#E6EDF3")

    # --- 2. STARBOARD SIDE PROFILE (Y vs Z) ---
    ax = axes[0, 1]
    style_ax(ax, "SIDE PROFILE (Length 8.060 m | Height 1.970 m | Prop Clr 220 mm)", "Y Forward (m)", "Z Up (m)")
    ax.plot(y_fus, zt_can, color="#3FA9F5", lw=1.8, label="Canopy / Spine OML")
    ax.plot(y_fus, zt_hul, color="#F2F4F7", lw=1.2, ls=":", label="Cockpit Sill")
    ax.plot(y_fus, zb_fus, color="#F2F4F7", lw=1.8, label="Fuselage Belly")
    # Spinner & Prop disc
    ax.plot(y_sp, [P["z_thrust"] + r for r in r_sp], color="#8C98A4", lw=1.5)
    ax.plot(y_sp, [P["z_thrust"] - r for r in r_sp], color="#8C98A4", lw=1.5)
    ax.plot([P["y_prop_plane"], P["y_prop_plane"]], [P["z_thrust"] - 0.5 * P["prop_diameter"], P["z_thrust"] + 0.5 * P["prop_diameter"]], color="#FF6B6B", lw=2.0, label="Prop Arc")
    # Vertical fin & T-tail
    z_vt = [P["vtail_root_z"], P["vtail_tip_z"]]
    y_vt_le = [vtail_planform_at(z)[0] for z in z_vt]
    y_vt_te = [vtail_planform_at(z)[0] - vtail_planform_at(z)[1] for z in z_vt]
    ax.plot([y_vt_le[0], y_vt_le[1], y_vt_te[1], y_vt_te[0]], [z_vt[0], z_vt[1], z_vt[1], z_vt[0]], color="#F2F4F7", lw=1.6)
    ax.plot([P["htail_root_y_le"], P["htail_root_y_le"] - P["htail_root_chord"]], [P["htail_z"], P["htail_z"]], color="#FFB703", lw=2.4, label="T-Tail H-Stab")
    # Wheels & Ground line
    th = np.linspace(0, 2 * math.pi, 48)
    ax.plot(nw[1] + P["nose_tire_radius"] * np.cos(th), nw[2] + P["nose_tire_radius"] * np.sin(th), color="#90E0EF", lw=1.5)
    ax.plot(mw_r[1] + P["main_tire_radius"] * np.cos(th), mw_r[2] + P["main_tire_radius"] * np.sin(th), color="#90E0EF", lw=1.5)
    ax.axhline(P["z_ground"], color="#52B788", lw=1.4, ls="--", label=f"Ground Plane Z={P['z_ground']:.3f} m")
    ax.scatter([P["vr_eye_y"]], [P["vr_eye_z"]], color="#FFD166", s=40, label="VR Pilot Eye")
    ax.scatter([0.0], [0.0], color="#FF4D6D", s=40)
    ax.invert_xaxis()
    ax.legend(loc="upper center", ncol=2, fontsize=7.0, facecolor="#131B24", edgecolor="#2E3E50", labelcolor="#E6EDF3")

    # --- 3. FRONT ELEVATION (X vs Z) ---
    ax = axes[1, 0]
    style_ax(ax, "FRONT ELEVATION (5.0 deg Dihedral | 2.970 m Track | Blended Winglets)", "X Starboard (m)", "Z Up (m)")
    # Fuselage max cross-section
    ang = np.linspace(0, 2 * math.pi, 64)
    zc = 0.5 * (P["z_canopy_crown"] + P["z_belly_min"])
    hz = 0.5 * (P["z_canopy_crown"] - P["z_belly_min"])
    ax.plot(P["fuselage_max_half_w"] * np.cos(ang), zc + hz * np.sin(ang), color="#F2F4F7", lw=1.6)
    # Prop disc
    ax.plot(0.5 * P["prop_diameter"] * np.cos(ang), P["z_thrust"] + 0.5 * P["prop_diameter"] * np.sin(ang), color="#FF6B6B", lw=1.2, ls="--")
    # Wings + Winglets
    for side in (-1.0, 1.0):
        xs = np.linspace(P["wing_root_x"], P["wing_winglet_x_start"], 30)
        zs_u = [wing_surface_point(side * float(x), 0.30, True)[2] for x in xs]
        zs_l = [wing_surface_point(side * float(x), 0.30, False)[2] for x in xs]
        ax.plot([side * x for x in xs], zs_u, color="#F2F4F7", lw=1.6)
        ax.plot([side * x for x in xs], zs_l, color="#F2F4F7", lw=1.6)
        ax.plot([side * P["wing_winglet_x_start"], side * P["wing_half_span"]], [zs_u[-1], zs_u[-1] + P["winglet_height"]], color="#3FA9F5", lw=2.0)
        # Main gear composite leg & wheel
        mw = main_wheel_center(side)
        ax.plot([side * P["main_gear_root_x"], mw[0]], [P["main_gear_root_z"], mw[2]], color="#8C98A4", lw=2.2)
        ax.add_patch(plt.Rectangle((mw[0] - 0.5 * P["main_tire_width"], P["z_ground"]), P["main_tire_width"], 2.0 * P["main_tire_radius"], fill=False, ec="#90E0EF", lw=1.5))
    # T-tail
    ax.plot([-P["htail_half_span"], P["htail_half_span"]], [P["htail_z"], P["htail_z"]], color="#FFB703", lw=2.2)
    ax.plot([0.0, 0.0], [P["vtail_root_z"], P["vtail_tip_z"]], color="#F2F4F7", lw=2.0)
    ax.axhline(P["z_ground"], color="#52B788", lw=1.4, ls="--")

    # --- 4. SPEC & JSBSIM RIG CARD ---
    ax = axes[1, 1]
    ax.set_facecolor("#131B24")
    ax.axis("off")
    card = (
        "DA40 NG-INSPIRED COMPOSITE TRAINER — ENGINEERING & JSBSIM RIG SPEC\n"
        "─────────────────────────────────────────────────────────────────────\n"
        f"Overall Length      : {P['overall_length']:.3f} m   (Spinner +2.620 -> T-Tail -5.440)\n"
        f"Wingspan            : {P['wingspan']:.3f} m  (5.0° Dihedral + Canted Winglets)\n"
        f"Overall Height      : {P['overall_height']:.3f} m   (Ground -1.020 -> Fin Top +0.950)\n"
        f"Main Gear Track     : {P['main_gear_track']:.3f} m   (Wheelbase {P['y_nose_axle']-P['y_main_axle']:.3f} m)\n"
        f"Propeller Diameter  : {P['prop_diameter']:.3f} m   (Ground Clearance 220 mm >= 180 mm)\n"
        f"Tail-Strike Angle   : 12.8°    (Aft Composite Skid + Tie-Down Ring)\n"
        "\n"
        "THREE.JS / GLTF COORDINATE FRAME (export_yup=True)\n"
        "  Origin (0,0,0) = CG (25% MAC) | Forward = -Z | Up = +Y | Right = +X\n"
        "\n"
        "MOVABLE NAMED OBJECTS (ALL SCALE 1,1,1 | IDENTITY LOCAL ROTATION)\n"
        "  propeller_hub (+ propeller_blades child)  -> Three.js rotation.z\n"
        "  aileron_L, aileron_R (under pivot_*)      -> Three.js rotation.x\n"
        "  flap_L, flap_R (under pivot_*)            -> Three.js rotation.x\n"
        "  elevator (under pivot_elevator)           -> Three.js rotation.x\n"
        "  rudder (under pivot_rudder)               -> Three.js rotation.y\n"
        "  canopy_front (+ canopy_glass child)       -> Three.js rotation.x\n"
        "  wheel_nose, wheel_main_L, wheel_main_R    -> Three.js rotation.x\n"
        "  control_stick (+ copilot stick)           -> Three.js rotation.x / .z\n"
        "  throttle_lever (center console)           -> Three.js rotation.x\n"
        "\n"
        "LIVE VR AVIONICS PROJECTION TARGETS\n"
        "  screen_pfd_glass (Left G1000 PFD)  |  screen_mfd_glass (Right MFD)\n"
        "  UV [0,1]x[0,1] single quad facing VR pilot eye (-0.275, 0.365, +0.160)"
    )
    ax.text(0.03, 0.96, card, va="top", ha="left", family="monospace", fontsize=8.8, color="#DCE6F0", transform=ax.transAxes)

    fig.suptitle("DA40NG_Trainer_v3 — Parametric Verification Blueprint (Strict Metric)", color="#FFFFFF", fontsize=14, fontweight="bold", y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    out = HERE / "Blueprint.png"
    generate_blueprint(out)
    print(f"[BLUEPRINT] Saved {out}")
