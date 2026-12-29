extends Node3D
class_name ValencroftRegion

# Runtime loader for the attached 150 x 150 km Valencroft Alps world north of Intl Hub / Ironhorn / Frostspine.
# Coordinate system: +X East [-94280..+55720 m], +Y Up (VEX=1.0, sea=0.0 m), Z [-200000..-50000 m].

const ASSET_DIR := "res://assets/valencroft"
const ORIGIN_X := -94280.0
const ORIGIN_Z := -200000.0
const CENTER_X := -19280.0
const CENTER_Z := -125000.0
const WORLD_SIZE := 150000.0

var meta: Dictionary = {}
var ocean_mat: ShaderMaterial = null
var _rwy_asphalt_mat: ShaderMaterial = null
var _rwy_conc_mat: StandardMaterial3D = null
var _rwy_gravel_mat: StandardMaterial3D = null
var _city_mats: Array[ShaderMaterial] = []
var _loaded := false


func build(
	tex_pine: Texture2D,
	tex_broadleaf: Texture2D,
	tex_ocean_nrm: Texture2D,
	sh_foliage: Shader
) -> bool:
	var meta_path := ASSET_DIR.path_join("valencroft_meta.json")
	if not FileAccess.file_exists(meta_path):
		push_warning("ValencroftRegion missing %s" % meta_path)
		return false
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(meta_path))
	if not (parsed is Dictionary):
		return false
	meta = parsed

	var alb_tex := load(ASSET_DIR.path_join("valencroft_albedo.png")) as Texture2D
	var nrm_tex := load(ASSET_DIR.path_join("valencroft_normal.png")) as Texture2D
	var msk_tex := load(ASSET_DIR.path_join("valencroft_masks.png")) as Texture2D
	var sh_terr := load("res://shaders/valencroft_terrain.gdshader") as Shader
	var sh_sea := load("res://shaders/frostspine_ocean.gdshader") as Shader

	# 1. Tiled 1:1 terrain mesh (8x8 = 64 tiles, seamless global normals)
	var terr_path := ASSET_DIR.path_join("valencroft_terrain_lod0.glb")
	if ResourceLoader.exists(terr_path) and sh_terr != null:
		var tmat := ShaderMaterial.new()
		tmat.shader = sh_terr
		tmat.set_shader_parameter("albedo_map", alb_tex)
		tmat.set_shader_parameter("normal_map", nrm_tex)
		tmat.set_shader_parameter("masks_map", msk_tex)
		tmat.set_shader_parameter("grass_alb", load("res://assets/pbr_cc0/grass_ground/grass_ground_diffuse_1k.png"))
		tmat.set_shader_parameter("grass_nrm", load("res://assets/pbr_cc0/grass_ground/grass_ground_nor_gl_1k.png"))
		tmat.set_shader_parameter("cliff_alb", load("res://assets/pbr_cc0/cliff_side/cliff_side_diffuse_1k.png"))
		tmat.set_shader_parameter("cliff_nrm", load("res://assets/pbr_cc0/cliff_side/cliff_side_nor_gl_1k.png"))
		tmat.set_shader_parameter("soil_alb", load("res://assets/pbr_cc0/farm_soil/farm_soil_diffuse_1k.png"))
		tmat.set_shader_parameter("soil_nrm", load("res://assets/pbr_cc0/farm_soil/farm_soil_nor_gl_1k.png"))
		var terr_scene := load(terr_path) as PackedScene
		if terr_scene != null:
			var tinst := terr_scene.instantiate()
			tinst.name = "ValencroftTerrain"
			tinst.position = Vector3(CENTER_X, 0.0, CENTER_Z)
			_apply_terrain_mat(tinst, tmat)
			add_child(tinst)

	# 2. All rich micro-detail landmarks (9 airfields, 4 villages, city, roads, bridges, piers, boats, viaducts, dams, castle, ski, powerlines)
	var land_path := ASSET_DIR.path_join("valencroft_landmarks.glb")
	if ResourceLoader.exists(land_path):
		var land_scene := load(land_path) as PackedScene
		if land_scene != null:
			var linst := land_scene.instantiate()
			linst.name = "ValencroftLandmarks"
			linst.position = Vector3(CENTER_X, 0.0, CENTER_Z)
			_apply_landmark_fixups(linst)
			add_child(linst)

	# 3. Flush sea plane covering Valencroft [-94280..+55720] x [-200000..-50000]
	if sh_sea != null:
		ocean_mat = ShaderMaterial.new()
		ocean_mat.shader = sh_sea
		ocean_mat.set_shader_parameter("masks_map", msk_tex)
		ocean_mat.set_shader_parameter("wave_normal_map", tex_ocean_nrm)
		ocean_mat.set_shader_parameter("origin_xz", Vector2(ORIGIN_X, ORIGIN_Z))
		ocean_mat.set_shader_parameter("world_size_m", WORLD_SIZE)
		ocean_mat.set_shader_parameter("shallow_color", Color(0.09, 0.44, 0.44))
		ocean_mat.set_shader_parameter("mid_color", Color(0.028, 0.20, 0.28))
		var sea_mesh := PlaneMesh.new()
		sea_mesh.size = Vector2(WORLD_SIZE, WORLD_SIZE)
		sea_mesh.subdivide_width = 96
		sea_mesh.subdivide_depth = 96
		var sea := MeshInstance3D.new()
		sea.name = "ValencroftSea"
		sea.mesh = sea_mesh
		sea.position = Vector3(CENTER_X, 0.0, CENTER_Z)
		sea.material_override = ocean_mat
		sea.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(sea)

		# Outer horizon ocean rings around Valencroft (non-overlapping with Hub/Ironhorn/Frostspine!)
		var apron_specs := [
			["ValOceanNorth", Vector3(CENTER_X, -0.05, -260000.0), Vector2(420000.0, 120000.0)],
			["ValOceanWest", Vector3(-154280.0, -0.05, -125000.0), Vector2(120000.0, 150000.0)],
			["ValOceanEast", Vector3(115720.0, -0.05, -125000.0), Vector2(120000.0, 150000.0)],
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

	# 4. Dense instanced conifer pines + leafy broadleaf trees
	_build_forests(tex_pine, tex_broadleaf, sh_foliage)

	# 4B. Urban street-grid pad, concrete podiums, rooftop penthouses & low-rise infill blocks around Valencroft City
	var linst_city := get_node_or_null("ValencroftLandmarks")
	if linst_city != null:
		var wc_u := WorldCollider.new()
		wc_u.load_airport("intl_hub_v1")
		var ex_u: Array = []
		for afr in meta.get("airfields", []):
			if afr is Dictionary:
				ex_u.append(Vector3(float(afr.get("x", 0.0)), float(afr.get("z", 0.0)), maxf(float(afr.get("len_m", 1000.0)) * 0.65, 950.0)))
		var sh_c := load("res://shaders/skyscraper_facade.gdshader") as Shader
		var umats := CityUrbanBuilder.find_and_build(self, linst_city, Transform3D.IDENTITY, "Val_Valencroft_City", Callable(wc_u, "sample_valencroft_y"), [0, 1, 2], 0, sh_c, ex_u)
		for sm in umats:
			_city_mats.append(sm)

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
		mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		var nm := String(mi.name).to_lower()
		if nm.contains("runway") or nm.contains("shoulder") or nm.contains("thr") or nm.contains("dash") or nm.contains("taxi") or nm.contains("road"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if nm.contains("airfields"):
			_apply_airfield_pbr(mi)
		elif nm.contains("valencroft_city") and mi.mesh != null:
			_apply_city_facades(mi)
		elif nm.contains("castle") and mi.mesh != null:
			_apply_castle_pbr(mi)
		elif nm.contains("viaducts_dams") and mi.mesh != null:
			_apply_dam_pbr(mi)
	for ch in node.get_children():
		_apply_landmark_fixups(ch)


func _apply_castle_pbr(mi: MeshInstance3D) -> void:
	_ensure_airfield_pbr_mats()
	var stone_m := _rwy_conc_mat.duplicate() as StandardMaterial3D
	stone_m.albedo_color = Color(0.84, 0.79, 0.72)
	stone_m.uv1_scale = Vector3(0.08, 0.08, 0.08)
	var roof_m := StandardMaterial3D.new()
	roof_m.albedo_color = Color(0.62, 0.24, 0.16)
	roof_m.normal_enabled = true
	roof_m.normal_texture = load("res://assets/pbr_cc0/farm_soil/farm_soil_nor_gl_1k.png")
	roof_m.roughness = 0.82
	roof_m.uv1_triplanar = true
	roof_m.uv1_world_triplanar = true
	roof_m.uv1_scale = Vector3(0.18, 0.18, 0.18)
	var vine_m := StandardMaterial3D.new()
	vine_m.albedo_color = Color(0.46, 0.56, 0.32)
	vine_m.albedo_texture = load("res://assets/pbr_cc0/grass_ground/grass_ground_diffuse_1k.png")
	vine_m.normal_enabled = true
	vine_m.normal_texture = load("res://assets/pbr_cc0/grass_ground/grass_ground_nor_gl_1k.png")
	vine_m.roughness = 0.94
	vine_m.uv1_triplanar = true
	vine_m.uv1_world_triplanar = true
	vine_m.uv1_scale = Vector3(0.12, 0.12, 0.12)
	for si in mi.mesh.get_surface_count():
		var m := mi.get_active_material(si)
		if m == null:
			continue
		var rn := String(m.resource_name)
		if rn == "stone":
			mi.set_surface_override_material(si, stone_m)
		elif rn == "roof_r":
			mi.set_surface_override_material(si, roof_m)
		elif rn == "green":
			mi.set_surface_override_material(si, vine_m)
		elif rn == "concrete" and _rwy_conc_mat != null:
			mi.set_surface_override_material(si, _rwy_conc_mat)


func _apply_dam_pbr(mi: MeshInstance3D) -> void:
	_ensure_airfield_pbr_mats()
	var sh_conc := load("res://shaders/weathered_concrete.gdshader") as Shader
	var stone_m: Material = _rwy_conc_mat
	if sh_conc != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh_conc
		sm.set_shader_parameter("conc_alb", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png"))
		sm.set_shader_parameter("conc_nrm", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_nor_gl_1k.png"))
		sm.set_shader_parameter("base_tint", Color(0.51, 0.50, 0.48))
		sm.set_shader_parameter("uv_scale", 0.016)
		sm.set_shader_parameter("wet_strength", 0.0)
		stone_m = sm
	for si in mi.mesh.get_surface_count():
		var m := mi.get_active_material(si)
		if m == null:
			continue
		var rn := String(m.resource_name)
		if (rn == "dam" or rn == "concrete" or rn == "stone") and stone_m != null:
			mi.set_surface_override_material(si, stone_m)


func _apply_city_facades(mi: MeshInstance3D) -> void:
	var sh_city := load("res://shaders/skyscraper_facade.gdshader") as Shader
	if sh_city == null:
		return
	var hidden := StandardMaterial3D.new()
	hidden.albedo_color = Color(0.0, 0.0, 0.0, 0.0)
	hidden.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	hidden.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	hidden.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var specs := {
		"tower_g": [Color(0.22, 0.28, 0.36), Color(0.11, 0.22, 0.34), 0.80],
		"tower_c": [Color(0.49, 0.50, 0.52), Color(0.12, 0.18, 0.25), 0.50],
		"tower_w": [Color(0.56, 0.52, 0.46), Color(0.13, 0.18, 0.24), 0.44],
	}
	var made := {}
	for k in specs:
		var sm := ShaderMaterial.new()
		sm.shader = sh_city
		sm.set_shader_parameter("facade_tint", specs[k][0])
		sm.set_shader_parameter("glass_tint", specs[k][1])
		sm.set_shader_parameter("glass_ratio", specs[k][2])
		made[k] = sm
		_city_mats.append(sm)
	for si in mi.mesh.get_surface_count():
		var m := mi.get_active_material(si)
		if m == null:
			continue
		var rn := String(m.resource_name)
		if rn == "window":
			mi.set_surface_override_material(si, hidden)
		elif made.has(rn):
			mi.set_surface_override_material(si, made[rn])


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
	_rwy_gravel_mat = StandardMaterial3D.new()
	_rwy_gravel_mat.albedo_color = Color(0.84, 0.80, 0.74)
	_rwy_gravel_mat.albedo_texture = load("res://assets/pbr_cc0/farm_soil/farm_soil_diffuse_1k.png")
	_rwy_gravel_mat.normal_enabled = true
	_rwy_gravel_mat.normal_texture = load("res://assets/pbr_cc0/farm_soil/farm_soil_nor_gl_1k.png")
	_rwy_gravel_mat.roughness_texture = load("res://assets/pbr_cc0/farm_soil/farm_soil_rough_1k.png")
	_rwy_gravel_mat.roughness = 0.95
	_rwy_gravel_mat.uv1_triplanar = true
	_rwy_gravel_mat.uv1_world_triplanar = true
	_rwy_gravel_mat.uv1_scale = Vector3(0.08, 0.08, 0.08)


func _apply_airfield_pbr(mi: MeshInstance3D) -> void:
	if mi.mesh == null:
		return
	_ensure_airfield_pbr_mats()
	for si in mi.mesh.get_surface_count():
		var m := mi.get_active_material(si)
		if m == null:
			continue
		var rn := String(m.resource_name).to_lower()
		if rn == "asphalt" and _rwy_asphalt_mat != null:
			mi.set_surface_override_material(si, _rwy_asphalt_mat)
		elif rn == "concrete" and _rwy_conc_mat != null:
			mi.set_surface_override_material(si, _rwy_conc_mat)
		elif rn == "gravel" and _rwy_gravel_mat != null:
			mi.set_surface_override_material(si, _rwy_gravel_mat)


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
	var tpath := ASSET_DIR.path_join("valencroft_trees.json")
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
	_spawn_tree_mm("ValencroftPines", pines, TreeMeshFactory.make_pine_lod_far(24.0, 32.0, tex_pine, sh_foliage, Color(0.64, 0.78, 0.60)), tex_pine, sh_foliage, Color(0.70, 0.84, 0.66))
	_spawn_tree_mm("ValencroftBroadleaf", leafs, TreeMeshFactory.make_broadleaf_lod_far(24.0, 24.0, tex_broadleaf, sh_foliage, Color(0.72, 0.82, 0.58)), tex_broadleaf, sh_foliage, Color(0.78, 0.88, 0.62))
	_spawn_valley_fill_trees(tex_pine, sh_foliage)


func _spawn_valley_fill_trees(tex_pine: Texture2D, sh_foliage: Shader) -> void:
	var hpath := ASSET_DIR.path_join("valencroft_height_1025.f32")
	if not FileAccess.file_exists(hpath):
		return
	var raw := FileAccess.get_file_as_bytes(hpath)
	var n := 1025
	if raw.size() != n * n * 4:
		return
	var heights := raw.to_float32_array()
	var afs: Array = meta.get("airfields", [])
	var rng := RandomNumberGenerator.new()
	rng.seed = 40961
	# Cluster dense Swiss-style conifers around valleys, Lake Verena shore, Dagger Gorge, Castle & Delta
	var hotspots := [
		Vector3(-16280.0, -132000.0, 9500.0),  # Verena Valley AFB flanks
		Vector3(-29000.0, -129000.0, 12000.0), # Lake Verena shores
		Vector3(2720.0, -113000.0, 11000.0),   # Dagger Gorge slopes
		Vector3(-60280.0, -100000.0, 9000.0),  # Castle foothills
		Vector3(25720.0, -84000.0, 13000.0),   # Valencroft delta outskirts
		Vector3(-64480.0, -183000.0, 10000.0), # NW Fjords rims
	]
	var fill: Array = []
	var cell_m := WORLD_SIZE / float(n - 1)
	var attempts := 0
	while fill.size() < 26000 and attempts < 140000:
		attempts += 1
		var hs: Vector3 = hotspots[rng.randi_range(0, hotspots.size() - 1)]
		var ang := rng.randf_range(0.0, TAU)
		var rad := sqrt(rng.randf()) * hs.z
		var wx := hs.x + cos(ang) * rad
		var wz := hs.y + sin(ang) * rad
		var fx := (wx - ORIGIN_X) / WORLD_SIZE * float(n - 1)
		var fz := (wz - ORIGIN_Z) / WORLD_SIZE * float(n - 1)
		if fx < 2.0 or fx > float(n - 3) or fz < 2.0 or fz > float(n - 3):
			continue
		var ix := int(fx)
		var iz := int(fz)
		var u := fx - float(ix)
		var v := fz - float(iz)
		var h00 := heights[iz * n + ix]
		var h10 := heights[iz * n + ix + 1]
		var h01 := heights[(iz + 1) * n + ix]
		var h11 := heights[(iz + 1) * n + ix + 1]
		var h := lerpf(lerpf(h00, h10, u), lerpf(h01, h11, u), v)
		if h < 10.0 or h > 1620.0:
			continue
		var gx := (h10 - heights[iz * n + ix - 1]) / (2.0 * cell_m)
		var gz := (h01 - heights[(iz - 1) * n + ix]) / (2.0 * cell_m)
		if sqrt(gx * gx + gz * gz) > 0.38:
			continue
		# Keep Valencroft City core & Castle hilltop clear
		if Vector2(wx - 25720.0, wz + 84000.0).length() < 4200.0:
			continue
		if Vector2(wx + 60280.0, wz + 100000.0).length() < 1100.0:
			continue
		var blocked := false
		for afr in afs:
			if afr is Dictionary:
				var ax := float(afr.get("x", 0.0))
				var az := float(afr.get("z", 0.0))
				var clr := maxf(float(afr.get("len_m", 1000.0)) * 0.65, 950.0)
				if absf(wx - ax) < clr and absf(wz - az) < clr:
					blocked = true
					break
		if blocked:
			continue
		fill.append([wx, h - 1.5, wz, rng.randf_range(0.75, 1.45), rng.randf_range(0.0, TAU), 1])
	_spawn_tree_mm("ValencroftPinesFill", fill, TreeMeshFactory.make_pine_lod_far(26.0, 34.0, tex_pine, sh_foliage, Color(0.58, 0.74, 0.54)), tex_pine, sh_foliage, Color(0.62, 0.78, 0.58))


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
	mmi.visibility_range_end = 28000.0
	add_child(mmi)


func set_lighting_mode(idx: int) -> void:
	var w_sky := Color(0.50, 0.69, 0.88) if idx == 0 else (Color(0.42, 0.50, 0.66) if idx == 1 else Color(0.025, 0.045, 0.095))
	var w_deep := Color(0.018, 0.082, 0.150) if idx == 0 else (Color(0.010, 0.042, 0.095) if idx == 1 else Color(0.003, 0.008, 0.020))
	var w_nboost := 0.0 if idx == 0 else (0.025 if idx == 1 else 0.10)
	if ocean_mat != null:
		ocean_mat.set_shader_parameter("sky_reflect_tint", w_sky)
		ocean_mat.set_shader_parameter("deep_color", w_deep)
		ocean_mat.set_shader_parameter("night_rough_boost", w_nboost)
	var nf := 0.0 if idx == 0 else (0.38 if idx == 1 else 1.0)
	for cm in _city_mats:
		cm.set_shader_parameter("night_factor", nf)
