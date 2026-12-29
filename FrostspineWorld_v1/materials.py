"""
materials.py - Frostspine World v2.0 dual Cycles + GLB PBR material library:
  - Triplanar world-space biome splat mapping (zero cliff UV stretching!)
  - Multi-scale distance-faded tangent-space detail normals (erosion + rock strata + micro)
  - 16-ray horizon-based baked AO + live crevice AO
  - Beer-Lambert depth water, organic shoreline foam, dual-scale sun glitter ripples & real reflection
  - Flowing frothy waterfall ribbon shader (animated downward UV drift!)
  - Coursed ashlar masonry stone & canvas-painted numbered runway pavement
  - Per-tree vertex-color variation for lush instanced foliage
  - Real Principled Volume volcano plume + soft mist/dust/cloud shaders
  - Clean glTF-2.0 material graph rebuild for Unity 6 / glTFast export
"""
from __future__ import annotations

import math

import bpy

from params import ASSETS_DIR

BAKED_DIR = ASSETS_DIR / "baked"


def _load_packed_image(filename: str, colorspace: str = "sRGB", baked: bool = False) -> bpy.types.Image:
    """Load an image from disk once, set colorspace, and pack safely into .blend."""
    img = bpy.data.images.get(filename)
    if img is None:
        base = BAKED_DIR if baked else ASSETS_DIR
        path = base / filename
        if not path.exists():
            raise FileNotFoundError(f"Required texture missing: {path}")
        img = bpy.data.images.load(str(path), check_existing=True)
        img.name = filename
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    if not img.packed_file:
        try:
            img.pack()
        except Exception:
            pass
    return img


def _new_principled(
    name: str,
    base_color: tuple[float, float, float, float],
    metallic: float = 0.0,
    roughness: float = 0.65,
    specular_ior: float = 0.5,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.1,
    emission_color: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
    transmission_weight: float = 0.0,
    alpha: float = 1.0,
    albedo_img: bpy.types.Image | None = None,
    normal_img: bpy.types.Image | None = None,
    normal_scale: float = 0.0,
    uv_repeat: float = 1.0,
    albedo_tint: tuple[float, float, float, float] | None = None,
    blend_mode_blended: bool = False,
) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (520, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (180, 0)
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular_ior
    bsdf.inputs["Coat Weight"].default_value = coat_weight
    bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    bsdf.inputs["Transmission Weight"].default_value = transmission_weight
    bsdf.inputs["Alpha"].default_value = alpha
    if emission_color is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = emission_color
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if blend_mode_blended:
        try:
            mat.surface_render_method = "BLENDED"
        except Exception:
            pass

    if albedo_img is not None or (normal_img is not None and normal_scale > 0.0):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (-860, -120)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.location = (-660, -120)
        mp.inputs["Scale"].default_value = (uv_repeat, uv_repeat, 1.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

        if albedo_img is not None:
            tex_a = nt.nodes.new("ShaderNodeTexImage")
            tex_a.location = (-380, 140)
            tex_a.image = albedo_img
            nt.links.new(mp.outputs["Vector"], tex_a.inputs["Vector"])
            if albedo_tint is not None:
                mix_t = nt.nodes.new("ShaderNodeMix")
                mix_t.data_type = "RGBA"
                mix_t.blend_type = "MULTIPLY"
                mix_t.location = (-80, 140)
                mix_t.inputs["Factor"].default_value = 1.0
                mix_t.inputs["B"].default_value = albedo_tint
                nt.links.new(tex_a.outputs["Color"], mix_t.inputs["A"])
                nt.links.new(mix_t.outputs["Result"], bsdf.inputs["Base Color"])
            else:
                nt.links.new(tex_a.outputs["Color"], bsdf.inputs["Base Color"])

        if normal_img is not None and normal_scale > 0.0:
            tex_n = nt.nodes.new("ShaderNodeTexImage")
            tex_n.location = (-380, -220)
            tex_n.image = normal_img
            nmap = nt.nodes.new("ShaderNodeNormalMap")
            nmap.location = (-80, -220)
            nmap.inputs["Strength"].default_value = normal_scale
            nt.links.new(mp.outputs["Vector"], tex_n.inputs["Vector"])
            nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
            nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _build_terrain_material(
    mode: str,
    albedo_baked: bpy.types.Image,
    splat_img: bpy.types.Image,
    ao_img: bpy.types.Image,
    rough_img: bpy.types.Image,
    erosion_norm: bpy.types.Image,
    rock_norm: bpy.types.Image,
    micro_norm: bpy.types.Image,
) -> bpy.types.Material:
    mat = bpy.data.materials.get("Mat_Terrain")
    if mat is None:
        mat = bpy.data.materials.new(name="Mat_Terrain")
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (1180, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (860, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.36
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1380, 120)

    tex_alb = nt.nodes.new("ShaderNodeTexImage")
    tex_alb.location = (-980, 380)
    tex_alb.image = albedo_baked
    nt.links.new(tc.outputs["UV"], tex_alb.inputs["Vector"])

    # Primary erosion tangent-space normal (always active — crisp gullies in Cycles + GLB!)
    tex_en = nt.nodes.new("ShaderNodeTexImage")
    tex_en.location = (-980, -340)
    tex_en.image = erosion_norm
    nt.links.new(tc.outputs["UV"], tex_en.inputs["Vector"])

    if mode == "glb":
        # Direct glTF-2.0 compliant graph: baked AO albedo + erosion normal + roughness map
        tex_r = nt.nodes.new("ShaderNodeTexImage")
        tex_r.location = (-600, 40)
        tex_r.image = rough_img
        nt.links.new(tc.outputs["UV"], tex_r.inputs["Vector"])
        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.location = (220, -260)
        nmap.inputs["Strength"].default_value = 0.85
        nt.links.new(tex_alb.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])
        nt.links.new(tex_en.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
        return mat

    # --- CYCLES HERO: Triplanar cliff rock + biome splat + horizon AO + distance-faded multi-scale normals ---
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (-1380, -260)

    # Triplanar rock texture (box projection avoids ALL vertical cliff UV stretching!)
    tex_rock_col = nt.nodes.new("ShaderNodeTexImage")
    tex_rock_col.location = (-980, 80)
    tex_rock_col.image = rock_norm
    tex_rock_col.projection = "BOX"
    tex_rock_col.projection_blend = 0.35
    mp_tri = nt.nodes.new("ShaderNodeMapping")
    mp_tri.location = (-1180, -40)
    mp_tri.inputs["Scale"].default_value = (0.35, 0.35, 0.35)
    nt.links.new(geom.outputs["Position"], mp_tri.inputs["Vector"])
    nt.links.new(mp_tri.outputs["Vector"], tex_rock_col.inputs["Vector"])

    # Read splat masks: R=rock/cliff, G=snow, B=sand/desert, A=salt/alpine
    tex_splat = nt.nodes.new("ShaderNodeTexImage")
    tex_splat.location = (-980, 640)
    tex_splat.image = splat_img
    nt.links.new(tc.outputs["UV"], tex_splat.inputs["Vector"])
    sep_sp = nt.nodes.new("ShaderNodeSeparateColor")
    sep_sp.location = (-680, 640)
    nt.links.new(tex_splat.outputs["Color"], sep_sp.inputs["Color"])

    # Slope-driven triplanar granite tint on cliffs (zero UV stretch on fjord/peak faces)
    sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep_n.location = (-1140, -260)
    nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
    cliff_map = nt.nodes.new("ShaderNodeMapRange")
    cliff_map.location = (-860, -180)
    cliff_map.clamp = True
    cliff_map.inputs["From Min"].default_value = 0.80
    cliff_map.inputs["From Max"].default_value = 0.38
    cliff_map.inputs["To Min"].default_value = 0.0
    cliff_map.inputs["To Max"].default_value = 0.72
    nt.links.new(sep_n.outputs["Z"], cliff_map.inputs["Value"])

    # Modulate slate cliff color with triplanar rock strata luminance
    sep_rk = nt.nodes.new("ShaderNodeSeparateColor")
    sep_rk.location = (-680, 80)
    nt.links.new(tex_rock_col.outputs["Color"], sep_rk.inputs["Color"])
    rk_ramp = nt.nodes.new("ShaderNodeMapRange")
    rk_ramp.location = (-460, 80)
    rk_ramp.inputs["From Min"].default_value = 0.25
    rk_ramp.inputs["From Max"].default_value = 0.80
    rk_ramp.inputs["To Min"].default_value = 0.11
    rk_ramp.inputs["To Max"].default_value = 0.26
    nt.links.new(sep_rk.outputs["Red"], rk_ramp.inputs["Value"])

    comb_rk = nt.nodes.new("ShaderNodeCombineColor")
    comb_rk.location = (-240, 80)
    nt.links.new(rk_ramp.outputs["Result"], comb_rk.inputs["Red"])
    nt.links.new(rk_ramp.outputs["Result"], comb_rk.inputs["Green"])
    mul_b = nt.nodes.new("ShaderNodeMath")
    mul_b.operation = "MULTIPLY"
    mul_b.location = (-360, -20)
    mul_b.inputs[1].default_value = 1.08
    nt.links.new(rk_ramp.outputs["Result"], mul_b.inputs[0])
    nt.links.new(mul_b.outputs["Value"], comb_rk.inputs["Blue"])

    mix_cliff = nt.nodes.new("ShaderNodeMix")
    mix_cliff.data_type = "RGBA"
    mix_cliff.location = (0, 340)
    nt.links.new(cliff_map.outputs["Result"], mix_cliff.inputs["Factor"])
    nt.links.new(tex_alb.outputs["Color"], mix_cliff.inputs["A"])
    nt.links.new(comb_rk.outputs["Color"], mix_cliff.inputs["B"])

    # Snow highlight protection & subtle cool alpine scatter
    mix_snow = nt.nodes.new("ShaderNodeMix")
    mix_snow.data_type = "RGBA"
    mix_snow.location = (260, 360)
    mix_snow.inputs["B"].default_value = (0.78, 0.83, 0.90, 1.0)
    mul_sn = nt.nodes.new("ShaderNodeMath")
    mul_sn.operation = "MULTIPLY"
    mul_sn.location = (60, 560)
    mul_sn.inputs[1].default_value = 0.42
    nt.links.new(sep_sp.outputs["Green"], mul_sn.inputs[0])
    nt.links.new(mul_sn.outputs["Value"], mix_snow.inputs["Factor"])
    nt.links.new(mix_cliff.outputs["Result"], mix_snow.inputs["A"])

    # Baked 16-ray horizon AO + subtle live crevice AO
    tex_ao = nt.nodes.new("ShaderNodeTexImage")
    tex_ao.location = (-200, 620)
    tex_ao.image = ao_img
    nt.links.new(tc.outputs["UV"], tex_ao.inputs["Vector"])
    ao_live = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao_live.samples = 8
    ao_live.inputs["Distance"].default_value = 1.6
    ao_live.location = (200, 620)

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.location = (540, 360)
    mix_ao.inputs["Factor"].default_value = 0.38
    nt.links.new(mix_snow.outputs["Result"], mix_ao.inputs["A"])
    nt.links.new(ao_live.outputs["Color"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness map (snow 0.34, wet shore 0.44, desert/rock matte 0.86-0.92)
    tex_r = nt.nodes.new("ShaderNodeTexImage")
    tex_r.location = (240, 40)
    tex_r.image = rough_img
    nt.links.new(tc.outputs["UV"], tex_r.inputs["Vector"])
    nt.links.new(tex_r.outputs["Color"], bsdf.inputs["Roughness"])

    # --- Distance-faded multi-scale detail normal mapping ---
    cam_d = nt.nodes.new("ShaderNodeCameraData")
    cam_d.location = (-680, -680)
    fade_med = nt.nodes.new("ShaderNodeMapRange")
    fade_med.location = (-400, -560)
    fade_med.clamp = True
    fade_med.inputs["From Min"].default_value = 18.0
    fade_med.inputs["From Max"].default_value = 95.0
    fade_med.inputs["To Min"].default_value = 0.55
    fade_med.inputs["To Max"].default_value = 0.10
    nt.links.new(cam_d.outputs["View Z Depth"], fade_med.inputs["Value"])

    fade_micro = nt.nodes.new("ShaderNodeMapRange")
    fade_micro.location = (-400, -780)
    fade_micro.clamp = True
    fade_micro.inputs["From Min"].default_value = 4.0
    fade_micro.inputs["From Max"].default_value = 34.0
    fade_micro.inputs["To Min"].default_value = 0.42
    fade_micro.inputs["To Max"].default_value = 0.0
    nt.links.new(cam_d.outputs["View Z Depth"], fade_micro.inputs["Value"])

    # Triplanar rock strata normal (tiled macro)
    mp_r = nt.nodes.new("ShaderNodeMapping")
    mp_r.location = (-980, -580)
    mp_r.inputs["Scale"].default_value = (1.6, 1.6, 1.6)
    tex_rn = nt.nodes.new("ShaderNodeTexImage")
    tex_rn.location = (-740, -500)
    tex_rn.image = rock_norm
    tex_rn.projection = "BOX"
    tex_rn.projection_blend = 0.35
    nt.links.new(geom.outputs["Position"], mp_r.inputs["Vector"])
    nt.links.new(mp_r.outputs["Vector"], tex_rn.inputs["Vector"])

    # Fine micro grain normal (high freq, fades out far away)
    mp_m = nt.nodes.new("ShaderNodeMapping")
    mp_m.location = (-980, -820)
    mp_m.inputs["Scale"].default_value = (96.0, 96.0, 1.0)
    tex_mn = nt.nodes.new("ShaderNodeTexImage")
    tex_mn.location = (-740, -820)
    tex_mn.image = micro_norm
    nt.links.new(tc.outputs["UV"], mp_m.inputs["Vector"])
    nt.links.new(mp_m.outputs["Vector"], tex_mn.inputs["Vector"])

    # Blend normals via stacked NormalMap nodes (eroded gullies -> strata -> fine grain)
    nm_base = nt.nodes.new("ShaderNodeNormalMap")
    nm_base.location = (-20, -340)
    nm_base.inputs["Strength"].default_value = 0.90
    nt.links.new(tex_en.outputs["Color"], nm_base.inputs["Color"])

    nm_med = nt.nodes.new("ShaderNodeNormalMap")
    nm_med.location = (240, -480)
    nt.links.new(fade_med.outputs["Result"], nm_med.inputs["Strength"])
    nt.links.new(tex_rn.outputs["Color"], nm_med.inputs["Color"])

    mix_n1 = nt.nodes.new("ShaderNodeVectorMath")
    mix_n1.operation = "NORMALIZE"
    mix_n1.location = (480, -380)
    add_n1 = nt.nodes.new("ShaderNodeVectorMath")
    add_n1.operation = "ADD"
    add_n1.location = (340, -320)
    nt.links.new(nm_base.outputs["Normal"], add_n1.inputs[0])
    nt.links.new(nm_med.outputs["Normal"], add_n1.inputs[1])
    nt.links.new(add_n1.outputs["Vector"], mix_n1.inputs[0])

    nm_micro = nt.nodes.new("ShaderNodeNormalMap")
    nm_micro.location = (240, -740)
    nt.links.new(fade_micro.outputs["Result"], nm_micro.inputs["Strength"])
    nt.links.new(tex_mn.outputs["Color"], nm_micro.inputs["Color"])

    add_n2 = nt.nodes.new("ShaderNodeVectorMath")
    add_n2.operation = "ADD"
    add_n2.location = (560, -560)
    nt.links.new(mix_n1.outputs["Vector"], add_n2.inputs[0])
    nt.links.new(nm_micro.outputs["Normal"], add_n2.inputs[1])

    norm_final = nt.nodes.new("ShaderNodeVectorMath")
    norm_final.operation = "NORMALIZE"
    norm_final.location = (700, -460)
    nt.links.new(add_n2.outputs["Vector"], norm_final.inputs[0])
    nt.links.new(norm_final.outputs["Vector"], bsdf.inputs["Normal"])

    return mat


def _build_ocean_material(
    mode: str,
    foam_depth_img: bpy.types.Image,
    water_norm: bpy.types.Image,
) -> bpy.types.Material:
    mat = bpy.data.materials.get("Mat_Ocean_Water")
    if mat is None:
        mat = bpy.data.materials.new(name="Mat_Ocean_Water")
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (760, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (440, 0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["IOR"].default_value = 1.333
    bsdf.inputs["Specular IOR Level"].default_value = 0.58
    bsdf.inputs["Coat Weight"].default_value = 0.45 if mode == "cycles" else 0.0
    bsdf.inputs["Coat Roughness"].default_value = 0.03
    bsdf.inputs["Alpha"].default_value = 0.94
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-1040, 0)

    # Primary wave ripple normal (GLB safe)
    mp1 = nt.nodes.new("ShaderNodeMapping")
    mp1.location = (-740, -240)
    mp1.inputs["Scale"].default_value = (44.0, 44.0, 1.0)
    tex_n1 = nt.nodes.new("ShaderNodeTexImage")
    tex_n1.location = (-480, -240)
    tex_n1.image = water_norm
    nt.links.new(tc.outputs["UV"], mp1.inputs["Vector"])
    nt.links.new(mp1.outputs["Vector"], tex_n1.inputs["Vector"])

    if mode == "glb":
        bsdf.inputs["Base Color"].default_value = (0.025, 0.145, 0.245, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.07
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.location = (60, -240)
        nm.inputs["Strength"].default_value = 0.22
        nt.links.new(tex_n1.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        return mat

    # Cycles: Beer-Lambert depth fade + organic shoreline foam + dual-scale glitter ripples
    tex_fd = nt.nodes.new("ShaderNodeTexImage")
    tex_fd.location = (-700, 220)
    tex_fd.image = foam_depth_img
    nt.links.new(tc.outputs["UV"], tex_fd.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    sep.location = (-420, 220)
    nt.links.new(tex_fd.outputs["Color"], sep.inputs["Color"])

    mix_depth = nt.nodes.new("ShaderNodeMix")
    mix_depth.data_type = "RGBA"
    mix_depth.location = (-120, 260)
    mix_depth.inputs["A"].default_value = (0.065, 0.310, 0.340, 1.0)  # Shallow coastal turquoise
    mix_depth.inputs["B"].default_value = (0.010, 0.045, 0.125, 1.0)  # Deep pelagic navy
    nt.links.new(sep.outputs["Red"], mix_depth.inputs["Factor"])

    # Mix organic white shoreline foam band
    mix_foam = nt.nodes.new("ShaderNodeMix")
    mix_foam.data_type = "RGBA"
    mix_foam.location = (160, 240)
    mix_foam.inputs["B"].default_value = (0.86, 0.90, 0.93, 1.0)
    nt.links.new(sep.outputs["Green"], mix_foam.inputs["Factor"])
    nt.links.new(mix_depth.outputs["Result"], mix_foam.inputs["A"])
    nt.links.new(mix_foam.outputs["Result"], bsdf.inputs["Base Color"])

    # Roughness rougher on frothy foam, mirror-glossy on open water for real reflection & glitter
    map_r = nt.nodes.new("ShaderNodeMapRange")
    map_r.location = (160, 20)
    map_r.inputs["From Min"].default_value = 0.0
    map_r.inputs["From Max"].default_value = 1.0
    map_r.inputs["To Min"].default_value = 0.045
    map_r.inputs["To Max"].default_value = 0.48
    nt.links.new(sep.outputs["Green"], map_r.inputs["Value"])
    nt.links.new(map_r.outputs["Result"], bsdf.inputs["Roughness"])

    # Dual rotated ripple frequencies for crisp sun glitter
    mp2 = nt.nodes.new("ShaderNodeMapping")
    mp2.location = (-740, -520)
    mp2.inputs["Scale"].default_value = (118.0, 118.0, 1.0)
    mp2.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(37.0))
    tex_n2 = nt.nodes.new("ShaderNodeTexImage")
    tex_n2.location = (-480, -520)
    tex_n2.image = water_norm
    nt.links.new(tc.outputs["UV"], mp2.inputs["Vector"])
    nt.links.new(mp2.outputs["Vector"], tex_n2.inputs["Vector"])

    nm1 = nt.nodes.new("ShaderNodeNormalMap")
    nm1.location = (-160, -240)
    nm1.inputs["Strength"].default_value = 0.16
    nt.links.new(tex_n1.outputs["Color"], nm1.inputs["Color"])

    nm2 = nt.nodes.new("ShaderNodeNormalMap")
    nm2.location = (-160, -520)
    nm2.inputs["Strength"].default_value = 0.10
    nt.links.new(tex_n2.outputs["Color"], nm2.inputs["Color"])

    add_n = nt.nodes.new("ShaderNodeVectorMath")
    add_n.operation = "ADD"
    add_n.location = (90, -340)
    nt.links.new(nm1.outputs["Normal"], add_n.inputs[0])
    nt.links.new(nm2.outputs["Normal"], add_n.inputs[1])
    norm_n = nt.nodes.new("ShaderNodeVectorMath")
    norm_n.operation = "NORMALIZE"
    norm_n.location = (260, -340)
    nt.links.new(add_n.outputs["Vector"], norm_n.inputs[0])
    nt.links.new(norm_n.outputs["Vector"], bsdf.inputs["Normal"])
    return mat


def _build_waterfall_material(mode: str, wf_img: bpy.types.Image) -> bpy.types.Material:
    mat = bpy.data.materials.get("Mat_Waterfall")
    if mat is None:
        mat = bpy.data.materials.new(name="Mat_Waterfall")
    nt = mat.node_tree
    nt.nodes.clear()
    try:
        mat.surface_render_method = "BLENDED"
    except Exception:
        pass

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (560, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (220, 0)
    bsdf.inputs["Roughness"].default_value = 0.14
    bsdf.inputs["Emission Color"].default_value = (0.68, 0.88, 0.98, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.25
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-740, 0)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.location = (-520, 0)
    mp.inputs["Scale"].default_value = (1.0, 1.0, 1.0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-240, 0)
    tex.image = wf_img
    tex.extension = "CLIP" if mode == "cycles" else "REPEAT"
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    return mat


def _build_foliage_material(mode: str) -> bpy.types.Material:
    mat = bpy.data.materials.get("Mat_Tree_Foliage")
    if mat is None:
        mat = bpy.data.materials.new(name="Mat_Tree_Foliage")
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (440, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (140, 0)
    bsdf.inputs["Roughness"].default_value = 0.78
    bsdf.inputs["Specular IOR Level"].default_value = 0.25
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if mode == "glb":
        bsdf.inputs["Base Color"].default_value = (0.065, 0.165, 0.062, 1.0)
        return mat

    # Use per-tree vertex color attribute "TreeTint" for organic color variation
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "TreeTint"
    attr.location = (-260, 80)
    nt.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def _build_soft_particle_mat(name: str, puff_img: bpy.types.Image, tint: tuple[float, float, float, float], alpha_mul: float) -> bpy.types.Material:
    mat = bpy.data.materials.get(name)
    if mat is None:
        mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    nt.nodes.clear()
    try:
        mat.surface_render_method = "BLENDED"
    except Exception:
        pass
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (500, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (180, 0)
    bsdf.inputs["Base Color"].default_value = tint
    bsdf.inputs["Roughness"].default_value = 0.96
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-600, -100)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.location = (-340, -100)
    tex.image = puff_img
    tex.extension = "CLIP"
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.location = (-60, -160)
    mul.inputs[1].default_value = alpha_mul
    nt.links.new(tc.outputs["UV"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Alpha"], mul.inputs[0])
    nt.links.new(mul.outputs["Value"], bsdf.inputs["Alpha"])
    return mat


def _build_volumetric_plume_mat() -> bpy.types.Material:
    mat = bpy.data.materials.get("Mat_Volcano_Volume")
    if mat is None:
        mat = bpy.data.materials.new(name="Mat_Volcano_Volume")
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (640, 0)
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.location = (320, 0)
    vol.inputs["Color"].default_value = (0.24, 0.22, 0.21, 1.0)
    vol.inputs["Anisotropy"].default_value = 0.35
    vol.inputs["Blackbody Intensity"].default_value = 0.0
    nt.links.new(vol.outputs["Volume"], out.inputs["Volume"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-780, 0)
    # Radial spherical falloff inside EACH lobe's normalized Generated bounds (0..1 -> -1..+1)
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "QUADRATIC_SPHERE"
    grad.location = (-420, 120)
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.location = (-620, 120)
    mp.inputs["Location"].default_value = (-1.0, -1.0, -1.0)
    mp.inputs["Scale"].default_value = (2.0, 2.0, 2.0)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], grad.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-420, -140)
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 6.0
    noise.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

    sub = nt.nodes.new("ShaderNodeMath")
    sub.operation = "MULTIPLY"
    sub.location = (-160, 0)
    nt.links.new(grad.outputs["Fac"], sub.inputs[0])
    nt.links.new(noise.outputs["Fac"], sub.inputs[1])

    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.location = (60, 0)
    ramp.clamp = True
    ramp.inputs["From Min"].default_value = 0.10
    ramp.inputs["From Max"].default_value = 0.50
    ramp.inputs["To Min"].default_value = 0.0
    ramp.inputs["To Max"].default_value = 3.2
    nt.links.new(sub.outputs["Value"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], vol.inputs["Density"])
    return mat


def _build_beam_material(mode: str) -> bpy.types.Material:
    mat = bpy.data.materials.get("Mat_Lighthouse_Beam")
    if mat is None:
        mat = bpy.data.materials.new(name="Mat_Lighthouse_Beam")
    nt = mat.node_tree
    nt.nodes.clear()
    try:
        mat.surface_render_method = "BLENDED"
    except Exception:
        pass
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (260, 0)
    bsdf.inputs["Base Color"].default_value = (1.0, 0.90, 0.55, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.5
    bsdf.inputs["Emission Color"].default_value = (1.0, 0.92, 0.60, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 2.8 if mode == "cycles" else 1.5
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if mode == "glb":
        bsdf.inputs["Alpha"].default_value = 0.14
        return mat

    # Soft distance + grazing Fresnel fade so beam dissolves organically into air
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (-680, -140)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-460, -140)
    nt.links.new(tc.outputs["UV"], sep.inputs["Vector"])
    fade = nt.nodes.new("ShaderNodeMapRange")
    fade.location = (-220, -140)
    fade.clamp = True
    fade.inputs["From Min"].default_value = 0.0
    fade.inputs["From Max"].default_value = 1.0
    fade.inputs["To Min"].default_value = 0.24
    fade.inputs["To Max"].default_value = 0.0
    nt.links.new(sep.outputs["Y"], fade.inputs["Value"])

    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    lw.location = (-460, -340)
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    inv.location = (-220, -340)
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])

    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.location = (20, -220)
    nt.links.new(fade.outputs["Result"], mul.inputs[0])
    nt.links.new(inv.outputs["Value"], mul.inputs[1])
    nt.links.new(mul.outputs["Value"], bsdf.inputs["Alpha"])
    return mat


def build_materials(mode: str = "cycles") -> dict[str, bpy.types.Material]:
    albedo_baked = _load_packed_image("terrain_albedo_baked_2048.png", "sRGB", baked=True)
    splat_img = _load_packed_image("splat_masks_1024.png", "Non-Color", baked=True)
    ao_img = _load_packed_image("baked_ao_1024.png", "Non-Color", baked=True)
    rough_img = _load_packed_image("terrain_rough_1024.png", "Non-Color", baked=True)
    erosion_norm = _load_packed_image("erosion_normal_1024.png", "Non-Color", baked=True)
    rock_norm = _load_packed_image("detail_rock_normal_512.png", "Non-Color", baked=True)
    micro_norm = _load_packed_image("detail_micro_normal_512.png", "Non-Color", baked=True)
    foam_depth_img = _load_packed_image("foam_depth_1024.png", "Non-Color", baked=True)
    water_norm = _load_packed_image("water_normal_512.png", "Non-Color", baked=True)
    ashlar_alb = _load_packed_image("stone_ashlar_albedo_512.png", "sRGB", baked=True)
    ashlar_norm = _load_packed_image("stone_ashlar_normal_512.png", "Non-Color", baked=True)
    runway_img = _load_packed_image("runway_markings_512x2048.png", "sRGB", baked=True)
    wf_img = _load_packed_image("waterfall_streak_256.png", "sRGB", baked=True)
    puff_img = _load_packed_image("cloud_puff_256.png", "sRGB", baked=True)

    mats: dict[str, bpy.types.Material] = {}
    mats["Mat_Terrain"] = _build_terrain_material(mode, albedo_baked, splat_img, ao_img, rough_img, erosion_norm, rock_norm, micro_norm)
    mats["Mat_Ocean_Water"] = _build_ocean_material(mode, foam_depth_img, water_norm)
    mats["Mat_Alpine_Lake"] = _new_principled(
        "Mat_Alpine_Lake", (0.04, 0.21, 0.34, 1.0), roughness=0.05, specular_ior=0.65,
        coat_weight=0.45 if mode == "cycles" else 0.0, coat_roughness=0.03,
        normal_img=water_norm, normal_scale=0.12, uv_repeat=6.0,
    )
    mats["Mat_Waterfall"] = _build_waterfall_material(mode, wf_img)

    # Stone / Masonry / Industrial PBR materials
    mats["Mat_Plinth_Basalt"] = _new_principled(
        "Mat_Plinth_Basalt", (0.07, 0.075, 0.085, 1.0), roughness=0.84, normal_img=rock_norm, normal_scale=0.40, uv_repeat=3.0,
    )
    mats["Mat_Bridge_Steel"] = _new_principled(
        "Mat_Bridge_Steel", (0.56, 0.12, 0.065, 1.0), metallic=0.68, roughness=0.34, coat_weight=0.22,
        normal_img=micro_norm, normal_scale=0.18, uv_repeat=8.0,
    )
    mats["Mat_Concrete"] = _new_principled(
        "Mat_Concrete", (0.48, 0.47, 0.44, 1.0), roughness=0.82,
        albedo_img=ashlar_alb, albedo_tint=(0.76, 0.75, 0.72, 1.0),
        normal_img=ashlar_norm, normal_scale=0.45, uv_repeat=3.0,
    )
    mats["Mat_Asphalt"] = _new_principled(
        "Mat_Asphalt", (0.08, 0.085, 0.095, 1.0), roughness=0.78, normal_img=micro_norm, normal_scale=0.26, uv_repeat=12.0,
    )
    mats["Mat_Runway_Marked"] = _new_principled(
        "Mat_Runway_Marked", (1.0, 1.0, 1.0, 1.0), roughness=0.76,
        albedo_img=runway_img, normal_img=micro_norm, normal_scale=0.18, uv_repeat=1.0,
    )
    mats["Mat_Markings_White"] = _new_principled("Mat_Markings_White", (0.86, 0.86, 0.83, 1.0), roughness=0.55)
    mats["Mat_Steel_Dark"] = _new_principled("Mat_Steel_Dark", (0.14, 0.15, 0.18, 1.0), metallic=0.86, roughness=0.34)
    mats["Mat_Marble"] = _new_principled(
        "Mat_Marble", (0.82, 0.78, 0.70, 1.0), roughness=0.44, coat_weight=0.12,
        albedo_img=ashlar_alb, albedo_tint=(0.94, 0.90, 0.82, 1.0),
        normal_img=ashlar_norm, normal_scale=0.52, uv_repeat=2.2,
    )
    mats["Mat_Marble_Dark"] = _new_principled(
        "Mat_Marble_Dark", (0.44, 0.40, 0.34, 1.0), roughness=0.64,
        albedo_img=ashlar_alb, albedo_tint=(0.64, 0.59, 0.51, 1.0),
        normal_img=ashlar_norm, normal_scale=0.55, uv_repeat=2.5,
    )
    mats["Mat_Bronze"] = _new_principled("Mat_Bronze", (0.48, 0.33, 0.15, 1.0), metallic=0.88, roughness=0.30)
    mats["Mat_Lighthouse_White"] = _new_principled(
        "Mat_Lighthouse_White", (0.86, 0.85, 0.81, 1.0), roughness=0.56,
        albedo_img=ashlar_alb, albedo_tint=(0.98, 0.97, 0.94, 1.0),
        normal_img=ashlar_norm, normal_scale=0.36, uv_repeat=3.0,
    )
    mats["Mat_Lighthouse_Red"] = _new_principled(
        "Mat_Lighthouse_Red", (0.62, 0.085, 0.065, 1.0), roughness=0.48, coat_weight=0.18,
        normal_img=ashlar_norm, normal_scale=0.28, uv_repeat=3.0,
    )
    mats["Mat_Glass_Lantern"] = _new_principled(
        "Mat_Glass_Lantern", (0.76, 0.90, 0.96, 1.0), roughness=0.06, alpha=0.38, blend_mode_blended=True,
    )
    mats["Mat_Lighthouse_Beam"] = _build_beam_material(mode)

    # Emissive accents calibrated for ACES 2.0 + Glare Threshold=3.2 (bloom hits ONLY these + sun!)
    mats["Mat_Emissive_Beacon"] = _new_principled(
        "Mat_Emissive_Beacon", (1.0, 0.94, 0.72, 1.0), roughness=0.18,
        emission_color=(1.0, 0.92, 0.65, 1.0), emission_strength=28.0,
    )
    mats["Mat_Emissive_Fire"] = _new_principled(
        "Mat_Emissive_Fire", (1.0, 0.42, 0.06, 1.0), roughness=0.3,
        emission_color=(1.0, 0.42, 0.06, 1.0), emission_strength=16.0,
    )
    mats["Mat_Emissive_Amber"] = _new_principled(
        "Mat_Emissive_Amber", (1.0, 0.76, 0.25, 1.0), roughness=0.22,
        emission_color=(1.0, 0.76, 0.25, 1.0), emission_strength=11.0,
    )
    mats["Mat_Magic_Crystal"] = _new_principled(
        "Mat_Magic_Crystal", (0.15, 0.85, 1.0, 1.0), roughness=0.10, coat_weight=0.5,
        emission_color=(0.18, 0.88, 1.0, 1.0), emission_strength=12.0,
    )
    mats["Mat_Volcano_Lava"] = _new_principled(
        "Mat_Volcano_Lava", (0.98, 0.20, 0.02, 1.0), roughness=0.38,
        emission_color=(1.0, 0.26, 0.03, 1.0), emission_strength=24.0,
    )

    mats["Mat_Isle_Rock"] = _new_principled(
        "Mat_Isle_Rock", (0.24, 0.20, 0.17, 1.0), roughness=0.90,
        normal_img=rock_norm, normal_scale=0.72, uv_repeat=3.0,
    )
    mats["Mat_Isle_Grass"] = _new_principled(
        "Mat_Isle_Grass", (0.14, 0.30, 0.11, 1.0), roughness=0.84,
        normal_img=micro_norm, normal_scale=0.35, uv_repeat=5.0,
    )
    mats["Mat_Wreck_Hull"] = _new_principled(
        "Mat_Wreck_Hull", (0.34, 0.15, 0.10, 1.0), metallic=0.28, roughness=0.70,
        normal_img=micro_norm, normal_scale=0.42, uv_repeat=6.0,
    )
    mats["Mat_Tree_Trunk"] = _new_principled("Mat_Tree_Trunk", (0.18, 0.11, 0.065, 1.0), roughness=0.92)
    mats["Mat_Tree_Foliage"] = _build_foliage_material(mode)

    # Atmosphere / Soft Particle materials
    mats["Mat_Volcano_Volume"] = _build_volumetric_plume_mat()
    mats["Mat_Volcano_Plume"] = _build_soft_particle_mat("Mat_Volcano_Plume", puff_img, (0.26, 0.24, 0.23, 1.0), 0.56)
    mats["Mat_Mist_Puff"] = _build_soft_particle_mat("Mat_Mist_Puff", puff_img, (0.88, 0.93, 0.98, 1.0), 0.22)
    mats["Mat_Desert_Dust"] = _build_soft_particle_mat("Mat_Desert_Dust", puff_img, (0.76, 0.58, 0.38, 1.0), 0.14)
    mats["Mat_Cloud_Soft"] = _build_soft_particle_mat("Mat_Cloud_Soft", puff_img, (0.94, 0.95, 0.98, 1.0), 0.42)

    return mats


def swap_to_glb_materials() -> dict[str, bpy.types.Material]:
    return build_materials(mode="glb")
