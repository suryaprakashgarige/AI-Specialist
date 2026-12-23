"""
studio.py - Seamless 360-degree Cycles OptiX/AgX studio bowl seated at Z = z_ground,
softbox rim/strip lighting, and 7 uncropped proof cameras (including VR Pilot Cockpit view).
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

    # GPU priority: OPTIX -> CUDA -> HIP -> METAL -> CPU fallback
    prefs = bpy.context.preferences.addons.get("cycles")
    gpu_enabled = False
    if prefs is not None:
        cprefs = prefs.preferences
        for dev_type in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                cprefs.compute_device_type = dev_type
                cprefs.get_devices()
                active = [d for d in cprefs.devices if d.type == dev_type]
                if active:
                    for d in cprefs.devices:
                        d.use = (d.type == dev_type)
                    scene.cycles.device = "GPU"
                    gpu_enabled = True
                    break
            except Exception:
                continue
    if not gpu_enabled:
        scene.cycles.device = "CPU"

    # AgX Color Management
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "None"
    scene.view_settings.exposure = -0.10

    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"


def _build_cyclorama(col: bpy.types.Collection) -> bpy.types.Object:
    zg = P["z_ground"]
    bm = bmesh.new()
    # 360-degree seamless studio bowl (radius = 36 m > 3x wingspan)
    radii_z = [
        (0.05, zg),
        (12.0, zg),
        (20.0, zg),
        (25.0, zg + 1.2),
        (29.0, zg + 4.5),
        (32.0, zg + 11.0),
        (34.0, zg + 22.0),
    ]
    n_seg = 48
    rings = [
        [(r * math.cos(2 * math.pi * i / n_seg), r * math.sin(2 * math.pi * i / n_seg), z) for i in range(n_seg)]
        for r, z in radii_z
    ]
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=False)

    # Dark hangar/studio cyclorama material
    mat = bpy.data.materials.new("Mat_Studio_Cyclorama")
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.016, 0.018, 0.022, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.28
    bsdf.inputs["Specular IOR Level"].default_value = 0.40

    return finalize_bm(bm, "Studio_Cyclorama_Bowl", col, mat, smooth=True, sharp_angle_deg=None)


def _add_area_light(name: str, loc, target, energy: float, size_x: float, size_y: float, color=(1.0, 1.0, 1.0), spread_deg: float = 68.0, col=None):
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
    direction = Vector(target) - Vector(loc)
    lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    link_to_collection(lobj, col)
    return lobj


def _add_camera(name: str, loc, target, lens_mm: float, col: bpy.types.Collection) -> bpy.types.Object:
    cdata = bpy.data.cameras.new(name)
    cdata.lens = lens_mm
    cdata.clip_start = 0.05
    cdata.clip_end = 250.0
    cobj = bpy.data.objects.new(name, cdata)
    cobj.location = loc
    direction = Vector(target) - Vector(loc)
    cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    link_to_collection(cobj, col)
    return cobj


def setup_studio(samples: int = 96) -> dict[str, bpy.types.Object]:
    _configure_cycles_and_agx(samples=samples)
    col = ensure_collection("06_Studio_Cameras")

    # Subtle low-key studio world ambient
    world = bpy.context.scene.world
    if world is None:
        world = bpy.data.worlds.new("Studio_World")
        bpy.context.scene.world = world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is not None:
        bg.inputs["Color"].default_value = (0.045, 0.055, 0.072, 1.0)
        bg.inputs["Strength"].default_value = 0.35

    _build_cyclorama(col)

    # Sculpting automotive/aviation softbox strip rig
    _add_area_light("Studio_Light_KeyTop",      ( 0.0,  1.5, 7.5), (0.0, -1.0, 0.0), 4200.0, 12.0, 3.2, (1.00, 0.99, 0.97), 65.0, col)
    _add_area_light("Studio_Light_Front34",     ( 8.5,  7.5, 4.2), (0.0,  0.0, 0.0), 3200.0,  6.0, 2.6, (1.00, 0.97, 0.93), 62.0, col)
    _add_area_light("Studio_Light_RimCool",     (-9.0, -6.5, 4.5), (0.0, -1.2, 0.1), 2400.0,  7.0, 2.2, (0.82, 0.91, 1.00), 60.0, col)
    _add_area_light("Studio_Light_CockpitFill", (-1.2,  0.6, 2.4), (0.0,  0.3, 0.0),  320.0,  1.5, 1.2, (0.95, 0.97, 1.00), 75.0, col)

    # 7 Uncropped Proof + VR Cockpit Cameras
    cams = {
        "Cam_Hero_Front34": _add_camera("Studio_Cam_Hero_Front34", ( 8.6,  7.4,  2.1), ( 0.0, -1.0, -0.15), 52.0, col),
        "Cam_Rear34":       _add_camera("Studio_Cam_Rear34",       (-8.2, -8.8,  2.3), ( 0.0, -1.2, -0.10), 52.0, col),
        "Cam_Side_Profile": _add_camera("Studio_Cam_Side_Profile", (13.2, -1.4,  0.1), ( 0.0, -1.4, -0.08), 68.0, col),
        "Cam_Top_Plan":     _add_camera("Studio_Cam_Top_Plan",     ( 0.0, -1.4, 15.8), ( 0.0, -1.4,  0.00), 48.0, col),
        "Cam_Nose_Macro":   _add_camera("Studio_Cam_Nose_Macro",   (-2.0,  4.4,  0.5), ( 0.0,  2.0,  0.10), 65.0, col),
        "Cam_Gear_Wingtip": _add_camera("Studio_Cam_Gear_Wingtip", (-3.8,  2.0, -0.35), (-1.4, -0.1, -0.60), 65.0, col),
        "Cam_VR_Cockpit":   _add_camera("Studio_Cam_VR_Cockpit",   (P["vr_eye_x"], P["vr_eye_y"], P["vr_eye_z"]), (0.0, P["panel_y"], 0.02), 24.0, col),
    }
    bpy.context.scene.camera = cams["Cam_Hero_Front34"]
    return cams
