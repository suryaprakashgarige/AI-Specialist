"""
materials.py - Blender 5.2+ safe, AgX-calibrated PBR materials with strict glTF 2.0 export parity.
- Tangent-space NormalMap only (zero height-bump nodes for glTF parity).
- Zero procedural Mix/Noise/LayerWeight wired into Base Color or Alpha in GLB mode.
- Direct scalar Alpha + blend_method="BLEND" on all single-sheet glass & alpha decals.
"""
from __future__ import annotations

from typing import Dict, Optional, Tuple

import bpy

from textures import build_all_textures


def _get_bsdf(mat):
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    return nt, bsdf


def _make_pbr(
    name: str,
    base_color: Tuple[float, float, float],
    roughness: float = 0.6,
    metallic: float = 0.0,
    specular_ior: float = 0.5,
    coat_weight: float = 0.0,
    coat_roughness: float = 0.04,
    alpha: float = 1.0,
    emission_color: Optional[Tuple[float, float, float]] = None,
    emission_strength: float = 0.0,
    albedo_img=None,
    normal_img=None,
    normal_strength: float = 0.45,
    use_alpha_from_img: bool = False,
):
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
        nt, bsdf = _get_bsdf(mat)
        for node in list(nt.nodes):
            if node.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"):
                nt.nodes.remove(node)
    else:
        mat = bpy.data.materials.new(name=name)
        nt, bsdf = _get_bsdf(mat)

    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular_ior
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat_weight
    if "Coat Roughness" in bsdf.inputs:
        bsdf.inputs["Coat Roughness"].default_value = coat_roughness
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = alpha

    if emission_color is not None and emission_strength > 0.0:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emission_color, 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength

    if albedo_img is not None:
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        tex_node.image = albedo_img
        tex_node.location = (-360, 260)
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        if use_alpha_from_img and "Alpha" in bsdf.inputs:
            nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])

    if normal_img is not None:
        n_tex = nt.nodes.new("ShaderNodeTexImage")
        n_tex.image = normal_img
        n_tex.location = (-520, -140)
        n_map = nt.nodes.new("ShaderNodeNormalMap")
        n_map.inputs["Strength"].default_value = normal_strength
        n_map.location = (-240, -140)
        nt.links.new(n_tex.outputs["Color"], n_map.inputs["Color"])
        nt.links.new(n_map.outputs["Normal"], bsdf.inputs["Normal"])

    if alpha < 0.99 or use_alpha_from_img:
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        if hasattr(mat, "shadow_method"):
            mat.shadow_method = "HASHED"
    else:
        if hasattr(mat, "blend_method"):
            mat.blend_method = "OPAQUE"

    return mat


def build_materials(export_mode: str = "glb") -> Dict[str, object]:
    """Build complete AgX-calibrated airport material library (glb-clean by default)."""
    _ = export_mode  # All materials use direct packed image/scalar sockets for 100% Cycles + glTF parity
    tex = build_all_textures()
    mats = {}

    # Terrain & Pavements
    mats["grass"] = _make_pbr(
        "Mat_Airfield_Grass", (0.045, 0.088, 0.028), roughness=0.92, specular_ior=0.20,
        albedo_img=tex["grass_albedo"], normal_img=tex["grass_normal"], normal_strength=0.35,
    )
    mats["asphalt_runway"] = _make_pbr(
        "Mat_Asphalt_Runway", (0.028, 0.029, 0.032), roughness=0.80, specular_ior=0.28,
        albedo_img=tex["asphalt_albedo"], normal_img=tex["asphalt_normal"], normal_strength=0.45,
    )
    mats["asphalt_shoulder"] = _make_pbr(
        "Mat_Asphalt_Shoulder", (0.042, 0.044, 0.046), roughness=0.86, specular_ior=0.22,
        normal_img=tex["asphalt_normal"], normal_strength=0.35,
    )
    mats["asphalt_road"] = _make_pbr(
        "Mat_Asphalt_Road", (0.032, 0.033, 0.036), roughness=0.82, specular_ior=0.26,
        albedo_img=tex["asphalt_albedo"], normal_img=tex["asphalt_normal"], normal_strength=0.35,
    )
    mats["concrete_apron"] = _make_pbr(
        "Mat_Concrete_Apron", (0.24, 0.235, 0.22), roughness=0.84, specular_ior=0.28,
        albedo_img=tex["concrete_albedo"], normal_img=tex["concrete_normal"], normal_strength=0.42,
    )
    mats["concrete_struct"] = _make_pbr(
        "Mat_Concrete_Structural", (0.28, 0.275, 0.26), roughness=0.82, specular_ior=0.26,
        normal_img=tex["concrete_normal"], normal_strength=0.22,
    )
    mats["concrete_dark"] = _make_pbr(
        "Mat_Concrete_Drainage", (0.14, 0.14, 0.135), roughness=0.88, specular_ior=0.22,
    )
    mats["rubber_skid"] = _make_pbr(
        "Mat_Rubber_Skid", (0.008, 0.008, 0.009), roughness=0.88, specular_ior=0.18, alpha=0.52,
    )

    # Aviation Paint Markings
    mats["paint_white"] = _make_pbr("Mat_Paint_White", (0.78, 0.78, 0.76), roughness=0.62)
    mats["paint_yellow"] = _make_pbr("Mat_Paint_Yellow", (0.82, 0.56, 0.02), roughness=0.58)
    mats["paint_red"] = _make_pbr("Mat_Paint_Red", (0.62, 0.04, 0.03), roughness=0.55)
    mats["paint_orange"] = _make_pbr("Mat_Aviation_Orange", (0.76, 0.18, 0.015), roughness=0.44)

    # Metals & Architectural Cladding
    mats["steel_galv"] = _make_pbr("Mat_Steel_Galvanized", (0.48, 0.50, 0.53), roughness=0.36, metallic=0.88)
    mats["steel_dark"] = _make_pbr("Mat_Steel_Structural_Dark", (0.045, 0.052, 0.062), roughness=0.42, metallic=0.82)
    mats["alu_cladding"] = _make_pbr(
        "Mat_Alu_Cladding_Silver", (0.62, 0.65, 0.69), roughness=0.28, metallic=0.85,
        coat_weight=0.35, coat_roughness=0.06,
    )
    mats["alu_roof"] = _make_pbr(
        "Mat_Terminal_Roof_Alu", (0.58, 0.61, 0.65), roughness=0.32, metallic=0.78,
        normal_img=tex["corrugated_normal"], normal_strength=0.22,
    )
    mats["hangar_corrugated"] = _make_pbr(
        "Mat_Hangar_Corrugated", (0.34, 0.37, 0.41), roughness=0.42, metallic=0.68,
        normal_img=tex["corrugated_normal"], normal_strength=0.50,
    )
    mats["hangar_door_blue"] = _make_pbr(
        "Mat_Hangar_Door_Blue", (0.06, 0.14, 0.28), roughness=0.38, metallic=0.55,
        normal_img=tex["corrugated_normal"], normal_strength=0.45,
    )
    mats["jetbridge_panel"] = _make_pbr(
        "Mat_JetBridge_White", (0.72, 0.74, 0.76), roughness=0.34, metallic=0.20,
        normal_img=tex["corrugated_normal"], normal_strength=0.18,
    )
    mats["rubber_black"] = _make_pbr("Mat_Rubber_Black", (0.010, 0.010, 0.012), roughness=0.78, specular_ior=0.22)
    mats["solar_panel"] = _make_pbr(
        "Mat_Solar_Panel", (0.015, 0.028, 0.075), roughness=0.14, metallic=0.35, coat_weight=0.85, coat_roughness=0.03,
    )
    mats["foliage"] = _make_pbr("Mat_Tree_Foliage", (0.035, 0.095, 0.025), roughness=0.85, specular_ior=0.22)
    mats["bark"] = _make_pbr("Mat_Tree_Bark", (0.08, 0.05, 0.03), roughness=0.92, specular_ior=0.18)

    # Single-Sheet Architectural & ATC Glass (strictly alphaMode="BLEND" for glTF parity)
    mats["glass_terminal"] = _make_pbr(
        "Mat_Glass_Terminal", (0.08, 0.18, 0.26), roughness=0.06, metallic=0.15,
        specular_ior=0.65, coat_weight=0.80, coat_roughness=0.02, alpha=0.34,
    )
    mats["glass_atc"] = _make_pbr(
        "Mat_Glass_ATC_Tint", (0.02, 0.07, 0.06), roughness=0.05, metallic=0.18,
        specular_ior=0.70, coat_weight=0.85, coat_roughness=0.02, alpha=0.44,
    )
    mats["fence_chainlink"] = _make_pbr(
        "Mat_Glass_Fence_Chainlink", (0.52, 0.55, 0.58), roughness=0.42, metallic=0.80,
        albedo_img=tex["chainlink_rgba"], use_alpha_from_img=True,
    )

    # Interior & Vehicle Accents
    mats["interior_floor"] = _make_pbr("Mat_Terminal_Floor", (0.42, 0.41, 0.39), roughness=0.24, coat_weight=0.40)
    mats["interior_warm"] = _make_pbr(
        "Mat_Terminal_Interior_Glow", (0.95, 0.86, 0.70), roughness=0.40,
        emission_color=(1.0, 0.88, 0.70), emission_strength=1.8,
    )
    mats["gse_yellow"] = _make_pbr("Mat_GSE_Yellow", (0.85, 0.54, 0.02), roughness=0.28, coat_weight=0.65)
    mats["car_blue"] = _make_pbr("Mat_Car_Blue", (0.03, 0.11, 0.34), roughness=0.18, metallic=0.65, coat_weight=0.90)
    mats["car_silver"] = _make_pbr("Mat_Car_Silver", (0.58, 0.60, 0.64), roughness=0.18, metallic=0.75, coat_weight=0.90)
    mats["car_red"] = _make_pbr("Mat_Car_Red", (0.48, 0.02, 0.02), roughness=0.18, metallic=0.45, coat_weight=0.90)
    mats["car_white"] = _make_pbr("Mat_Car_White", (0.76, 0.77, 0.79), roughness=0.16, metallic=0.05, coat_weight=0.95)

    # Aviation Emissive Lighting
    mats["emit_white"] = _make_pbr("Mat_Emit_White", (1.0, 0.98, 0.92), roughness=0.2, emission_color=(1.0, 0.96, 0.88), emission_strength=12.0)
    mats["emit_amber"] = _make_pbr("Mat_Emit_Amber", (1.0, 0.62, 0.05), roughness=0.2, emission_color=(1.0, 0.58, 0.04), emission_strength=12.0)
    mats["emit_green"] = _make_pbr("Mat_Emit_Green", (0.05, 0.95, 0.25), roughness=0.2, emission_color=(0.05, 0.95, 0.25), emission_strength=14.0)
    mats["emit_red"] = _make_pbr("Mat_Emit_Red", (0.98, 0.06, 0.04), roughness=0.2, emission_color=(1.0, 0.05, 0.03), emission_strength=16.0)
    mats["emit_blue"] = _make_pbr("Mat_Emit_Blue", (0.06, 0.32, 1.0), roughness=0.2, emission_color=(0.08, 0.38, 1.0), emission_strength=14.0)

    # Packed Decal Materials (Runway 09/27 + Gates 1..5)
    mats["decal_rwy_09"] = _make_pbr(
        "Mat_Decal_RWY_09", (0.95, 0.95, 0.95), roughness=0.65,
        albedo_img=tex["rwy_09"], use_alpha_from_img=True,
    )
    mats["decal_rwy_27"] = _make_pbr(
        "Mat_Decal_RWY_27", (0.95, 0.95, 0.95), roughness=0.65,
        albedo_img=tex["rwy_27"], use_alpha_from_img=True,
    )
    for g in range(1, 6):
        mats[f"decal_gate_{g}"] = _make_pbr(
            f"Mat_Decal_Gate_{g}", (0.95, 0.95, 0.95), roughness=0.60,
            albedo_img=tex[f"gate_{g}"], use_alpha_from_img=True,
        )

    return mats
