"""
materials.py - Blender 5.2+ safe, AgX-calibrated PBR materials with strict glTF 2.0 parity (v2.0).
- Packed baseColor, metallicRoughness (G=Roughness, B=Metallic), and tangent-space NormalMap.
- Alpha-only single-sheet glass (never Alpha + Transmission).
- Calibrated albedos so concrete aprons & white roofs hold rich detail under DAYLIGHT & GOLDEN_HOUR.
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
    mr_img=None,
    normal_img=None,
    normal_strength: float = 0.45,
    use_alpha_from_img: bool = False,
    emit_from_albedo: bool = False,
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
        tex_node.location = (-380, 260)
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        if use_alpha_from_img and "Alpha" in bsdf.inputs:
            nt.links.new(tex_node.outputs["Alpha"], bsdf.inputs["Alpha"])
        if emit_from_albedo and "Emission Color" in bsdf.inputs:
            nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Emission Color"])
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = max(2.0, emission_strength)

    if mr_img is not None:
        mr_tex = nt.nodes.new("ShaderNodeTexImage")
        mr_tex.image = mr_img
        mr_tex.location = (-560, 40)
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        sep.location = (-300, 40)
        nt.links.new(mr_tex.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    if normal_img is not None:
        n_tex = nt.nodes.new("ShaderNodeTexImage")
        n_tex.image = normal_img
        n_tex.location = (-560, -180)
        n_map = nt.nodes.new("ShaderNodeNormalMap")
        n_map.inputs["Strength"].default_value = normal_strength
        n_map.location = (-260, -180)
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
    _ = export_mode
    tex = build_all_textures()
    mats = {}

    # Terrain, Surroundings & Pavements
    mats["grass"] = _make_pbr(
        "Mat_Airfield_Grass", (0.045, 0.085, 0.025), roughness=0.92, specular_ior=0.18,
        albedo_img=tex["grass_albedo"], normal_img=tex["grass_normal"], normal_strength=0.40,
    )
    mats["surroundings"] = _make_pbr(
        "Mat_Surroundings_Terrain", (0.06, 0.09, 0.035), roughness=0.95, specular_ior=0.14,
        albedo_img=tex["surroundings_albedo"], normal_img=tex["grass_normal"], normal_strength=0.25,
    )
    mats["gravel"] = _make_pbr(
        "Mat_Gravel_Shoulder", (0.14, 0.125, 0.105), roughness=0.94, specular_ior=0.16,
        albedo_img=tex["gravel_albedo"], normal_img=tex["asphalt_normal"], normal_strength=0.50,
    )
    mats["asphalt_runway"] = _make_pbr(
        "Mat_Asphalt_Runway", (0.022, 0.024, 0.027), roughness=0.80, specular_ior=0.28,
        albedo_img=tex["asphalt_albedo"], mr_img=tex["asphalt_mr"], normal_img=tex["asphalt_normal"], normal_strength=0.55,
    )
    mats["asphalt_shoulder"] = _make_pbr(
        "Mat_Asphalt_Shoulder", (0.038, 0.040, 0.044), roughness=0.86, specular_ior=0.22,
        normal_img=tex["asphalt_normal"], normal_strength=0.38,
    )
    mats["asphalt_road"] = _make_pbr(
        "Mat_Asphalt_Road", (0.028, 0.030, 0.033), roughness=0.82, specular_ior=0.25,
        albedo_img=tex["asphalt_albedo"], normal_img=tex["asphalt_normal"], normal_strength=0.38,
    )
    mats["concrete_apron"] = _make_pbr(
        "Mat_Concrete_Apron", (0.20, 0.195, 0.185), roughness=0.84, specular_ior=0.26,
        albedo_img=tex["concrete_albedo"], mr_img=tex["concrete_mr"], normal_img=tex["concrete_normal"], normal_strength=0.52,
    )
    mats["concrete_struct"] = _make_pbr(
        "Mat_Concrete_Structural", (0.24, 0.235, 0.225), roughness=0.82, specular_ior=0.24,
        normal_img=tex["concrete_normal"], normal_strength=0.32,
    )
    mats["concrete_dark"] = _make_pbr("Mat_Concrete_Drainage", (0.11, 0.11, 0.105), roughness=0.88, specular_ior=0.20)
    mats["rubber_skid"] = _make_pbr(
        "Mat_Rubber_Skid", (0.01, 0.01, 0.012), roughness=0.86, specular_ior=0.18,
        albedo_img=tex["skid_rgba"], use_alpha_from_img=True,
    )
    mats["oil_stain"] = _make_pbr(
        "Mat_Apron_OilStain", (0.03, 0.03, 0.03), roughness=0.55, specular_ior=0.32,
        albedo_img=tex["oil_stain_rgba"], use_alpha_from_img=True,
    )

    # Weathered Aviation Paint Markings
    mats["paint_white"] = _make_pbr(
        "Mat_Paint_White", (0.68, 0.67, 0.64), roughness=0.66,
        albedo_img=tex["paint_white_weathered"], normal_img=tex["asphalt_normal"], normal_strength=0.18,
    )
    mats["paint_yellow"] = _make_pbr(
        "Mat_Paint_Yellow", (0.76, 0.50, 0.02), roughness=0.62,
        albedo_img=tex["paint_yellow_weathered"], normal_img=tex["asphalt_normal"], normal_strength=0.18,
    )
    mats["paint_red"] = _make_pbr("Mat_Paint_Red", (0.56, 0.035, 0.025), roughness=0.58)
    mats["paint_orange"] = _make_pbr("Mat_Aviation_Orange", (0.78, 0.18, 0.012), roughness=0.44)

    # Architectural Metals & Cladding
    mats["steel_galv"] = _make_pbr("Mat_Steel_Galvanized", (0.44, 0.46, 0.49), roughness=0.36, metallic=0.88)
    mats["steel_dark"] = _make_pbr("Mat_Steel_Structural_Dark", (0.042, 0.048, 0.058), roughness=0.40, metallic=0.84)
    mats["chrome"] = _make_pbr("Mat_Chrome_Hydraulic", (0.82, 0.84, 0.86), roughness=0.10, metallic=0.98)
    mats["alu_cladding"] = _make_pbr(
        "Mat_Alu_Cladding_Silver", (0.50, 0.53, 0.57), roughness=0.28, metallic=0.84,
        coat_weight=0.30, coat_roughness=0.06,
    )
    mats["alu_roof"] = _make_pbr(
        "Mat_Terminal_Roof_Alu", (0.44, 0.47, 0.51), roughness=0.32, metallic=0.78,
        normal_img=tex["standing_seam_normal"], normal_strength=0.48,
    )
    mats["soffit_warm"] = _make_pbr("Mat_Terminal_Soffit_Warm", (0.28, 0.22, 0.16), roughness=0.58, metallic=0.10)
    mats["hangar_corrugated"] = _make_pbr(
        "Mat_Hangar_Corrugated", (0.30, 0.33, 0.37), roughness=0.42, metallic=0.68,
        normal_img=tex["corrugated_normal"], normal_strength=0.58,
    )
    mats["hangar_door_blue"] = _make_pbr(
        "Mat_Hangar_Door_Blue", (0.055, 0.13, 0.26), roughness=0.36, metallic=0.56,
        normal_img=tex["corrugated_normal"], normal_strength=0.52,
    )
    mats["jetbridge_panel"] = _make_pbr(
        "Mat_JetBridge_Cladding", (0.54, 0.56, 0.59), roughness=0.34, metallic=0.38,
        normal_img=tex["corrugated_normal"], normal_strength=0.42,
    )
    mats["jetbridge_bellows"] = _make_pbr(
        "Mat_JetBridge_Bellows", (0.045, 0.048, 0.052), roughness=0.72, specular_ior=0.25,
        normal_img=tex["corrugated_normal"], normal_strength=0.65,
    )
    mats["rubber_black"] = _make_pbr("Mat_Rubber_Black", (0.012, 0.012, 0.015), roughness=0.76, specular_ior=0.22)
    mats["solar_panel"] = _make_pbr(
        "Mat_Solar_Panel", (0.014, 0.026, 0.072), roughness=0.14, metallic=0.35, coat_weight=0.85, coat_roughness=0.03,
    )
    mats["foliage"] = _make_pbr("Mat_Tree_Foliage", (0.032, 0.088, 0.022), roughness=0.86, specular_ior=0.20)
    mats["foliage_dark"] = _make_pbr("Mat_Tree_Foliage_Dark", (0.022, 0.062, 0.018), roughness=0.88, specular_ior=0.18)
    mats["bark"] = _make_pbr("Mat_Tree_Bark", (0.075, 0.048, 0.028), roughness=0.92, specular_ior=0.16)

    # Single-Sheet Alpha-Only Glass (strictly alphaMode="BLEND" for glTF parity)
    mats["glass_terminal"] = _make_pbr(
        "Mat_Glass_Terminal", (0.05, 0.14, 0.22), roughness=0.05, metallic=0.18,
        specular_ior=0.68, coat_weight=0.82, coat_roughness=0.02, alpha=0.36,
    )
    mats["glass_atc"] = _make_pbr(
        "Mat_Glass_ATC_Tint", (0.015, 0.065, 0.055), roughness=0.04, metallic=0.22,
        specular_ior=0.72, coat_weight=0.88, coat_roughness=0.02, alpha=0.48,
    )
    mats["glass_vehicle"] = _make_pbr(
        "Mat_Glass_Vehicle_Tint", (0.015, 0.025, 0.040), roughness=0.05, metallic=0.25,
        coat_weight=0.90, coat_roughness=0.02, alpha=0.68,
    )
    mats["fence_chainlink"] = _make_pbr(
        "Mat_Glass_Fence_Chainlink", (0.50, 0.53, 0.56), roughness=0.42, metallic=0.80,
        albedo_img=tex["chainlink_rgba"], use_alpha_from_img=True,
    )

    # Interior, GSE & Vehicle Finishes
    mats["interior_floor"] = _make_pbr("Mat_Terminal_Floor", (0.32, 0.31, 0.29), roughness=0.24, coat_weight=0.38)
    mats["interior_warm"] = _make_pbr(
        "Mat_Terminal_Interior_Glow", (0.98, 0.86, 0.65), roughness=0.40,
        emission_color=(1.0, 0.85, 0.62), emission_strength=3.5,
    )
    mats["gse_yellow"] = _make_pbr("Mat_GSE_Yellow", (0.82, 0.52, 0.015), roughness=0.28, coat_weight=0.65)
    mats["gse_white"] = _make_pbr("Mat_GSE_White", (0.64, 0.65, 0.67), roughness=0.26, coat_weight=0.60)
    mats["gse_blue"] = _make_pbr("Mat_GSE_Blue", (0.035, 0.14, 0.38), roughness=0.24, metallic=0.35, coat_weight=0.70)
    mats["gse_red"] = _make_pbr("Mat_GSE_FuelRed", (0.58, 0.03, 0.025), roughness=0.24, coat_weight=0.75)
    mats["car_blue"] = _make_pbr("Mat_Car_Blue", (0.03, 0.11, 0.34), roughness=0.18, metallic=0.65, coat_weight=0.90)
    mats["car_silver"] = _make_pbr("Mat_Car_Silver", (0.50, 0.52, 0.56), roughness=0.18, metallic=0.75, coat_weight=0.90)
    mats["car_red"] = _make_pbr("Mat_Car_Red", (0.46, 0.02, 0.02), roughness=0.18, metallic=0.45, coat_weight=0.90)
    mats["car_white"] = _make_pbr("Mat_Car_White", (0.66, 0.67, 0.69), roughness=0.16, metallic=0.05, coat_weight=0.95)

    # Aviation Emissive Lights & Illuminated Sign Decals
    mats["emit_white"] = _make_pbr("Mat_Emit_White", (1.0, 0.98, 0.92), roughness=0.2, emission_color=(1.0, 0.96, 0.88), emission_strength=14.0)
    mats["emit_amber"] = _make_pbr("Mat_Emit_Amber", (1.0, 0.62, 0.05), roughness=0.2, emission_color=(1.0, 0.58, 0.04), emission_strength=14.0)
    mats["emit_green"] = _make_pbr("Mat_Emit_Green", (0.05, 0.95, 0.25), roughness=0.2, emission_color=(0.05, 0.95, 0.25), emission_strength=16.0)
    mats["emit_red"] = _make_pbr("Mat_Emit_Red", (0.98, 0.06, 0.04), roughness=0.2, emission_color=(1.0, 0.05, 0.03), emission_strength=18.0)
    mats["emit_blue"] = _make_pbr("Mat_Emit_Blue", (0.06, 0.32, 1.0), roughness=0.2, emission_color=(0.08, 0.38, 1.0), emission_strength=16.0)
    mats["emit_cyan"] = _make_pbr("Mat_Emit_RadarCyan", (0.05, 0.78, 0.95), roughness=0.2, emission_color=(0.08, 0.82, 1.0), emission_strength=6.0)

    mats["decal_rwy_09"] = _make_pbr("Mat_Decal_RWY_09", (0.90, 0.90, 0.88), roughness=0.68, albedo_img=tex["rwy_09"], use_alpha_from_img=True)
    mats["decal_rwy_27"] = _make_pbr("Mat_Decal_RWY_27", (0.90, 0.90, 0.88), roughness=0.68, albedo_img=tex["rwy_27"], use_alpha_from_img=True)
    mats["sign_09_27"] = _make_pbr("Mat_Sign_09_27", (0.9, 0.9, 0.9), roughness=0.35, albedo_img=tex["sign_09_27"], emission_strength=4.5, emit_from_albedo=True)
    mats["fids_board"] = _make_pbr("Mat_FIDS_Board", (0.9, 0.9, 0.9), roughness=0.25, albedo_img=tex["fids_board"], emission_strength=4.0, emit_from_albedo=True)
    mats["gantry_depart"] = _make_pbr("Mat_Gantry_Depart", (0.9, 0.9, 0.9), roughness=0.35, albedo_img=tex["gantry_depart"], emission_strength=2.2, emit_from_albedo=True)

    for letter in ("A", "B", "C", "D"):
        mats[f"sign_{letter}"] = _make_pbr(
            f"Mat_Sign_{letter}", (0.9, 0.9, 0.9), roughness=0.35,
            albedo_img=tex[f"sign_{letter}"], emission_strength=4.5, emit_from_albedo=True,
        )
    for g in range(1, 6):
        mats[f"decal_gate_{g}"] = _make_pbr(
            f"Mat_Decal_Gate_{g}", (0.90, 0.90, 0.88), roughness=0.62,
            albedo_img=tex[f"gate_{g}"], use_alpha_from_img=True,
        )

    return mats
