"""
build_all.py — Headless Blender 5.2+ / 5.3+ master builder for F-16C Block 50.
Usage:
  blender --background --factory-startup --python-exit-code 1 --python build_all.py -- \
      --variant USAF_BLOCK50 --samples 96 --export-glb --render --qa
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import bpy

import params as P
from textures import build_all_textures
from materials import build_materials
from mod01_fuselage_lerx import build_fuselage_lerx
from mod02_wings_empennage import build_wings_empennage
from mod03_propulsion_nozzle import build_propulsion_nozzle
from mod04_landing_gear import build_landing_gear
from mod05_cockpit_canopy import build_cockpit_canopy
from mod06_stores_details import build_stores_and_details
from studio import build_studio_and_cameras, configure_cycles_agx


def audit_world_bounds() -> dict:
    """
    Evaluate true post-depsgraph world-space bounding boxes of ALL non-studio
    meshes to guarantee ZERO double-translated/floating canopies, nozzles, or
    landing gear before GLB export or rendering.
    """
    from mathutils import Vector

    bpy.context.view_layer.update()
    xs, ys, zs = [], [], []
    per_obj: dict[str, dict] = {}
    max_x_obj = ("", -1e9)
    min_x_obj = ("", 1e9)
    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.name.startswith("Studio_"):
            continue
        if len(obj.data.vertices) == 0:
            continue
        # Evaluate TRUE transformed mesh vertices (never obj.bound_box, which inflates
        # swept rotated-pivot surfaces like the 40-deg LEF_L/R by +0.184 m/side!).
        mw = obj.matrix_world
        pts = [mw @ v.co for v in obj.data.vertices]
        ox = [v.x for v in pts]
        oy = [v.y for v in pts]
        oz = [v.z for v in pts]
        o_min_x, o_max_x = min(ox), max(ox)
        if o_max_x > max_x_obj[1]:
            max_x_obj = (obj.name, o_max_x)
        if o_min_x < min_x_obj[1]:
            min_x_obj = (obj.name, o_min_x)
        xs.extend((o_min_x, o_max_x))
        ys.extend((min(oy), max(oy)))
        zs.extend((min(oz), max(oz)))
        if obj.name in ("F16_Canopy_Bubble_Gold", "F16_Nozzle_Petal_01", "F16_NoseWheel_Tire", "F16_MainWheel_L_Tire", "F16_MainWheel_R_Tire", "F16_LEF_Mesh_R", "F16_Wingtip_LAU129_R", "F16_DropTank_370Gal_R"):
            per_obj[obj.name] = {
                "x": [round(o_min_x, 4), round(o_max_x, 4)],
                "y": [round(min(oy), 4), round(max(oy), 4)],
                "z": [round(min(oz), 4), round(max(oz), 4)],
            }

    span_x = max(xs) - min(xs)
    len_y = max(ys) - min(ys)
    height_z = max(zs) - min(zs)
    z_min = min(zs)
    issues: list[str] = []

    if abs(len_y - P.PARAMS["total_length"]) > 0.05:
        issues.append(f"World length {len_y:.3f} m != target {P.PARAMS['total_length']:.3f} m (possible floating part!)")
    if abs(span_x - P.PARAMS["wingspan"]) > 0.05:
        issues.append(f"World wingspan {span_x:.3f} m != target {P.PARAMS['wingspan']:.3f} m (min_x={min_x_obj[0]}:{min_x_obj[1]:.3f}, max_x={max_x_obj[0]}:{max_x_obj[1]:.3f})")
    if abs(height_z - P.PARAMS["overall_height"]) > 0.05:
        issues.append(f"World height {height_z:.3f} m != target {P.PARAMS['overall_height']:.3f} m")
    if abs(z_min - P.PARAMS["z_ground"]) > 0.006:
        issues.append(f"World Z_min {z_min:.4f} m != ground 0.000 m (tires floating or sunken!)")
    if "F16_Canopy_Bubble_Gold" in per_obj:
        cz_max = per_obj["F16_Canopy_Bubble_Gold"]["z"][1]
        if abs(cz_max - P.PARAMS["canopy_z_peak"]) > 0.06:
            issues.append(f"Canopy crown Z={cz_max:.3f} m != target {P.PARAMS['canopy_z_peak']:.3f} m (double-transform!)")
    if "F16_Nozzle_Petal_01" in per_obj:
        ny_min = per_obj["F16_Nozzle_Petal_01"]["y"][0]
        if abs(ny_min - P.PARAMS["y_nozzle_exit"]) > 0.06:
            issues.append(f"Nozzle petal exit Y={ny_min:.3f} m != target {P.PARAMS['y_nozzle_exit']:.3f} m (double-transform!)")

    bounds = {
        "length_m": round(len_y, 4),
        "wingspan_m": round(span_x, 4),
        "height_m": round(height_z, 4),
        "z_min_m": round(z_min, 4),
        "z_max_m": round(max(zs), 4),
        "x_extrema": {"min": [min_x_obj[0], round(min_x_obj[1], 4)], "max": [max_x_obj[0], round(max_x_obj[1], 4)]},
        "y_range_m": [round(min(ys), 4), round(max(ys), 4)],
        "key_parts": per_obj,
        "issues": issues,
        "pass": len(issues) == 0,
    }
    print(f"[WORLD BOUNDS AUDIT] {json.dumps(bounds, indent=2)}")
    return bounds


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def audit_glb_json(
    glb_path: Path,
    hero_mat_name: str = "Mat_Airframe_Upper",
    transparent_mat_prefixes: tuple[str, ...] = ("Mat_Glass_", "Mat_Lens_"),
) -> dict:
    data = glb_path.read_bytes()
    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2, f"Invalid GLB header: {magic} v{version}"
    chunk_len, chunk_type = struct.unpack_from("<II", data, 12)
    assert chunk_type == 0x4E4F534A, "First chunk is not JSON"
    j = json.loads(data[20 : 20 + chunk_len].decode("utf-8"))

    mats = j.get("materials", [])
    nodes = j.get("nodes", [])
    issues: list[str] = []

    leaked_studio = [n.get("name") for n in nodes if str(n.get("name", "")).startswith("Studio_")]
    if leaked_studio:
        issues.append(f"Studio nodes leaked into GLB: {leaked_studio}")

    for m in mats:
        mname = m.get("name", "")
        pbr = m.get("pbrMetallicRoughness", {})
        bcf = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
        if hero_mat_name and mname == hero_mat_name:
            if "baseColorTexture" not in pbr and all(abs(c - 0.8) < 0.02 for c in bcf[:3]):
                issues.append(f"{mname} exported as default 0.8 grey (procedural Base Color stripped!)")
        if any(mname.startswith(pref) for pref in transparent_mat_prefixes):
            if m.get("alphaMode", "OPAQUE") != "BLEND" and "KHR_materials_transmission" not in m.get("extensions", {}):
                issues.append(f"{mname} exported as OPAQUE (procedural Alpha stripped!)")

    report = {
        "file_mb": round(total_len / (1024 * 1024), 2),
        "images": len(j.get("images", [])),
        "textures": len(j.get("textures", [])),
        "materials": len(mats),
        "meshes": len(j.get("meshes", [])),
        "nodes": len(nodes),
        "issues": issues,
        "pass": len(issues) == 0 and len(j.get("meshes", [])) > 0,
    }
    print(f"[GLB AUDIT] {json.dumps(report, indent=2)}")
    return report


def export_pure_asset_glb(out_glb: Path) -> dict:
    """Export only aircraft geometry & rig pivots (strictly excluding Studio_* / cameras / lights)."""
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.data.objects:
        if obj.type in ("CAMERA", "LIGHT"):
            continue
        if obj.name.startswith("Studio_") or obj.name.startswith("Cam_"):
            continue
        obj.select_set(True)

    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_materials="EXPORT",
        export_draco_mesh_compression_enable=False,
        export_draco_mesh_compression_level=6,
    )
    return audit_glb_json(out_glb)


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Build F-16C Block 50 High-LOD Blender Package")
    ap.add_argument("--variant", default="USAF_BLOCK50", choices=["USAF_BLOCK50", "HAVE_GLASS_V", "AGGRESSOR"])
    ap.add_argument("--clean", action="store_true", help="Omit underwing pylons & CATM-120C training stores")
    ap.add_argument("--samples", type=int, default=96)
    ap.add_argument("--export-glb", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--cams", nargs="*", default=None, help="Optional subset of camera names to render")
    ap.add_argument("--qa", action="store_true")
    return ap.parse_args(argv)


def main() -> None:
    args = parse_args()
    out_dir = HERE / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    clear_scene()
    textures = build_all_textures(variant=args.variant)
    export_mode = "glb" if args.export_glb else "cycles"
    mats = build_materials(textures, variant=args.variant, export_mode=export_mode)

    build_fuselage_lerx(mats)
    build_wings_empennage(mats)
    build_propulsion_nozzle(mats)
    build_landing_gear(mats)
    build_cockpit_canopy(mats)
    build_stores_and_details(mats, clean_config=args.clean)

    # Save pure asset .blend + export Draco GLB before adding studio bowl if needed
    cams = build_studio_and_cameras()
    backend = configure_cycles_agx(samples=args.samples)
    world_bounds = audit_world_bounds()
    if not world_bounds["pass"]:
        raise RuntimeError(f"World bounds audit failed: {world_bounds['issues']}")
    print(f"[BUILD] F-16C Block 50 v{P.PARAMS['version']} ({args.variant}) built cleanly. Cycles backend: {backend}")

    blend_path = out_dir / f"F16C_Block50_v{P.PARAMS['version']}_{args.variant}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[SAVE] {blend_path}")

    if args.export_glb:
        glb_path = out_dir / f"F16C_Block50_v{P.PARAMS['version']}.glb"
        glb_report = export_pure_asset_glb(glb_path)
        (out_dir / "glb_audit.json").write_text(json.dumps(glb_report, indent=2), encoding="utf-8")
        if not glb_report["pass"]:
            raise RuntimeError(f"GLB audit failed: {glb_report['issues']}")

    if args.qa:
        tri_count = 0
        mesh_count = 0
        for obj in bpy.data.objects:
            if obj.type == "MESH" and not obj.name.startswith("Studio_"):
                mesh_count += 1
                obj.data.calc_loop_triangles()
                tri_count += len(obj.data.loop_triangles)
        qa_summary = {
            "asset": P.PARAMS["asset_name"],
            "variant": args.variant,
            "mesh_objects": mesh_count,
            "triangles": tri_count,
            "cycles_backend": backend,
            "world_bounds": world_bounds,
            "external_qa_dir": os.environ.get("BLENDER_QA_DIR", ""),
        }
        (out_dir / "qa_report.json").write_text(json.dumps(qa_summary, indent=2), encoding="utf-8")
        print(f"[QA] {json.dumps(qa_summary)}")

    if args.render:
        # Upgrade canopy material for Cycles hero glass transmission if rendering stills
        build_materials(textures, variant=args.variant, export_mode="cycles")
        cam_list = args.cams if args.cams else list(cams.keys())
        for cname in cam_list:
            if cname not in cams:
                print(f"[WARN] Camera not found: {cname}")
                continue
            bpy.context.scene.camera = cams[cname]
            bpy.context.scene.render.filepath = str(out_dir / f"{cname}_{args.variant}.png")
            bpy.ops.render.render(write_still=True)
            print(f"[RENDER] {cname}_{args.variant}.png")


if __name__ == "__main__":
    main()
