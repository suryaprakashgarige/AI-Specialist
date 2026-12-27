"""
materials.py — Blender 5.2+ / 5.3+ Principled BSDF v2 material suite for F-16C Block 50.
Enforces strict glTF 2.0 / Unity / Three.js parity:
  - Zero deprecated 3.x sockets (uses Specular IOR Level, Coat Weight, Emission Color, etc.).
  - No bump-map nodes (uses packed tangent-space NormalMap).
  - Zero procedural ColorRamp/Mix/LayerWeight into Base Color or Alpha in glb mode.
  - Gold-tinted single-sheet polycarbonate bubble canopy exports with alphaMode="BLEND".
"""
from __future__ import annotations

import bpy

VARIANT_PALETTES: dict[str, dict[str, tuple[float, float, float, float]]] = {
    # Authentic USAF 2-Tone Compass Ghost / Gunship Grey (AgX linear calibrated)
    "USAF_BLOCK50": {
        "upper": (0.108, 0.120, 0.136, 1.0),     # FS 36118 Gunship Grey (AgX studio calibrated)
        "lower": (0.205, 0.220, 0.238, 1.0),     # FS 36375 Light Compass Ghost Grey (belly/intake)
        "radome": (0.078, 0.084, 0.092, 1.0),    # Darker dielectric fiberglass nose radome
        "accent": (0.032, 0.036, 0.042, 1.0),    # Anti-glare panel & tactical dark trim
    },
    # Have Glass V Radar-Absorbent Dark Metallic Gunmetal
    "HAVE_GLASS_V": {
        "upper": (0.068, 0.072, 0.078, 1.0),
        "lower": (0.095, 0.100, 0.108, 1.0),
        "radome": (0.052, 0.055, 0.060, 1.0),
        "accent": (0.030, 0.033, 0.038, 1.0),
    },
    # Nellis USAF Aggressor Splinter Blue-Grey
    "AGGRESSOR": {
        "upper": (0.110, 0.165, 0.235, 1.0),
        "lower": (0.295, 0.320, 0.345, 1.0),
        "radome": (0.055, 0.062, 0.072, 1.0),
        "accent": (0.028, 0.034, 0.042, 1.0),
    },
}


def _new_principled_mat(name: str) -> tuple[bpy.types.Material, bpy.types.NodeTree, bpy.types.ShaderNode]:
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
        mat.node_tree.nodes.clear()
    else:
        mat = bpy.data.materials.new(name=name)
        if bpy.app.version < (5, 0, 0):
            mat.use_nodes = True

    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (420, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (80, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf


def _attach_normal_map(
    nt: bpy.types.NodeTree,
    bsdf: bpy.types.ShaderNode,
    image: bpy.types.Image,
    strength: float = 0.25,
    uv_scale: float = 1.0,
) -> None:
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.location = (-520, -240)
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = strength
    nmap.location = (-200, -240)
    if abs(uv_scale - 1.0) > 1e-4:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (-960, -240)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
        mp.location = (-740, -240)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


def build_materials(
    textures: dict[str, bpy.types.Image],
    variant: str = "USAF_BLOCK50",
    export_mode: str = "glb",
) -> dict[str, bpy.types.Material]:
    """Create all F-16C Block 50 PBR materials with verified Cycles + GLB parity."""
    pal = VARIANT_PALETTES.get(variant.upper(), VARIANT_PALETTES["USAF_BLOCK50"])
    mats: dict[str, bpy.types.Material] = {}

    # 1. Hero Upper Tactical Paint (FS 36118 / Have Glass V)
    m, nt, bsdf = _new_principled_mat("Mat_Airframe_Upper")
    bsdf.inputs["Base Color"].default_value = pal["upper"]
    bsdf.inputs["Metallic"].default_value = 0.35 if variant.upper() == "HAVE_GLASS_V" else 0.14
    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Specular IOR Level"].default_value = 0.45
    bsdf.inputs["Coat Weight"].default_value = 0.18
    bsdf.inputs["Coat Roughness"].default_value = 0.25
    _attach_normal_map(nt, bsdf, textures["Tex_Airframe_Normal"], strength=0.28, uv_scale=0.35)
    mats["upper"] = m

    # 2. Lower Compass Ghost Grey Paint
    m, nt, bsdf = _new_principled_mat("Mat_Airframe_Lower")
    bsdf.inputs["Base Color"].default_value = pal["lower"]
    bsdf.inputs["Metallic"].default_value = 0.10
    bsdf.inputs["Roughness"].default_value = 0.44
    bsdf.inputs["Specular IOR Level"].default_value = 0.42
    _attach_normal_map(nt, bsdf, textures["Tex_Airframe_Normal"], strength=0.22, uv_scale=0.35)
    mats["lower"] = m

    # 3. Dielectric Nose Radome
    m, nt, bsdf = _new_principled_mat("Mat_Radome_Composite")
    bsdf.inputs["Base Color"].default_value = pal["radome"]
    bsdf.inputs["Metallic"].default_value = 0.02
    bsdf.inputs["Roughness"].default_value = 0.50
    bsdf.inputs["Specular IOR Level"].default_value = 0.36
    mats["radome"] = m

    # 4. Matte Tactical Dark Trim / Anti-Glare / Intake Interior
    m, nt, bsdf = _new_principled_mat("Mat_Dark_Tactical")
    bsdf.inputs["Base Color"].default_value = pal["accent"]
    bsdf.inputs["Metallic"].default_value = 0.08
    bsdf.inputs["Roughness"].default_value = 0.58
    bsdf.inputs["Specular IOR Level"].default_value = 0.28
    mats["dark_trim"] = m

    # 5. Intake Duct Deep Interior (Light-absorbing dark grey/black)
    m, nt, bsdf = _new_principled_mat("Mat_Intake_Interior")
    bsdf.inputs["Base Color"].default_value = (0.014, 0.016, 0.018, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.05
    bsdf.inputs["Roughness"].default_value = 0.72
    mats["intake_dark"] = m

    # 6. GE F110-GE-129 Carbon-Titanium Nozzle Petals
    m, nt, bsdf = _new_principled_mat("Mat_Nozzle_Titanium")
    bsdf.inputs["Base Color"].default_value = (0.075, 0.072, 0.068, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.86
    bsdf.inputs["Roughness"].default_value = 0.34
    _attach_normal_map(nt, bsdf, textures["Tex_Nozzle_Normal"], strength=0.45, uv_scale=1.5)
    mats["nozzle_outer"] = m

    # 7. Nozzle Inner Heat-Tinted Liner
    m, nt, bsdf = _new_principled_mat("Mat_Nozzle_Liner")
    bsdf.inputs["Base Color"].default_value = (0.24, 0.20, 0.16, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.78
    bsdf.inputs["Roughness"].default_value = 0.42
    _attach_normal_map(nt, bsdf, textures["Tex_Nozzle_Normal"], strength=0.35, uv_scale=2.0)
    mats["nozzle_inner"] = m

    # 8. Afterburner Plume (Subtle Mach-diamond glow)
    m, nt, bsdf = _new_principled_mat("Mat_Lens_Afterburner")
    bsdf.inputs["Base Color"].default_value = (1.0, 0.52, 0.14, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.15
    bsdf.inputs["Alpha"].default_value = 0.38
    bsdf.inputs["Emission Color"].default_value = (1.0, 0.48, 0.12, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 3.2
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    mats["afterburner"] = m

    # 9. Landing Gear White Gloss Enamel (USAF standard white wheel wells & struts)
    m, nt, bsdf = _new_principled_mat("Mat_Gear_White")
    bsdf.inputs["Base Color"].default_value = (0.68, 0.69, 0.70, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.05
    bsdf.inputs["Roughness"].default_value = 0.26
    bsdf.inputs["Coat Weight"].default_value = 0.45
    bsdf.inputs["Coat Roughness"].default_value = 0.08
    mats["gear_white"] = m

    # 10. Hydraulic Oleo Chrome / Pitot Steel
    m, nt, bsdf = _new_principled_mat("Mat_Chrome_Oleo")
    bsdf.inputs["Base Color"].default_value = (0.92, 0.93, 0.95, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.04
    mats["chrome"] = m

    # 11. Brushed Aluminum / Missile Rails / Hardware
    m, nt, bsdf = _new_principled_mat("Mat_Metal_Aluminum")
    bsdf.inputs["Base Color"].default_value = (0.48, 0.50, 0.53, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.90
    bsdf.inputs["Roughness"].default_value = 0.28
    mats["metal_alu"] = m

    # 12. Vulcanized Aircraft Tire Rubber (AgX-calibrated deep dark)
    m, nt, bsdf = _new_principled_mat("Mat_Tire_Rubber")
    bsdf.inputs["Base Color"].default_value = (0.011, 0.011, 0.012, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.78
    bsdf.inputs["Specular IOR Level"].default_value = 0.22
    _attach_normal_map(nt, bsdf, textures["Tex_Tire_Normal"], strength=0.40, uv_scale=1.0)
    mats["tire"] = m

    # 13. Frameless Gold-Tinted Polycarbonate Bubble Canopy (Strict GLB BLEND Parity!)
    m, nt, bsdf = _new_principled_mat("Mat_Glass_Canopy_Gold")
    bsdf.inputs["Base Color"].default_value = (0.62, 0.42, 0.08, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.18
    bsdf.inputs["Roughness"].default_value = 0.05
    bsdf.inputs["IOR"].default_value = 1.54
    bsdf.inputs["Specular IOR Level"].default_value = 0.85
    bsdf.inputs["Coat Weight"].default_value = 0.90
    bsdf.inputs["Coat Roughness"].default_value = 0.02
    bsdf.inputs["Alpha"].default_value = 0.28
    if export_mode == "cycles":
        bsdf.inputs["Transmission Weight"].default_value = 0.35
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    mats["canopy_gold"] = m

    # 14. Holographic HUD Combiner Glass (Clear-Green Dichroic)
    m, nt, bsdf = _new_principled_mat("Mat_Glass_HUD")
    bsdf.inputs["Base Color"].default_value = (0.12, 0.85, 0.35, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.05
    bsdf.inputs["Roughness"].default_value = 0.03
    bsdf.inputs["Alpha"].default_value = 0.24
    bsdf.inputs["Emission Color"].default_value = (0.10, 0.92, 0.28, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.85
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    mats["hud_glass"] = m

    # 15. Cockpit Tub Matte Charcoal & ACES II Fabric
    m, nt, bsdf = _new_principled_mat("Mat_Cockpit_Charcoal")
    bsdf.inputs["Base Color"].default_value = (0.015, 0.017, 0.020, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.12
    bsdf.inputs["Roughness"].default_value = 0.62
    mats["cockpit_dark"] = m

    m, nt, bsdf = _new_principled_mat("Mat_Seat_Cushion")
    bsdf.inputs["Base Color"].default_value = (0.035, 0.042, 0.032, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.85
    mats["seat_cushion"] = m

    # 16. Cockpit MFD Glowing Display Atlas (Direct Packed Image -> GLB Safe!)
    m, nt, bsdf = _new_principled_mat("Mat_Cockpit_MFD")
    tex_mfd = nt.nodes.new("ShaderNodeTexImage")
    tex_mfd.image = textures["Tex_Cockpit_MFD"]
    tex_mfd.location = (-360, 120)
    nt.links.new(tex_mfd.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex_mfd.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.8
    bsdf.inputs["Roughness"].default_value = 0.12
    mats["cockpit_mfd"] = m

    # 17. Navigation, Landing, Formation & Strobe Lights
    for key, nm, col, strength in [
        ("nav_red", "Mat_Emissive_NavRed", (1.0, 0.04, 0.02, 1.0), 4.5),
        ("nav_green", "Mat_Emissive_NavGreen", (0.04, 1.0, 0.12, 1.0), 4.5),
        ("nav_white", "Mat_Emissive_Landing", (1.0, 0.96, 0.88, 1.0), 6.0),
        ("slime_light", "Mat_Emissive_Formation", (0.72, 0.92, 0.32, 1.0), 1.4),
        ("ded_amber", "Mat_Emissive_DED", (1.0, 0.56, 0.06, 1.0), 2.4),
        ("missile_body", "Mat_Missile_Body", (0.50, 0.52, 0.54, 1.0), 0.0),
    ]:
        m, nt, bsdf = _new_principled_mat(nm)
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Roughness"].default_value = 0.25 if strength == 0.0 else 0.12
        if strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = col
            bsdf.inputs["Emission Strength"].default_value = strength
        mats[key] = m

    return mats
