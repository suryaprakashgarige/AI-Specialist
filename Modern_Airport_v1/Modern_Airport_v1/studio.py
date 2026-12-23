"""
studio.py - Cycles OptiX/CUDA GPU configuration, AgX color management, physical Nishita sky
(DAYLIGHT and GOLDEN_HOUR variants), and 7 uncropped proof & macro cameras.
All studio objects use the `Studio_` prefix so build_all.py strictly excludes them from GLB export.
"""
from __future__ import annotations

import math
from typing import Dict, Tuple

import bpy
from mathutils import Vector

from blender_core import get_or_reset_collection, link_obj
from params import PARAMS

COLLECTION_NAME = "09_Studio_Cameras"


def configure_cycles_gpu(samples: int = 96, res_x: int = 1920, res_y: int = 1080) -> str:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.015
    scene.cycles.use_denoising = True
    if hasattr(scene.cycles, "denoiser"):
        try:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
        except Exception:
            pass
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    # AgX Color Management with graceful fallback
    try:
        scene.view_settings.view_transform = PARAMS["lighting"]["view_transform"]
        scene.view_settings.look = PARAMS["lighting"]["look"]
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "None"
    scene.view_settings.exposure = PARAMS["lighting"].get("exposure", -0.15)

    # Probe GPU backends: OPTIX -> CUDA -> HIP -> METAL -> CPU
    active_backend = "CPU"
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs is not None:
        cprefs = prefs.preferences
        for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                cprefs.compute_device_type = backend
                cprefs.get_devices()
                gpu_found = False
                for dev in cprefs.devices:
                    if dev.type == backend:
                        dev.use = True
                        gpu_found = True
                    else:
                        dev.use = False
                if gpu_found:
                    scene.cycles.device = "GPU"
                    active_backend = backend
                    break
            except Exception:
                continue
    if active_backend == "CPU":
        scene.cycles.device = "CPU"
    print(f"[STUDIO] Cycles backend={active_backend}, samples={samples}, AgX={scene.view_settings.view_transform}")
    return active_backend


def _setup_sky_world(variant: str = "DAYLIGHT") -> None:
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Studio_World")
    world = scene.world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    enum_items = [item.identifier for item in sky.bl_rna.properties["sky_type"].enum_items]
    sky.sky_type = "MULTIPLE_SCATTERING" if "MULTIPLE_SCATTERING" in enum_items else "NISHITA"

    is_golden = variant.upper() == "GOLDEN_HOUR"
    elev_deg = 8.5 if is_golden else PARAMS["lighting"]["sun_elevation_deg"]
    azim_deg = 108.0 if is_golden else PARAMS["lighting"]["sun_azimuth_deg"]

    if hasattr(sky, "sun_elevation"):
        sky.sun_elevation = math.radians(elev_deg)
    if hasattr(sky, "sun_rotation"):
        sky.sun_rotation = math.radians(azim_deg)
    if hasattr(sky, "air_density"):
        sky.air_density = 1.6 if is_golden else 1.15
    if hasattr(sky, "dust_density"):
        sky.dust_density = 2.2 if is_golden else 1.25
    if hasattr(sky, "sun_disc"):
        sky.sun_disc = True

    bg.inputs["Strength"].default_value = 0.72 if is_golden else 0.85
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def _add_camera(name: str, loc: Tuple[float, float, float], target: Tuple[float, float, float], lens: float, col):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.5
    cam_data.clip_end = 6000.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    link_obj(cam_obj, col)
    return cam_obj


def setup_studio(variant: str = "DAYLIGHT", samples: int = 96) -> Dict[str, object]:
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    configure_cycles_gpu(samples=samples)
    _setup_sky_world(variant=variant)

    # 7 Uncropped Proof & Macro Cameras covering the entire 1200x620m airport & critical close-ups
    cam_specs = {
        "Studio_Cam_Hero_Overview": ((-460.0, -470.0, 225.0), (0.0, -25.0, 8.0), 34.0),
        "Studio_Cam_Runway_Approach09": ((-690.0, -210.0, 48.0), (0.0, -210.0, 2.0), 42.0),
        "Studio_Cam_Terminal_Apron34": ((-175.0, -110.0, 24.0), (15.0, 32.0, 10.0), 38.0),
        "Studio_Cam_JetBridge_Macro": ((-45.0, -34.0, 11.5), (0.0, 4.0, 4.2), 50.0),
        "Studio_Cam_ATC_Tower_Hero": ((165.0, -55.0, 20.0), (255.0, 35.0, 28.0), 46.0),
        "Studio_Cam_Hangar_Cargo": ((-220.0, -78.0, 22.0), (-320.0, 32.0, 9.0), 38.0),
        "Studio_Cam_Landside_Viaduct": ((210.0, 165.0, 34.0), (0.0, 80.0, 7.0), 38.0),
    }
    cams = {}
    for cname, (loc, tgt, lens) in cam_specs.items():
        cams[cname] = _add_camera(cname, loc, tgt, lens, col)
    bpy.context.scene.camera = cams["Studio_Cam_Hero_Overview"]
    print(f"[OK] {COLLECTION_NAME}: {len(cams)} proof cameras ready")
    return cams
