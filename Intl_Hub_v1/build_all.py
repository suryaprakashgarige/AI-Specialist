"""
build_all.py - Master headless CLI orchestrator for Modular Modern International Airport v2.0.
Builds all 9 modular collections, executes mesh QA -> output/qa_report.json,
saves .blend, exports Modern_Airport_v2.glb (strictly excluding Studio_*),
runs binary GLB JSON integrity audit -> output/glb_audit.json,
and renders the 4 core Cycles OptiX/AgX views (or all 7 with --all-cams).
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

import bmesh
import bpy

from blender_core import clear_default_scene
from materials import build_materials
from mod01_site_layout import build_section_01
from mod02_runways_taxiways import build_section_02
from mod03_apron_stands import build_section_03
from mod04_terminal_building import build_section_04
from mod05_jet_bridges import build_section_05
from mod06_atc_tower import build_section_06
from mod07_hangar_cargo import build_section_07
from mod08_landside_viaduct import build_section_08
from mod09_gse_props import build_section_09
from mod10_hub_ils_infra import build_section_10
from studio import CORE_PROOF_CAMS, setup_studio


def run_blender_qa(out_path: Path) -> dict:
    """Inspect live Blender scene meshes for triangle totals, zero-face meshes, and bounding envelopes."""
    mesh_objs = [o for o in bpy.data.objects if o.type == "MESH" and not o.name.startswith("Studio_")]
    total_tris = 0
    empty_meshes = []
    non_manifold_solid = []
    single_sheet_keywords = ("Glass", "Glazing", "Chainlink", "Decal", "Stencil", "Numeral", "SkidZone", "OilStain", "Face", "FIDS", "Gantry_Sign", "Skirt")

    for obj in mesh_objs:
        mesh = obj.data
        mesh.calc_loop_triangles()
        tris = len(mesh.loop_triangles)
        total_tris += tris
        if tris == 0:
            empty_meshes.append(obj.name)
            continue
        if not any(k in obj.name for k in single_sheet_keywords):
            bm = bmesh.new()
            try:
                bm.from_mesh(mesh)
                bad_edges = sum(1 for e in bm.edges if not e.is_manifold)
                if bad_edges > 0:
                    non_manifold_solid.append({"object": obj.name, "non_manifold_edges": bad_edges})
            finally:
                bm.free()

    report = {
        "version": "2.0.0",
        "mesh_objects": len(mesh_objs),
        "total_triangles": total_tris,
        "packed_images": len(bpy.data.images),
        "materials": len(bpy.data.materials),
        "empty_meshes": empty_meshes,
        "non_manifold_solid_meshes": non_manifold_solid,
        "pass": len(empty_meshes) == 0 and len(non_manifold_solid) == 0 and total_tris > 0,
    }
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[QA REPORT] objects={len(mesh_objs)}, tris={total_tris:,}, non_manifold_solids={len(non_manifold_solid)}, pass={report['pass']}")
    return report


def audit_glb_json(
    glb_path: Path,
    hero_mat_names: tuple[str, ...] = ("Mat_Terminal_Roof_Alu", "Mat_Asphalt_Runway", "Mat_Airfield_Grass", "Mat_Concrete_Apron"),
    transparent_mat_prefixes: tuple[str, ...] = ("Mat_Glass_",),
) -> dict:
    data = glb_path.read_bytes()
    magic, version, total_len = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2, f"Invalid GLB header: {magic} v{version}"
    chunk_len, chunk_type = struct.unpack_from("<II", data, 12)
    assert chunk_type == 0x4E4F534A, "First GLB chunk is not JSON"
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
        if mname in hero_mat_names:
            if "baseColorTexture" not in pbr and all(abs(c - 0.8) < 0.02 for c in bcf[:3]):
                issues.append(f"{mname} exported as default 0.8 grey (Base Color stripped)")
        if any(mname.startswith(pref) for pref in transparent_mat_prefixes):
            if m.get("alphaMode", "OPAQUE") != "BLEND" and "KHR_materials_transmission" not in m.get("extensions", {}):
                issues.append(f"{mname} exported as OPAQUE (Alpha stripped!)")

    report = {
        "file": glb_path.name,
        "file_mb": round(total_len / (1024 * 1024), 2),
        "images": len(j.get("images", [])),
        "textures": len(j.get("textures", [])),
        "materials": len(mats),
        "meshes": len(j.get("meshes", [])),
        "nodes": len(nodes),
        "issues": issues,
        "pass": len(issues) == 0 and len(j.get("meshes", [])) > 0 and len(j.get("images", [])) > 0,
    }
    print(f"[GLB AUDIT] {json.dumps(report, indent=2)}")
    return report


def export_pure_airport_glb(glb_path: Path) -> dict:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.data.objects:
        if obj.name.startswith("Studio_") or obj.type in ("CAMERA", "LIGHT"):
            continue
        obj.select_set(True)

    bpy.ops.export_scene.gltf(
        filepath=str(glb_path),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_materials="EXPORT",
        export_draco_mesh_compression_enable=False,
    )
    return audit_glb_json(glb_path)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Build Modular Modern International Airport v2.0 in Blender 5.2+")
    p.add_argument("--variant", default="DAYLIGHT", choices=["DAYLIGHT", "GOLDEN_HOUR"])
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--export-glb", action="store_true")
    p.add_argument("--render", action="store_true")
    p.add_argument("--all-cams", action="store_true", help="Render all 7 cameras instead of 4 core views")
    p.add_argument("--qa", action="store_true")
    p.add_argument("--cams", nargs="*", default=None)
    p.add_argument("--sections", nargs="*", type=int, default=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    return p.parse_args(argv)


def main() -> int:
    args = parse_args()
    out_dir = HERE / "output"
    out_dir.mkdir(parents=True, exist_ok=True)

    clear_default_scene()
    mats = build_materials(export_mode="glb")

    builders = {
        1: build_section_01,
        2: build_section_02,
        3: build_section_03,
        4: build_section_04,
        5: build_section_05,
        6: build_section_06,
        7: build_section_07,
        8: build_section_08,
        9: build_section_09,
        10: build_section_10,
    }
    for sec in args.sections:
        if sec in builders:
            builders[sec](mats)

    cams = setup_studio(variant=args.variant, samples=args.samples)

    if args.qa:
        qa = run_blender_qa(out_dir / "qa_report.json")
        if not qa["pass"]:
            print("[WARN] QA flagged issues; inspect output/qa_report.json")

    blend_path = out_dir / f"Intl_Hub_v1_{args.variant}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[OK] Saved .blend: {blend_path}")

    if args.export_glb:
        glb_path = out_dir / "Intl_Hub_v1.glb"
        report = export_pure_airport_glb(glb_path)
        (out_dir / "glb_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        if not report["pass"]:
            print("[FAIL] GLB audit failed!")
            return 1

    if args.render:
        scene = bpy.context.scene
        if args.cams:
            selected = args.cams
        elif args.all_cams:
            selected = list(cams.keys())
        else:
            selected = list(CORE_PROOF_CAMS)
        for cname in selected:
            full_name = cname if cname in cams else f"Studio_{cname}"
            if full_name not in cams:
                print(f"[WARN] Camera not found: {cname}")
                continue
            scene.camera = cams[full_name]
            img_path = out_dir / f"{full_name}_{args.variant}.png"
            scene.render.filepath = str(img_path)
            bpy.ops.render.render(write_still=True)
            print(f"[OK] Rendered: {img_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
