"""
generate_blueprint.py - Generates a 4-panel technical masterplan & orthographic schematic (Blueprint.png)
strictly from specs.json / params.py for pre-flight visual & geometric verification.
"""
from __future__ import annotations

from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon

from params import (
    PARAMS,
    ZONES,
    fence_bounds,
    jet_bridge_endpoints,
    rect_bounds,
    service_road_inner_bounds,
    service_road_outer_bounds,
    terminal_roof_z,
    viaduct_surface_z,
)

HERE = Path(__file__).resolve().parent


def _draw_rect(ax, bounds, fc, ec="#d0e8ff", lw=0.8, alpha=0.85, label=None, zorder=2):
    x0, x1, y0, y1 = bounds
    r = Rectangle((x0, y0), x1 - x0, y1 - y0, facecolor=fc, edgecolor=ec, linewidth=lw, alpha=alpha, zorder=zorder)
    ax.add_patch(r)
    if label:
        ax.text(0.5 * (x0 + x1), 0.5 * (y0 + y1), label, color="#ffffff", fontsize=6.5,
                ha="center", va="center", weight="bold", zorder=zorder + 2)


def build_blueprint(out_path: Path) -> None:
    fig = plt.figure(figsize=(16, 10), dpi=180, facecolor="#0b1320")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.35, 1.0], width_ratios=[1.35, 1.0], hspace=0.26, wspace=0.20)

    # Panel 1: TOP MASTERPLAN (XY)
    ax1 = fig.add_subplot(gs[0, :])
    ax1.set_facecolor("#0f1c2e")
    ax1.set_title("TOP MASTERPLAN (XY) — 1200 x 620 m CLOSED CODE-4C AIRPORT v2.0 + GSE FLEET & 6.4km SURROUNDINGS", color="#e6f2ff", fontsize=11, weight="bold", pad=8)

    s = ZONES["site"]
    _draw_rect(ax1, (-0.5 * s["width_x"], 0.5 * s["width_x"], -0.5 * s["depth_y"], 0.5 * s["depth_y"]), "#1c3324", "#4fa37a", lw=1.0, alpha=0.95)
    _draw_rect(ax1, fence_bounds(), "none", "#ff6b35", lw=0.9, alpha=0.95)
    _draw_rect(ax1, service_road_outer_bounds(), "none", "#9ca3af", lw=1.4, alpha=0.85)
    _draw_rect(ax1, service_road_inner_bounds(), "none", "#6b7280", lw=0.7, alpha=0.70)

    # Drainage swales (cyan)
    for d in ZONES["drainage_segments"]:
        _draw_rect(ax1, (d["x_start"], d["x_end"], d["y"] - 0.5 * d["width"], d["y"] + 0.5 * d["width"]), "#0ea5e9", "#7dd3fc", lw=0.6, alpha=0.9, zorder=3)

    # Runway + Blast pads
    rwy = ZONES["runway"]
    rx, ry = rwy["center"][0], rwy["center"][1]
    rl, rw, bp = rwy["length_x"], rwy["width_y"], rwy["blast_pad_length"]
    _draw_rect(ax1, (rx - 0.5 * rl - bp, rx + 0.5 * rl + bp, ry - 0.5 * rw - rwy["shoulder_width"], ry + 0.5 * rw + rwy["shoulder_width"]), "#334155", "#64748b", lw=0.6, zorder=3)
    _draw_rect(ax1, (rx - 0.5 * rl, rx + 0.5 * rl, ry - 0.5 * rw, ry + 0.5 * rw), "#1e293b", "#f8fafc", lw=1.0, label="RUNWAY 09 / 27 (960 x 45 m)", zorder=4)

    # Parallel taxiway & connectors
    twy = ZONES["taxiway_parallel"]
    _draw_rect(ax1, rect_bounds(twy["center"][0], twy["center"][1], twy["length_x"], twy["width_y"]), "#273549", "#facc15", lw=0.8, label="PARALLEL TAXIWAY (960 x 23 m)", zorder=4)
    for c in ZONES["taxiway_connectors"]:
        _draw_rect(ax1, (c["x"] - 0.5 * c["width"], c["x"] + 0.5 * c["width"], c["y_start"], c["y_end"]), "#273549", "#facc15", lw=0.7, label=c["label"], zorder=4)
    for ac in ZONES["apron_connectors"]:
        _draw_rect(ax1, (ac["x"] - 0.5 * ac["width"], ac["x"] + 0.5 * ac["width"], ac["y_start"], ac["y_end"]), "#273549", "#facc15", lw=0.7, label=ac["label"], zorder=4)

    # Aprons (flush with terminal/hangar/cargo)
    ap = ZONES["apron"]
    hap = ZONES["hangar_apron"]
    _draw_rect(ax1, rect_bounds(ap["center"][0], ap["center"][1], ap["length_x"], ap["depth_y"]), "#475569", "#cbd5e1", lw=0.9, zorder=3)
    _draw_rect(ax1, rect_bounds(hap["center"][0], hap["center"][1], hap["length_x"], hap["depth_y"]), "#475569", "#cbd5e1", lw=0.9, label="HANGAR / CARGO APRON", zorder=3)

    # Terminal, Hangar, Cargo, ATC, Viaduct, Parking
    t = ZONES["terminal"]
    _draw_rect(ax1, rect_bounds(t["center"][0], t["center"][1], t["length_x"], t["depth_y"]), "#1d4ed8", "#93c5fd", lw=1.1, label="TERMINAL (320 x 54 m)", zorder=5)
    hc = ZONES["hangar_cargo"]
    _draw_rect(ax1, rect_bounds(hc["hangar_center"][0], hc["hangar_center"][1], hc["hangar_size"][0], hc["hangar_size"][1]), "#0f766e", "#5eead4", lw=1.0, label="HANGAR", zorder=5)
    _draw_rect(ax1, rect_bounds(hc["cargo_center"][0], hc["cargo_center"][1], hc["cargo_size"][0], hc["cargo_size"][1]), "#0369a1", "#7dd3fc", lw=1.0, label="CARGO", zorder=5)

    atc = ZONES["atc_tower"]
    _draw_rect(ax1, rect_bounds(atc["center"][0], atc["center"][1], atc["base_footprint"][0], atc["base_footprint"][1]), "#9333ea", "#e9d5ff", lw=1.0, zorder=5)
    ax1.add_patch(Circle((atc["center"][0], atc["center"][1]), atc["cab_top_radius"], facecolor="#c084fc", edgecolor="#ffffff", lw=1.0, zorder=6))
    ax1.text(atc["center"][0], atc["center"][1] + 15.0, "ATC 46m", color="#f3e8ff", fontsize=7, ha="center", weight="bold", zorder=7)

    # Jet bridges & Stand markers
    for i in range(ZONES["jet_bridges"]["count"]):
        p0, p1 = jet_bridge_endpoints(i)
        ax1.plot([p0[0], p1[0]], [p0[1], p1[1]], color="#fbbf24", lw=2.2, zorder=6)
        gx = ap["stand_x_positions"][i]
        ax1.plot([gx, gx], [-64.0, ap["stand_nose_wheel_y"]], color="#facc15", lw=0.9, ls="--", zorder=5)
        ax1.text(gx, -46.0, f"G{i+1}", color="#fef08a", fontsize=6.5, ha="center", weight="bold", zorder=6)

    # Viaduct + Ramps + Skybridges + Parking
    ls = ZONES["landside"]
    v_half = 0.5 * ls["viaduct_length_x"] + ls["viaduct_ramp_length_x"]
    _draw_rect(ax1, (-v_half, v_half, ls["viaduct_center"][1] - 0.5 * ls["viaduct_width_y"], ls["viaduct_center"][1] + 0.5 * ls["viaduct_width_y"]),
               "#64748b", "#f8fafc", lw=0.9, label="DEPARTURES VIADUCT + 90m RAMPS", zorder=5)
    _draw_rect(ax1, rect_bounds(ls["parking_center"][0], ls["parking_center"][1], ls["parking_length_x"], ls["parking_depth_y"]),
               "#334155", "#38bdf8", lw=1.0, label="3-LEVEL PARKING + SOLAR CANOPIES", zorder=5)
    for sx in ls["skybridge_x_positions"]:
        _draw_rect(ax1, (sx - 3.25, sx + 3.25, 88.0, 119.0), "#38bdf8", "#e0f2fe", lw=0.8, zorder=6)

    # Plot GSE Fleet Placements (v2.0 mod09_gse_props)
    for g in ZONES.get("gse_placements", []):
        ax1.plot(g["x"], g["y"], marker="s", markersize=3.2, color="#f97316", markeredgecolor="#ffffff", markeredgewidth=0.4, zorder=7)
    ax1.set_xlim(-625, 625)
    ax1.set_ylim(-330, 330)
    ax1.set_aspect("equal")
    ax1.grid(True, color="#1e3a5f", lw=0.4, ls=":")
    ax1.tick_params(colors="#94a3b8", labelsize=7.5)
    ax1.set_xlabel("X — East / West (m)", color="#cbd5e1", fontsize=8)
    ax1.set_ylabel("Y — Airside (-Y) to Landside (+Y) (m)", color="#cbd5e1", fontsize=8)

    # Panel 2: SOUTH AIRSIDE ELEVATION (XZ)
    ax2 = fig.add_subplot(gs[1, 0])
    ax2.set_facecolor("#0f1c2e")
    ax2.set_title("SOUTH AIRSIDE ELEVATION (XZ) — HANGAR, CARGO, TERMINAL, ATC & VIADUCT RAMPS", color="#e6f2ff", fontsize=9.5, weight="bold")
    ax2.axhline(0.0, color="#4fa37a", lw=1.2)
    # Viaduct + ramps profile
    xs_v = np.linspace(-250, 250, 200)
    zs_v = [viaduct_surface_z(float(x)) for x in xs_v]
    ax2.plot(xs_v, zs_v, color="#94a3b8", lw=2.0, label="Viaduct + 5.74% Ramps")
    # Terminal, Hangar, Cargo silhouettes
    _draw_rect(ax2, (-160, 160, 0, 16.5), "#1d4ed8", "#93c5fd", lw=1.0, alpha=0.8, label="Terminal 16.5m")
    _draw_rect(ax2, (-378, -302, 0, 18.0), "#0f766e", "#5eead4", lw=1.0, alpha=0.85, label="Hangar 18m")
    _draw_rect(ax2, (-278, -218, 0, 11.0), "#0369a1", "#7dd3fc", lw=1.0, alpha=0.85, label="Cargo 11m")
    # ATC Tower silhouette
    ax2.add_patch(Polygon([(249.8, 0), (260.2, 0), (258.8, 38.5), (263.0, 44.0), (260.0, 46.0),
                           (250.0, 46.0), (247.0, 44.0), (251.2, 38.5)], facecolor="#9333ea", edgecolor="#f3e8ff", lw=1.0))
    ax2.plot([255, 255], [46.0, 54.0], color="#f87171", lw=1.5)
    ax2.text(255, 55.5, "ATC 46m / Mast 54m", color="#f3e8ff", fontsize=7, ha="center", weight="bold")
    ax2.set_xlim(-420, 320)
    ax2.set_ylim(-4, 62)
    ax2.grid(True, color="#1e3a5f", lw=0.4, ls=":")
    ax2.tick_params(colors="#94a3b8", labelsize=7.5)
    ax2.set_xlabel("X (m)", color="#cbd5e1", fontsize=8)
    ax2.set_ylabel("Elevation Z (m)", color="#cbd5e1", fontsize=8)

    # Panel 3: NORTH-SOUTH CROSS SECTION (YZ) THROUGH TERMINAL, JET BRIDGE, VIADUCT & PARKING
    ax3 = fig.add_subplot(gs[1, 1])
    ax3.set_facecolor("#0f1c2e")
    ax3.set_title("CROSS-SECTION PROFILE (YZ) — RUNWAY -> APRON -> PBB -> TERMINAL -> VIADUCT -> PARKING", color="#e6f2ff", fontsize=8.5, weight="bold")
    ax3.axhline(0.0, color="#4fa37a", lw=1.2)
    # Terminal airfoil roof profile
    ys_r = np.linspace(14.0, 82.0, 80)
    zs_r = [terminal_roof_z(float(y)) for y in ys_r]
    ax3.fill_between(ys_r, [z - 0.85 for z in zs_r], zs_r, color="#93c5fd", alpha=0.85)
    _draw_rect(ax3, (20.0, 74.0, 0.0, 15.6), "#1d4ed8", "#93c5fd", lw=0.9, alpha=0.55, label="Terminal")
    # Jet bridge slope
    ax3.plot([-10.6, 20.0], [3.85, 5.2], color="#fbbf24", lw=3.0)
    ax3.plot([-10.6, -10.6], [0.05, 3.85], color="#94a3b8", lw=1.4)
    ax3.text(-4.0, 8.0, "PBB\n3.85->5.2m", color="#fef08a", fontsize=6.5, ha="center")
    # Viaduct + Skybridge + Parking
    _draw_rect(ax3, (74.0, 88.0, 4.25, 5.2), "#64748b", "#f8fafc", lw=0.9)
    ax3.plot([88.0, 119.0], [5.2, 5.2], color="#38bdf8", lw=3.0)
    _draw_rect(ax3, (119.0, 211.0, 0.0, 13.7), "#334155", "#38bdf8", lw=0.9, label="Parking + Solar")
    # Runway & Taxiway markers on -Y
    ax3.plot([-232.5, -187.5], [0.4, 0.4], color="#f8fafc", lw=3.0)
    ax3.text(-210.0, 3.5, "RWY\n09/27", color="#f8fafc", fontsize=6.5, ha="center")
    ax3.plot([-121.5, -98.5], [0.4, 0.4], color="#facc15", lw=3.0)
    ax3.text(-110.0, 3.5, "TWY", color="#facc15", fontsize=6.5, ha="center")
    ax3.set_xlim(-260, 235)
    ax3.set_ylim(-3, 28)
    ax3.grid(True, color="#1e3a5f", lw=0.4, ls=":")
    ax3.tick_params(colors="#94a3b8", labelsize=7.5)
    ax3.set_xlabel("Y — Airside (-Y) to Landside (+Y) (m)", color="#cbd5e1", fontsize=8)
    ax3.set_ylabel("Elevation Z (m)", color="#cbd5e1", fontsize=8)

    fig.suptitle("MODULAR MODERN INTERNATIONAL AIRPORT v2.0 — PRE-FLIGHT ENGINEERING BLUEPRINT", color="#ffffff", fontsize=13, weight="bold", y=0.975)
    fig.savefig(out_path, dpi=180, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    print(f"[OK] Saved engineering blueprint: {out_path}")


if __name__ == "__main__":
    build_blueprint(HERE / "Blueprint.png")
