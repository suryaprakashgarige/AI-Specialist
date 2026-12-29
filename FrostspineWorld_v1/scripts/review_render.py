"""Render the built asset so it can be LOOKED AT, and compare it with reference silhouettes.

  blender -b --factory-startup output/asset.blend --python scripts/review_render.py -- \
      --out output/review --refs refs --samples 24

refs/ may hold side.png, front.png, top.png: straight-on views, dark subject on white
(or transparent background), oriented like the renders (side: camera on +X, nose to the
right; front: camera on +Y; top: nose up).
Writes review_sheet.png (rows: beauty, clay; columns: hero, side, front, top), single
views, overlay_<view>.png and review_report.json.
"""
from __future__ import annotations

import argparse, json, math, sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

VIEWS = {  # name: (direction towards camera, orthographic)
    "hero": ((0.75, 1.0, 0.45), False),
    "side": ((1.0, 0.0, 0.0), True),
    "front": ((0.0, 1.0, 0.0), True),
    "top": ((0.0, 0.0, 1.0), True),
}
W, H = 960, 640


def load_rgba(path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(path), check_existing=False)
    w, h = img.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    bpy.data.images.remove(img)
    return buf.reshape(h, w, 4)  # row 0 = bottom


def save_rgba(path: Path, a: np.ndarray) -> None:
    h, w = a.shape[:2]
    img = bpy.data.images.new("sheet", w, h, alpha=True)
    img.pixels.foreach_set(np.ascontiguousarray(a, dtype=np.float32).ravel())
    img.filepath_raw, img.file_format = str(path), "PNG"
    img.save()
    bpy.data.images.remove(img)


def over_grey(a: np.ndarray, g: float = 0.5) -> np.ndarray:
    out = a.copy()
    out[..., :3] = a[..., :3] * a[..., 3:] + g * (1 - a[..., 3:])
    out[..., 3] = 1
    return out


def ref_mask(a: np.ndarray) -> np.ndarray:
    if a[..., 3].min() < 0.5:
        return a[..., 3] > 0.5
    return a[..., :3].mean(axis=2) < 0.85


def crop_to_height(m: np.ndarray, height: int = 500) -> np.ndarray:
    ys, xs = np.nonzero(m)
    if len(ys) == 0:
        raise ValueError("empty silhouette")
    m = m[ys.min(): ys.max() + 1, xs.min(): xs.max() + 1]
    width = max(1, round(m.shape[1] * height / m.shape[0]))
    yi = np.arange(height) * m.shape[0] // height
    xi = np.arange(width) * m.shape[1] // width
    return m[yi][:, xi]


def compare(render_alpha: np.ndarray, ref: np.ndarray, out: Path) -> dict:
    a, b = crop_to_height(render_alpha > 0.5), crop_to_height(ref_mask(ref))
    width = max(a.shape[1], b.shape[1])
    pad = lambda m: np.pad(m, ((0, 0), ((width - m.shape[1]) // 2, width - m.shape[1] - (width - m.shape[1]) // 2)))
    aspect_error = (a.shape[1] - b.shape[1]) / b.shape[1] * 100
    a, b = pad(a), pad(b)
    img = np.ones((*a.shape, 4), dtype=np.float32)
    img[a & b] = (0.35, 0.35, 0.35, 1)
    img[a & ~b] = (0.9, 0.15, 0.1, 1)   # red: model has, reference does not
    img[~a & b] = (0.1, 0.35, 0.9, 1)   # blue: reference has, model is missing
    save_rgba(out, img)
    return {"iou": round(float((a & b).sum() / (a | b).sum()), 3),
            "width_to_height_error_pct": round(float(aspect_error), 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/review")
    ap.add_argument("--refs", default="refs")
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--only", help="render just this root object and its children")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    out, refs = Path(args.out).resolve(), Path(args.refs).resolve()
    out.mkdir(parents=True, exist_ok=True)

    scene = bpy.context.scene
    for o in list(scene.objects):
        if o.name.startswith("Studio_") or o.type in {"LIGHT", "CAMERA"}:
            bpy.data.objects.remove(o)
    if args.only:
        root = scene.objects.get(args.only)
        if root is None:
            sys.exit(f"review_render: no object named {args.only}")
        keep = {root, *root.children_recursive}
        for o in list(scene.objects):
            if o not in keep:
                o.hide_render = o.hide_viewport = True
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    pts = [inst.matrix_world @ Vector(c) for inst in deps.object_instances
           if not inst.object.original.hide_render and inst.object.type in {"MESH", "CURVE", "CURVES", "FONT", "SURFACE"}
           for c in inst.object.bound_box]
    if not pts:
        sys.exit("review_render: no geometry in the scene")
    lo = Vector([min(p[i] for p in pts) for i in range(3)])
    hi = Vector([max(p[i] for p in pts) for i in range(3)])
    mid, size = (lo + hi) / 2, (hi - lo).length

    scene.render.engine = "CYCLES"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = W, H
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.0
    world = bpy.data.worlds.new("review_world")
    scene.world = world
    world.use_nodes = True
    bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.8, 0.82, 0.85, 1)
    bg.inputs["Strength"].default_value = 0.6
    for name, rot, energy in (("key", (50, 0, 140), 3.0), ("rim", (60, 0, -40), 2.0)):
        light = bpy.data.lights.new(name, "SUN")
        light.energy, light.angle = energy, math.radians(20)
        ob = bpy.data.objects.new(name, light)
        ob.rotation_euler = [math.radians(v) for v in rot]
        scene.collection.objects.link(ob)

    cam_data = bpy.data.cameras.new("review_cam")
    cam = bpy.data.objects.new("review_cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    clay = bpy.data.materials.new("review_clay")
    clay.use_nodes = True
    bsdf = next(n for n in clay.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.35, 0.35, 0.35, 1)
    bsdf.inputs["Roughness"].default_value = 0.45

    report: dict = {"bbox_size_m": [round(hi[i] - lo[i], 4) for i in range(3)], "silhouettes": {}}
    rows = []
    for mode in ("beauty", "clay"):
        bpy.context.view_layer.material_override = clay if mode == "clay" else None
        tiles = []
        for name, (d, ortho) in VIEWS.items():
            d = Vector(d).normalized()
            cam_data.type = "ORTHO" if ortho else "PERSP"
            cam_data.lens = 70
            dist = size * 3 if ortho else size * 2.1
            cam.location = mid + d * dist
            # top view keeps +Y (nose) up
            cam.rotation_euler = (0, 0, 0) if name == "top" else (-d).to_track_quat("-Z", "Y").to_euler()
            cam_data.clip_end = dist + size * 3
            ext = hi - lo
            u, v = {"side": (ext.y, ext.z), "front": (ext.x, ext.z),
                    "top": (ext.x, ext.y)}.get(name, (size, size))
            cam_data.ortho_scale = max(u, v * W / H) * 1.1
            path = out / f"{mode}_{name}.png"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            a = load_rgba(path)
            tiles.append(over_grey(a))
            ref = refs / f"{name}.png"
            if mode == "clay" and ortho and ref.exists():
                report["silhouettes"][name] = compare(a[..., 3], load_rgba(ref), out / f"overlay_{name}.png")
        rows.append(np.concatenate(tiles, axis=1))
    save_rgba(out / "review_sheet.png", np.concatenate(rows[::-1], axis=0))  # beauty on top
    if not report["silhouettes"]:
        report["warning"] = "No reference silhouettes: proportions are UNVERIFIED."
    (out / "review_report.json").write_text(json.dumps(report, indent=2))
    print("[REVIEW]", json.dumps(report))


if __name__ == "__main__":
    main()
