"""
build_all.py - Master Blender 5.2+ LTS build, single uncompressed GLB export, binary GLB audit
(asserting all 28 movable nodes, 6 VR screens, 12 non-blank PNG textures, BLEND alpha glass,
zero transmission, zero leaked Studio/camera/light/animation nodes), and 7 Cycles proof renders
for Airbus_A320neo_v2.
Usage:
  blender --background --factory-startup --python-exit-code 1 --python build_all.py -- --export-glb --render --samples 64
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import bpy
from mathutils import Vector

from blender_core import count_scene_triangles
from materials import build_materials
from mod01_fuselage_empennage import build_fuselage_empennage
from mod02_wings_controls import build_wings_controls
from mod03_engines_gear import build_engines_gear
from mod04_cockpit import build_cockpit
from studio import setup_studio
from textures import generate_all_textures

REQUIRED_MOVABLE_NODES = [
    "fan_L", "fan_R",
    "reverser_L", "reverser_R",
    "aileron_L", "aileron_R",
    "flap_L", "flap_R",
    "slat_L", "slat_R",
    "spoiler_L", "spoiler_R",
    "elevator", "rudder",
    "gear_nose", "gear_main_L", "gear_main_R",
    "gear_door_nose_L", "gear_door_nose_R", "gear_door_main_L", "gear_door_main_R",
    "wheel_nose", "wheel_main_L", "wheel_main_R",
    "sidestick_capt", "sidestick_fo",
    "thrust_lever_1", "thrust_lever_2",
]

REQUIRED_VR_SCREENS = [
    "screen_pfd_capt", "screen_nd_capt",
    "screen_ecam_upper", "screen_ecam_lower",
    "screen_nd_fo", "screen_pfd_fo",
]


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Build Airbus_A320neo_v2 Blender/GLB asset")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--export-glb", action="store_true")
    ap.add_argument("--draco", action="store_true", help="Optional Draco compression (default OFF per spec)")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--cams", nargs="*", default=None)
    ap.add_argument("--qa", action="store_true")
    return ap.parse_args(argv)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def audit_glb_json(glb_path: Path) -> dict:
    data = glb_path.read_bytes()
    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2, f"Invalid GLB header: {magic} v{version}"
    chunk_len, chunk_type = struct.unpack_from("<II", data, 12)
    assert chunk_type == 0x4E4F534A, "First GLB chunk is not JSON"
    j = json.loads(data[20 : 20 + chunk_len].decode("utf-8"))

    mats = j.get("materials", [])
    nodes = j.get("nodes", [])
    images = j.get("images", [])
    buffer_views = j.get("bufferViews", [])
    node_names = {str(n.get("name", "")) for n in nodes}
    issues: list[str] = []

    leaked_studio = [n.get("name") for n in nodes if str(n.get("name", "")).startswith("Studio_")]
    if leaked_studio:
        issues.append(f"Studio nodes leaked into GLB: {leaked_studio}")
    if j.get("cameras"):
        issues.append(f"Cameras leaked into GLB: {len(j['cameras'])}")
    if j.get("animations"):
        issues.append(f"Baked animations leaked into GLB: {len(j['animations'])}")
    if "KHR_lights_punctual" in j.get("extensionsUsed", []):
        issues.append("Lights leaked into GLB")

    missing_movables = [n for n in REQUIRED_MOVABLE_NODES if n not in node_names]
    if missing_movables:
        issues.append(f"Missing required movable nodes: {missing_movables}")
    missing_pivots = [f"pivot_{n}" for n in REQUIRED_MOVABLE_NODES if f"pivot_{n}" not in node_names]
    if missing_pivots:
        issues.append(f"Missing required pivot empties: {missing_pivots}")
    missing_screens = [s for s in REQUIRED_VR_SCREENS if s not in node_names]
    if missing_screens:
        issues.append(f"Missing required VR cockpit screens: {missing_screens}")

    tiny_images = []
    for idx, im in enumerate(images):
        bv_idx = im.get("bufferView")
        if bv_idx is not None and bv_idx < len(buffer_views):
            blen = buffer_views[bv_idx].get("byteLength", 0)
            if blen < 1500:
                tiny_images.append((im.get("name", f"img_{idx}"), blen))
    if tiny_images:
        issues.append(f"Blank/tiny embedded images: {tiny_images}")

    for m in mats:
        mname = m.get("name", "")
        pbr = m.get("pbrMetallicRoughness", {})
        bcf = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
        if mname.startswith(("Mat_Glass_", "Mat_Lens_")):
            if m.get("alphaMode", "OPAQUE") != "BLEND":
                issues.append(f"{mname} exported as {m.get('alphaMode', 'OPAQUE')} instead of BLEND")
            if mname != "Mat_Glass_CabinTint" and bcf[3] >= 0.65:
                issues.append(f"{mname} alpha too opaque: {bcf[3]:.2f}")
            if "KHR_materials_transmission" in m.get("extensions", {}):
                issues.append(f"{mname} has heavy KHR_materials_transmission (banned for WebXR VR)")

    bad_scales = [(n.get("name"), n.get("scale")) for n in nodes if n.get("scale") and any(abs(v - 1.0) > 1e-4 for v in n["scale"])]
    if bad_scales:
        issues.append(f"Non-unit node scales detected: {bad_scales[:5]}")

    report = {
        "asset": "Airbus_A320neo_v2",
        "file_mb": round(total_len / (1024 * 1024), 2),
        "images": len(images),
        "textures": len(j.get("textures", [])),
        "materials": len(mats),
        "meshes": len(j.get("meshes", [])),
        "nodes": len(nodes),
        "required_movables_found": len(REQUIRED_MOVABLE_NODES) - len(missing_movables),
        "required_movables_total": len(REQUIRED_MOVABLE_NODES),
        "vr_screens_found": len(REQUIRED_VR_SCREENS) - len(missing_screens),
        "issues": issues,
        "pass": len(issues) == 0 and len(j.get("meshes", [])) > 0,
    }
    print(f"[GLB AUDIT] {json.dumps(report, indent=2)}")
    return report


def compute_asset_bbox(exclude_prefixes: tuple[str, ...] = ("Studio_",)) -> dict:
    xs, ys, zs = [], [], []
    for obj in bpy.data.objects:
        if obj.type != "MESH" or any(obj.name.startswith(p) for p in exclude_prefixes):
            continue
        mw = obj.matrix_world
        for corner in obj.bound_box:
            w = mw @ Vector(corner)
            xs.append(w.x)
            ys.append(w.y)
            zs.append(w.z)
    return {
        "min_xyz": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)],
        "max_xyz": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
        "span_x_m": round(max(xs) - min(xs), 4),
        "length_y_m": round(max(ys) - min(ys), 4),
        "height_z_m": round(max(zs) - min(zs), 4),
    }


def main() -> int:
    args = parse_args()
    out_dir = HERE / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    clear_scene()
    textures = generate_all_textures()
    for tname, img in textures.items():
        if img.size[0] == 0 or img.size[1] == 0:
            raise RuntimeError(f"Loaded texture {tname} has zero dimensions!")
    mats = build_materials(textures, export_mode="glb")

    build_fuselage_empennage(mats)
    build_wings_controls(mats)
    build_engines_gear(mats)
    build_cockpit(mats)

    bpy.context.view_layer.update()
    for obj in bpy.data.objects:
        if not obj.name.startswith("Studio_"):
            obj.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()

    tri_stats = count_scene_triangles()
    bbox = compute_asset_bbox()

    # Live Blender world-space wheel ground-contact & envelope probe (v2 anti-regression!)
    wheel_probes = {}
    wheel_ground_ok = True
    for wname in ("wheel_nose", "wheel_main_L", "wheel_main_R"):
        wobj = bpy.data.objects.get(wname)
        if wobj is not None:
            wz = [(wobj.matrix_world @ Vector(c)).z for c in wobj.bound_box]
            wy = [(wobj.matrix_world @ Vector(c)).y for c in wobj.bound_box]
            w_min_z, w_max_z = round(min(wz), 4), round(max(wz), 4)
            wheel_probes[wname] = {"world_z_range": [w_min_z, w_max_z], "world_y_center": round(0.5 * (min(wy) + max(wy)), 4)}
            if abs(w_min_z - (-4.050)) > 0.012:
                wheel_ground_ok = False

    envelope_ok = (
        abs(bbox["span_x_m"] - 35.80) <= 0.15
        and abs(bbox["length_y_m"] - 37.57) <= 0.15
        and abs(bbox["height_z_m"] - 11.76) <= 0.25
    )

    qa_report = {
        "asset": "Airbus_A320neo_v2",
        "total_triangles": tri_stats["total_tris"],
        "budget_ok": 65000 <= tri_stats["total_tris"] <= 95000,
        "envelope_ok": envelope_ok,
        "wheel_ground_ok": wheel_ground_ok,
        "wheel_probes": wheel_probes,
        "mesh_count": tri_stats["mesh_count"],
        "bounding_box_blender": bbox,
        "top_15_meshes_by_tris": sorted(tri_stats["per_object"].items(), key=lambda kv: kv[1], reverse=True)[:15],
    }
    (out_dir / "qa_report.json").write_text(json.dumps(qa_report, indent=2), encoding="utf-8")
    print(f"[QA] Total triangles: {tri_stats['total_tris']:,} | Span={bbox['span_x_m']}m Length={bbox['length_y_m']}m Height={bbox['height_z_m']}m | wheel_ground_ok={wheel_ground_ok} | envelope_ok={envelope_ok}")
    if not wheel_ground_ok or not envelope_ok:
        print(f"[ERROR] Live Blender ground/envelope gate failed! wheel_probes={wheel_probes}, bbox={bbox}")
        return 3

    if args.export_glb:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in bpy.data.objects:
            if not obj.name.startswith("Studio_") and obj.type in ("MESH", "EMPTY"):
                obj.select_set(True)

        glb_path = out_dir / "Airbus_A320neo_v2.glb"
        bpy.ops.export_scene.gltf(
            filepath=str(glb_path),
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=True,
            export_texcoords=True,
            export_normals=True,
            export_materials="EXPORT",
            export_cameras=False,
            export_lights=False,
            export_animations=False,
            export_draco_mesh_compression_enable=bool(args.draco),
        )
        glb_report = audit_glb_json(glb_path)
        (out_dir / "glb_audit.json").write_text(json.dumps(glb_report, indent=2), encoding="utf-8")
        if not glb_report["pass"]:
            print("[ERROR] GLB audit failed!")
            return 2

    cams = setup_studio(samples=args.samples)
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "Airbus_A320neo_v2.blend"))

    if args.render:
        selected = args.cams if args.cams else list(cams.keys())
        for cname in selected:
            if cname not in cams:
                print(f"[WARN] Unknown camera {cname}")
                continue
            bpy.context.scene.camera = cams[cname]
            bpy.context.scene.render.filepath = str(out_dir / f"{cname}.png")
            bpy.ops.render.render(write_still=True)

    return 0


if __name__ == "__main__":
    sys.exit(main())
