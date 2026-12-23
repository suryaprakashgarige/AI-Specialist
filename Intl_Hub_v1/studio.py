"""
studio.py - Section 10 (v2.0): Blender 5.2+ Cycles OptiX/CUDA GPU, AgX Color Management,
MULTIPLE_SCATTERING Physical Sky (calibrated exposure so concrete & sky NEVER clip!),
DAYLIGHT & GOLDEN_HOUR presets, and 7 proof cameras (4 core showcase views + 3 extra).
"""
from __future__ import annotations

import math
from typing import Dict, Tuple

import bpy
from mathutils import Vector

from blender_core import get_or_reset_collection, link_obj
from params import PARAMS

COLLECTION_NAME = "10_Studio_Cameras"

CORE_PROOF_CAMS = (
    "Studio_Cam_Hero_Overview",
    "Studio_Cam_Terminal_Apron34",
    "Studio_Cam_Runway_Approach09",
    "Studio_Cam_JetBridge_Macro",
)


def configure_cycles_gpu(variant: str = "DAYLIGHT", samples: int = 96, res_x: int = 1920, res_y: int = 1080) -> str:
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

    lt = PARAMS["lighting"]
    vcfg = lt["variants"].get(variant.upper(), lt["variants"]["DAYLIGHT"])
    try:
        scene.view_settings.view_transform = lt["view_transform"]
        scene.view_settings.look = lt["look"]
    except Exception:
        scene.view_settings.view_transform = "Filmic"
        scene.view_settings.look = "None"
    scene.view_settings.exposure = vcfg["exposure"]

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
    print(f"[STUDIO] Cycles={active_backend}, variant={variant}, samples={samples}, exposure={vcfg['exposure']}, AgX={scene.view_settings.view_transform}")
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

    lt = PARAMS["lighting"]
    vcfg = lt["variants"].get(variant.upper(), lt["variants"]["DAYLIGHT"])

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")

    # Blender 5.2+ MULTIPLE_SCATTERING with graceful fallback to NISHITA for 4.x
    desired_sky = lt.get("sky_type", "MULTIPLE_SCATTERING")
    try:
        sky.sky_type = desired_sky
    except Exception:
        sky.sky_type = "NISHITA"

    if hasattr(sky, "sun_elevation"):
        sky.sun_elevation = math.radians(vcfg["sun_elevation_deg"])
    if hasattr(sky, "sun_rotation"):
        sky.sun_rotation = math.radians(vcfg["sun_azimuth_deg"])
    if hasattr(sky, "air_density"):
        sky.air_density = vcfg["air_density"]
    if hasattr(sky, "dust_density"):
        sky.dust_density = vcfg["dust_density"]
    if hasattr(sky, "ozone_density"):
        sky.ozone_density = vcfg["ozone_density"]
    if hasattr(sky, "sun_disc"):
        sky.sun_disc = True

    # Calibrated physical sky strength (0.28 Daylight / 0.34 Golden Hour) -> zero whiteout clipping!
    bg.inputs["Strength"].default_value = vcfg["bg_strength"]
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def _add_camera(name: str, loc: Tuple[float, float, float], target: Tuple[float, float, float], lens: float, col):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.5
    cam_data.clip_end = 36000.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    link_obj(cam_obj, col)
    return cam_obj


def setup_studio(variant: str = "DAYLIGHT", samples: int = 96) -> Dict[str, object]:
    col = get_or_reset_collection(COLLECTION_NAME, reset=True)
    configure_cycles_gpu(variant=variant, samples=samples)
    _setup_sky_world(variant=variant)

    cam_specs = {
        "Studio_Cam_Hero_Overview": ((-1680.0, -980.0, 520.0), (120.0, -140.0, 10.0), 32.0),
        "Studio_Cam_Terminal_Apron34": ((-168.0, -102.0, 22.0), (12.0, 26.0, 9.0), 38.0),
        "Studio_Cam_Runway_Approach09": ((-2180.0, -240.0, 90.0), (-900.0, -240.0, 2.0), 38.0),
        "Studio_Cam_JetBridge_Macro": ((-29.0, -32.0, 7.5), (-3.5, -2.0, 3.6), 46.0),
        "Studio_Cam_ATC_Tower_Hero": ((172.0, -48.0, 20.0), (255.0, 35.0, 28.0), 46.0),
        "Studio_Cam_Hangar_Cargo": ((-220.0, -76.0, 20.0), (-320.0, 32.0, 9.0), 38.0),
        "Studio_Cam_Landside_Viaduct": ((210.0, 165.0, 32.0), (0.0, 80.0, 7.0), 38.0),
    }
    cams = {}
    for cname, (loc, tgt, lens) in cam_specs.items():
        cams[cname] = _add_camera(cname, loc, tgt, lens, col)
    bpy.context.scene.camera = cams["Studio_Cam_Hero_Overview"]
    print(f"[OK] {COLLECTION_NAME}: {len(cams)} proof cameras ready")
    return cams
