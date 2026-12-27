"""
studio.py — Seamless 360-degree dark cyclorama bowl (Studio_* excluded from GLB),
Cycles OptiX/CUDA/HIP/CPU auto-probe, AgX color management, low-key aviation
softbox strip lighting, and 7 uncropped proof + macro cameras.
"""
from __future__ import annotations

import math
import bpy
from mathutils import Vector

import params as P
from blender_core import ensure_collection, link_object, make_loft_object


def configure_cycles_agx(samples: int = 96, res_x: int = 1920, res_y: int = 1080) -> str:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # Probe GPU backends cleanly: OPTIX -> CUDA -> HIP -> METAL -> CPU
    active_backend = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                prefs.compute_device_type = backend
                prefs.get_devices()
                gpu_devs = [d for d in prefs.devices if d.type != "CPU"]
                if gpu_devs:
                    for d in prefs.devices:
                        d.use = d.type != "CPU"
                    scene.cycles.device = "GPU"
                    active_backend = backend
                    break
            except Exception:
                continue
        if active_backend == "CPU":
            scene.cycles.device = "CPU"
    except Exception:
        scene.cycles.device = "CPU"

    # AgX Color Management with graceful fallback
    try:
        scene.view_settings.view_transform = "AgX"
        try:
            scene.view_settings.look = "AgX - Medium High Contrast"
        except Exception:
            scene.view_settings.look = "None"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = -0.10
    return active_backend


def _build_cyclorama_material() -> bpy.types.Material:
    name = "Studio_Cyclorama_Mat"
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name=name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.012, 0.013, 0.016, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.28
    bsdf.inputs["Specular IOR Level"].default_value = 0.35
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def _add_area_light(
    name: str,
    loc: tuple[float, float, float],
    target: tuple[float, float, float],
    energy: float,
    size_x: float,
    size_y: float,
    color: tuple[float, float, float],
    col: bpy.types.Collection,
    spread_deg: float = 65.0,
) -> bpy.types.Object:
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.shape = "RECTANGLE"
    ldata.size = size_x
    ldata.size_y = size_y
    ldata.energy = energy
    ldata.color = color
    if hasattr(ldata, "spread"):
        ldata.spread = math.radians(spread_deg)
    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    lobj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    link_object(lobj, col)
    return lobj


def _add_camera(
    name: str,
    loc: tuple[float, float, float],
    target: tuple[float, float, float],
    lens_mm: float,
    col: bpy.types.Collection,
) -> bpy.types.Object:
    cdata = bpy.data.cameras.new(name=name)
    cdata.lens = lens_mm
    cdata.clip_start = 0.05
    cdata.clip_end = 500.0
    cobj = bpy.data.objects.new(name=name, object_data=cdata)
    cobj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    link_object(cobj, col)
    return cobj


def build_studio_and_cameras() -> dict[str, bpy.types.Object]:
    col = ensure_collection("07_Studio_Cameras")

    # 1. Low-key neutral dark world environment
    world = bpy.context.scene.world or bpy.data.worlds.new("Studio_World")
    bpy.context.scene.world = world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    wnt = world.node_tree
    bg = next((n for n in wnt.nodes if n.type == "BACKGROUND"), None)
    if bg is not None:
        bg.inputs["Color"].default_value = (0.045, 0.055, 0.072, 1.0)
        bg.inputs["Strength"].default_value = 0.35

    # 2. Seamless 360-Degree Swept Cyclorama Bowl (radius = 48 m > 3x length)
    r_floor = 26.0
    r_wall = 48.0
    profile_rz = [
        (0.05, -0.001),
        (r_floor, -0.001),
        (r_floor + 5.0, 0.8),
        (r_floor + 11.0, 4.0),
        (r_floor + 16.5, 10.5),
        (r_wall - 2.0, 19.0),
        (r_wall, 32.0),
    ]
    rings = []
    for rad, zz in profile_rz:
        rings.append([
            (rad * math.cos(2.0 * math.pi * i / 48), rad * math.sin(2.0 * math.pi * i / 48), zz)
            for i in range(48)
        ])
    make_loft_object(
        "Studio_Cyclorama_Bowl",
        rings,
        col,
        _build_cyclorama_material(),
        cap_start=True,
        cap_end=False,
        smooth=True,
        single_sided=True,
    )

    # 3. Aviation Hangar Studio Strip Lighting
    center = (0.0, 0.0, 1.75)
    _add_area_light("Studio_Key_OverheadStrip", (4.5, 6.0, 12.5), center, 28000.0, 14.0, 3.2, (1.0, 0.98, 0.95), col, 62.0)
    _add_area_light("Studio_Fill_LeftGrazing", (-14.0, 4.5, 5.5), center, 12500.0, 12.0, 4.0, (0.82, 0.90, 1.0), col, 70.0)
    _add_area_light("Studio_Rim_RearKicker", (10.0, -13.0, 6.5), (0.0, -3.5, 2.0), 16000.0, 9.0, 2.8, (0.95, 0.92, 0.88), col, 58.0)

    # 4. Seven Uncropped Proof & Macro Cameras
    cams = {
        "Cam_Hero_Front34": _add_camera("Cam_Hero_Front34", (12.8, 13.8, 4.2), (0.0, 0.2, 1.75), 52.0, col),
        "Cam_Rear34": _add_camera("Cam_Rear34", (-12.5, -13.5, 4.4), (0.0, -0.8, 1.80), 52.0, col),
        "Cam_Side_Profile": _add_camera("Cam_Side_Profile", (23.5, 0.0, 2.2), (0.0, 0.0, 2.10), 75.0, col),
        "Cam_Top_Planform": _add_camera("Cam_Top_Planform", (0.0, 0.0, 25.0), (0.0, 0.0, 1.60), 65.0, col),
        "Cam_Front_Intake_Macro": _add_camera("Cam_Front_Intake_Macro", (2.8, 7.6, 1.15), (0.0, 2.5, 1.05), 62.0, col),
        "Cam_Nozzle_Tail_Macro": _add_camera("Cam_Nozzle_Tail_Macro", (3.6, -10.8, 2.0), (0.0, -6.4, 1.75), 65.0, col),
        "Cam_Cockpit_Interior": _add_camera("Cam_Cockpit_Interior", (0.0, 2.98, 2.48), (0.0, 4.25, 2.02), 26.0, col),
    }
    bpy.context.scene.camera = cams["Cam_Hero_Front34"]
    return cams
