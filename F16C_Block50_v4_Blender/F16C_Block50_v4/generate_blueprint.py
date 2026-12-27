"""
generate_blueprint.py — Generates Blueprint.png (Top Planform, Side Profile,
Front Elevation, and 3D Isometric Wireframe) directly from params.py evaluators.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import params as P


def generate_blueprint(out_path: Path | None = None) -> Path:
    if out_path is None:
        out_path = HERE / "Blueprint.png"

    fig = plt.figure(figsize=(16, 11), dpi=160, facecolor="#0B1220")
    fig.suptitle(
        "LOCKHEED MARTIN F-16C BLOCK 50 FIGHTING FALCON — PARAMETRIC VERIFICATION BLUEPRINT (METRIC, Z_GROUND=0.000 m)",
        color="#E2E8F0", fontsize=12, fontweight="bold", y=0.97,
    )

    bg = "#0F172A"
    grid_c = "#1E293B"
    line_c = "#38BDF8"
    accent_c = "#F59E0B"
    green_c = "#34D399"
    dim_c = "#94A3B8"

    ys = np.linspace(P.PARAMS["y_radome_tip"], P.PARAMS["y_fuselage_end"], 80)
    wcs, wls, zts, zbs = zip(*[P.fuselage_envelope_at(float(y)) for y in ys])

    # Wing outline polygon (starboard)
    x0, x1 = P.PARAMS["wing_root_x"], P.PARAMS["wing_tip_x"]
    yle0, yte0, _ = P.wing_le_te_at_x(x0)
    yle1, yte1, _ = P.wing_le_te_at_x(x1)
    # H-tail outline
    hx0, hx1 = P.PARAMS["htail_root_x"], P.PARAMS["htail_half_span"]
    hyle0, hyte0, _ = P.htail_le_te_at_x(hx0)
    hyle1, hyte1, _ = P.htail_le_te_at_x(hx1)

    # --- 1. TOP PLANFORM (X vs Y) ---
    ax1 = fig.add_subplot(2, 2, 1, facecolor=bg)
    ax1.set_title("TOP PLANFORM (Wingspan 9.450 m | Length 15.030 m)", color="#F8FAFC", fontsize=10, fontweight="bold")
    for sgn in (-1.0, 1.0):
        ax1.plot([sgn * w for w in wls], ys, color=line_c, lw=1.6)
        ax1.plot([sgn * w for w in wcs], ys, color=dim_c, lw=0.8, ls="--")
        # Main wing + LAU-129 tip rail
        ax1.plot([sgn * x0, sgn * x1, sgn * x1, sgn * x0], [yle0, yle1, yte1, yte0], color=line_c, lw=1.8)
        rx = sgn * P.PARAMS["rail_x_center"]
        ax1.plot([rx, rx], [P.PARAMS["rail_y_front"], P.PARAMS["rail_y_rear"]], color=accent_c, lw=2.2)
        # Flaperon & LEF hinge lines
        fx0, fx1 = P.PARAMS["flaperon_x_in"], P.PARAMS["flaperon_x_out"]
        fyle0, _, fch0 = P.wing_le_te_at_x(fx0)
        fyle1, _, fch1 = P.wing_le_te_at_x(fx1)
        ax1.plot([sgn * fx0, sgn * fx1], [fyle0 - 0.75 * fch0, fyle1 - 0.75 * fch1], color=green_c, lw=1.1, ls=":")
        # Horizontal stabilator
        ax1.plot([sgn * hx0, sgn * hx1, sgn * hx1, sgn * hx0], [hyle0, hyle1, hyte1, hyte0], color=line_c, lw=1.6)
    # Pitot + Nozzle
    ax1.plot([0, 0], [P.PARAMS["y_radome_tip"], P.PARAMS["y_pitot_tip"]], color=accent_c, lw=2.0)
    r_ex = P.PARAMS["nozzle_r_exit"]
    r_fr = P.PARAMS["nozzle_r_front"]
    ax1.plot([-r_fr, -r_ex, r_ex, r_fr], [P.PARAMS["nozzle_y_front"], P.PARAMS["nozzle_y_exit"], P.PARAMS["nozzle_y_exit"], P.PARAMS["nozzle_y_front"]], color=accent_c, lw=1.6)
    # Landing gear wheel contact points
    ax1.scatter([0, -P.PARAMS["gear_main_x"], P.PARAMS["gear_main_x"]], [P.PARAMS["gear_nose_y"], P.PARAMS["gear_main_y"], P.PARAMS["gear_main_y"]], color=green_c, s=36, zorder=5, label="Tire Contacts")
    ax1.set_aspect("equal")
    ax1.set_xlim(-5.6, 5.6)
    ax1.set_ylim(-8.3, 8.3)
    ax1.grid(color=grid_c, ls="-", lw=0.6)
    ax1.tick_params(colors=dim_c, labelsize=8)
    ax1.set_xlabel("X [m] (Starboard +)", color=dim_c, fontsize=8)
    ax1.set_ylabel("Y [m] (Forward +)", color=dim_c, fontsize=8)

    # --- 2. SIDE PROFILE (Y vs Z) ---
    ax2 = fig.add_subplot(2, 2, 2, facecolor=bg)
    ax2.set_title("SIDE ELEVATION (Height 5.090 m | Wheelbase 4.000 m | Z_ground = 0.000)", color="#F8FAFC", fontsize=10, fontweight="bold")
    ax2.axhline(0.0, color=green_c, lw=1.4, ls="-", label="Ground Z=0.000")
    ax2.plot(ys, zts, color=line_c, lw=1.8)
    ax2.plot(ys, zbs, color=line_c, lw=1.8)
    # Pitot
    ax2.plot([P.PARAMS["y_radome_tip"], P.PARAMS["y_pitot_tip"]], [P.PARAMS["z_nose_tip"], P.PARAMS["z_nose_tip"]], color=accent_c, lw=2.0)
    # Gold bubble canopy crown
    ycan = np.linspace(P.PARAMS["canopy_y_front"], P.PARAMS["canopy_y_rear"], 40)
    zcrown = [P.canopy_arch_at_y(float(y))[2] for y in ycan]
    ax2.plot(ycan, zcrown, color=accent_c, lw=2.2, label="Gold Bubble Canopy")
    # MCID chin intake
    yin = np.linspace(P.PARAMS["y_intake_lip"], P.PARAMS["y_intake_blend"], 30)
    _, zit, zib = zip(*[P.intake_profile_at_y(float(y)) for y in yin])
    ax2.plot(yin, zit, color=line_c, lw=1.2, ls="--")
    ax2.plot(yin, zib, color=line_c, lw=1.8)
    # Vertical tail + rudder hinge
    z_vr, z_vt = P.PARAMS["vtail_z_root"], P.PARAMS["vtail_z_tip"]
    vle0, vte0, _ = P.vtail_le_te_at_z(z_vr)
    vle1, vte1, _ = P.vtail_le_te_at_z(z_vt)
    ax2.plot([vle0, vle1, vte1, vte0], [z_vr, z_vt, z_vt, z_vr], color=line_c, lw=1.8)
    # Nozzle
    zc_n = P.PARAMS["z_nozzle_cl"]
    ax2.plot([P.PARAMS["nozzle_y_front"], P.PARAMS["nozzle_y_exit"], P.PARAMS["nozzle_y_exit"], P.PARAMS["nozzle_y_front"]],
             [zc_n + r_fr, zc_n + r_ex, zc_n - r_ex, zc_n - r_fr], color=accent_c, lw=1.6)
    # Tires (exact circles resting on Z=0)
    th = np.linspace(0, 2 * np.pi, 48)
    rn, rm = P.PARAMS["tire_nose_r"], P.PARAMS["tire_main_r"]
    ax2.plot(P.PARAMS["gear_nose_y"] + rn * np.cos(th), rn + rn * np.sin(th), color=green_c, lw=1.8)
    ax2.plot(P.PARAMS["gear_main_y"] + rm * np.cos(th), rm + rm * np.sin(th), color=green_c, lw=1.8)
    # Tailstrike angle line
    ax2.plot([P.PARAMS["gear_main_y"], P.PARAMS["y_nozzle_exit"]], [0.0, zc_n - r_ex], color="#EF4444", lw=1.0, ls=":")
    ax2.set_aspect("equal")
    ax2.set_xlim(-8.3, 8.3)
    ax2.set_ylim(-0.5, 5.8)
    ax2.grid(color=grid_c, ls="-", lw=0.6)
    ax2.tick_params(colors=dim_c, labelsize=8)
    ax2.set_xlabel("Y [m] (Forward +)", color=dim_c, fontsize=8)
    ax2.set_ylabel("Z [m] (Up +)", color=dim_c, fontsize=8)

    # --- 3. FRONT ELEVATION (X vs Z) ---
    ax3 = fig.add_subplot(2, 2, 3, facecolor=bg)
    ax3.set_title("FRONT ELEVATION (Track 2.370 m | Ventral Fin Cant 15 deg)", color="#F8FAFC", fontsize=10, fontweight="bold")
    ax3.axhline(0.0, color=green_c, lw=1.4)
    # Fuselage max cross-section + Canopy arch + Intake mouth
    wc_m, wl_m, zt_m, zb_m = P.fuselage_envelope_at(0.5)
    zm_m = 0.5 * (zt_m + zb_m)
    ax3.plot(wc_m * np.sin(th), zm_m + 0.5 * (zt_m - zb_m) * np.cos(th), color=line_c, lw=1.6)
    # Canopy max arch
    hw_c, zs_c, zc_c = P.canopy_arch_at_y(3.70)
    phi = np.linspace(-0.5 * np.pi, 0.5 * np.pi, 32)
    ax3.plot(hw_c * np.sin(phi), zs_c + (zc_c - zs_c) * (np.cos(phi) ** 0.85), color=accent_c, lw=2.0)
    # MCID chin intake mouth
    hw_i, zt_i, zb_i = P.intake_profile_at_y(P.PARAMS["y_intake_lip"])
    ax3.plot(hw_i * np.sin(th), 0.5 * (zt_i + zb_i) + 0.5 * (zt_i - zb_i) * np.cos(th), color=line_c, lw=1.8)
    # Wings + Horizontal stabilators + Vertical tail + Ventral fins + Gear struts
    ax3.plot([-x1, x1], [P.PARAMS["wing_z_root"], P.PARAMS["wing_z_root"]], color=line_c, lw=2.2)
    ax3.plot([-hx1, hx1], [P.PARAMS["htail_z"], P.PARAMS["htail_z"]], color=dim_c, lw=1.6)
    ax3.plot([0, 0], [z_vr, z_vt], color=line_c, lw=2.2)
    cant_r = math.radians(P.PARAMS["vfin_cant_deg"])
    for sgn in (-1.0, 1.0):
        zr = P.fuselage_surface_z_bot(P.PARAMS["vfin_y_rear"], sgn * P.PARAMS["vfin_x_root"]) + 0.02
        ax3.plot([sgn * P.PARAMS["vfin_x_root"], sgn * (P.PARAMS["vfin_x_root"] + P.PARAMS["vfin_span"] * math.sin(cant_r))],
                 [zr, zr - P.PARAMS["vfin_span"] * math.cos(cant_r)], color=accent_c, lw=1.8)
        # Main gear strut & tire rectangle
        xm = sgn * P.PARAMS["gear_main_x"]
        ax3.plot([sgn * P.PARAMS["gear_main_attach_x"], xm], [P.PARAMS["gear_main_attach_z"], rm], color=green_c, lw=1.6)
        w2 = 0.5 * P.PARAMS["tire_main_w"]
        ax3.plot([xm - w2, xm + w2, xm + w2, xm - w2, xm - w2], [0, 0, 2 * rm, 2 * rm, 0], color=green_c, lw=1.8)
    # Nose tire
    wn2 = 0.5 * P.PARAMS["tire_nose_w"]
    ax3.plot([-wn2, wn2, wn2, -wn2, -wn2], [0, 0, 2 * rn, 2 * rn, 0], color=green_c, lw=1.6)
    ax3.set_aspect("equal")
    ax3.set_xlim(-5.4, 5.4)
    ax3.set_ylim(-0.4, 5.6)
    ax3.grid(color=grid_c, ls="-", lw=0.6)
    ax3.tick_params(colors=dim_c, labelsize=8)
    ax3.set_xlabel("X [m]", color=dim_c, fontsize=8)
    ax3.set_ylabel("Z [m]", color=dim_c, fontsize=8)

    # --- 4. 3D ISOMETRIC WIREFRAME ---
    ax4 = fig.add_subplot(2, 2, 4, projection="3d", facecolor=bg)
    ax4.set_title("3D ISOMETRIC ENVELOPE & RIG AXES", color="#F8FAFC", fontsize=10, fontweight="bold")
    ax4.plot(np.zeros_like(ys), ys, zts, color=line_c, lw=1.6)
    ax4.plot(np.zeros_like(ys), ys, zbs, color=line_c, lw=1.4)
    ax4.plot(np.zeros_like(ycan), ycan, zcrown, color=accent_c, lw=2.0)
    ax4.plot([0, 0, 0, 0], [vle0, vle1, vte1, vte0], [z_vr, z_vt, z_vt, z_vr], color=line_c, lw=1.8)
    for sgn in (-1.0, 1.0):
        ax4.plot([sgn * x0, sgn * x1, sgn * x1, sgn * x0], [yle0, yle1, yte1, yte0], [P.PARAMS["wing_z_root"]] * 4, color=line_c, lw=1.8)
        ax4.plot([sgn * hx0, sgn * hx1, sgn * hx1, sgn * hx0], [hyle0, hyle1, hyte1, hyte0], [P.PARAMS["htail_z"]] * 4, color=dim_c, lw=1.5)
        ax4.plot([sgn * P.PARAMS["gear_main_attach_x"], sgn * P.PARAMS["gear_main_x"]],
                 [P.PARAMS["gear_main_attach_y"], P.PARAMS["gear_main_y"]],
                 [P.PARAMS["gear_main_attach_z"], 0.0], color=green_c, lw=1.8)
    ax4.plot([0, 0], [P.PARAMS["gear_nose_attach_y"], P.PARAMS["gear_nose_y"]], [P.PARAMS["gear_nose_attach_z"], 0.0], color=green_c, lw=1.8)
    ax4.view_init(elev=22, azim=-48)
    ax4.set_xlim(-6.0, 6.0)
    ax4.set_ylim(-8.0, 8.0)
    ax4.set_zlim(0.0, 6.0)
    ax4.tick_params(colors=dim_c, labelsize=7)
    ax4.xaxis.pane.fill = False
    ax4.yaxis.pane.fill = False
    ax4.zaxis.pane.fill = False

    plt.tight_layout(rect=[0.0, 0.0, 1.0, 0.94])
    fig.savefig(out_path, dpi=160, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"[BLUEPRINT] Saved {out_path}")
    return out_path


if __name__ == "__main__":
    generate_blueprint()
