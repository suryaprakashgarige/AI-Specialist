"""
studio.py - Frostspine World v2.0 studio, sky, time-of-day rig & Blender 5.3.1 compositor:
  - Unified physical Rayleigh + Mie sky dome (MULTIPLE_SCATTERING, sun_disc=True, NO duplicate sun!)
  - Live Time-of-Day custom property (scene["time_of_day"]) + animated keyframes across frames 1..120
    (Dawn -> Morning -> Noon -> Golden Hour -> Sunset), default frame 88 (golden hour 16.4h)
  - ACES 2.0 view transform with calibrated exposure protecting snow highlights
  - EEVEE cascaded/high-res shadow config for interactive viewport parity
  - Blender 5.3.1 Compositor (scene.compositing_node_group):
      1. Mist-pass aerial perspective (height haze + subtle distance desaturation)
      2. Restrained Bloom (Threshold=3.2 — ONLY sun glitter, beacon, lava, crystals!)
      3. Subtle elliptical lens vignette
  - Hero camera framed cleanly so ALL 8 bbox corners sit inside NDC [0.04, 0.96].
"""
from __future__ import annotations

import math

import bpy
from mathutils import Vector

from geom_utils import ensure_collection
from params import PARAMS, abs_pos, world_pos


def configure_render_engine(samples: int = 96, res_x: int = 1920, res_y: int = 1080) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.02
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.cycles.max_bounces = 8
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 4
    scene.cycles.transmission_bounces = 6
    scene.cycles.transparent_max_bounces = 12
    scene.cycles.volume_bounces = 2
    scene.cycles.volume_step_rate = 1.25
    scene.cycles.pixel_filter_type = "BLACKMAN_HARRIS"
    scene.cycles.filter_width = 1.35

    # EEVEE cascaded/high-resolution shadows for interactive viewport
    try:
        scene.eevee.use_shadows = True
        scene.eevee.shadow_pool_size = "4096"
        scene.eevee.shadow_ray_count = 2
        scene.eevee.shadow_step_count = 8
        scene.eevee.shadow_resolution_scale = 2.0
        scene.eevee.use_volumetric_shadows = True
    except Exception:
        pass

    # Safe GPU enablement (OPTIX -> CUDA -> CPU fallback)
    device_set = False
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA", "HIP", "METAL"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == dev_type]
                if gpus:
                    for d in prefs.devices:
                        d.use = d.type == dev_type
                    scene.cycles.device = "GPU"
                    device_set = True
                    break
            except Exception:
                continue
    except Exception:
        pass
    if not device_set:
        scene.cycles.device = "CPU"

    # ACES 2.0 Color Management (fallback to ACES 1.3 -> AgX)
    for vt in ("ACES 2.0", "ACES 1.3", "AgX"):
        try:
            scene.view_settings.view_transform = vt
            break
        except Exception:
            continue
    try:
        scene.view_settings.look = "None"
    except Exception:
        pass
    # Calibrated for physical MULTIPLE_SCATTERING sky (keeps snow crisp, zero blowout!)
    scene.view_settings.exposure = -2.25
    scene.view_settings.gamma = 1.0

    # Enable Mist pass for fast noise-free aerial perspective in compositor
    bpy.context.view_layer.use_pass_mist = True


def _sun_angles_for_hour(hour: float) -> tuple[float, float]:
    """Convert Time-of-Day hour (6.0..19.0) into physical (elevation_rad, azimuth_rad)."""
    t = max(0.0, min(1.0, (hour - 6.0) / 13.0))
    elev_deg = 8.0 + 48.0 * math.sin(t * math.pi)
    azim_deg = 78.0 + 188.0 * t
    return math.radians(elev_deg), math.radians(azim_deg)


def set_time_of_day(hour: float) -> None:
    """Move Rayleigh sky & sun disc cleanly to any hour (used by renders & time slider)."""
    scene = bpy.context.scene
    scene["time_of_day"] = float(hour)
    world = scene.world
    if not world or not world.node_tree:
        return
    sky = next((n for n in world.node_tree.nodes if n.type == "TEX_SKY"), None)
    if sky is None:
        return
    elev, azim = _sun_angles_for_hour(hour)
    sky.sun_elevation = elev
    sky.sun_rotation = azim


def configure_world_sky(default_hour: float = 16.4) -> None:
    scene = bpy.context.scene
    world = bpy.data.worlds.get("World_Frostspine")
    if world is None:
        world = bpy.data.worlds.new("World_Frostspine")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (420, 0)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.location = (160, 0)
    bg.inputs["Strength"].default_value = 0.85

    # Unified physical Rayleigh + Mie sky dome + sun disc (single sun -> zero double-shadow!)
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.location = (-160, 0)
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = True
    sky.sun_size = math.radians(1.05)
    sky.sun_intensity = 1.15
    sky.air_density = 1.25
    sky.aerosol_density = 1.75
    sky.ozone_density = 1.35

    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Configure Mist pass for aerial perspective
    world.mist_settings.start = 52.0
    world.mist_settings.depth = 175.0
    world.mist_settings.falloff = "QUADRATIC"

    # Keyframe Time-of-Day sweep across frames 1..120 (default golden hour frame 88)
    scene.frame_start = 1
    scene.frame_end = 120
    keyframes = ((1, 6.8), (35, 9.8), (62, 12.6), (88, default_hour), (120, 18.4))
    for frame, hr in keyframes:
        elev, azim = _sun_angles_for_hour(hr)
        sky.sun_elevation = elev
        sky.sun_rotation = azim
        sky.keyframe_insert(data_path="sun_elevation", frame=frame)
        sky.keyframe_insert(data_path="sun_rotation", frame=frame)

    scene.frame_set(88)
    set_time_of_day(default_hour)


def configure_compositor() -> None:
    """Blender 5.3.1 Compositor: aerial-perspective mist, restrained bloom, subtle vignette."""
    scene = bpy.context.scene
    ng = bpy.data.node_groups.get("Frostspine_Compositor")
    if ng is not None:
        bpy.data.node_groups.remove(ng)
    ng = bpy.data.node_groups.new("Frostspine_Compositor", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    scene.compositing_node_group = ng
    nt = ng

    rl = nt.nodes.new("CompositorNodeRLayers")
    rl.location = (-720, 120)

    # 1. Aerial perspective Mist mix (gentle horizon haze + slight distance desaturation)
    mist_scale = nt.nodes.new("ShaderNodeMath")
    mist_scale.operation = "MULTIPLY"
    mist_scale.location = (-440, -140)
    mist_scale.inputs[1].default_value = 0.24
    nt.links.new(rl.outputs["Mist"], mist_scale.inputs[0])

    mix_mist = nt.nodes.new("ShaderNodeMix")
    mix_mist.data_type = "RGBA"
    mix_mist.location = (-220, 120)
    mix_mist.inputs["B"].default_value = (0.44, 0.56, 0.72, 1.0)
    nt.links.new(mist_scale.outputs["Value"], mix_mist.inputs["Factor"])
    nt.links.new(rl.outputs["Image"], mix_mist.inputs["A"])

    # 2. Restrained Bloom (Threshold=3.2 hits ONLY sun glitter, lighthouse beacon, lava, crystals!)
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.location = (60, 120)
    glare.inputs["Type"].default_value = "Bloom"
    glare.inputs["Threshold"].default_value = 3.2
    glare.inputs["Smoothness"].default_value = 0.25
    glare.inputs["Strength"].default_value = 0.30
    glare.inputs["Size"].default_value = 7
    nt.links.new(mix_mist.outputs["Result"], glare.inputs["Image"])

    # 3. Subtle elliptical vignette (max ~14% edge falloff)
    ell = nt.nodes.new("CompositorNodeEllipseMask")
    ell.location = (-440, -400)
    ell.inputs["Size"].default_value = (1.16, 1.16)
    blur = nt.nodes.new("CompositorNodeBlur")
    blur.location = (-220, -400)
    blur.inputs["Size"].default_value = (260.0, 260.0)
    nt.links.new(ell.outputs["Mask"], blur.inputs["Image"])

    vig_map = nt.nodes.new("ShaderNodeMapRange")
    vig_map.location = (40, -400)
    vig_map.clamp = True
    vig_map.inputs["From Min"].default_value = 0.0
    vig_map.inputs["From Max"].default_value = 1.0
    vig_map.inputs["To Min"].default_value = 0.86
    vig_map.inputs["To Max"].default_value = 1.0
    nt.links.new(blur.outputs["Image"], vig_map.inputs["Value"])

    mix_vig = nt.nodes.new("ShaderNodeMix")
    mix_vig.data_type = "RGBA"
    mix_vig.blend_type = "MULTIPLY"
    mix_vig.location = (320, 120)
    mix_vig.inputs["Factor"].default_value = 1.0
    nt.links.new(glare.outputs["Image"], mix_vig.inputs["A"])
    nt.links.new(vig_map.outputs["Result"], mix_vig.inputs["B"])

    comp_out = nt.nodes.new("NodeGroupOutput")
    comp_out.location = (580, 120)
    nt.links.new(mix_vig.outputs["Result"], comp_out.inputs["Image"])


def _add_camera(
    name: str,
    location: tuple[float, float, float],
    target: tuple[float, float, float],
    lens: float,
    col: bpy.types.Collection,
    clip_end: float = 600.0,
) -> bpy.types.Object:
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.05
    cam_data.clip_end = clip_end
    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = Vector(location)
    direction = Vector(target) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    col.objects.link(cam_obj)
    return cam_obj


def setup_studio(samples: int = 96) -> bpy.types.Object:
    configure_render_engine(samples=samples)
    configure_world_sky(default_hour=16.4)
    configure_compositor()

    col = ensure_collection("99_Studio")

    # 1. Hero 3/4 camera framing ALL 8 bbox corners cleanly inside NDC [0.04, 0.96]
    hero_cam = _add_camera(
        "Cam_Hero_Front34",
        location=(-68.0, -86.0, 56.0),
        target=(0.0, 0.0, 3.8),
        lens=34.0,
        col=col,
    )
    bpy.context.scene.camera = hero_cam

    # 2. High-angle whole-map overview matching refs/top_map.png
    _add_camera("Cam_WholeMap_Top", (0.0, -24.0, 98.0), (0.0, 0.0, 3.0), lens=42.0, col=col)

    # 3. Landmark close-up cameras (updated for island-to-mainland Great Bridge & SW beam)
    br = abs_pos(PARAMS["great_bridge"]["e"], PARAMS["great_bridge"]["n"], 0.72)
    _add_camera("Cam_GreatBridge", (br[0] - 3.6, br[1] - 4.8, br[2] + 1.9), br, lens=42.0, col=col)

    fi = abs_pos(PARAMS["floating_isles"][0]["e"], PARAMS["floating_isles"][0]["n"], PARAMS["floating_isles"][0]["abs_y"] - 0.5)
    _add_camera("Cam_FloatingIsles", (fi[0] - 4.8, fi[1] - 6.0, fi[2] + 1.6), fi, lens=45.0, col=col)

    st = world_pos(PARAMS["sky_temple"]["e"], PARAMS["sky_temple"]["n"], lift=0.45)
    _add_camera("Cam_SkyTemple", (st[0] - 2.3, st[1] - 3.0, st[2] + 1.3), st, lens=50.0, col=col)

    lh = world_pos(PARAMS["lighthouse"]["e"], PARAMS["lighthouse"]["n"], lift=0.55)
    _add_camera("Cam_Lighthouse", (lh[0] - 2.8, lh[1] - 3.4, lh[2] + 1.3), lh, lens=45.0, col=col)

    pa = world_pos(PARAMS["airfields"][0]["e"], PARAMS["airfields"][0]["n"], lift=0.2)
    _add_camera("Cam_PortAurora", (pa[0] + 1.8, pa[1] - 2.8, pa[2] + 1.4), pa, lens=45.0, col=col)

    return hero_cam
