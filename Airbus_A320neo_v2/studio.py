"""
studio.py (Airbus_A320neo_v2) - 360-degree seamless studio cyclorama (r=120 m, seated at z_ground=-4.050 m),
Cycles OptiX GPU + OpenImageDenoise + AgX color management, hangar softbox lighting,
and 7 uncropped proof + macro + VR cockpit cameras.
"""
from __future__ import annotations

import math

import bpy
import bmesh
from mathutils import Vector

from blender_core import ensure_collection, finalize_bm, link_to_collection, loft_rings
from params import PARAMS as P


def _configure_cycles_and_agx(samples: int = 64) -> None:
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
    radii_z = [(0.5, zg), (45.0, zg), (75.0, zg), (92.0, zg + 6.0), (108.0, zg + 22.0), (120.0, zg + 52.0), (126.0, zg + 90.0)]
    n_seg = 56
    rings = [[(r * math.cos(2 * math.pi * i / n_seg), r * math.sin(2 * math.pi * i / n_seg), z) for i in range(n_seg)] for r, z in radii_z]
    loft_rings(bm, rings, closed_ring=True, cap_start=True, cap_end=False)

    mat = bpy.data.materials.new("Mat_Studio_Cyclorama")
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.042, 0.048, 0.056, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.44
    bsdf.inputs["Specular IOR Level"].default_value = 0.30
    return finalize_bm(bm, "Studio_Cyclorama_Bowl", col, mat, smooth=True, sharp_angle_deg=None)


def _add_area_light(name: str, loc, target, energy: float, size_x: float, size_y: float, color=(1.0, 1.0, 1.0), spread_deg: float = 78.0, col=None):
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
    cdata.clip_start = 0.05
    cdata.clip_end = 500.0
    cobj = bpy.data.objects.new(name, cdata)
    cobj.location = loc
    cobj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    link_to_collection(cobj, col)
    return cobj


def setup_studio(samples: int = 64) -> dict[str, bpy.types.Object]:
    _configure_cycles_and_agx(samples=samples)
    col = ensure_collection("06_Studio_Cameras")

    world = bpy.context.scene.world or bpy.data.worlds.new("Studio_World")
    bpy.context.scene.world = world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg is not None:
        bg.inputs["Color"].default_value = (0.14, 0.17, 0.22, 1.0)
        bg.inputs["Strength"].default_value = 0.42

    _build_cyclorama(col)

    # Full-scale airliner hangar softbox rig (calibrated for 37.57 m x 35.80 m wingspan)
    _add_area_light("Studio_Light_KeyTop",      (  0.0,   0.0, 28.0), (0.0,  0.0, 0.0), 42000.0, 40.0, 14.0, (1.00, 0.98, 0.95), 80.0, col)
    _add_area_light("Studio_Light_Front34",     ( 32.0,  34.0, 14.0), (0.0,  2.0, 0.0), 32000.0, 22.0, 10.0, (1.00, 0.96, 0.91), 72.0, col)
    _add_area_light("Studio_Light_RimCool",     (-34.0, -30.0, 16.0), (0.0, -4.0, 1.0), 26000.0, 24.0,  9.0, (0.82, 0.91, 1.00), 68.0, col)
    _add_area_light("Studio_Light_CockpitFill", (  0.0,  14.8,  1.45), (0.0, 15.6, 0.45),  120.0,  1.2,  0.8, (0.96, 0.97, 1.00), 85.0, col)

    # 7 Uncropped Proof + Macro + VR Cockpit Cameras
    cams = {
        "Cam_Hero_Front34":         _add_camera("Studio_Cam_Hero_Front34",         ( 34.0,  30.0,  6.8), ( 0.0, -1.0,  0.6), 46.0, col),
        "Cam_Rear34":               _add_camera("Studio_Cam_Rear34",               (-34.0, -34.0,  7.5), ( 0.0, -2.0,  0.8), 46.0, col),
        "Cam_Side_Profile":         _add_camera("Studio_Cam_Side_Profile",         ( 56.0,  -0.8,  1.4), ( 0.0, -0.8,  1.2), 56.0, col),
        "Cam_Top_Plan":             _add_camera("Studio_Cam_Top_Plan",             (  0.0,  -0.8, 66.0), ( 0.0, -0.8,  0.0), 46.0, col),
        "Cam_Engine_Gear_Macro":    _add_camera("Studio_Cam_Engine_Gear_Macro",    (-11.2,   9.6, -1.5), (-5.2,  1.6, -2.4), 56.0, col),
        "Cam_Nose_Windshield_Macro":_add_camera("Studio_Cam_Nose_Windshield_Macro",(  7.5,  21.5,  1.6), ( 0.0, 15.4,  0.4), 58.0, col),
        "Cam_VR_Cockpit":           _add_camera("Studio_Cam_VR_Cockpit",           (P["vr_eye_x"], P["vr_eye_y"], P["vr_eye_z"]), (-0.10, P["cockpit_panel_y"] + 0.60, 0.56), 20.0, col),
    }
    bpy.context.scene.camera = cams["Cam_Hero_Front34"]
    return cams
