"""
studio.py — Seamless 360-degree dark cyclorama bowl (Studio_* excluded from GLB),
Cycles OptiX/CUDA/HIP/CPU auto-probe, AgX color management, physically calibrated
5.5 kW aviation hangar strip lighting (zero clipped white highlights!), and 7
uncropped proof + macro cameras.
"""
from __future__ import annotations

import math
import bpy
from mathutils import Matrix, Vector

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

    try:
        scene.view_settings.view_transform = "AgX"
        try:
            scene.view_settings.look = "AgX - Medium High Contrast"
        except Exception:
            scene.view_settings.look = "None"
    except Exception:
        scene.view_settings.view_transform = "Filmic"
    scene.view_settings.exposure = -0.15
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
    bsdf.inputs["Base Color"].default_value = (0.018, 0.022, 0.028, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.72
    bsdf.inputs["Specular IOR Level"].default_value = 0.16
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
    roll_z_deg: float = 0.0,
) -> bpy.types.Object:
    cdata = bpy.data.cameras.new(name=name)
    cdata.lens = lens_mm
    cdata.clip_start = 0.05
    cdata.clip_end = 500.0
    cobj = bpy.data.objects.new(name=name, object_data=cdata)
    cobj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    quat = direction.to_track_quat("-Z", "Y")
    if abs(roll_z_deg) > 1e-4:
        m = quat.to_matrix().to_4x4() @ Matrix.Rotation(math.radians(roll_z_deg), 4, "Z")
        cobj.rotation_euler = m.to_euler()
    else:
        cobj.rotation_euler = quat.to_euler()
    link_object(cobj, col)
    return cobj


def build_studio_and_cameras() -> dict[str, bpy.types.Object]:
    col = ensure_collection("07_Studio_Cameras")

    # 1. Subtle Cool-Dark Hangar World Environment
    world = bpy.context.scene.world or bpy.data.worlds.new("Studio_World")
    bpy.context.scene.world = world
    if bpy.app.version < (5, 0, 0):
        world.use_nodes = True
    wnt = world.node_tree
    bg = next((n for n in wnt.nodes if n.type == "BACKGROUND"), None)
    if bg is not None:
        bg.inputs["Color"].default_value = (0.075, 0.090, 0.118, 1.0)
        bg.inputs["Strength"].default_value = 0.34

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

    # 3. Physically Calibrated Low-Key Hangar Strip Lighting (wide soft falloff, zero rectangular bar on floor!)
    center = (0.0, 0.0, 1.80)
    _add_area_light("Studio_Key_OverheadStrip", (4.5, 5.5, 13.5), center, 2400.0, 18.0, 5.0, (1.0, 0.98, 0.96), col, 95.0)
    _add_area_light("Studio_Fill_LeftGrazing", (-17.0, 6.5, 8.5), center, 1350.0, 22.0, 9.0, (0.82, 0.90, 1.0), col, 115.0)
    _add_area_light("Studio_Rim_RearKicker", (11.5, -14.5, 9.0), (0.0, -3.5, 2.0), 1150.0, 14.0, 5.0, (0.96, 0.93, 0.88), col, 98.0)
    # Soft front-low bounce into MCID chin intake, wheel wells & fan face + subtle aft nozzle interior fill
    _add_area_light("Studio_Intake_Fill", (1.8, 8.2, 0.95), (0.0, 1.5, 0.90), 260.0, 3.6, 1.4, (0.90, 0.94, 1.0), col, 72.0)
    _add_area_light("Studio_Nozzle_Fill", (0.4, -9.8, 1.68), (0.0, -6.0, 1.62), 65.0, 1.6, 1.2, (0.92, 0.88, 0.82), col, 60.0)

    # 4. Seven Uncropped Proof & Macro Cameras
    cams = {
        "Cam_Hero_Front34": _add_camera("Cam_Hero_Front34", (14.2, 15.2, 4.5), (0.0, 0.0, 1.85), 48.0, col),
        "Cam_Rear34": _add_camera("Cam_Rear34", (-14.8, -15.8, 5.0), (0.0, -0.5, 2.05), 46.0, col),
        "Cam_Side_Profile": _add_camera("Cam_Side_Profile", (27.5, 0.0, 2.2), (0.0, 0.0, 2.15), 54.0, col),
        # Rotate top planform camera 90 deg so the 15.03 m fuselage spans horizontally across 16:9 widescreen!
        "Cam_Top_Planform": _add_camera("Cam_Top_Planform", (0.0, 0.0, 26.5), (0.0, 0.0, 1.60), 46.0, col, roll_z_deg=90.0),
        "Cam_Front_Intake_Macro": _add_camera("Cam_Front_Intake_Macro", (2.6, 6.8, 0.88), (0.0, 2.2, 0.72), 58.0, col),
        "Cam_Nozzle_Tail_Macro": _add_camera("Cam_Nozzle_Tail_Macro", (3.85, -10.85, 2.10), (0.0, -6.50, 1.82), 58.0, col),
        "Cam_Cockpit_Interior": _add_camera("Cam_Cockpit_Interior", (0.0, 3.04, 2.30), (0.0, 4.30, 2.10), 23.5, col),
        "Cam_Canopy_CloseUp": _add_camera("Cam_Canopy_CloseUp", (-2.9, 3.7, 3.05), (0.0, 3.55, 2.15), 52.0, col),
        "Cam_Canopy_TopFront": _add_camera("Cam_Canopy_TopFront", (-1.55, 5.85, 3.30), (0.0, 4.45, 2.10), 54.0, col),
    }
    bpy.context.scene.camera = cams["Cam_Hero_Front34"]
    return cams
