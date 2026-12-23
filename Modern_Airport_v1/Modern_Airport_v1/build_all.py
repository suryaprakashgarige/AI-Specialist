"""
build_all.py - Master headless CLI orchestrator for Modular Modern International Airport.
Runs all 8 modular geometry builders, saves .blend, exports Draco GLB (strictly excluding Studio_*),
executes binary GLB JSON integrity auditing, and renders Cycles OptiX/AgX proof views.

Usage:
    blender --background --factory-startup --python-exit-code 1 --python build_all.py -- \
        --variant DAYLIGHT --samples 64 --export-glb --render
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
from studio import setup_studio


def audit_glb_json(
    glb_path: Path,
    hero_mat_names: tuple[str, ...] = ("Mat_Terminal_Roof_Alu", "Mat_Asphalt_Runway", "Mat_Airfield_Grass"),
    transparent_mat_prefixes: tuple[str, ...] = ("Mat_Glass_",),
) -> dict:
    """Parse binary GLB JSON chunk directly to confirm zero grey/opaque shader stripping & zero Studio leaks."""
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
                issues.append(f"{mname} exported as default 0.8 grey (procedural Base Color stripped)")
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
    """Export all airport meshes & pivots cleanly to Draco GLB, strictly excluding Studio_* objects."""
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
        export_draco_mesh_compression_enable=True,
    )
    return audit_glb_json(glb_path)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Build Modular Modern International Airport in Blender 5.2+")
    p.add_argument("--variant", default="DAYLIGHT", choices=["DAYLIGHT", "GOLDEN_HOUR"])
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--export-glb", action="store_true")
    p.add_argument("--render", action="store_true")
    p.add_argument("--qa", action="store_true")
    p.add_argument("--cams", nargs="*", default=None, help="Optional subset of camera names to render")
    p.add_argument("--sections", nargs="*", type=int, default=[1, 2, 3, 4, 5, 6, 7, 8])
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
    }
    for sec in args.sections:
        if sec in builders:
            builders[sec](mats)

    cams = setup_studio(variant=args.variant, samples=args.samples)

    # Save packed .blend file
    blend_path = out_dir / f"Modern_Airport_v1_{args.variant}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[OK] Saved .blend: {blend_path}")

    # Export Draco GLB & run binary integrity audit
    if args.export_glb:
        glb_path = out_dir / "Modern_Airport_v1.glb"
        report = export_pure_airport_glb(glb_path)
        (out_dir / "glb_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        if not report["pass"]:
            print("[FAIL] GLB audit failed!")
            return 1

    # Render Cycles proof views
    if args.render:
        scene = bpy.context.scene
        selected = args.cams if args.cams else list(cams.keys())
        for cname in selected:
            # Allow shorthand without Studio_ prefix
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
