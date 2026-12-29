extends Node3D
class_name AegisRegion

# Runtime loader for the attached 120 x 120 km Aegis Bay & Proving Plains AI-Pilot Lab world.
# Coordinate system: +X East [-12800..+107200 m], +Y Up (VEX=1.0, sea=0.0 m), Z [+50000..+170000 m].

const ASSET_DIR := "res://assets/aegis"
const ORIGIN_X := -12800.0
const ORIGIN_Z := 50000.0
const CENTER_X := 47200.0
const CENTER_Z := 110000.0
const WORLD_SIZE := 120000.0

var meta: Dictionary = {}
var ocean_mat: ShaderMaterial = null
var _loaded := false


func build(
	tex_pine: Texture2D,
	tex_broadleaf: Texture2D,
	tex_ocean_nrm: Texture2D,
	sh_foliage: Shader
) -> bool:
	var meta_path := ASSET_DIR.path_join("aegis_meta.json")
	if not FileAccess.file_exists(meta_path):
		push_warning("AegisRegion missing %s" % meta_path)
		return false
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(meta_path))
	if not (parsed is Dictionary):
		return false
	meta = parsed

	var alb_tex := load(ASSET_DIR.path_join("aegis_albedo.png")) as Texture2D
	var nrm_tex := load(ASSET_DIR.path_join("aegis_normal.png")) as Texture2D
	var msk_tex := load(ASSET_DIR.path_join("aegis_masks.png")) as Texture2D
	var sh_terr := load("res://shaders/aegis_terrain.gdshader") as Shader
	var sh_sea := load("res://shaders/frostspine_ocean.gdshader") as Shader

	# 1. Tiled 1:1 terrain mesh (8x8 = 64 tiles, seamless custom global normals)
	var terr_path := ASSET_DIR.path_join("aegis_terrain_lod0.glb")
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
			tinst.name = "AegisTerrain"
			tinst.position = Vector3(CENTER_X, 0.0, CENTER_Z)
			_apply_terrain_mat(tinst, tmat)
			add_child(tinst)

	# 2. All 7 batched landmark groups (11 airfields incl. 3 sloped ridges, 580 towers, port, bridges, highways, farms, pylons, Arctic)
	var land_path := ASSET_DIR.path_join("aegis_landmarks.glb")
	if ResourceLoader.exists(land_path):
		var land_scene := load(land_path) as PackedScene
		if land_scene != null:
			var linst := land_scene.instantiate()
			linst.name = "AegisLandmarks"
			linst.position = Vector3(CENTER_X, 0.0, CENTER_Z)
			_apply_landmark_fixups(linst)
			add_child(linst)

	# 2B. Real-world meter PBR sloped runways (ICAO piano keys, numbers, dirty concrete shoulders, flush retaining walls)
	_build_sloped_runways()

	# 3. Flush sea plane covering Aegis [-12800..+107200] x [+50000..+170000] + non-overlapping aprons
	if sh_sea != null:
		ocean_mat = ShaderMaterial.new()
		ocean_mat.shader = sh_sea
		ocean_mat.set_shader_parameter("masks_map", msk_tex)
		ocean_mat.set_shader_parameter("wave_normal_map", tex_ocean_nrm)
		ocean_mat.set_shader_parameter("origin_xz", Vector2(ORIGIN_X, ORIGIN_Z))
		ocean_mat.set_shader_parameter("world_size_m", WORLD_SIZE)
		ocean_mat.set_shader_parameter("shallow_color", Color(0.08, 0.44, 0.46))
		ocean_mat.set_shader_parameter("mid_color", Color(0.025, 0.16, 0.25))
		var sea_mesh := PlaneMesh.new()
		sea_mesh.size = Vector2(WORLD_SIZE, WORLD_SIZE)
		var sea := MeshInstance3D.new()
		sea.name = "AegisSea"
		sea.mesh = sea_mesh
		sea.position = Vector3(CENTER_X, 0.0, CENTER_Z)
		sea.material_override = ocean_mat
		sea.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(sea)

		var apron_specs := [
			["AegisOceanEast", Vector3(158600.0, -0.05, 125000.0), Vector2(102800.0, 150000.0)],
			["AegisOceanSouth", Vector3(47200.0, -0.05, 215000.0), Vector2(120000.0, 90000.0)],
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

	# 4. Shelterbelt broadleaf groves & foothill pines (strictly off Arctic shelf, city core, port, highways & runways!)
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
		mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		var nm := String(mi.name).to_lower()
		if nm.contains("airfields") or nm.contains("highways"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	for ch in node.get_children():
		_apply_landmark_fixups(ch)


func _build_sloped_runways() -> void:
	var sh_rwy := load("res://shaders/aegis_runway.gdshader") as Shader
	var a_alb := load("res://assets/pbr_cc0/aerial_asphalt_01/aerial_asphalt_01_diffuse_1k.png") as Texture2D
	var a_nrm := load("res://assets/pbr_cc0/aerial_asphalt_01/aerial_asphalt_01_nor_gl_1k.png") as Texture2D
	var a_rgh := load("res://assets/pbr_cc0/aerial_asphalt_01/aerial_asphalt_01_rough_1k.png") as Texture2D
	var c_alb := load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png") as Texture2D
	var c_nrm := load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_nor_gl_1k.png") as Texture2D
	var c_rgh := load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_rough_1k.png") as Texture2D
	if sh_rwy == null or a_alb == null or c_alb == null:
		return

	var wall_mat := StandardMaterial3D.new()
	wall_mat.albedo_texture = c_alb
	wall_mat.normal_enabled = (c_nrm != null)
	wall_mat.normal_texture = c_nrm
	wall_mat.roughness_texture = c_rgh
	wall_mat.roughness = 0.94
	wall_mat.albedo_color = Color(0.56, 0.53, 0.49)
	wall_mat.vertex_color_use_as_albedo = true
	wall_mat.uv1_triplanar = true
	wall_mat.uv1_world_triplanar = true
	wall_mat.uv1_scale = Vector3(0.06, 0.06, 0.06)

	var grp := Node3D.new()
	grp.name = "AegisSlopedRunways"
	add_child(grp)

	var afs: Array = meta.get("airfields", [])
	for afr in afs:
		if not (afr is Dictionary):
			continue
		var af := afr as Dictionary
		if float(af.get("grade_pct", 0.0)) < 6.0:
			continue
		var id := String(af.get("id", "slope"))
		var cx := float(af.get("x", 0.0))
		var cz := float(af.get("z", 0.0))
		var length_m := float(af.get("len_m", 600.0))
		var width_m := float(af.get("width_m", 28.0))
		var sh_m := 6.5
		var hw_t := width_m * 0.5 + sh_m
		var hdg_deg := float(af.get("hdg_deg", 0.0))
		var hdg := deg_to_rad(hdg_deg)
		var elev_a := float(af.get("elev_a_m", 0.0)) + 0.65
		var elev_b := float(af.get("elev_b_m", 0.0)) + 0.65

		var fwd := Vector3(sin(hdg), 0.0, -cos(hdg))
		var right := Vector3(cos(hdg), 0.0, sin(hdg))
		var pa := Vector3(cx, elev_a, cz) - fwd * (length_m * 0.5)
		var pb := Vector3(cx, elev_b, cz) + fwd * (length_m * 0.5)
		var v0 := pa - right * hw_t
		var v1 := pa + right * hw_t
		var v2 := pb + right * hw_t
		var v3 := pb - right * hw_t
		var n_top := right.cross((pb - pa).normalized()).normalized()
		var t_top := right.normalized()

		# Compute standard aviation 2-digit runway numbers from heading
		var num_a := int(roundf(fposmod(hdg_deg, 360.0) / 10.0))
		if num_a == 0:
			num_a = 36
		var num_b := ((num_a + 17) % 36) + 1
		var pairs := 4 if width_m >= 34.0 else 3

		# Surface 0: Top deck (exact meter UVs, flush edges, zero shoulder step sliver)
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		st.set_normal(n_top)
		# Clockwise viewed from above in Godot (v0 -> v3 -> v2, v0 -> v2 -> v1)
		st.set_uv(Vector2(-hw_t, 0.0)); st.add_vertex(v0)
		st.set_uv(Vector2(-hw_t, length_m)); st.add_vertex(v3)
		st.set_uv(Vector2(hw_t, length_m)); st.add_vertex(v2)
		st.set_uv(Vector2(-hw_t, 0.0)); st.add_vertex(v0)
		st.set_uv(Vector2(hw_t, length_m)); st.add_vertex(v2)
		st.set_uv(Vector2(hw_t, 0.0)); st.add_vertex(v1)
		st.generate_tangents()
		var deck_mesh := st.commit()

		var rmat := ShaderMaterial.new()
		rmat.shader = sh_rwy
		rmat.set_shader_parameter("asphalt_alb", a_alb)
		rmat.set_shader_parameter("asphalt_nrm", a_nrm)
		rmat.set_shader_parameter("asphalt_rgh", a_rgh)
		rmat.set_shader_parameter("conc_alb", c_alb)
		rmat.set_shader_parameter("conc_nrm", c_nrm)
		rmat.set_shader_parameter("conc_rgh", c_rgh)
		rmat.set_shader_parameter("rwy_width_m", width_m)
		rmat.set_shader_parameter("rwy_len_m", length_m)
		rmat.set_shader_parameter("sh_width_m", sh_m)
		rmat.set_shader_parameter("num_a", num_a)
		rmat.set_shader_parameter("num_b", num_b)
		rmat.set_shader_parameter("piano_pairs", pairs)
		var _t_unused := t_top

		var deck_mi := MeshInstance3D.new()
		deck_mi.name = "%s_deck" % id
		deck_mi.mesh = deck_mesh
		deck_mi.material_override = rmat
		deck_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		deck_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		grp.add_child(deck_mi)

		# Surface 1: Flush 22 m-deep concrete retaining walls on all 4 sides with base contact-AO darkening
		var wall_d := 22.0
		var down := Vector3(0.0, -wall_d, 0.0)
		var top_col := Color(0.95, 0.94, 0.92)
		var bot_col := Color(0.32, 0.30, 0.27)
		var wst := SurfaceTool.new()
		wst.begin(Mesh.PRIMITIVE_TRIANGLES)
		var sides := [
			[v0, v1, -fwd],
			[v1, v2, right],
			[v2, v3, fwd],
			[v3, v0, -right],
		]
		for sd in sides:
			var p_a: Vector3 = sd[0]
			var p_b: Vector3 = sd[1]
			var sn: Vector3 = (sd[2] as Vector3).normalized()
			wst.set_normal(sn)
			wst.set_color(top_col); wst.add_vertex(p_a)
			wst.set_color(top_col); wst.add_vertex(p_b)
			wst.set_color(bot_col); wst.add_vertex(p_b + down)
			wst.set_color(top_col); wst.add_vertex(p_a)
			wst.set_color(bot_col); wst.add_vertex(p_b + down)
			wst.set_color(bot_col); wst.add_vertex(p_a + down)
		var wall_mesh := wst.commit()
		var wall_mi := MeshInstance3D.new()
		wall_mi.name = "%s_abutment" % id
		wall_mi.mesh = wall_mesh
		wall_mi.material_override = wall_mat
		wall_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		wall_mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		grp.add_child(wall_mi)


func _make_tree_card_mesh(w: float, h: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var hw := w * 0.5
	for rot_deg in [0.0, 60.0, 120.0]:
		var basis := Basis(Vector3.UP, deg_to_rad(rot_deg))
		var p0 := basis * Vector3(-hw, -1.5, 0.0)
		var p1 := basis * Vector3(hw, -1.5, 0.0)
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
	var hpath := ASSET_DIR.path_join("aegis_height_1025.f32")
	if not FileAccess.file_exists(hpath) or sh_foliage == null:
		return
	var raw := FileAccess.get_file_as_bytes(hpath)
	var n := 1025
	if raw.size() != n * n * 4:
		return
	var heights := raw.to_float32_array()
	var afs: Array = meta.get("airfields", [])
	var rng := RandomNumberGenerator.new()
	rng.seed = 50588
	var pines: Array = []
	var leafs: Array = []
	var cell_m := WORLD_SIZE / float(n - 1)
	var attempts := 0
	while (pines.size() + leafs.size()) < 18000 and attempts < 90000:
		attempts += 1
		var wx := rng.randf_range(ORIGIN_X + 10000.0, ORIGIN_X + WORLD_SIZE - 8000.0)
		# Keep strictly NORTH of Arctic sea channel (z < 134000 m, i.e. n > 36 km)
		var wz := rng.randf_range(ORIGIN_Z + 12000.0, 134000.0)
		var fx := (wx - ORIGIN_X) / WORLD_SIZE * float(n - 1)
		var fz := (wz - ORIGIN_Z) / WORLD_SIZE * float(n - 1)
		var ix := int(fx)
		var iz := int(fz)
		if ix < 2 or ix >= n - 2 or iz < 2 or iz >= n - 2:
			continue
		var u := fx - float(ix)
		var v := fz - float(iz)
		var h00 := heights[iz * n + ix]
		var h10 := heights[iz * n + ix + 1]
		var h01 := heights[(iz + 1) * n + ix]
		var h11 := heights[(iz + 1) * n + ix + 1]
		var h := lerpf(lerpf(h00, h10, u), lerpf(h01, h11, u), v)
		if h < 9.0 or h > 760.0:
			continue
		var gx := (h10 - heights[iz * n + ix - 1]) / (2.0 * cell_m)
		var gz := (h01 - heights[(iz - 1) * n + ix]) / (2.0 * cell_m)
		if sqrt(gx * gx + gz * gz) > 0.34:
			continue
		# Clear Megacity downtowns, container port, decoy highways, and all 11 airfields
		var e_km := (wx - ORIGIN_X) * 0.001
		var n_km := (170000.0 - wz) * 0.001
		if Vector2(e_km - 27.5, n_km - 76.5).length() < 5.5 or Vector2(e_km - 44.5, n_km - 84.5).length() < 5.0:
			continue
		if absf(e_km - 19.8) < 5.0 and absf(n_km - 85.2) < 3.6:
			continue
		if absf(e_km - 42.0) < 0.35 or absf(n_km - 46.2) < 0.35:
			continue
		var blocked := false
		for afr in afs:
			if afr is Dictionary:
				var ax := float(afr.get("x", 0.0))
				var az := float(afr.get("z", 0.0))
				var clr := maxf(float(afr.get("len_m", 1000.0)) * 0.68, 950.0)
				if absf(wx - ax) < clr and absf(wz - az) < clr:
					blocked = true
					break
		if blocked:
			continue
		if h > 95.0:
			pines.append([wx, h - 1.2, wz, rng.randf_range(0.75, 1.35), rng.randf_range(0.0, TAU)])
		else:
			if rng.randf() < 0.55:
				leafs.append([wx, h - 1.2, wz, rng.randf_range(0.70, 1.25), rng.randf_range(0.0, TAU)])
	_spawn_mm("AegisPines", pines, _make_tree_card_mesh(24.0, 34.0), tex_pine, sh_foliage, Color(0.62, 0.78, 0.58))
	_spawn_mm("AegisBroadleaf", leafs, _make_tree_card_mesh(28.0, 26.0), tex_broadleaf, sh_foliage, Color(0.74, 0.85, 0.58))


func _spawn_mm(node_name: String, rows: Array, mesh: ArrayMesh, tex: Texture2D, sh: Shader, tint: Color) -> void:
	if rows.is_empty():
		return
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = rows.size()
	for i in rows.size():
		var r: Array = rows[i]
		var sc := float(r[3])
		var b := Basis(Vector3.UP, float(r[4])).scaled(Vector3(sc, sc, sc))
		mm.set_instance_transform(i, Transform3D(b, Vector3(float(r[0]), float(r[1]), float(r[2]))))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = node_name
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.visibility_range_end = 26000.0
	var mat := ShaderMaterial.new()
	mat.shader = sh
	mat.set_shader_parameter("foliage_tex", tex)
	mat.set_shader_parameter("tint_color", tint)
	mat.set_shader_parameter("normal_lift", 0.55)
	mmi.material_override = mat
	add_child(mmi)


func set_lighting_mode(idx: int) -> void:
	var w_sky := Color(0.48, 0.67, 0.86) if idx == 0 else (Color(0.56, 0.55, 0.62) if idx == 1 else Color(0.03, 0.05, 0.10))
	var w_deep := Color(0.014, 0.064, 0.138) if idx == 0 else (Color(0.014, 0.048, 0.100) if idx == 1 else Color(0.004, 0.010, 0.025))
	var w_nboost := 0.0 if idx == 0 else (0.055 if idx == 1 else 0.08)
	if ocean_mat != null:
		ocean_mat.set_shader_parameter("sky_reflect_tint", w_sky)
		ocean_mat.set_shader_parameter("deep_color", w_deep)
		ocean_mat.set_shader_parameter("night_rough_boost", w_nboost)
