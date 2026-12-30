extends Node3D
class_name FrostspineRegion

# Runtime loader for the attached 61.44 x 61.44 km Frostspine world east of Intl Hub v1.
# Coordinate system: +X East [12800..74240 m], +Y Up (VEX=1.0, sea=0.0 m), Z [-30720..30720 m].

const ASSET_DIR := "res://assets/frostspine"
const ORIGIN_X := 12800.0
const ORIGIN_Z := -30720.0
const CENTER_X := 43520.0
const CENTER_Z := 0.0
const WORLD_SIZE := 61440.0

var meta: Dictionary = {}
var ocean_mat: ShaderMaterial = null
var _rwy_asphalt_mat: ShaderMaterial = null
var _rwy_conc_mat: StandardMaterial3D = null
var _crater_light: OmniLight3D = null
var _crater_base_energy := 14.0
var _crater_pos := Vector3.ZERO
var _plume_puffs: Array[MeshInstance3D] = []
var _plume_mats: Array[ShaderMaterial] = []
var _plume_time := 0.0
var _loaded := false


func build(
	tex_pine: Texture2D,
	tex_broadleaf: Texture2D,
	tex_ocean_nrm: Texture2D,
	sh_foliage: Shader
) -> bool:
	var meta_path := ASSET_DIR.path_join("frostspine_meta.json")
	if not FileAccess.file_exists(meta_path):
		push_warning("FrostspineRegion missing %s" % meta_path)
		return false
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(meta_path))
	if not (parsed is Dictionary):
		return false
	meta = parsed

	var alb_tex := load(ASSET_DIR.path_join("frostspine_albedo.png")) as Texture2D
	var msk_tex := load(ASSET_DIR.path_join("frostspine_masks.png")) as Texture2D
	var sh_terr := load("res://shaders/frostspine_terrain.gdshader") as Shader
	var sh_sea := load("res://shaders/frostspine_ocean.gdshader") as Shader

	# 1. Tiled 1:1 terrain mesh (4x4 tiles, seamless global normals)
	var terr_path := ASSET_DIR.path_join("frostspine_terrain_lod0.glb")
	if ResourceLoader.exists(terr_path) and sh_terr != null:
		var tmat := ShaderMaterial.new()
		tmat.shader = sh_terr
		tmat.set_shader_parameter("albedo_map", alb_tex)
		tmat.set_shader_parameter("masks_map", msk_tex)
		tmat.set_shader_parameter("grass_alb", load("res://assets/pbr_cc0/grass_ground/grass_ground_diffuse_1k.png"))
		tmat.set_shader_parameter("grass_nrm", load("res://assets/pbr_cc0/grass_ground/grass_ground_nor_gl_1k.png"))
		tmat.set_shader_parameter("cliff_alb", load("res://assets/pbr_cc0/cliff_side/cliff_side_diffuse_1k.png"))
		tmat.set_shader_parameter("cliff_nrm", load("res://assets/pbr_cc0/cliff_side/cliff_side_nor_gl_1k.png"))
		tmat.set_shader_parameter("soil_alb", load("res://assets/pbr_cc0/farm_soil/farm_soil_diffuse_1k.png"))
		tmat.set_shader_parameter("soil_nrm", load("res://assets/pbr_cc0/farm_soil/farm_soil_nor_gl_1k.png"))
		var vc_u: Array = meta.get("volcano_crater", [18800.0, 950.0, 17720.0])
		tmat.set_shader_parameter("volcano_crater_xz", Vector2(float(vc_u[0]), float(vc_u[2])))
		var terr_scene := load(terr_path) as PackedScene
		if terr_scene != null:
			var tinst := terr_scene.instantiate()
			tinst.name = "FrostspineTerrain"
			tinst.position = Vector3(CENTER_X, 0.0, CENTER_Z)
			_apply_terrain_mat(tinst, tmat)
			add_child(tinst)

	# 2. Landmarks, 5 airfields, Great Bridge, Floating Isles, Dam, Lighthouse, Temple, Wreck
	var land_path := ASSET_DIR.path_join("frostspine_landmarks.glb")
	if ResourceLoader.exists(land_path):
		var land_scene := load(land_path) as PackedScene
		if land_scene != null:
			var linst := land_scene.instantiate()
			linst.name = "FrostspineLandmarks"
			linst.position = Vector3(CENTER_X, 0.0, CENTER_Z)
			_apply_landmark_fixups(linst)
			add_child(linst)

	# 3. Flush sea plane + seamless outer ocean ring extending to horizon
	if sh_sea != null:
		ocean_mat = ShaderMaterial.new()
		ocean_mat.shader = sh_sea
		ocean_mat.set_shader_parameter("masks_map", msk_tex)
		ocean_mat.set_shader_parameter("wave_normal_map", tex_ocean_nrm)
		ocean_mat.set_shader_parameter("origin_xz", Vector2(ORIGIN_X, ORIGIN_Z))
		ocean_mat.set_shader_parameter("world_size_m", WORLD_SIZE)
		var sea_mesh := PlaneMesh.new()
		sea_mesh.size = Vector2(WORLD_SIZE, WORLD_SIZE)
		sea_mesh.subdivide_width = 96
		sea_mesh.subdivide_depth = 96
		var sea := MeshInstance3D.new()
		sea.name = "FrostspineSea"
		sea.mesh = sea_mesh
		sea.position = Vector3(CENTER_X, 0.0, CENTER_Z)
		sea.material_override = ocean_mat
		sea.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(sea)

		# Outer deep-ocean apron extending east/north/south (stops cleanly at z=-50000 & z=+50000!)
		var apron_specs := [
			["OceanEast", Vector3(142120.0, -0.05, 0.0), Vector2(135760.0, 100000.0)],
			["OceanNorth", Vector3(ORIGIN_X + WORLD_SIZE * 0.5, -0.05, -40360.0), Vector2(WORLD_SIZE, 19280.0)],
			["OceanSouth", Vector3(ORIGIN_X + WORLD_SIZE * 0.5, -0.05, 40360.0), Vector2(WORLD_SIZE, 19280.0)],
		]
		for spec in apron_specs:
			var pm := PlaneMesh.new()
			pm.size = spec[2]
			var mi := MeshInstance3D.new()
			mi.name = String(spec[0])
			mi.mesh = pm
			mi.position = spec[1]
			mi.material_override = ocean_mat
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			add_child(mi)

	# 4. Volcano ash plume + crater glow
	var vc: Array = meta.get("volcano_crater", [18800.0, 950.0, 17720.0])
	_build_volcano_plume(Vector3(float(vc[0]), float(vc[1]), float(vc[2])))

	# 4B. Concrete + granite riprap wave-breakers grounding Great Bridge tower footings
	_build_great_bridge_footings()

	# 5. Instanced forest clumps (MultiMesh using existing photoreal foliage cards)
	_build_forests(tex_pine, tex_broadleaf, sh_foliage)

	_loaded = true
	return true


func _apply_terrain_mat(node: Node, mat: ShaderMaterial) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	for ch in node.get_children():
		_apply_terrain_mat(ch, mat)


func _apply_landmark_fixups(node: Node) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		var nm := String(mi.name)
		mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		if nm.begins_with("waterfall_"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			mi.material_override = _make_waterfall_mat()
		elif nm.begins_with("floating_isle_") and mi.mesh != null:
			_apply_floating_isle_pbr(mi)
		elif nm == "dam" and mi.mesh != null:
			_apply_dam_pbr(mi)
		elif nm == "great_bridge" and mi.mesh != null:
			_apply_great_bridge_pbr(mi)
		elif nm.begins_with("airfield_"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_apply_airfield_pbr(mi)
	for ch in node.get_children():
		_apply_landmark_fixups(ch)


var _waterfall_mat: ShaderMaterial = null
var _isle_rock_mat: ShaderMaterial = null
var _isle_turf_mat: StandardMaterial3D = null
var _dam_wet_mat: StandardMaterial3D = null


func _make_waterfall_mat() -> ShaderMaterial:
	if _waterfall_mat != null:
		return _waterfall_mat
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled;
varying vec3 v_wp;
float h21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}
float vn(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p); f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x), mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x), f.y);
}
void vertex() { v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment() {
	float t = TIME * 1.65;
	float s1 = vn(vec2((v_wp.x + v_wp.z) * 0.16, v_wp.y * 0.032 + t));
	float s2 = vn(vec2((v_wp.x - v_wp.z) * 0.34, v_wp.y * 0.085 + t * 1.7));
	float streak = smoothstep(0.28, 0.85, s1 * 0.62 + s2 * 0.38);
	float edge = smoothstep(0.0, 0.22, UV.x) * (1.0 - smoothstep(0.78, 1.0, UV.x));
	ALBEDO = mix(vec3(0.46, 0.72, 0.84), vec3(0.92, 0.96, 1.0), streak);
	ROUGHNESS = 0.22;
	ALPHA = clamp((0.28 + streak * 0.56) * mix(0.65, 1.0, edge), 0.0, 0.86);
}
"""
	_waterfall_mat = ShaderMaterial.new()
	_waterfall_mat.shader = sh
	return _waterfall_mat


func _apply_floating_isle_pbr(mi: MeshInstance3D) -> void:
	if _isle_rock_mat == null:
		var sh := Shader.new()
		sh.code = """
shader_type spatial;
uniform sampler2D rock_alb : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
varying vec3 v_wp;
varying vec3 v_wn;
void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}
void fragment() {
	vec3 wn = abs(normalize(v_wn));
	vec3 w = pow(wn, vec3(3.0)); w /= max(w.x + w.y + w.z, 0.0001);
	mat2 rot = mat2(vec2(0.57, -0.82), vec2(0.82, 0.57));
	vec2 ux = rot * (v_wp.zy * 0.012);
	vec2 uy = rot * (v_wp.xz * 0.012);
	vec2 uz = rot * (v_wp.xy * 0.012);
	vec3 c = texture(rock_alb, ux).rgb * w.x + texture(rock_alb, uy).rgb * w.y + texture(rock_alb, uz).rgb * w.z;
	float lum = dot(c, vec3(0.2126, 0.7152, 0.0722));
	float m = clamp(0.76 + (lum - 0.145) * 4.2, 0.28, 1.48);
	// Dark weathered undersides & cool mossy granite rim (kills smooth clay Floating Isles!)
	float under_ao = mix(0.48, 1.0, smoothstep(-0.85, 0.25, normalize(v_wn).y));
	float moss = smoothstep(0.45, 0.85, normalize(v_wn).y);
	ALBEDO = mix(vec3(0.26, 0.27, 0.29), vec3(0.16, 0.25, 0.13), moss * 0.55) * m * under_ao;
	vec2 n = (texture(rock_nrm, ux).xy * 2.0 - 1.0) * w.x
		+ (texture(rock_nrm, uy).xy * 2.0 - 1.0) * w.y
		+ (texture(rock_nrm, uz).xy * 2.0 - 1.0) * w.z;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(n.x * 0.9, 0.0, n.y * 0.9, 0.0)).xyz);
	ROUGHNESS = 0.94;
	SPECULAR = 0.14;
}
"""
		_isle_rock_mat = ShaderMaterial.new()
		_isle_rock_mat.shader = sh
		_isle_rock_mat.set_shader_parameter("rock_alb", load("res://assets/pbr_cc0/cliff_side/cliff_side_diffuse_1k.png"))
		_isle_rock_mat.set_shader_parameter("rock_nrm", load("res://assets/pbr_cc0/cliff_side/cliff_side_nor_gl_1k.png"))
	if _isle_turf_mat == null:
		_isle_turf_mat = StandardMaterial3D.new()
		_isle_turf_mat.albedo_color = Color(0.72, 0.82, 0.62)
		_isle_turf_mat.albedo_texture = load("res://assets/pbr_cc0/grass_ground/grass_ground_diffuse_1k.png")
		_isle_turf_mat.normal_enabled = true
		_isle_turf_mat.normal_texture = load("res://assets/pbr_cc0/grass_ground/grass_ground_nor_gl_1k.png")
		_isle_turf_mat.roughness = 0.92
		_isle_turf_mat.uv1_triplanar = true
		_isle_turf_mat.uv1_world_triplanar = true
		_isle_turf_mat.uv1_scale = Vector3(0.04, 0.04, 0.04)
	for si in mi.mesh.get_surface_count():
		var m := mi.get_active_material(si)
		if m == null:
			continue
		var rn := String(m.resource_name)
		if rn == "FS_IsleRock":
			mi.set_surface_override_material(si, _isle_rock_mat)
		elif rn == "FS_IsleTurf":
			mi.set_surface_override_material(si, _isle_turf_mat)


func _make_anti_tile_concrete(tint: Color, uv_sc: float, wet_bot: float, wet_top: float, wet_str: float, spillway: float) -> ShaderMaterial:
	var sh := load("res://shaders/weathered_concrete.gdshader") as Shader
	if sh == null:
		return null
	var sm := ShaderMaterial.new()
	sm.shader = sh
	sm.set_shader_parameter("conc_alb", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png"))
	sm.set_shader_parameter("conc_nrm", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_nor_gl_1k.png"))
	sm.set_shader_parameter("base_tint", tint)
	sm.set_shader_parameter("uv_scale", uv_sc)
	sm.set_shader_parameter("wet_bottom_y", wet_bot)
	sm.set_shader_parameter("wet_top_y", wet_top)
	sm.set_shader_parameter("wet_strength", wet_str)
	sm.set_shader_parameter("is_spillway", spillway)
	return sm


func _apply_dam_pbr(mi: MeshInstance3D) -> void:
	_ensure_airfield_pbr_mats()
	var dam_m := _make_anti_tile_concrete(Color(0.50, 0.50, 0.48), 0.016, 0.0, 2.0, 0.0, 0.0)
	var spill_m := _make_anti_tile_concrete(Color(0.42, 0.45, 0.44), 0.018, 0.0, 2.0, 0.0, 0.85)
	for si in mi.mesh.get_surface_count():
		var m := mi.get_active_material(si)
		if m == null:
			continue
		var rn := String(m.resource_name)
		if rn == "FS_Concrete":
			if dam_m != null:
				mi.set_surface_override_material(si, dam_m)
			elif _rwy_conc_mat != null:
				mi.set_surface_override_material(si, _rwy_conc_mat)
		elif rn == "FS_WetConcrete":
			if spill_m != null:
				mi.set_surface_override_material(si, spill_m)
			elif _dam_wet_mat != null:
				mi.set_surface_override_material(si, _dam_wet_mat)


func _apply_great_bridge_pbr(mi: MeshInstance3D) -> void:
	_ensure_airfield_pbr_mats()
	var conc_m := _make_anti_tile_concrete(Color(0.52, 0.52, 0.50), 0.018, 1.2, 4.5, 1.0, 0.0)
	var red_m := StandardMaterial3D.new()
	red_m.albedo_color = Color(0.64, 0.20, 0.14)
	red_m.metallic = 0.28
	red_m.roughness = 0.50
	var steel_m := StandardMaterial3D.new()
	steel_m.albedo_color = Color(0.36, 0.39, 0.42)
	steel_m.metallic = 0.65
	steel_m.roughness = 0.42
	for si in mi.mesh.get_surface_count():
		var m := mi.get_active_material(si)
		if m == null:
			continue
		var rn := String(m.resource_name)
		if rn == "FS_Concrete":
			if conc_m != null:
				mi.set_surface_override_material(si, conc_m)
			elif _rwy_conc_mat != null:
				mi.set_surface_override_material(si, _rwy_conc_mat)
		elif rn == "FS_Asphalt" and _rwy_asphalt_mat != null:
			mi.set_surface_override_material(si, _rwy_asphalt_mat)
		elif rn == "FS_BridgeRed":
			mi.set_surface_override_material(si, red_m)
		elif rn == "FS_Steel":
			mi.set_surface_override_material(si, steel_m)


func _build_great_bridge_footings() -> void:
	_ensure_airfield_pbr_mats()
	var wc := WorldCollider.new()
	wc.load_airport("intl_hub_v1")
	var grp := Node3D.new()
	grp.name = "GreatBridgeFootings"
	add_child(grp)
	var rock_mat := _make_anti_tile_concrete(Color(0.49, 0.50, 0.49), 0.018, 1.2, 4.5, 1.0, 0.0)
	# Exact Great Bridge main suspension tower coordinates (verified from FS_LampRed x=25340, 27360, z=-3130)
	for tx in [25340.0, 27360.0]:
		var gy := maxf(wc.sample_frostspine_y(tx, -3130.0), 0.0)
		var fender := CylinderMesh.new()
		fender.top_radius = 48.0
		fender.bottom_radius = 76.0
		fender.height = gy + 26.0
		fender.radial_segments = 16
		var fmi := MeshInstance3D.new()
		fmi.name = "TowerFender_%d" % int(tx)
		fmi.mesh = fender
		fmi.position = Vector3(tx, gy - 6.0, -3130.0)
		fmi.material_override = rock_mat
		grp.add_child(fmi)
		# Stepped concrete plinth cap collar crowning the caisson footing
		var plinth := CylinderMesh.new()
		plinth.top_radius = 50.0
		plinth.bottom_radius = 53.0
		plinth.height = 3.8
		plinth.radial_segments = 16
		var pmi := MeshInstance3D.new()
		pmi.name = "TowerPlinthCap_%d" % int(tx)
		pmi.mesh = plinth
		pmi.position = Vector3(tx, gy + 7.2, -3130.0)
		pmi.material_override = rock_mat
		grp.add_child(pmi)


func _ensure_airfield_pbr_mats() -> void:
	if _rwy_asphalt_mat != null:
		return
	var sh_rwy := load("res://shaders/runway_asphalt.gdshader") as Shader
	if sh_rwy != null:
		_rwy_asphalt_mat = ShaderMaterial.new()
		_rwy_asphalt_mat.shader = sh_rwy
		_rwy_asphalt_mat.set_shader_parameter("asphalt_alb", load("res://assets/pbr_cc0/aerial_asphalt_01/aerial_asphalt_01_diffuse_1k.png"))
		_rwy_asphalt_mat.set_shader_parameter("asphalt_nrm", load("res://assets/pbr_cc0/aerial_asphalt_01/aerial_asphalt_01_nor_gl_1k.png"))
		_rwy_asphalt_mat.set_shader_parameter("asphalt_rgh", load("res://assets/pbr_cc0/aerial_asphalt_01/aerial_asphalt_01_rough_1k.png"))
		_rwy_asphalt_mat.set_shader_parameter("base_color", Color(0.145, 0.152, 0.164))
		_rwy_asphalt_mat.set_shader_parameter("grain_scale", 0.16)
		_rwy_asphalt_mat.set_shader_parameter("wear_strength", 0.78)
		_rwy_asphalt_mat.set_shader_parameter("is_runway", false)
		_rwy_asphalt_mat.set_shader_parameter("world_seams", false)
	_rwy_conc_mat = StandardMaterial3D.new()
	_rwy_conc_mat.albedo_texture = load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png")
	_rwy_conc_mat.normal_enabled = true
	_rwy_conc_mat.normal_texture = load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_nor_gl_1k.png")
	_rwy_conc_mat.roughness_texture = load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_rough_1k.png")
	_rwy_conc_mat.roughness = 0.90
	_rwy_conc_mat.uv1_triplanar = true
	_rwy_conc_mat.uv1_world_triplanar = true
	_rwy_conc_mat.uv1_scale = Vector3(0.06, 0.06, 0.06)


func _apply_airfield_pbr(mi: MeshInstance3D) -> void:
	if mi.mesh == null:
		return
	_ensure_airfield_pbr_mats()
	for si in mi.mesh.get_surface_count():
		var m := mi.get_active_material(si)
		if m == null:
			continue
		var rn := String(m.resource_name).to_lower()
		if rn.contains("asphalt") and _rwy_asphalt_mat != null:
			mi.set_surface_override_material(si, _rwy_asphalt_mat)
		elif rn.contains("concrete") and _rwy_conc_mat != null:
			mi.set_surface_override_material(si, _rwy_conc_mat)


func _build_volcano_plume(crater_pos: Vector3) -> void:
	_crater_pos = crater_pos
	_plume_puffs.clear()
	_plume_mats.clear()
	var root := Node3D.new()
	root.name = "VolcanoPlume"
	add_child(root)

	_crater_light = OmniLight3D.new()
	_crater_light.position = crater_pos + Vector3(0.0, 120.0, 0.0)
	_crater_light.light_color = Color(1.0, 0.34, 0.08)
	_crater_light.light_energy = _crater_base_energy
	_crater_light.omni_range = 2800.0
	root.add_child(_crater_light)

	var sh_smoke := load("res://shaders/volumetric_smoke.gdshader") as Shader
	var smoke_noise := FastNoiseLite.new()
	smoke_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	smoke_noise.fractal_type = FastNoiseLite.FRACTAL_FBM
	smoke_noise.fractal_octaves = 4
	smoke_noise.frequency = 0.024
	var cloud_tex := NoiseTexture2D.new()
	cloud_tex.width = 256
	cloud_tex.height = 256
	cloud_tex.seamless = true
	cloud_tex.seamless_blend_skirt = 0.18
	cloud_tex.noise = smoke_noise
	for i in 12:
		var k := float(i) / 11.0
		var sz := 680.0 + k * 2150.0
		var qm := QuadMesh.new()
		qm.size = Vector2(sz, sz)
		var mi := MeshInstance3D.new()
		mi.name = "AshPuff_%d" % i
		mi.mesh = qm
		mi.position = crater_pos + Vector3(k * k * 4200.0, 260.0 + k * 3200.0, sin(float(i) * 2.1) * k * 520.0)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if sh_smoke != null:
			var sm := ShaderMaterial.new()
			sm.shader = sh_smoke
			sm.set_shader_parameter("cloud_tex", cloud_tex)
			sm.set_shader_parameter("has_cloud_tex", 1.0)
			sm.set_shader_parameter("smoke_color", Color(0.24, 0.21, 0.20).lerp(Color(0.54, 0.52, 0.50), k))
			sm.set_shader_parameter("base_alpha", 0.64 - 0.28 * k)
			sm.set_shader_parameter("under_glow_color", Color(1.0, 0.28, 0.035))
			sm.set_shader_parameter("under_glow_strength", 1.75 * pow(1.0 - k, 1.85))
			sm.set_shader_parameter("rise_speed", 0.58)
			sm.set_shader_parameter("soft_fade_m", 240.0)
			mi.material_override = sm
			_plume_mats.append(sm)
		root.add_child(mi)
		_plume_puffs.append(mi)

	# Live rising glowing incandescent ember sparks drifting out of the crater rim
	var embers := GPUParticles3D.new()
	embers.name = "CraterEmbers"
	embers.position = crater_pos + Vector3(0.0, 22.0, 0.0)
	embers.amount = 72
	embers.lifetime = 5.5
	embers.preprocess = 5.5
	embers.randomness = 0.65
	var pmat := ParticleProcessMaterial.new()
	pmat.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_RING
	pmat.emission_ring_axis = Vector3.UP
	pmat.emission_ring_height = 20.0
	pmat.emission_ring_radius = 190.0
	pmat.emission_ring_inner_radius = 20.0
	pmat.direction = Vector3(0.32, 0.94, 0.06)
	pmat.spread = 28.0
	pmat.initial_velocity_min = 42.0
	pmat.initial_velocity_max = 98.0
	pmat.gravity = Vector3(12.0, -4.5, 2.0)
	var grad := Gradient.new()
	grad.set_color(0, Color(1.0, 0.85, 0.32, 0.0))
	grad.add_point(0.12, Color(1.0, 0.68, 0.16, 1.0))
	grad.add_point(0.65, Color(1.0, 0.24, 0.03, 0.85))
	grad.set_color(grad.get_point_count() - 1, Color(0.55, 0.08, 0.01, 0.0))
	var gtex := GradientTexture1D.new()
	gtex.gradient = grad
	pmat.color_ramp = gtex
	embers.process_material = pmat
	var em_q := QuadMesh.new()
	em_q.size = Vector2(18.0, 18.0)
	var sh_em := Shader.new()
	sh_em.code = """
shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, unshaded;
void vertex() {
	float s = length(MODEL_MATRIX[0].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(vec4(INV_VIEW_MATRIX[0].xyz * s, 0.0), vec4(INV_VIEW_MATRIX[1].xyz * s, 0.0), vec4(INV_VIEW_MATRIX[2].xyz * s, 0.0), MODEL_MATRIX[3]);
}
void fragment() {
	float d = length(UV * 2.0 - 1.0);
	float spark = pow(clamp(1.0 - d, 0.0, 1.0), 2.4);
	ALBEDO = COLOR.rgb * 3.8;
	ALPHA = spark * COLOR.a;
}
"""
	var em_mat := ShaderMaterial.new()
	em_mat.shader = sh_em
	embers.draw_pass_1 = em_q
	embers.material_override = em_mat
	embers.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(embers)


func _process(delta: float) -> void:
	if _plume_puffs.is_empty():
		return
	_plume_time += delta
	var n := _plume_puffs.size()
	for i in n:
		var k := fposmod(float(i) / float(n) + _plume_time * 0.055, 1.0)
		var mi := _plume_puffs[i]
		mi.position = _crater_pos + Vector3(k * k * 4200.0, 260.0 + k * 3200.0, sin(float(i) * 2.1 + _plume_time * 0.35) * k * 520.0)
		var sc := lerpf(0.62, 1.55, k)
		mi.scale = Vector3(sc, sc, sc)
		if i < _plume_mats.size():
			var fade := smoothstep(0.0, 0.14, k) * (1.0 - smoothstep(0.72, 1.0, k))
			_plume_mats[i].set_shader_parameter("base_alpha", (0.64 - 0.28 * k) * fade)
			_plume_mats[i].set_shader_parameter("under_glow_strength", 1.75 * pow(1.0 - k, 1.95) * fade)
	if is_instance_valid(_crater_light):
		var flick := 0.80 + 0.22 * sin(_plume_time * 2.7) + 0.11 * sin(_plume_time * 6.3 + 0.8)
		_crater_light.light_energy = _crater_base_energy * flick


func _make_tree_card_mesh(w: float, h: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var hw := w * 0.5
	for rot_deg in [0.0, 60.0, 120.0]:
		var basis := Basis(Vector3.UP, deg_to_rad(rot_deg))
		var p0 := basis * Vector3(-hw, -2.0, 0.0)
		var p1 := basis * Vector3(hw, -2.0, 0.0)
		var p2 := basis * Vector3(hw, h, 0.0)
		var p3 := basis * Vector3(-hw, h, 0.0)
		var n := (basis * Vector3(0.0, 0.25, 1.0)).normalized()
		st.set_normal(n); st.set_uv(Vector2(0, 1)); st.add_vertex(p0)
		st.set_normal(n); st.set_uv(Vector2(1, 1)); st.add_vertex(p1)
		st.set_normal(n); st.set_uv(Vector2(1, 0)); st.add_vertex(p2)
		st.set_normal(n); st.set_uv(Vector2(0, 1)); st.add_vertex(p0)
		st.set_normal(n); st.set_uv(Vector2(1, 0)); st.add_vertex(p2)
		st.set_normal(n); st.set_uv(Vector2(0, 0)); st.add_vertex(p3)
	return st.commit()


func _build_forests(tex_pine: Texture2D, tex_broadleaf: Texture2D, sh_foliage: Shader) -> void:
	var tpath := ASSET_DIR.path_join("frostspine_trees.json")
	if not FileAccess.file_exists(tpath) or sh_foliage == null:
		return
	var arr: Variant = JSON.parse_string(FileAccess.get_file_as_string(tpath))
	if not (arr is Array):
		return
	var pines: Array = []
	var leafs: Array = []
	for row in arr:
		if row is Array and row.size() >= 6:
			if int(row[5]) == 1:
				pines.append(row)
			else:
				leafs.append(row)
	_spawn_tree_mm("FrostspinePines", pines, TreeMeshFactory.make_pine_lod_far(24.0, 34.0, tex_pine, sh_foliage, Color(0.68, 0.80, 0.64)), tex_pine, sh_foliage, Color(0.76, 0.88, 0.72))
	_spawn_tree_mm("FrostspineBroadleaf", leafs, TreeMeshFactory.make_broadleaf_lod_far(26.0, 26.0, tex_broadleaf, sh_foliage, Color(0.74, 0.82, 0.60)), tex_broadleaf, sh_foliage, Color(0.84, 0.90, 0.68))


func _spawn_tree_mm(node_name: String, rows: Array, mesh: ArrayMesh, _tex: Texture2D, _sh: Shader, _tint: Color) -> void:
	if rows.is_empty():
		return
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = rows.size()
	for i in rows.size():
		var r: Array = rows[i]
		var sc := float(r[3])
		var yaw := float(r[4])
		var b := Basis(Vector3.UP, yaw).scaled(Vector3(sc, sc, sc))
		mm.set_instance_transform(i, Transform3D(b, Vector3(float(r[0]), float(r[1]), float(r[2]))))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = node_name
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.visibility_range_end = 22000.0
	add_child(mmi)


func set_lighting_mode(idx: int) -> void:
	var w_sky := Color(0.50, 0.69, 0.88) if idx == 0 else (Color(0.42, 0.50, 0.66) if idx == 1 else Color(0.025, 0.045, 0.095))
	var w_deep := Color(0.018, 0.082, 0.150) if idx == 0 else (Color(0.010, 0.042, 0.095) if idx == 1 else Color(0.003, 0.008, 0.020))
	var w_nboost := 0.0 if idx == 0 else (0.025 if idx == 1 else 0.10)
	if ocean_mat != null:
		ocean_mat.set_shader_parameter("sky_reflect_tint", w_sky)
		ocean_mat.set_shader_parameter("deep_color", w_deep)
		ocean_mat.set_shader_parameter("night_rough_boost", w_nboost)
	_crater_base_energy = 14.0 if idx == 0 else (28.0 if idx == 1 else 60.0)
	if is_instance_valid(_crater_light):
		_crater_light.light_energy = _crater_base_energy
