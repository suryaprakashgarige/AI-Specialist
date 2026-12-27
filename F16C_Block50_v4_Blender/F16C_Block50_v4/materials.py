"""
materials.py — Blender 5.2+ / 5.3+ Principled BSDF v2 photoreal PBR suite for
F-16C Block 50 v4 (strict Cycles + Draco glTF 2.0 / Unity / Three.js parity):
  - Direct packed 2K Albedo + Roughness + Normal maps on airframe & vertical tail
  - Zero deprecated 3.x sockets, no bump-map nodes, zero procedural Base Color hacks
  - Clear dichroic HUD glass with RGBA vector symbology (alphaMode="BLEND")
  - Soot-stained F110 corrugated ceramic liner & anodized carbon-titanium nozzle
"""
from __future__ import annotations

import bpy

VARIANT_PALETTES: dict[str, dict[str, tuple[float, float, float, float]]] = {
    # Calibrated LINEAR shader colors strictly matched to sRGB Tex_Airframe_Top_Albedo
    # (FS 36118 ~0.031 lin, FS 36270 ~0.066 lin -> FS 36375 lower ~0.095 lin, Radome ~0.029 lin)
    "USAF_BLOCK50": {
        "lower": (0.095, 0.103, 0.114, 1.0),
        "radome": (0.029, 0.032, 0.038, 1.0),
        "accent": (0.026, 0.030, 0.035, 1.0),
    },
    "HAVE_GLASS_V": {
        "lower": (0.032, 0.035, 0.039, 1.0),
        "radome": (0.018, 0.020, 0.024, 1.0),
        "accent": (0.015, 0.017, 0.020, 1.0),
    },
    "AGGRESSOR": {
        "lower": (0.105, 0.120, 0.136, 1.0),
        "radome": (0.022, 0.026, 0.032, 1.0),
        "accent": (0.020, 0.024, 0.030, 1.0),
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
    out.location = (460, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)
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
    tex.location = (-520, -260)
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = strength
    nmap.location = (-200, -260)
    if abs(uv_scale - 1.0) > 1e-4:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (-960, -260)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
        mp.location = (-740, -260)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])


def build_materials(
    textures: dict[str, bpy.types.Image],
    variant: str = "USAF_BLOCK50",
    export_mode: str = "glb",
) -> dict[str, bpy.types.Material]:
    pal = VARIANT_PALETTES.get(variant.upper(), VARIANT_PALETTES["USAF_BLOCK50"])
    mats: dict[str, bpy.types.Material] = {}

    # 1. Hero Airframe Upper + Wings (2K Packed Albedo + Roughness + Normal!)
    m, nt, bsdf = _new_principled_mat("Mat_Airframe_Upper")
    t_alb = nt.nodes.new("ShaderNodeTexImage")
    t_alb.image = textures["Tex_Airframe_Top_Albedo"]
    t_alb.location = (-480, 240)
    nt.links.new(t_alb.outputs["Color"], bsdf.inputs["Base Color"])

    t_rgh = nt.nodes.new("ShaderNodeTexImage")
    t_rgh.image = textures["Tex_Airframe_Top_Rough"]
    t_rgh.location = (-480, 0)
    nt.links.new(t_rgh.outputs["Color"], bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = 0.22 if variant.upper() == "HAVE_GLASS_V" else 0.08
    bsdf.inputs["Specular IOR Level"].default_value = 0.42
    bsdf.inputs["Coat Weight"].default_value = 0.04
    bsdf.inputs["Coat Roughness"].default_value = 0.36
    _attach_normal_map(nt, bsdf, textures["Tex_Airframe_Top_Normal"], strength=0.18, uv_scale=1.0)
    mats["upper"] = m

    # 2. Vertical Stabilizer Tactical Tail Flash + Squadron Serial ("WW" / "AF 91-352")
    m, nt, bsdf = _new_principled_mat("Mat_Tail_Livery")
    t_talb = nt.nodes.new("ShaderNodeTexImage")
    t_talb.image = textures["Tex_Tail_Side_Albedo"]
    t_talb.location = (-480, 200)
    nt.links.new(t_talb.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.08
    bsdf.inputs["Roughness"].default_value = 0.56
    bsdf.inputs["Coat Weight"].default_value = 0.04
    bsdf.inputs["Coat Roughness"].default_value = 0.34
    _attach_normal_map(nt, bsdf, textures["Tex_Tail_Side_Normal"], strength=0.18, uv_scale=1.0)
    mats["tail_livery"] = m

    # 3. Lower Compass Ghost Grey (Intake, Belly Doors, Drop Tanks, Pylons)
    m, nt, bsdf = _new_principled_mat("Mat_Airframe_Lower")
    bsdf.inputs["Base Color"].default_value = pal["lower"]
    bsdf.inputs["Metallic"].default_value = 0.06
    bsdf.inputs["Roughness"].default_value = 0.56
    bsdf.inputs["Specular IOR Level"].default_value = 0.40
    _attach_normal_map(nt, bsdf, textures["Tex_Airframe_Top_Normal"], strength=0.10, uv_scale=0.35)
    mats["lower"] = m

    # 4. Dielectric Nose Radome
    m, nt, bsdf = _new_principled_mat("Mat_Radome_Composite")
    bsdf.inputs["Base Color"].default_value = pal["radome"]
    bsdf.inputs["Metallic"].default_value = 0.02
    bsdf.inputs["Roughness"].default_value = 0.52
    bsdf.inputs["Specular IOR Level"].default_value = 0.35
    mats["radome"] = m

    # 5. Matte Tactical Dark Trim / Rails / Antennas / Bezels
    m, nt, bsdf = _new_principled_mat("Mat_Dark_Tactical")
    bsdf.inputs["Base Color"].default_value = pal["accent"]
    bsdf.inputs["Metallic"].default_value = 0.14
    bsdf.inputs["Roughness"].default_value = 0.54
    bsdf.inputs["Specular IOR Level"].default_value = 0.30
    mats["dark_trim"] = m

    # 6. Intake Duct Forward Light-Grey Trunk (real F-16C FS 36622!) + Deep Shadow Interior
    m, nt, bsdf = _new_principled_mat("Mat_Intake_Trunk")
    bsdf.inputs["Base Color"].default_value = (0.26, 0.275, 0.29, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.04
    bsdf.inputs["Roughness"].default_value = 0.44
    mats["intake_trunk"] = m

    m, nt, bsdf = _new_principled_mat("Mat_Intake_Interior")
    bsdf.inputs["Base Color"].default_value = (0.042, 0.045, 0.050, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.15
    bsdf.inputs["Roughness"].default_value = 0.65
    mats["intake_dark"] = m

    # 7. GE F110-GE-129 Carbon-Titanium Outer Nozzle Petals
    m, nt, bsdf = _new_principled_mat("Mat_Nozzle_Titanium")
    bsdf.inputs["Base Color"].default_value = (0.064, 0.062, 0.060, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.80
    bsdf.inputs["Roughness"].default_value = 0.38
    _attach_normal_map(nt, bsdf, textures["Tex_Nozzle_Normal"], strength=0.26, uv_scale=1.6)
    mats["nozzle_outer"] = m

    # 8. Nozzle Inner Titanium Seal Flaps (Heat-blued steel/bronze tint)
    m, nt, bsdf = _new_principled_mat("Mat_Nozzle_Seal")
    bsdf.inputs["Base Color"].default_value = (0.17, 0.135, 0.105, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Roughness"].default_value = 0.30
    _attach_normal_map(nt, bsdf, textures["Tex_Nozzle_Normal"], strength=0.20, uv_scale=2.0)
    mats["nozzle_seal"] = m

    # 9. GE F110 Corrugated Ceramic Afterburner Liner (Heat-soot gradient SiC ceramic!)
    m, nt, bsdf = _new_principled_mat("Mat_Nozzle_Ceramic")
    t_cer = nt.nodes.new("ShaderNodeTexImage")
    t_cer.image = textures["Tex_Nozzle_Ceramic"]
    t_cer.location = (-480, 160)
    nt.links.new(t_cer.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.06
    bsdf.inputs["Roughness"].default_value = 0.78
    _attach_normal_map(nt, bsdf, textures["Tex_Nozzle_Normal"], strength=0.28, uv_scale=2.2)
    mats["nozzle_ceramic"] = m

    # 10. Deep Soot-Charred Flameholder & Liner Groove
    m, nt, bsdf = _new_principled_mat("Mat_Nozzle_Soot")
    bsdf.inputs["Base Color"].default_value = (0.075, 0.068, 0.062, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.32
    bsdf.inputs["Roughness"].default_value = 0.72
    mats["nozzle_soot"] = m

    # 11. Afterburner Plume (Toggleable node, parked scaled down in cold config)
    m, nt, bsdf = _new_principled_mat("Mat_Lens_Afterburner")
    bsdf.inputs["Base Color"].default_value = (1.0, 0.52, 0.14, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.15
    bsdf.inputs["Alpha"].default_value = 0.38
    bsdf.inputs["Emission Color"].default_value = (1.0, 0.48, 0.12, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 3.2
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    mats["afterburner"] = m

    # 12. Landing Gear Gloss White Enamel & Wheel Wells
    m, nt, bsdf = _new_principled_mat("Mat_Gear_White")
    bsdf.inputs["Base Color"].default_value = (0.48, 0.50, 0.52, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.05
    bsdf.inputs["Roughness"].default_value = 0.30
    bsdf.inputs["Coat Weight"].default_value = 0.35
    bsdf.inputs["Coat Roughness"].default_value = 0.12
    mats["gear_white"] = m

    # 13. Oleo Chrome / Pitot Steel / Machined Alloy / Carbon Brake Disc
    m, nt, bsdf = _new_principled_mat("Mat_Chrome_Oleo")
    bsdf.inputs["Base Color"].default_value = (0.92, 0.93, 0.95, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.04
    mats["chrome"] = m

    m, nt, bsdf = _new_principled_mat("Mat_Metal_Aluminum")
    bsdf.inputs["Base Color"].default_value = (0.45, 0.47, 0.50, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.90
    bsdf.inputs["Roughness"].default_value = 0.28
    mats["metal_alu"] = m

    m, nt, bsdf = _new_principled_mat("Mat_Brake_Rotor")
    bsdf.inputs["Base Color"].default_value = (0.14, 0.14, 0.15, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.85
    bsdf.inputs["Roughness"].default_value = 0.42
    mats["brake_rotor"] = m

    # 14. Vulcanized Aircraft Tire Rubber
    m, nt, bsdf = _new_principled_mat("Mat_Tire_Rubber")
    bsdf.inputs["Base Color"].default_value = (0.011, 0.011, 0.012, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.78
    bsdf.inputs["Specular IOR Level"].default_value = 0.22
    _attach_normal_map(nt, bsdf, textures["Tex_Tire_Normal"], strength=0.45, uv_scale=1.0)
    mats["tire"] = m

    # 15. Frameless Gold-Tinted Polycarbonate Bubble Canopy (Strict Alpha-only — zero double attenuation!)
    m, nt, bsdf = _new_principled_mat("Mat_Glass_Canopy_Gold")
    if export_mode == "cycles":
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.location = (-440, 180)
        lw.inputs["Blend"].default_value = 0.32
        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = "RGBA"
        mix_c.location = (-180, 180)
        mix_c.inputs["A"].default_value = (0.86, 0.72, 0.38, 1.0)  # Clear warm champagne head-on
        mix_c.inputs["B"].default_value = (0.78, 0.50, 0.08, 1.0)  # Rich gold ITO grazing glint
        nt.links.new(lw.outputs["Facing"], mix_c.inputs["Factor"])
        nt.links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])
        mix_a = nt.nodes.new("ShaderNodeMapRange")
        mix_a.location = (-180, -60)
        mix_a.inputs["To Min"].default_value = 0.08
        mix_a.inputs["To Max"].default_value = 0.30
        nt.links.new(lw.outputs["Facing"], mix_a.inputs["Value"])
        nt.links.new(mix_a.outputs["Result"], bsdf.inputs["Alpha"])
    else:
        bsdf.inputs["Base Color"].default_value = (0.72, 0.54, 0.18, 1.0)
        bsdf.inputs["Alpha"].default_value = 0.20
    bsdf.inputs["Metallic"].default_value = 0.14
    bsdf.inputs["Roughness"].default_value = 0.035
    bsdf.inputs["IOR"].default_value = 1.54
    bsdf.inputs["Specular IOR Level"].default_value = 0.90
    bsdf.inputs["Coat Weight"].default_value = 0.95
    bsdf.inputs["Coat Roughness"].default_value = 0.015
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    mats["canopy_gold"] = m

    # 16. Clear Dichroic HUD Combiner Glass with Crisp Vector Symbology RGBA!
    m, nt, bsdf = _new_principled_mat("Mat_Glass_HUD")
    t_hud = nt.nodes.new("ShaderNodeTexImage")
    t_hud.image = textures["Tex_HUD_Symbology"]
    t_hud.location = (-440, 120)
    nt.links.new(t_hud.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_hud.outputs["Color"], bsdf.inputs["Emission Color"])
    nt.links.new(t_hud.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Emission Strength"].default_value = 2.6
    bsdf.inputs["Roughness"].default_value = 0.03
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    mats["hud_glass"] = m

    # 17. Targeting Pod Sapphire Optical Window
    m, nt, bsdf = _new_principled_mat("Mat_Glass_Sapphire")
    bsdf.inputs["Base Color"].default_value = (0.04, 0.12, 0.22, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.35
    bsdf.inputs["Roughness"].default_value = 0.03
    bsdf.inputs["Alpha"].default_value = 0.68
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    mats["sapphire"] = m

    # 18. Cockpit Matte Charcoal, ACES II Cushion & Harness Straps
    m, nt, bsdf = _new_principled_mat("Mat_Cockpit_Charcoal")
    bsdf.inputs["Base Color"].default_value = (0.015, 0.017, 0.020, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.14
    bsdf.inputs["Roughness"].default_value = 0.58
    mats["cockpit_dark"] = m

    m, nt, bsdf = _new_principled_mat("Mat_Seat_Cushion")
    bsdf.inputs["Base Color"].default_value = (0.032, 0.038, 0.030, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.86
    mats["seat_cushion"] = m

    # 19. Glowing MFD & Amber DED Displays
    m, nt, bsdf = _new_principled_mat("Mat_Cockpit_MFD")
    t_mfd = nt.nodes.new("ShaderNodeTexImage")
    t_mfd.image = textures["Tex_Cockpit_MFD"]
    t_mfd.location = (-360, 120)
    nt.links.new(t_mfd.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_mfd.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 2.0
    bsdf.inputs["Roughness"].default_value = 0.12
    mats["cockpit_mfd"] = m

    m, nt, bsdf = _new_principled_mat("Mat_Cockpit_DED")
    t_ded = nt.nodes.new("ShaderNodeTexImage")
    t_ded.image = textures["Tex_Cockpit_DED"]
    t_ded.location = (-360, 120)
    nt.links.new(t_ded.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_ded.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 2.4
    bsdf.inputs["Roughness"].default_value = 0.12
    mats["cockpit_ded"] = m

    m, nt, bsdf = _new_principled_mat("Mat_Backup_Gauge")
    t_bg = nt.nodes.new("ShaderNodeTexImage")
    t_bg.image = textures["Tex_Backup_Gauges"]
    t_bg.location = (-360, 120)
    nt.links.new(t_bg.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t_bg.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 0.55
    bsdf.inputs["Roughness"].default_value = 0.18
    mats["backup_gauge"] = m

    # 20. Tactical Lights, Missile Bodies & Hazard Accents
    for key, nm, col, strength in [
        ("nav_red", "Mat_Emissive_NavRed", (1.0, 0.04, 0.02, 1.0), 4.5),
        ("nav_green", "Mat_Emissive_NavGreen", (0.04, 1.0, 0.12, 1.0), 4.5),
        ("nav_white", "Mat_Emissive_Landing", (1.0, 0.95, 0.82, 1.0), 2.2),
        ("slime_light", "Mat_Emissive_Formation", (0.72, 0.92, 0.32, 1.0), 1.4),
        ("missile_body", "Mat_Missile_Body", (0.42, 0.44, 0.46, 1.0), 0.0),
        ("hazard_yellow", "Mat_Hazard_Yellow", (0.76, 0.58, 0.04, 1.0), 0.0),
        ("button_red", "Mat_Button_Red", (0.68, 0.04, 0.03, 1.0), 0.0),
    ]:
        m, nt, bsdf = _new_principled_mat(nm)
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Roughness"].default_value = 0.28 if strength == 0.0 else 0.12
        if strength > 0.0:
            bsdf.inputs["Emission Color"].default_value = col
            bsdf.inputs["Emission Strength"].default_value = strength
        mats[key] = m

    return mats
