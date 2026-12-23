"""
materials.py (v4 Production Photoreal DA40 NG) - Blender 5.2+ LTS & glTF 2.0 / Three.js parity PBR materials.
Fixes v2 milky canopy glass: uses near-black tint, roughness 0.02, specular 0.85, alpha 0.16,
zero heavy transmission — razor-sharp reflections in Cycles & ultra-fast VR in Three.js.
"""
from __future__ import annotations

import bpy


def _srgb_to_linear_channel(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgba(hex_str: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    r = _srgb_to_linear_channel(int(h[0:2], 16) / 255.0)
    g = _srgb_to_linear_channel(int(h[2:4], 16) / 255.0)
    b = _srgb_to_linear_channel(int(h[4:6], 16) / 255.0)
    return (r, g, b, alpha)


def _new_bsdf_mat(name: str) -> tuple[bpy.types.Material, bpy.types.NodeTree, bpy.types.Node]:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (440, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (120, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf


def _wire_image(
    nt: bpy.types.NodeTree,
    img: bpy.types.Image,
    target_socket,
    scale: tuple[float, float] = (1.0, 1.0),
    is_normal: bool = False,
    normal_strength: float = 0.35,
) -> None:
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.location = (-360, -180 if is_normal else 140)
    if scale != (1.0, 1.0):
        tc = nt.nodes.new("ShaderNodeTexCoord")
        tc.location = (-740, -180 if is_normal else 140)
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.location = (-560, -180 if is_normal else 140)
        mp.inputs["Scale"].default_value = (scale[0], scale[1], 1.0)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])

    if is_normal:
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.location = (-100, -180)
        nm.inputs["Strength"].default_value = normal_strength
        nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], target_socket)
    else:
        nt.links.new(tex.outputs["Color"], target_socket)


def build_materials(textures: dict[str, bpy.types.Image], export_mode: str = "glb") -> dict[str, bpy.types.Material]:
    mats: dict[str, bpy.types.Material] = {}

    # 1. Primary Airframe Paint - Pearl Gloss White (#F2F4F7)
    m, nt, bsdf = _new_bsdf_mat("Mat_Airframe_PearlWhite")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#F2F4F7")
    bsdf.inputs["Metallic"].default_value = 0.05
    bsdf.inputs["Roughness"].default_value = 0.18
    bsdf.inputs["Specular IOR Level"].default_value = 0.52
    bsdf.inputs["Coat Weight"].default_value = 0.90
    bsdf.inputs["Coat Roughness"].default_value = 0.04
    mats["pearl_white"] = m

    # 2. Fuselage Orthographic Livery Composite (pearl white + cobalt #124E96 + slate silver #8C98A4)
    m, nt, bsdf = _new_bsdf_mat("Mat_Fuselage_Livery")
    _wire_image(nt, textures["livery_albedo"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.08
    bsdf.inputs["Roughness"].default_value = 0.18
    bsdf.inputs["Specular IOR Level"].default_value = 0.54
    bsdf.inputs["Coat Weight"].default_value = 0.95
    bsdf.inputs["Coat Roughness"].default_value = 0.035
    mats["fuselage_livery"] = m

    # 3. Wing Livery Painted Composite
    m, nt, bsdf = _new_bsdf_mat("Mat_Wing_Livery")
    _wire_image(nt, textures["wing_albedo"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.06
    bsdf.inputs["Roughness"].default_value = 0.20
    bsdf.inputs["Specular IOR Level"].default_value = 0.50
    bsdf.inputs["Coat Weight"].default_value = 0.82
    bsdf.inputs["Coat Roughness"].default_value = 0.045
    mats["wing_livery"] = m

    # 4. Aerospace Cobalt Blue Metallic Clearcoat Accent (#124E96)
    m, nt, bsdf = _new_bsdf_mat("Mat_Accent_CobaltBlue")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#124E96")
    bsdf.inputs["Metallic"].default_value = 0.52
    bsdf.inputs["Roughness"].default_value = 0.18
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.03
    mats["cobalt_blue"] = m

    # 5. Slate Silver Metallic Accent (#8C98A4)
    m, nt, bsdf = _new_bsdf_mat("Mat_Accent_SlateSilver")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#8C98A4")
    bsdf.inputs["Metallic"].default_value = 0.72
    bsdf.inputs["Roughness"].default_value = 0.22
    bsdf.inputs["Coat Weight"].default_value = 0.85
    bsdf.inputs["Coat Roughness"].default_value = 0.04
    mats["slate_silver"] = m

    # 6. Woven Matte Carbon Fiber (propeller blades, intake throats, spinner backplate)
    m, nt, bsdf = _new_bsdf_mat("Mat_Carbon_Weave")
    _wire_image(nt, textures["carbon_albedo"], bsdf.inputs["Base Color"], scale=(6.0, 6.0))
    _wire_image(nt, textures["carbon_normal"], bsdf.inputs["Normal"], scale=(6.0, 6.0), is_normal=True, normal_strength=0.45)
    bsdf.inputs["Metallic"].default_value = 0.08
    bsdf.inputs["Roughness"].default_value = 0.35
    bsdf.inputs["Coat Weight"].default_value = 0.30
    bsdf.inputs["Coat Roughness"].default_value = 0.14
    mats["carbon"] = m

    # 7. Crystal-Clear Tinted Aviation Acrylic Canopy Glass (NO milky haze, NO heavy transmission!)
    m, nt, bsdf = _new_bsdf_mat("Mat_Glass_Canopy")
    bsdf.inputs["Base Color"].default_value = (0.012, 0.018, 0.026, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.02
    bsdf.inputs["Specular IOR Level"].default_value = 0.85
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.015
    bsdf.inputs["Transmission Weight"].default_value = 0.0
    bsdf.inputs["Alpha"].default_value = 0.16
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    mats["canopy_glass"] = m

    # 8. Clear Light Lens Covers (wingtip nav/strobe, leading-edge LED landing pod)
    m, nt, bsdf = _new_bsdf_mat("Mat_Lens_Clear")
    bsdf.inputs["Base Color"].default_value = (0.03, 0.04, 0.05, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.02
    bsdf.inputs["Specular IOR Level"].default_value = 0.88
    bsdf.inputs["Transmission Weight"].default_value = 0.0
    bsdf.inputs["Alpha"].default_value = 0.14
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    mats["lens_clear"] = m

    # 9. Brushed Stainless / Titanium (exhaust, pitot, bolts, boarding steps, buckles, fuel caps)
    m, nt, bsdf = _new_bsdf_mat("Mat_Metal_BrushedStainless")
    bsdf.inputs["Base Color"].default_value = (0.68, 0.70, 0.73, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.35
    _wire_image(nt, textures["metal_normal"], bsdf.inputs["Normal"], scale=(4.0, 4.0), is_normal=True, normal_strength=0.28)
    mats["stainless"] = m

    # 10. Dark Anodized Aluminum / Avionics Bezels / Ceramic Window Frit
    m, nt, bsdf = _new_bsdf_mat("Mat_Metal_DarkAnodized")
    bsdf.inputs["Base Color"].default_value = (0.032, 0.036, 0.042, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.80
    bsdf.inputs["Roughness"].default_value = 0.32
    mats["dark_metal"] = m

    # 11. Reflector Bowl Chrome (Landing LED parabolic reflectors & seat headrest posts)
    m, nt, bsdf = _new_bsdf_mat("Mat_Metal_ChromeReflector")
    bsdf.inputs["Base Color"].default_value = (0.94, 0.95, 0.97, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.04
    mats["chrome"] = m

    # 12. Vulcanized Tire Rubber
    m, nt, bsdf = _new_bsdf_mat("Mat_Rubber_Tire")
    bsdf.inputs["Base Color"].default_value = (0.014, 0.015, 0.016, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Specular IOR Level"].default_value = 0.22
    _wire_image(nt, textures["tire_normal"], bsdf.inputs["Normal"], scale=(1.0, 1.0), is_normal=True, normal_strength=0.60)
    mats["tire"] = m

    # 13. Rubber Perimeter Seal / Textured Stick Grips / Ceramic Glazing Frit
    m, nt, bsdf = _new_bsdf_mat("Mat_Rubber_Seal")
    bsdf.inputs["Base Color"].default_value = (0.008, 0.009, 0.011, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.72
    bsdf.inputs["Specular IOR Level"].default_value = 0.22
    _wire_image(nt, textures["leather_normal"], bsdf.inputs["Normal"], scale=(12.0, 12.0), is_normal=True, normal_strength=0.28)
    mats["rubber_seal"] = m

    # 14. Intake Deep Duct Backing & Radiator Heat-Exchanger Core
    m, nt, bsdf = _new_bsdf_mat("Mat_Intake_DarkCore")
    bsdf.inputs["Base Color"].default_value = (0.009, 0.010, 0.012, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.35
    bsdf.inputs["Roughness"].default_value = 0.75
    mats["intake_dark"] = m

    # 15. Cockpit Interior Charcoal Leather / Matte Polymer (#1A1E24)
    m, nt, bsdf = _new_bsdf_mat("Mat_Cockpit_Charcoal")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#1A1E24")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.72
    _wire_image(nt, textures["leather_normal"], bsdf.inputs["Normal"], scale=(8.0, 8.0), is_normal=True, normal_strength=0.25)
    mats["cockpit_charcoal"] = m

    # 16. Cockpit Upholstered Liner & B-Pillar Headliner (Rich Matte Slate Graphite)
    m, nt, bsdf = _new_bsdf_mat("Mat_Cockpit_Headliner")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#272C34")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.80
    _wire_image(nt, textures["leather_normal"], bsdf.inputs["Normal"], scale=(10.0, 10.0), is_normal=True, normal_strength=0.18)
    mats["cockpit_liner"] = m

    # 17. Cockpit Glare Shield Ultra-Matte Anti-Reflection Suede/Polymer
    m, nt, bsdf = _new_bsdf_mat("Mat_Cockpit_GlareShield")
    bsdf.inputs["Base Color"].default_value = (0.010, 0.012, 0.015, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Specular IOR Level"].default_value = 0.12
    _wire_image(nt, textures["leather_normal"], bsdf.inputs["Normal"], scale=(10.0, 10.0), is_normal=True, normal_strength=0.20)
    mats["glare_shield"] = m

    # 18. Seat Fabric / 4-Point Harness Webbing
    m, nt, bsdf = _new_bsdf_mat("Mat_Cockpit_Harness")
    bsdf.inputs["Base Color"].default_value = (0.022, 0.026, 0.032, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.84
    mats["harness"] = m

    # 19. Safety Red Accent (PTT/AP switch, engine master guard, fuel valve, prop tips)
    m, nt, bsdf = _new_bsdf_mat("Mat_Accent_SafetyRed")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#C82222")
    bsdf.inputs["Metallic"].default_value = 0.06
    bsdf.inputs["Roughness"].default_value = 0.28
    mats["safety_red"] = m

    # 20. White Rocker Switch / Indicator Cap Accent
    m, nt, bsdf = _new_bsdf_mat("Mat_Cockpit_SwitchWhite")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#D8DCE2")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.42
    mats["switch_white"] = m

    # 21. G1000 PFD & MFD Screen Surfaces (Clean UV quads for live Three.js CanvasTexture)
    for key, mname, tex_key in (
        ("g1000_pfd", "Mat_Screen_G1000_PFD", "g1000_pfd"),
        ("g1000_mfd", "Mat_Screen_G1000_MFD", "g1000_mfd"),
    ):
        m, nt, bsdf = _new_bsdf_mat(mname)
        _wire_image(nt, textures[tex_key], bsdf.inputs["Base Color"])
        _wire_image(nt, textures[tex_key], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.25 if export_mode == "cycles" else 0.75
        bsdf.inputs["Roughness"].default_value = 0.06
        bsdf.inputs["Metallic"].default_value = 0.0
        mats[key] = m

    # 22. Real Backlit Standby Instrument Dials (ASI, AI, ALT)
    for key, mname, tex_key in (
        ("dial_asi", "Mat_Standby_ASI", "dial_asi"),
        ("dial_ai", "Mat_Standby_AI", "dial_ai"),
        ("dial_alt", "Mat_Standby_ALT", "dial_alt"),
    ):
        m, nt, bsdf = _new_bsdf_mat(mname)
        _wire_image(nt, textures[tex_key], bsdf.inputs["Base Color"])
        _wire_image(nt, textures[tex_key], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.25 if export_mode == "cycles" else 0.80
        bsdf.inputs["Roughness"].default_value = 0.08
        mats[key] = m

    # 23. Emissive Navigation, Landing & Avionics LEDs
    for key, mname, col, strength in (
        ("led_red", "Mat_Emissive_NavRed", (1.0, 0.04, 0.02, 1.0), 6.0),
        ("led_green", "Mat_Emissive_NavGreen", (0.02, 1.0, 0.14, 1.0), 6.0),
        ("led_white", "Mat_Emissive_StrobeWhite", (0.95, 0.97, 1.0, 1.0), 8.0),
    ):
        m, nt, bsdf = _new_bsdf_mat(mname)
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Emission Color"].default_value = col
        bsdf.inputs["Emission Strength"].default_value = strength
        bsdf.inputs["Roughness"].default_value = 0.12
        mats[key] = m

    # 24. Ultra-Matte Gritty Sandpaper Boarding Wing-Walk Grip Pad (ZERO mirror reflection!)
    m, nt, bsdf = _new_bsdf_mat("Mat_Wing_GripWalk")
    bsdf.inputs["Base Color"].default_value = (0.012, 0.013, 0.015, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.94
    bsdf.inputs["Specular IOR Level"].default_value = 0.12
    bsdf.inputs["Coat Weight"].default_value = 0.0
    _wire_image(nt, textures["leather_normal"], bsdf.inputs["Normal"], scale=(16.0, 16.0), is_normal=True, normal_strength=0.45)
    mats["wing_grip"] = m

    return mats
