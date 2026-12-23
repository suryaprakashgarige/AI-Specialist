"""
generate_blueprint.py - Multi-view strict metric orthographic engineering blueprint for Airbus_A320neo_v1.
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
    fuselage_half_width_at,
    fuselage_z_bot_at,
    fuselage_z_top_at,
    htail_planform_at,
    main_wheel_center,
    nacelle_outer_profile,
    nose_wheel_center,
    vtail_planform_at,
    wing_hinge_line,
    wing_planform_at,
    wing_surface_point,
)

HERE = Path(__file__).resolve().parent


def generate_blueprint(out_path: Path) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(16, 11), dpi=160)
    fig.patch.set_facecolor("#0C1219")

    def style_ax(ax, title, xlabel, ylabel):
        ax.set_facecolor("#111A24")
        ax.set_title(title, color="#EAF2FA", fontsize=11, fontweight="bold", pad=8)
        ax.set_xlabel(xlabel, color="#9BA8B5", fontsize=9)
        ax.set_ylabel(ylabel, color="#9BA8B5", fontsize=9)
        ax.tick_params(colors="#8B98A5", labelsize=8)
        ax.grid(True, color="#223040", linestyle="--", linewidth=0.6)
        ax.set_aspect("equal", adjustable="box")
        for s in ax.spines.values():
            s.set_color("#2C3E50")

    y_fus = np.linspace(P["y_nose_tip"], P["y_tail_aft"], 200)
    hw_fus = [fuselage_half_width_at(float(y)) for y in y_fus]
    zt_fus = [fuselage_z_top_at(float(y)) for y in y_fus]
    zb_fus = [fuselage_z_bot_at(float(y)) for y in y_fus]

    # --- 1. TOP PLANFORM VIEW ---
    ax = axes[0, 0]
    style_ax(ax, "TOP PLAN VIEW (Span 35.800 m | Length 37.570 m | 25° Sweep | CG = 0,0)", "X Starboard (m)", "Y Forward (m)")
    ax.plot(hw_fus, y_fus, color="#F4F6F9", lw=1.6)
    ax.plot([-w for w in hw_fus], y_fus, color="#F4F6F9", lw=1.6)
    for side in (-1.0, 1.0):
        xs = np.linspace(P["wing_root_x"], P["wing_sharklet_x_start"], 40)
        les = [wing_planform_at(float(x))[0] for x in xs]
        tes = [wing_planform_at(float(x))[0] - wing_planform_at(float(x))[1] for x in xs]
        ax.plot([side * x for x in xs], les, color="#F4F6F9", lw=1.6)
        ax.plot([side * x for x in xs], tes, color="#F4F6F9", lw=1.6)
        # Sharklet sweep
        ax.plot([side * P["wing_sharklet_x_start"], side * P["wing_half_span"]], [les[-1], les[-1] + P["sharklet_sweep_y"]], color="#2D8CEB", lw=2.0)
        ax.plot([side * P["wing_sharklet_x_start"], side * P["wing_half_span"]], [tes[-1], les[-1] + P["sharklet_sweep_y"] - P["sharklet_tip_chord"]], color="#2D8CEB", lw=2.0)
        # Control hinges (Flap, Aileron, Slat)
        f1, f2 = wing_hinge_line(side, P["flap_x_in"], P["flap_x_out"], 1.0 - P["flap_chord_frac"])
        ax.plot([f1[0], f2[0]], [f1[1], f2[1]], color="#FFB703", lw=1.8, label="Flap Hinge" if side > 0 else None)
        a1, a2 = wing_hinge_line(side, P["aileron_x_in"], P["aileron_x_out"], 1.0 - P["aileron_chord_frac"])
        ax.plot([a1[0], a2[0]], [a1[1], a2[1]], color="#2EC4B6", lw=1.8, label="Aileron Hinge" if side > 0 else None)
        s1, s2 = wing_hinge_line(side, P["slat_x_in"], P["slat_x_out"], P["slat_chord_frac"])
        ax.plot([s1[0], s2[0]], [s1[1], s2[1]], color="#90E0EF", lw=1.4, label="Slat Hinge" if side > 0 else None)
        # Turbofan nacelles
        ex = side * P["engine_x"]
        r_e = P["engine_nacelle_max_r"]
        ax.add_patch(plt.Rectangle((ex - r_e, P["engine_y_cowl_aft"]), 2 * r_e, P["engine_y_inlet"] - P["engine_y_cowl_aft"], fill=False, ec="#FF9F1C", lw=1.5, label="Turbofans" if side > 0 else None))
        # Horizontal tailplane
        hx = np.linspace(0.55, P["htail_half_span"], 20)
        ax.plot([side * x for x in hx], [htail_planform_at(float(x))[0] for x in hx], color="#F4F6F9", lw=1.4)
        ax.plot([side * x for x in hx], [htail_planform_at(float(x))[0] - htail_planform_at(float(x))[1] for x in hx], color="#F4F6F9", lw=1.4)

    ax.scatter([0.0], [0.0], color="#FF4D6D", s=45, zorder=5, label="CG Origin (25% MAC)")
    nw, mw_l, mw_r = nose_wheel_center(), main_wheel_center(-1.0), main_wheel_center(1.0)
    ax.scatter([nw[0], mw_l[0], mw_r[0]], [nw[1], mw_l[1], mw_r[1]], color="#52B788", s=30, label="Gear (Track 7.59 m)")
    ax.legend(loc="lower right", fontsize=7.0, facecolor="#111A24", edgecolor="#2C3E50", labelcolor="#EAF2FA")

    # --- 2. SIDE PROFILE ---
    ax = axes[0, 1]
    style_ax(ax, "SIDE PROFILE (Length 37.570 m | Height 11.760 m | Wheelbase 12.640 m)", "Y Forward (m)", "Z Up (m)")
    ax.plot(y_fus, zt_fus, color="#F4F6F9", lw=1.8, label="Fuselage OML")
    ax.plot(y_fus, zb_fus, color="#F4F6F9", lw=1.8)
    # Vertical fin & Rudder
    z_vt = [P["vtail_root_z"], P["vtail_tip_z"]]
    ax.plot([vtail_planform_at(z)[0] for z in z_vt] + [vtail_planform_at(z)[0] - vtail_planform_at(z)[1] for z in reversed(z_vt)],
            [z_vt[0], z_vt[1], z_vt[1], z_vt[0]], color="#2D8CEB", lw=1.8, label="Vertical Tail (11.76 m)")
    # Engine nacelle profile
    ax.add_patch(plt.Rectangle((P["engine_y_cowl_aft"], P["engine_z"] - P["engine_nacelle_max_r"] + P["engine_flat_bottom_m"]),
                               P["engine_y_inlet"] - P["engine_y_cowl_aft"], 2 * P["engine_nacelle_max_r"] - P["engine_flat_bottom_m"],
                               fill=False, ec="#FF9F1C", lw=1.6, label="LEAP-1A Nacelle (0.64 m Clr)"))
    # Wheels & Ground line
    th = np.linspace(0, 2 * math.pi, 48)
    ax.plot(nw[1] + P["nose_tire_radius"] * np.cos(th), nw[2] + P["nose_tire_radius"] * np.sin(th), color="#90E0EF", lw=1.6)
    ax.plot(mw_r[1] + P["main_tire_radius"] * np.cos(th), mw_r[2] + P["main_tire_radius"] * np.sin(th), color="#90E0EF", lw=1.6)
    ax.axhline(P["z_ground"], color="#52B788", lw=1.5, ls="--", label=f"Ground Z={P['z_ground']:.3f} m")
    ax.scatter([P["vr_eye_y"]], [P["vr_eye_z"]], color="#FFD166", s=38, label="VR Capt Eye")
    ax.scatter([0.0], [0.0], color="#FF4D6D", s=38)
    ax.invert_xaxis()
    ax.legend(loc="upper left", ncol=2, fontsize=6.8, facecolor="#111A24", edgecolor="#2C3E50", labelcolor="#EAF2FA")

    # --- 3. FRONT ELEVATION ---
    ax = axes[1, 0]
    style_ax(ax, "FRONT ELEVATION (5.0° Dihedral | Track 7.590 m | Nacelle Clr 0.640 m)", "X Starboard (m)", "Z Up (m)")
    ang = np.linspace(0, 2 * math.pi, 64)
    ax.plot(P["fuselage_half_w"] * np.cos(ang), 2.07 * np.sin(ang), color="#F4F6F9", lw=1.8)
    ax.plot([0.0, 0.0], [2.07, P["vtail_tip_z"]], color="#2D8CEB", lw=2.2)
    for side in (-1.0, 1.0):
        xs = np.linspace(P["wing_root_x"], P["wing_sharklet_x_start"], 28)
        ax.plot([side * x for x in xs], [wing_surface_point(side * float(x), 0.30, True)[2] for x in xs], color="#F4F6F9", lw=1.6)
        ax.plot([side * x for x in xs], [wing_surface_point(side * float(x), 0.30, False)[2] for x in xs], color="#F4F6F9", lw=1.6)
        z_t = wing_surface_point(side * P["wing_sharklet_x_start"], 0.30, True)[2]
        ax.plot([side * P["wing_sharklet_x_start"], side * P["wing_half_span"]], [z_t, z_t + P["sharklet_height"]], color="#2D8CEB", lw=2.2)
        # Turbofan circle
        ex = side * P["engine_x"]
        ax.plot([ex + nacelle_outer_profile(0.28, a)[0] for a in ang], [P["engine_z"] + nacelle_outer_profile(0.28, a)[1] for a in ang], color="#FF9F1C", lw=1.6)
        # Main gear strut & dual tires
        mw = main_wheel_center(side)
        ax.plot([mw[0], mw[0]], [P["main_gear_pivot_z"], mw[2]], color="#9AA5B1", lw=2.2)
        for ws in (-1.0, 1.0):
            ax.add_patch(plt.Rectangle((mw[0] + ws * P["main_wheel_half_spacing"] - 0.5 * P["main_tire_width"], P["z_ground"]), P["main_tire_width"], 2 * P["main_tire_radius"], fill=False, ec="#90E0EF", lw=1.3))
        # H-tail
        hx = [0.55, P["htail_half_span"]]
        ax.plot([side * x for x in hx], [htail_planform_at(x)[2] for x in hx], color="#FFB703", lw=1.6)
    ax.axhline(P["z_ground"], color="#52B788", lw=1.5, ls="--")

    # --- 4. SPEC & 28-NODE JSBSIM RIG CARD ---
    ax = axes[1, 1]
    ax.set_facecolor("#111A24")
    ax.axis("off")
    card = (
        "AIRBUS A320neo — ENGINEERING & 28-NODE JSBSIM RIG SPECIFICATION\n"
        "─────────────────────────────────────────────────────────────────────\n"
        f"Overall Length      : {P['overall_length']:.3f} m   (Radome +18.000 -> APU -19.570)\n"
        f"Wingspan (Sharklets): {P['wingspan']:.3f} m   (25.0° Sweep | 5.0° Dihedral)\n"
        f"Overall Height      : {P['overall_height']:.3f} m   (Ground -4.050 -> Fin +7.710)\n"
        f"Fuselage Section    : {P['fuselage_width']:.2f} x {P['fuselage_height']:.2f} m (Oval Pressurized Barrel)\n"
        f"Gear Track / Base   : {P['main_gear_track']:.3f} m / {P['wheelbase']:.3f} m (Dual-Bogie Retractable)\n"
        f"Nacelle Clearance   : 0.640 m (>= 0.450 m) | Fan OD 1.98 m (18 Blades)\n"
        "\n"
        "THREE.JS / GLTF FRAME (export_yup=True | Origin CG = 25% MAC)\n"
        "  Forward = -Z | Up = +Y | Right = +X | Scale = (1, 1, 1)\n"
        "\n"
        "28 NAMED MOVABLE OBJECTS (ALL UNDER HINGE-ALIGNED pivot_* EMPTIES)\n"
        "  fan_L, fan_R (Z spin)        | reverser_L, reverser_R (+Z slide)\n"
        "  aileron_L/R, flap_L/R, slat_L/R, spoiler_L/R, elevator -> rot.x\n"
        "  rudder (swept hinge) -> rot.y\n"
        "  gear_nose (rot.x) | gear_main_L/R (rot.z inward retract)\n"
        "  gear_door_nose_L/R, gear_door_main_L/R | wheel_nose, wheel_main_L/R\n"
        "  sidestick_capt, sidestick_fo (rot.x/z) | thrust_lever_1, thrust_lever_2\n"
        "\n"
        "6 LIVE VR GLASS-COCKPIT SCREENS ([0,1]x[0,1] UV, -Y PILOT FACING)\n"
        "  screen_pfd_capt | screen_nd_capt | screen_ecam_upper\n"
        "  screen_ecam_lower | screen_nd_fo | screen_pfd_fo"
    )
    ax.text(0.02, 0.96, card, va="top", ha="left", family="monospace", fontsize=8.4, color="#DCE6F0", transform=ax.transAxes)

    fig.suptitle("Airbus_A320neo_v1 — Parametric Verification Blueprint (Strict Metric)", color="#FFFFFF", fontsize=14, fontweight="bold", y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    out = HERE / "Blueprint.png"
    generate_blueprint(out)
    print(f"[BLUEPRINT] Saved {out}")
