"""
materials.py (Airbus_A320neo_v1) - Blender 5.2+ LTS & glTF 2.0 / Three.js WebGL parity PBR materials.
- Direct scalar Base Color / Alpha or direct ShaderNodeTexImage ONLY (zero procedural node stripping in GLB!)
- Windshield & light lenses: alphaMode="BLEND", alpha=0.22/0.16, roughness=0.04, ZERO KHR_materials_transmission!
"""
from __future__ import annotations

import bpy


def _srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgba(hex_str: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = hex_str.lstrip("#")
    return (_srgb_to_linear(int(h[0:2], 16) / 255.0), _srgb_to_linear(int(h[2:4], 16) / 255.0), _srgb_to_linear(int(h[4:6], 16) / 255.0), alpha)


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


def _wire_image(nt, img, target_socket, scale=(1.0, 1.0), is_normal=False, normal_strength=0.35) -> None:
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

    # 1. Pearl Gloss White Airframe (#F4F6F9)
    m, nt, bsdf = _new_bsdf_mat("Mat_Airframe_PearlWhite")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#F4F6F9")
    bsdf.inputs["Metallic"].default_value = 0.06
    bsdf.inputs["Roughness"].default_value = 0.18
    bsdf.inputs["Specular IOR Level"].default_value = 0.54
    bsdf.inputs["Coat Weight"].default_value = 0.92
    bsdf.inputs["Coat Roughness"].default_value = 0.04
    mats["pearl_white"] = m

    # 2. Fuselage Airline Livery (Pearl White + Navy #0E3B7C + Cyan #2D8CEB + Silver #9AA5B1)
    m, nt, bsdf = _new_bsdf_mat("Mat_Fuselage_Livery")
    _wire_image(nt, textures["fuselage_livery"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.08
    bsdf.inputs["Roughness"].default_value = 0.18
    bsdf.inputs["Coat Weight"].default_value = 0.95
    bsdf.inputs["Coat Roughness"].default_value = 0.035
    mats["fuselage_livery"] = m

    # 3. Vertical Tail Fin Airline Livery
    m, nt, bsdf = _new_bsdf_mat("Mat_Tail_Livery")
    _wire_image(nt, textures["tail_livery"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.14
    bsdf.inputs["Roughness"].default_value = 0.18
    bsdf.inputs["Coat Weight"].default_value = 0.95
    bsdf.inputs["Coat Roughness"].default_value = 0.035
    mats["tail_livery"] = m

    # 4. Wing & Sharklet Livery
    m, nt, bsdf = _new_bsdf_mat("Mat_Wing_Livery")
    _wire_image(nt, textures["wing_livery"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.10
    bsdf.inputs["Roughness"].default_value = 0.22
    bsdf.inputs["Coat Weight"].default_value = 0.78
    bsdf.inputs["Coat Roughness"].default_value = 0.05
    mats["wing_livery"] = m

    # 5. Aerospace Navy Paint (#0E3B7C — nacelle cowling accents, Karman accents)
    m, nt, bsdf = _new_bsdf_mat("Mat_Paint_Navy")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#0E3B7C")
    bsdf.inputs["Metallic"].default_value = 0.35
    bsdf.inputs["Roughness"].default_value = 0.18
    bsdf.inputs["Coat Weight"].default_value = 0.95
    bsdf.inputs["Coat Roughness"].default_value = 0.035
    mats["navy"] = m

    # 6. Satin Wing / Control Surface Grey-White (#E4E9EF)
    m, nt, bsdf = _new_bsdf_mat("Mat_Airframe_WingGrey")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#E4E9EF")
    bsdf.inputs["Metallic"].default_value = 0.08
    bsdf.inputs["Roughness"].default_value = 0.24
    bsdf.inputs["Coat Weight"].default_value = 0.65
    mats["wing_grey"] = m

    # 7. Brushed Titanium / Stainless (Nacelle Lips, Exhaust Nozzles, APU, Pitots, Gear Oleo)
    m, nt, bsdf = _new_bsdf_mat("Mat_Metal_Titanium")
    bsdf.inputs["Base Color"].default_value = (0.64, 0.66, 0.70, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.30
    _wire_image(nt, textures["metal_normal"], bsdf.inputs["Normal"], scale=(4.0, 4.0), is_normal=True, normal_strength=0.26)
    mats["titanium"] = m

    # 8. Heat-Tinted Exhaust Core Titanium / Inconel
    m, nt, bsdf = _new_bsdf_mat("Mat_Metal_ExhaustCore")
    bsdf.inputs["Base Color"].default_value = (0.36, 0.34, 0.33, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.34
    _wire_image(nt, textures["metal_normal"], bsdf.inputs["Normal"], scale=(6.0, 6.0), is_normal=True, normal_strength=0.30)
    mats["exhaust_core"] = m

    # 9. Mirror Chrome Oleo Piston & Landing Light Reflectors
    m, nt, bsdf = _new_bsdf_mat("Mat_Metal_Chrome")
    bsdf.inputs["Base Color"].default_value = (0.93, 0.95, 0.97, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.04
    mats["chrome"] = m

    # 10. Landing Gear Structural Alloy Paint (Light Airbus Primer Grey)
    m, nt, bsdf = _new_bsdf_mat("Mat_Gear_AlloyGrey")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#C8CFD7")
    bsdf.inputs["Metallic"].default_value = 0.32
    bsdf.inputs["Roughness"].default_value = 0.36
    mats["gear_grey"] = m

    # 11. Woven Matte Carbon Fan Blades (roughness 0.34 + periodic normal)
    m, nt, bsdf = _new_bsdf_mat("Mat_Carbon_FanBlades")
    _wire_image(nt, textures["carbon_albedo"], bsdf.inputs["Base Color"], scale=(4.0, 4.0))
    _wire_image(nt, textures["carbon_normal"], bsdf.inputs["Normal"], scale=(4.0, 4.0), is_normal=True, normal_strength=0.42)
    bsdf.inputs["Metallic"].default_value = 0.12
    bsdf.inputs["Roughness"].default_value = 0.34
    bsdf.inputs["Coat Weight"].default_value = 0.25
    mats["carbon"] = m

    # 12. Nacelle Acoustic Intake Liner / Deep Duct Shadow Core
    m, nt, bsdf = _new_bsdf_mat("Mat_Nacelle_AcousticDark")
    bsdf.inputs["Base Color"].default_value = (0.022, 0.025, 0.030, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.25
    bsdf.inputs["Roughness"].default_value = 0.68
    mats["acoustic_dark"] = m

    # 13. Vulcanized Aircraft Tires (roughness 0.85, baked tread normal)
    m, nt, bsdf = _new_bsdf_mat("Mat_Rubber_Tire")
    bsdf.inputs["Base Color"].default_value = (0.012, 0.013, 0.015, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Specular IOR Level"].default_value = 0.22
    _wire_image(nt, textures["tire_normal"], bsdf.inputs["Normal"], scale=(1.0, 1.0), is_normal=True, normal_strength=0.58)
    mats["tire"] = m

    # 14. Dark Matte Trim / Windshield Frames / Wipers / Sidestick Grips
    m, nt, bsdf = _new_bsdf_mat("Mat_Trim_DarkMatte")
    bsdf.inputs["Base Color"].default_value = (0.014, 0.016, 0.020, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.20
    bsdf.inputs["Roughness"].default_value = 0.48
    mats["dark_trim"] = m

    # 15. Flush Cockpit Windshield Glass (Alpha-only BLEND, alpha=0.22, roughness=0.04, ZERO transmission!)
    m, nt, bsdf = _new_bsdf_mat("Mat_Glass_Windshield")
    bsdf.inputs["Base Color"].default_value = (0.014, 0.022, 0.034, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.04
    bsdf.inputs["Specular IOR Level"].default_value = 0.85
    bsdf.inputs["Coat Weight"].default_value = 0.90
    bsdf.inputs["Coat Roughness"].default_value = 0.02
    bsdf.inputs["Transmission Weight"].default_value = 0.0
    bsdf.inputs["Alpha"].default_value = 0.22
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    mats["windshield_glass"] = m

    # 16. Dark Tinted Passenger Window Glass & Clear Light Lenses
    m, nt, bsdf = _new_bsdf_mat("Mat_Glass_CabinTint")
    bsdf.inputs["Base Color"].default_value = (0.008, 0.012, 0.020, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.05
    bsdf.inputs["Specular IOR Level"].default_value = 0.82
    bsdf.inputs["Transmission Weight"].default_value = 0.0
    bsdf.inputs["Alpha"].default_value = 0.78
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    mats["cabin_glass"] = m

    m, nt, bsdf = _new_bsdf_mat("Mat_Lens_Clear")
    bsdf.inputs["Base Color"].default_value = (0.04, 0.05, 0.06, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.03
    bsdf.inputs["Specular IOR Level"].default_value = 0.88
    bsdf.inputs["Transmission Weight"].default_value = 0.0
    bsdf.inputs["Alpha"].default_value = 0.16
    if hasattr(m, "blend_method"):
        m.blend_method = "BLEND"
    mats["lens_clear"] = m

    # 17. Airbus Signature Blue-Grey Flight Deck Panels (#3E4B59) + Dark Slate Seats
    m, nt, bsdf = _new_bsdf_mat("Mat_Cockpit_AirbusSlate")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#3B4856")
    bsdf.inputs["Metallic"].default_value = 0.05
    bsdf.inputs["Roughness"].default_value = 0.68
    _wire_image(nt, textures["fabric_normal"], bsdf.inputs["Normal"], scale=(8.0, 8.0), is_normal=True, normal_strength=0.18)
    mats["cockpit_slate"] = m

    m, nt, bsdf = _new_bsdf_mat("Mat_Cockpit_SeatFabric")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#1E242C")
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.84
    _wire_image(nt, textures["fabric_normal"], bsdf.inputs["Normal"], scale=(10.0, 10.0), is_normal=True, normal_strength=0.28)
    mats["seat_fabric"] = m

    m, nt, bsdf = _new_bsdf_mat("Mat_Cockpit_GlareShield")
    bsdf.inputs["Base Color"].default_value = (0.012, 0.015, 0.019, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.88
    bsdf.inputs["Specular IOR Level"].default_value = 0.12
    mats["glare_shield"] = m

    m, nt, bsdf = _new_bsdf_mat("Mat_Accent_SafetyRed")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#CC2424")
    bsdf.inputs["Roughness"].default_value = 0.28
    mats["safety_red"] = m

    m, nt, bsdf = _new_bsdf_mat("Mat_Cockpit_SwitchWhite")
    bsdf.inputs["Base Color"].default_value = hex_to_linear_rgba("#DCE2E8")
    bsdf.inputs["Roughness"].default_value = 0.40
    mats["switch_white"] = m

    # 18. 6 Glass-Cockpit Display Materials (Clean UV quads for live Three.js CanvasTexture!)
    for key, mname, tkey in (
        ("pfd_capt", "Mat_Screen_PFD_Capt", "screen_pfd"),
        ("nd_capt", "Mat_Screen_ND_Capt", "screen_nd"),
        ("ecam_upper", "Mat_Screen_ECAM_Upper", "screen_ecam_upper"),
        ("ecam_lower", "Mat_Screen_ECAM_Lower", "screen_ecam_lower"),
        ("nd_fo", "Mat_Screen_ND_FO", "screen_nd"),
        ("pfd_fo", "Mat_Screen_PFD_FO", "screen_pfd"),
    ):
        m, nt, bsdf = _new_bsdf_mat(mname)
        _wire_image(nt, textures[tkey], bsdf.inputs["Base Color"])
        _wire_image(nt, textures[tkey], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.25 if export_mode == "cycles" else 0.80
        bsdf.inputs["Roughness"].default_value = 0.06
        mats[key] = m

    # 19. Emissive Navigation, Anti-Collision Beacon, Strobe & Landing Lights
    for key, mname, col, strength in (
        ("led_red", "Mat_Emissive_NavRed", (1.0, 0.03, 0.02, 1.0), 7.5),
        ("led_green", "Mat_Emissive_NavGreen", (0.02, 1.0, 0.14, 1.0), 7.5),
        ("led_white", "Mat_Emissive_LandingWhite", (0.96, 0.98, 1.0, 1.0), 9.0),
        ("led_amber", "Mat_Emissive_FCUAmber", (1.0, 0.62, 0.08, 1.0), 3.0),
    ):
        m, nt, bsdf = _new_bsdf_mat(mname)
        bsdf.inputs["Base Color"].default_value = col
        bsdf.inputs["Emission Color"].default_value = col
        bsdf.inputs["Emission Strength"].default_value = strength
        bsdf.inputs["Roughness"].default_value = 0.12
        mats[key] = m

    return mats
