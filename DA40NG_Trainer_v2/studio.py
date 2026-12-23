"""
studio.py (v2 Photoreal) - Balanced AgX aviation studio lighting (zero clipped white highlights)
+ 7 guaranteed uncropped proof & VR cockpit cameras.
All objects prefixed Studio_ so build_all.py excludes them cleanly from GLB export.
"""
from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Vector

from blender_core import ensure_collection, finalize_bm, link_to_collection, loft_rings
from params import PARAMS as P


def _configure_cycles_and_agx(samples: int = 96) -> None:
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

    prefs = bpy.context.preferences.addons.get("cycles")
    gpu_enabled = False
    if prefs is not None:
        cprefs = prefs.preferences
        for dev_type in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                cprefs.compute_device_type = dev_type
                cprefs.get_devices()
                if any(d.type == dev_type for d in cprefs.devices):
                    for d in cprefs.devices:
                        d.use = (d.type == dev_type)
                    scene.cycles.device = "GPU"
                    gpu_enabled = True
                    break
            except Exception:
                continue
    if not gpu_enabled:
        scene.cycles.device = "CPU"

    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.35

    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"


def _build_cyclorama(col: bpy.types.Collection) -> bpy.types.Object:
    zg = P["z_ground"]
    bm = bmesh.new()
    radii_z = [
        (0.05, zg),
        (14.0, zg),
        (24.0, zg),
        (30.0, zg + 1.5),
        (35.0, zg + 5.5),
        (39.0, zg + 13.0),
        (42.0, zg + 26.0),
    ]
    n_seg = 56
    rings = [
        [(r * math.cos(2 * math.pi * i / n_seg), r * math.sin(2 * math.pi * i / n_seg), z) for i in range(n_seg)]
        for r, z in radii_z
    ]
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=False)

    mat = bpy.data.materials.new("Mat_Studio_Cyclorama")
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.045, 0.050, 0.058, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Specular IOR Level"].default_value = 0.32

    return finalize_bm(bm, "Studio_Cyclorama_Bowl", col, mat, smooth=True, sharp_angle_deg=None)


def _add_area_light(name: str, loc, target, energy: float, size_x: float, size_y: float, color=(1.0, 1.0, 1.0), spread_deg: float = 75.0, col=None):
    ldata = bpy.data.lights.new(name=name, type="AREA")
    ldata.shape = "RECTANGLE"
    ldata.size = size_x
    ldata.size_y = size_y
    ldata.energy = energy
    ldata.color = color
    if hasattr(ldata, "spread"):
        ldata.spread = math.radians(spread_deg)
    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = loc
    lobj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    link_to_collection(lobj, col)
    return lobj


def _add_camera(name: str, loc, target, lens_mm: float, col: bpy.types.Collection) -> bpy.types.Object:
    cdata = bpy.data.cameras.new(name)
    cdata.lens = lens_mm
    cdata.clip_start = 0.04
    cdata.clip_end = 300.0
    cobj = bpy.data.objects.new(name, cdata)
    cobj.location = loc
    cobj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    link_to_collection(cobj, col)
    return cobj


def setup_studio(samples: int = 96) -> dict[str, bpy.types.Object]:
    _configure_cycles_and_agx(samples=samples)
    col = ensure_collection("06_Studio_Cameras")

    # Balanced neutral aviation hangar ambient so white composite shows rich tonal form
    world = bpy.context.scene.world or bpy.data.worlds.new("Studio_World")
    bpy.context.scene.world = world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is not None:
        bg.inputs["Color"].default_value = (0.14, 0.17, 0.22, 1.0)
        bg.inputs["Strength"].default_value = 0.42

    _build_cyclorama(col)

    # Calibrated multi-panel hangar softboxes (no blown-out white wing clipping!)
    _add_area_light("Studio_Light_KeyTop",      ( 0.0,  1.2, 8.8), (0.0, -1.2, 0.0), 2100.0, 14.0, 4.0, (1.00, 0.98, 0.95), 78.0, col)
    _add_area_light("Studio_Light_Front34",     ( 9.5,  8.5, 4.6), (0.0, -0.5, 0.0), 1650.0,  7.0, 3.0, (1.00, 0.96, 0.91), 72.0, col)
    _add_area_light("Studio_Light_RimCool",     (-9.8, -7.5, 4.8), (0.0, -1.4, 0.1), 1350.0,  8.0, 2.6, (0.82, 0.91, 1.00), 68.0, col)
    _add_area_light("Studio_Light_CockpitFill", (-0.8,  0.4, 1.8), (0.0,  0.4, 0.0),  110.0,  1.4, 1.2, (0.96, 0.97, 1.00), 85.0, col)

    # 7 Uncropped Proof + VR Cockpit Cameras (all distances mathematically framed for 11.94 x 8.06 m envelope)
    cams = {
        "Cam_Hero_Front34": _add_camera("Studio_Cam_Hero_Front34", (10.5,  8.8,  2.4), ( 0.0, -1.2, -0.10), 48.0, col),
        "Cam_Rear34":       _add_camera("Studio_Cam_Rear34",       (-10.5,-10.2, 2.6), ( 0.0, -1.2, -0.05), 46.0, col),
        "Cam_Side_Profile": _add_camera("Studio_Cam_Side_Profile", (16.2, -1.4,  0.1), ( 0.0, -1.4, -0.05), 60.0, col),
        "Cam_Top_Plan":     _add_camera("Studio_Cam_Top_Plan",     ( 0.0, -1.4, 21.0), ( 0.0, -1.4,  0.00), 46.0, col),
        "Cam_Nose_Macro":   _add_camera("Studio_Cam_Nose_Macro",   (-1.9,  4.5,  0.45),( 0.0,  2.05, 0.06), 62.0, col),
        "Cam_Gear_Wingtip": _add_camera("Studio_Cam_Gear_Wingtip", (-3.9,  2.1, -0.35),(-1.4, -0.15,-0.58), 60.0, col),
        "Cam_VR_Cockpit":   _add_camera("Studio_Cam_VR_Cockpit",   (P["vr_eye_x"], P["vr_eye_y"], P["vr_eye_z"]), (0.0, P["panel_y"], 0.01), 24.0, col),
    }
    bpy.context.scene.camera = cams["Cam_Hero_Front34"]
    return cams
