"""
build_all.py - Master Blender 5.2+ headless/interactive build script for Frostspine World.

Usage:
  blender --background --python build_all.py -- --qa --export-glb
  blender --background --python build_all.py -- --qa --export-glb --compression none --terrain-step 1 --tree-count 3200
  blender --background --python build_all.py -- --qa --render-hero
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy

PROJECT_ROOT = Path(__file__).resolve().parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
for p in (str(PROJECT_ROOT), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from geom_airfields import build_all_airfields
from geom_atmosphere import build_atmosphere
from geom_foliage import build_forests
from geom_landmarks import build_all_landmarks
from geom_terrain import build_terrain_system
from geom_utils import create_pivot, ensure_collection
from materials import build_materials, swap_to_glb_materials
from params import OUTPUT_DIR, PARAMS
from studio import set_time_of_day, setup_studio
from terrain_prep import bake_all_terrain_assets


def _parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description="Build Frostspine World 3D scene in Blender 5.2+")
    parser.add_argument("--qa", action="store_true", help="Run mesh QA and write output/qa_report.json")
    parser.add_argument("--export-glb", action="store_true", help="Export output/asset.glb and run audit_glb.py")
    parser.add_argument("--compression", choices=("none", "draco", "meshopt"), default="none", help="GLB compression (default: none for Unity 6)")
    parser.add_argument("--export-mode", choices=("cycles", "glb"), default="cycles", help="Initial material mode")
    parser.add_argument("--terrain-step", type=int, default=PARAMS["default_terrain_step"], help="Terrain grid stride (1=512x512 hero, 2=256x256 game)")
    parser.add_argument("--tree-count", type=int, default=PARAMS["default_tree_count"], help="Number of conifer trees to build")
    parser.add_argument("--samples", type=int, default=96, help="Cycles render samples")
    parser.add_argument("--render-hero", action="store_true", help="Render Cam_Hero_Front34 to output/hero_front34.png")
    parser.add_argument("--render-tod", action="store_true", help="Also render Dawn & Noon shots to prove shadow slider")
    parser.add_argument("--rebake-maps", action="store_true", help="Force re-bake of erosion, AO, splat & PBR textures")
    return parser.parse_args(argv)


def _clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def _export_glb_file(glb_path: Path, compression: str) -> None:
    # Deselect studio/camera/LOD1/LOD2/volumetric-only objects so clean LOD0 + soft FX cards export
    bpy.ops.object.select_all(action="DESELECT")
    for obj in bpy.data.objects:
        if obj.name.startswith("FX_Volcano_Plume_Cards"):
            obj.hide_viewport = False
            obj.select_set(True)
            continue
        if (
            obj.type in ("MESH", "EMPTY")
            and not obj.hide_render
            and not obj.name.startswith("Studio_")
            and not obj.name.startswith("Cam_")
            and not obj.name.startswith("Terrain_LOD1_")
            and not obj.name.startswith("Terrain_LOD2_")
            and not obj.name.startswith("FX_Volcano_Plume_")
        ):
            obj.select_set(True)

    kwargs = {
        "filepath": str(glb_path),
        "export_format": "GLB",
        "use_selection": True,
        "export_apply": True,
        "export_texcoords": True,
        "export_normals": True,
        "export_materials": "EXPORT",
        "export_yup": True,
    }
    if compression == "draco":
        kwargs["export_draco_mesh_compression_enable"] = True
        kwargs["export_draco_mesh_compression_level"] = 6

    bpy.ops.export_scene.gltf(**kwargs)


def main() -> int:
    args = _parse_args()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    specs = json.loads((PROJECT_ROOT / "specs.json").read_text(encoding="utf-8"))

    _clear_scene()
    bake_all_terrain_assets(force=args.rebake_maps)
    mats = build_materials(mode=args.export_mode)

    root_col = ensure_collection("00_Root")
    root_pivot = create_pivot("Pivot_WorldRoot", location=(0.0, 0.0, 0.0), col=root_col)

    build_terrain_system(root_pivot, mats, terrain_step=args.terrain_step)
    build_all_landmarks(root_pivot, mats)
    build_all_airfields(root_pivot, mats)
    build_forests(root_pivot, mats, tree_count=args.tree_count)
    build_atmosphere(root_pivot, mats)
    setup_studio(samples=args.samples)

    # Save Cycles-ready .blend BEFORE any GLB material swap
    blend_path = OUTPUT_DIR / "asset.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[BUILD] Saved {blend_path}")

    if args.qa:
        import qa_mesh

        qa_report = qa_mesh.run_mesh_qa(OUTPUT_DIR / "qa_report.json", specs=specs)
        print(f"[QA] Status={qa_report.get('pass')} tris={qa_report.get('total_triangles')} dims={qa_report.get('dimensions_m')}")

    if args.render_hero:
        scene = bpy.context.scene
        set_time_of_day(16.4)
        scene.render.filepath = str(OUTPUT_DIR / "hero_front34.png")
        bpy.ops.render.render(write_still=True)
        print(f"[RENDER] Saved {scene.render.filepath}")

    if args.render_tod:
        scene = bpy.context.scene
        prev_samples = scene.cycles.samples
        scene.cycles.samples = max(48, prev_samples // 2)
        for label, frame_no in (("hero_dawn", 1), ("hero_noon", 62)):
            scene.frame_set(frame_no)
            scene.render.filepath = str(OUTPUT_DIR / f"{label}.png")
            bpy.ops.render.render(write_still=True)
            print(f"[RENDER] Saved {scene.render.filepath} (frame {frame_no})")
        scene.frame_set(88)
        scene.cycles.samples = prev_samples

    if args.export_glb:
        swap_to_glb_materials()
        glb_path = OUTPUT_DIR / "asset.glb"
        _export_glb_file(glb_path, compression=args.compression)
        print(f"[GLB] Exported {glb_path}")

        import audit_glb

        audit_res = audit_glb.audit_glb_json(
            glb_path,
            OUTPUT_DIR / "glb_audit.json",
            required_pivots=tuple(specs.get("required_pivots", [])),
            expected_compression=args.compression,
        )
        print(f"[GLB_AUDIT] Status={audit_res.get('pass')}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
