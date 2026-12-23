"""
build_all.py - Master Blender 5.2+ LTS build, GLB export, binary GLB audit, and Cycles proof renderer
for DA40NG_Trainer_v1 (Three.js + JSBSim + VR Cockpit).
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
from mod03_propulsion_gear import build_propulsion_gear
from mod04_cockpit_canopy import build_cockpit_canopy
from params import PARAMS as P
from studio import setup_studio
from textures import generate_all_textures

REQUIRED_MOVABLE_NODES = [
    "propeller_hub",
    "propeller_blades",
    "aileron_L",
    "aileron_R",
    "flap_L",
    "flap_R",
    "elevator",
    "rudder",
    "canopy_front",
    "wheel_nose",
    "wheel_main_L",
    "wheel_main_R",
    "control_stick",
    "throttle_lever",
]


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Build DA40NG_Trainer_v1 Blender/GLB asset")
    ap.add_argument("--variant", default="DEFAULT")
    ap.add_argument("--samples", type=int, default=64)
    ap.add_argument("--export-glb", action="store_true")
    ap.add_argument("--draco", action="store_true", help="Enable Draco compression (requires DRACOLoader in Three.js)")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--cams", nargs="*", default=None, help="Subset of camera names to render")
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
    node_names = {str(n.get("name", "")) for n in nodes}
    issues: list[str] = []

    # 1. Zero leaked Studio_, Camera, or Light nodes
    leaked_studio = [n.get("name") for n in nodes if str(n.get("name", "")).startswith("Studio_")]
    if leaked_studio:
        issues.append(f"Studio nodes leaked into GLB: {leaked_studio}")
    if j.get("cameras"):
        issues.append(f"Cameras leaked into GLB: {len(j['cameras'])}")
    if j.get("animations"):
        issues.append(f"Baked animations leaked into GLB: {len(j['animations'])}")
    if "KHR_lights_punctual" in j.get("extensionsUsed", []):
        issues.append("Lights leaked into GLB")

    # 2. All required JSBSim movable objects present
    missing_movables = [name for name in REQUIRED_MOVABLE_NODES if name not in node_names]
    if missing_movables:
        issues.append(f"Missing required movable nodes: {missing_movables}")

    # 3. Material & Alpha-only Canopy Glass audit
    for m in mats:
        mname = m.get("name", "")
        pbr = m.get("pbrMetallicRoughness", {})
        bcf = pbr.get("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
        if mname == "Mat_Airframe_PearlWhite":
            if "baseColorTexture" not in pbr and all(abs(c - 0.8) < 0.02 for c in bcf[:3]):
                issues.append(f"{mname} exported as default 0.8 grey")
        if mname.startswith(("Mat_Glass_", "Mat_Lens_")):
            if m.get("alphaMode", "OPAQUE") != "BLEND":
                issues.append(f"{mname} exported as {m.get('alphaMode', 'OPAQUE')} instead of BLEND")
            if bcf[3] >= 0.65:
                issues.append(f"{mname} alpha too opaque: {bcf[3]:.2f}")
            if "KHR_materials_transmission" in m.get("extensions", {}):
                issues.append(f"{mname} has heavy KHR_materials_transmission (banned for fast Three.js VR)")

    # 4. Non-unit scale check across all exported nodes
    bad_scales = []
    for n in nodes:
        sc = n.get("scale")
        if sc and any(abs(v - 1.0) > 1e-4 for v in sc):
            bad_scales.append((n.get("name"), sc))
    if bad_scales:
        issues.append(f"Non-unit node scales detected: {bad_scales[:5]}")

    report = {
        "file_mb": round(total_len / (1024 * 1024), 2),
        "images": len(j.get("images", [])),
        "textures": len(j.get("textures", [])),
        "materials": len(mats),
        "meshes": len(j.get("meshes", [])),
        "nodes": len(nodes),
        "required_movables_found": len(REQUIRED_MOVABLE_NODES) - len(missing_movables),
        "required_movables_total": len(REQUIRED_MOVABLE_NODES),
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
    mats = build_materials(textures, export_mode="glb")

    build_fuselage_empennage(mats)
    build_wings_controls(mats)
    build_propulsion_gear(mats)
    build_cockpit_canopy(mats)

    bpy.context.view_layer.update()

    # Enforce strict unit scale on all aircraft objects before export
    for obj in bpy.data.objects:
        if not obj.name.startswith("Studio_"):
            obj.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()

    tri_stats = count_scene_triangles()
    bbox = compute_asset_bbox()
    qa_report = {
        "asset": "DA40NG_Trainer_v1",
        "total_triangles": tri_stats["total_tris"],
        "budget_ok": 60000 <= tri_stats["total_tris"] <= 95000,
        "mesh_count": tri_stats["mesh_count"],
        "bounding_box_blender": bbox,
        "top_10_meshes_by_tris": sorted(tri_stats["per_object"].items(), key=lambda kv: kv[1], reverse=True)[:10],
    }
    (out_dir / "qa_report.json").write_text(json.dumps(qa_report, indent=2), encoding="utf-8")
    print(f"[QA] Total triangles: {tri_stats['total_tris']:,} | Span={bbox['span_x_m']}m Length={bbox['length_y_m']}m Height={bbox['height_z_m']}m")

    # Export clean GLB BEFORE adding Studio cameras/lights/cyclorama
    if args.export_glb:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in bpy.data.objects:
            if not obj.name.startswith("Studio_") and obj.type in ("MESH", "EMPTY"):
                obj.select_set(True)

        glb_path = out_dir / "DA40NG_Trainer_v1.glb"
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
            print("[ERROR] GLB audit failed! Inspect output/glb_audit.json")
            return 2

    # Save Studio + Proof Render Setup
    cams = setup_studio(samples=args.samples)
    blend_path = out_dir / "DA40NG_Trainer_v1.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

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
