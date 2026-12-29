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
var _rwy_asphalt_mat: ShaderMaterial = null
var _rwy_conc_mat: StandardMaterial3D = null
var _rwy_gravel_mat: StandardMaterial3D = null
var _city_mats: Array[ShaderMaterial] = []
var _rwy_light_mats: Array[StandardMaterial3D] = []
var _apron_lights: Array[OmniLight3D] = []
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

	# 2B2. High-intensity runway lighting & apron floodlights on Bay Intl, Harbor City Regional, Prairie GA
	_build_flat_runway_lights()

	# 2C. Sculpted glacial icebergs replacing flat square tofu slabs in Aegis Arctic channel
	_build_sculpted_icebergs()

	# 2D. Sloped rock-armor riprap seawalls & concrete coping curbs on Bay Intl, Container Port, and Downtown Heliport
	_build_riprap_seawalls()

	# 2E. Bay Intl island PBR airfield ground overlay (mowed grass, concrete slab apron, parallel asphalt taxiways)
	_build_bay_intl_ground_overlay()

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
		sea_mesh.subdivide_width = 96
		sea_mesh.subdivide_depth = 96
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

	# 4B. Urban street-grid pad, concrete podiums, rooftop penthouses & low-rise infill blocks around Aegis Megacity
	var linst_city := get_node_or_null("AegisLandmarks")
	if linst_city != null:
		var wc_u := WorldCollider.new()
		wc_u.load_airport("intl_hub_v1")
		var ex_u: Array = [Vector3(6800.0, 83500.0, 4200.0)]
		for afr in meta.get("airfields", []):
			if afr is Dictionary:
				ex_u.append(Vector3(float(afr.get("x", 0.0)), float(afr.get("z", 0.0)), maxf(float(afr.get("len_m", 1000.0)) * 0.65, 950.0)))
		var sh_c := load("res://shaders/skyscraper_facade.gdshader") as Shader
		var umats := CityUrbanBuilder.find_and_build(self, linst_city, Transform3D.IDENTITY, "Aegis_Megacity_All", Callable(wc_u, "sample_aegis_y"), [0, 1, 2], 24, sh_c, ex_u)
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
		if nm.contains("airfields") or nm.contains("highways"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		# Hide flat square white tofu iceberg surfaces (replaced by _build_sculpted_icebergs)
		if (nm.contains("arctic") or nm.contains("airfields")) and mi.mesh != null:
			var hidden := StandardMaterial3D.new()
			hidden.albedo_color = Color(0.0, 0.0, 0.0, 0.0)
			hidden.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			hidden.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
			hidden.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			for si in mi.mesh.get_surface_count():
				var m := mi.get_active_material(si)
				if m != null and String(m.resource_name) == "iceberg":
					mi.set_surface_override_material(si, hidden)
		# Strip giant salmon placeholder beacon cubes around the 3 sloped runways (replaced with 0.35 m stanchions + PAPI + windsock)
		if nm.contains("airfields") and mi.mesh is ArrayMesh:
			_strip_sloped_beacons(mi)
			_apply_airfield_pbr(mi)
		elif nm.contains("megacity") and mi.mesh != null:
			_apply_city_facades(mi)
		elif nm.contains("port") and mi.mesh != null:
			_apply_port_materials(mi)
	for ch in node.get_children():
		_apply_landmark_fixups(ch)


func _apply_port_materials(mi: MeshInstance3D) -> void:
	var sh_cont := load("res://shaders/shipping_container.gdshader") as Shader
	if sh_cont == null:
		return
	var cont_specs := {
		"cont_red": [Color(0.46, 0.14, 0.11), Color(0.28, 0.09, 0.08)],
		"cont_teal": [Color(0.11, 0.30, 0.33), Color(0.08, 0.19, 0.23)],
		"cont_ochre": [Color(0.56, 0.38, 0.12), Color(0.38, 0.25, 0.09)],
		"cont_navy": [Color(0.11, 0.18, 0.30), Color(0.08, 0.13, 0.22)],
	}
	var crane_mat := StandardMaterial3D.new()
	crane_mat.albedo_color = Color(0.76, 0.30, 0.09)
	crane_mat.metallic = 0.52
	crane_mat.roughness = 0.44
	var yellow_mat := StandardMaterial3D.new()
	yellow_mat.albedo_color = Color(0.74, 0.56, 0.12)
	yellow_mat.metallic = 0.42
	yellow_mat.roughness = 0.48
	for si in mi.mesh.get_surface_count():
		var m := mi.get_active_material(si)
		if m == null:
			continue
		var rn := String(m.resource_name)
		if cont_specs.has(rn):
			var sm := ShaderMaterial.new()
			sm.shader = sh_cont
			sm.set_shader_parameter("base_tint", cont_specs[rn][0])
			sm.set_shader_parameter("alt_tint", cont_specs[rn][1])
			mi.set_surface_override_material(si, sm)
		elif rn == "orange":
			mi.set_surface_override_material(si, crane_mat)
		elif rn == "yellow":
			mi.set_surface_override_material(si, yellow_mat)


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
		"tower_glass": [Color(0.22, 0.28, 0.36), Color(0.11, 0.22, 0.35), 0.80],
		"tower_conc": [Color(0.49, 0.50, 0.53), Color(0.12, 0.18, 0.26), 0.50],
		"tower_warm": [Color(0.56, 0.51, 0.45), Color(0.14, 0.19, 0.25), 0.44],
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
		if rn == "window_lit":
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
	_rwy_gravel_mat.albedo_color = Color(0.95, 0.90, 0.80)
	_rwy_gravel_mat.albedo_texture = load("res://assets/pbr_cc0/farm_soil/farm_soil_diffuse_1k.png")
	_rwy_gravel_mat.normal_enabled = true
	_rwy_gravel_mat.normal_texture = load("res://assets/pbr_cc0/farm_soil/farm_soil_nor_gl_1k.png")
	_rwy_gravel_mat.roughness_texture = load("res://assets/pbr_cc0/farm_soil/farm_soil_rough_1k.png")
	_rwy_gravel_mat.roughness = 0.94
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
		elif rn == "coral_gravel" and _rwy_gravel_mat != null:
			mi.set_surface_override_material(si, _rwy_gravel_mat)


func _strip_sloped_beacons(mi: MeshInstance3D) -> void:
	var src := mi.mesh as ArrayMesh
	var b_idx := -1
	for si in src.get_surface_count():
		var m := mi.get_active_material(si)
		if m != null and String(m.resource_name) == "beacon":
			b_idx = si
			break
	if b_idx < 0:
		return
	var sloped_pts: Array[Vector2] = []
	for afr in meta.get("airfields", []):
		if afr is Dictionary and float((afr as Dictionary).get("grade_pct", 0.0)) >= 6.0:
			sloped_pts.append(Vector2(float(afr["x"]), float(afr["z"])))
	if sloped_pts.is_empty():
		return
	var arrays := src.surface_get_arrays(b_idx)
	var vs: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	var idxs: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
	if vs.is_empty() or idxs.is_empty():
		return
	var keep := PackedInt32Array()
	for ti in range(0, idxs.size(), 3):
		var v0 := vs[idxs[ti]]
		var wx := CENTER_X + v0.x
		var wz := CENTER_Z + v0.z
		var near_slope := false
		for sp in sloped_pts:
			if Vector2(wx - sp.x, wz - sp.y).length() < 950.0:
				near_slope = true
				break
		if not near_slope:
			keep.append(idxs[ti]); keep.append(idxs[ti + 1]); keep.append(idxs[ti + 2])
	if keep.size() == idxs.size():
		return
	if keep.is_empty():
		var hidden := StandardMaterial3D.new()
		hidden.albedo_color = Color(0.0, 0.0, 0.0, 0.0)
		hidden.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		hidden.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
		hidden.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mi.set_surface_override_material(b_idx, hidden)
		return
	# Rebuild ArrayMesh preserving all other surfaces + overrides
	var mats: Array[Material] = []
	var prims: Array[int] = []
	var surfs: Array[Array] = []
	for si in src.get_surface_count():
		mats.append(mi.get_surface_override_material(si) if mi.get_surface_override_material(si) != null else src.surface_get_material(si))
		prims.append(src.surface_get_primitive_type(si))
		var sa := src.surface_get_arrays(si)
		if si == b_idx:
			sa[Mesh.ARRAY_INDEX] = keep
		surfs.append(sa)
	var dst := ArrayMesh.new()
	for si in surfs.size():
		dst.add_surface_from_arrays(prims[si], surfs[si])
		if mats[si] != null:
			dst.surface_set_material(si, mats[si])
	mi.mesh = dst


func _build_sculpted_icebergs() -> void:
	var hpath := ASSET_DIR.path_join("aegis_hazards.json")
	if not FileAccess.file_exists(hpath):
		return
	var hz: Variant = JSON.parse_string(FileAccess.get_file_as_string(hpath))
	if not (hz is Dictionary):
		return
	var bergs: Array = (hz as Dictionary).get("icebergs", [])
	if bergs.is_empty():
		return
	var grp := Node3D.new()
	grp.name = "AegisSculptedIcebergs"
	add_child(grp)

	var ice_mat := StandardMaterial3D.new()
	ice_mat.vertex_color_use_as_albedo = true
	ice_mat.vertex_color_is_srgb = true
	ice_mat.roughness = 0.42
	ice_mat.metallic_specular = 0.65
	ice_mat.normal_enabled = true
	ice_mat.normal_texture = load("res://assets/pbr_cc0/cliff_side/cliff_side_nor_gl_1k.png") as Texture2D
	ice_mat.normal_scale = 0.35
	ice_mat.uv1_triplanar = true
	ice_mat.uv1_world_triplanar = true
	ice_mat.uv1_scale = Vector3(0.015, 0.015, 0.015)

	var foam_mat := StandardMaterial3D.new()
	foam_mat.albedo_color = Color(0.84, 0.93, 0.96, 0.46)
	foam_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	foam_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	foam_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	var rng := RandomNumberGenerator.new()
	rng.seed = 91827
	for bi in bergs.size():
		var row: Array = bergs[bi]
		if row.size() < 5:
			continue
		var bx := ORIGIN_X + float(row[0]) * 1000.0
		var bz := 170000.0 - float(row[1]) * 1000.0
		var b_rad := float(row[2]) * 0.38
		var b_h := maxf(float(row[3]) * 1.95, 42.0)
		var yaw := float(row[4])

		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		var segs := 14
		var rings := 5
		var ring_pts: Array = []
		var ring_cols: Array = []
		for ri in rings:
			var r_scale := 1.05 if ri == 0 else (0.94 if ri == 1 else (0.76 if ri == 2 else (0.48 if ri == 3 else 0.14)))
			var base_y := -8.0 if ri == 0 else (0.8 if ri == 1 else (b_h * 0.34 if ri == 2 else (b_h * 0.72 if ri == 3 else b_h)))
			var pts_r: Array = []
			var cols_r: Array = []
			for si in segs:
				var ang := (float(si) / float(segs)) * TAU
				var jag := 0.68 + 0.56 * rng.randf()
				if ri == rings - 1:
					jag *= 0.65
				var rx := cos(ang) * b_rad * r_scale * jag
				var rz := sin(ang) * b_rad * 0.68 * r_scale * jag
				var py := base_y + (rng.randf_range(-0.18, 0.24) * b_h if ri >= 2 else rng.randf_range(-1.2, 2.0))
				pts_r.append(Vector3(rx, py, rz))
				# Wet glacial turquoise base -> crisp frost blue-white facets -> sunlit snow crest
				var c := Color(0.18, 0.54, 0.68) if ri == 0 else (Color(0.42, 0.69, 0.84) if ri == 1 else (Color(0.70, 0.82, 0.92) if ri == 2 else Color(0.90, 0.94, 0.98)))
				cols_r.append(c)
			ring_pts.append(pts_r)
			ring_cols.append(cols_r)

		for ri in (rings - 1):
			for si in segs:
				var sn := (si + 1) % segs
				var p00: Vector3 = ring_pts[ri][si]
				var p01: Vector3 = ring_pts[ri][sn]
				var p11: Vector3 = ring_pts[ri + 1][sn]
				var p10: Vector3 = ring_pts[ri + 1][si]
				# Outward-facing Godot front-face winding (verified against AC_16 pixels)
				st.set_color(ring_cols[ri][si]); st.add_vertex(p00)
				st.set_color(ring_cols[ri][sn]); st.add_vertex(p01)
				st.set_color(ring_cols[ri + 1][sn]); st.add_vertex(p11)
				st.set_color(ring_cols[ri][si]); st.add_vertex(p00)
				st.set_color(ring_cols[ri + 1][sn]); st.add_vertex(p11)
				st.set_color(ring_cols[ri + 1][si]); st.add_vertex(p10)
		st.generate_normals()
		var bmi := MeshInstance3D.new()
		bmi.name = "Iceberg_%d" % bi
		bmi.mesh = st.commit()
		bmi.position = Vector3(bx, 0.0, bz)
		bmi.rotation.y = yaw
		bmi.material_override = ice_mat
		bmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		bmi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		grp.add_child(bmi)

		# Subtle waterline foam skirt around iceberg
		var fst := SurfaceTool.new()
		fst.begin(Mesh.PRIMITIVE_TRIANGLES)
		for si in segs:
			var sn := (si + 1) % segs
			var i0: Vector3 = ring_pts[1][si]
			var i1: Vector3 = ring_pts[1][sn]
			var o0 := Vector3(i0.x * 1.18, 0.25, i0.z * 1.18)
			var o1 := Vector3(i1.x * 1.18, 0.25, i1.z * 1.18)
			var ii0 := Vector3(i0.x * 0.90, 0.25, i0.z * 0.90)
			var ii1 := Vector3(i1.x * 0.90, 0.25, i1.z * 0.90)
			fst.set_normal(Vector3.UP)
			fst.add_vertex(ii0); fst.add_vertex(ii1); fst.add_vertex(o1)
			fst.add_vertex(ii0); fst.add_vertex(o1); fst.add_vertex(o0)
		var fmi := MeshInstance3D.new()
		fmi.name = "IcebergFoam_%d" % bi
		fmi.mesh = fst.commit()
		fmi.position = Vector3(bx, 0.0, bz)
		fmi.rotation.y = yaw
		fmi.material_override = foam_mat
		fmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		grp.add_child(fmi)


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

		# Real-scale 0.35 m steel stanchions (green thr / white edge / red end) + 4-light PAPI + windsock + shack
		_build_sloped_runway_props(grp, id, pa, pb, fwd, right, width_m, length_m)


func _build_sloped_runway_props(
	grp: Node3D,
	id: String,
	pa: Vector3,
	pb: Vector3,
	fwd: Vector3,
	right: Vector3,
	width_m: float,
	length_m: float
) -> void:
	var pgrp := Node3D.new()
	pgrp.name = "%s_props" % id
	grp.add_child(pgrp)

	var post_mat := StandardMaterial3D.new()
	post_mat.albedo_color = Color(0.24, 0.26, 0.28)
	post_mat.metallic = 0.65
	post_mat.roughness = 0.45

	var green_mat := StandardMaterial3D.new()
	green_mat.albedo_color = Color(0.18, 0.95, 0.42)
	green_mat.emission_enabled = true
	green_mat.emission = Color(0.12, 0.95, 0.36)
	green_mat.emission_energy_multiplier = 2.6

	var white_mat := StandardMaterial3D.new()
	white_mat.albedo_color = Color(0.98, 0.94, 0.82)
	white_mat.emission_enabled = true
	white_mat.emission = Color(1.0, 0.92, 0.72)
	white_mat.emission_energy_multiplier = 2.2

	var red_mat := StandardMaterial3D.new()
	red_mat.albedo_color = Color(0.96, 0.16, 0.12)
	red_mat.emission_enabled = true
	red_mat.emission = Color(1.0, 0.12, 0.08)
	red_mat.emission_energy_multiplier = 2.6

	var post_mesh := CylinderMesh.new()
	post_mesh.top_radius = 0.05
	post_mesh.bottom_radius = 0.07
	post_mesh.height = 0.35
	post_mesh.radial_segments = 6

	var bulb_mesh := SphereMesh.new()
	bulb_mesh.radius = 0.11
	bulb_mesh.height = 0.20
	bulb_mesh.radial_segments = 8
	bulb_mesh.rings = 4

	var post_xfs: Array[Transform3D] = []
	var green_xfs: Array[Transform3D] = []
	var white_xfs: Array[Transform3D] = []
	var red_xfs: Array[Transform3D] = []

	var hw := width_m * 0.5 + 1.6
	# Lower threshold: 8 green stanchions across threshold edge
	for i in 8:
		var u: float = lerpf(-width_m * 0.46, width_m * 0.46, float(i) / 7.0)
		var base: Vector3 = pa + right * u
		post_xfs.append(Transform3D(Basis.IDENTITY, base + Vector3(0.0, 0.175, 0.0)))
		green_xfs.append(Transform3D(Basis.IDENTITY, base + Vector3(0.0, 0.40, 0.0)))
	# Upper end: 8 red end stanchions
	for i in 8:
		var u: float = lerpf(-width_m * 0.46, width_m * 0.46, float(i) / 7.0)
		var base: Vector3 = pb + right * u
		post_xfs.append(Transform3D(Basis.IDENTITY, base + Vector3(0.0, 0.175, 0.0)))
		red_xfs.append(Transform3D(Basis.IDENTITY, base + Vector3(0.0, 0.40, 0.0)))
	# Side edge lights every 60 m
	var n_edge := maxi(4, int(length_m / 60.0) + 1)
	for i in n_edge:
		var t: float = float(i) / float(n_edge - 1)
		var c: Vector3 = pa.lerp(pb, t)
		for side: float in [-1.0, 1.0]:
			var base: Vector3 = c + right * (side * hw)
			post_xfs.append(Transform3D(Basis.IDENTITY, base + Vector3(0.0, 0.175, 0.0)))
			white_xfs.append(Transform3D(Basis.IDENTITY, base + Vector3(0.0, 0.40, 0.0)))

	# 4-light PAPI bar on left side, 115 m up from lower threshold (2 white, 2 red) with slope-anchored pedestals
	var papi_origin := pa.lerp(pb, clampf(115.0 / length_m, 0.1, 0.25)) - right * (width_m * 0.5 + 8.5)
	var papi_box := BoxMesh.new()
	papi_box.size = Vector3(1.1, 0.45, 0.7)
	var papi_ped := BoxMesh.new()
	papi_ped.size = Vector3(0.45, 8.0, 0.45)
	var papi_stand := StandardMaterial3D.new()
	papi_stand.albedo_color = Color(0.22, 0.23, 0.24)
	for pi in 4:
		var ppos := papi_origin - right * (float(pi) * 3.0)
		var pmi := MeshInstance3D.new()
		pmi.mesh = papi_box
		pmi.position = ppos + Vector3(0.0, 0.35, 0.0)
		pmi.material_override = papi_stand
		pgrp.add_child(pmi)
		var ped := MeshInstance3D.new()
		ped.mesh = papi_ped
		ped.position = ppos + Vector3(0.0, -3.75, 0.0)
		ped.material_override = papi_stand
		pgrp.add_child(ped)
		if pi < 2:
			white_xfs.append(Transform3D(Basis.IDENTITY, ppos + Vector3(0.0, 0.38, 0.0) - fwd * 0.36))
		else:
			red_xfs.append(Transform3D(Basis.IDENTITY, ppos + Vector3(0.0, 0.38, 0.0) - fwd * 0.36))

	_add_mm_xfs(pgrp, "Stanchions", post_mesh, post_mat, post_xfs)
	_add_mm_xfs(pgrp, "ThrGreen", bulb_mesh, green_mat, green_xfs)
	_add_mm_xfs(pgrp, "EdgeWhite", bulb_mesh, white_mat, white_xfs)
	_add_mm_xfs(pgrp, "EndRed", bulb_mesh, red_mat, red_xfs)

	# Striped windsock mast (6 m tall) beside lower threshold
	var ws_pos := pa + right * (width_m * 0.5 + 11.0) + fwd * 30.0
	var mast_m := CylinderMesh.new()
	mast_m.top_radius = 0.06
	mast_m.bottom_radius = 0.11
	mast_m.height = 6.0
	var mast := MeshInstance3D.new()
	mast.mesh = mast_m
	mast.position = ws_pos + Vector3(0.0, 3.0, 0.0)
	mast.material_override = post_mat
	pgrp.add_child(mast)
	var sock_orange := StandardMaterial3D.new()
	sock_orange.albedo_color = Color(0.95, 0.32, 0.06)
	sock_orange.roughness = 0.85
	var sock_white := StandardMaterial3D.new()
	sock_white.albedo_color = Color(0.92, 0.92, 0.90)
	sock_white.roughness = 0.85
	for si in 5:
		var seg_m := CylinderMesh.new()
		seg_m.top_radius = lerpf(0.32, 0.16, float(si) / 5.0)
		seg_m.bottom_radius = lerpf(0.32, 0.16, float(si + 1) / 5.0)
		seg_m.height = 0.55
		var smi := MeshInstance3D.new()
		smi.mesh = seg_m
		smi.material_override = sock_orange if (si % 2 == 0) else sock_white
		smi.position = ws_pos + Vector3(0.0, 5.85, 0.0) + right * (0.45 + float(si) * 0.54)
		smi.rotation.z = deg_to_rad(-90.0)
		pgrp.add_child(smi)

	# Small mountain strip operations shack anchored deep into slope
	var sh_pos := pa + right * (width_m * 0.5 + 16.0) + fwd * 85.0
	var shack_wall := StandardMaterial3D.new()
	shack_wall.albedo_color = Color(0.76, 0.72, 0.65)
	shack_wall.roughness = 0.88
	var shack_roof := StandardMaterial3D.new()
	shack_roof.albedo_color = Color(0.34, 0.24, 0.20)
	shack_roof.roughness = 0.78
	var body_m := BoxMesh.new()
	body_m.size = Vector3(8.5, 9.0, 5.5) # sunk 5.8 m into slope -> zero floating overhang
	var body := MeshInstance3D.new()
	body.mesh = body_m
	body.position = sh_pos + Vector3(0.0, -1.3, 0.0)
	body.material_override = shack_wall
	pgrp.add_child(body)
	var roof_m := BoxMesh.new()
	roof_m.size = Vector3(9.4, 0.35, 6.4)
	var roof := MeshInstance3D.new()
	roof.mesh = roof_m
	roof.position = sh_pos + Vector3(0.0, 3.3, 0.0)
	roof.material_override = shack_roof
	pgrp.add_child(roof)


func _add_mm_xfs(parent: Node3D, node_name: String, mesh: Mesh, mat: Material, xfs: Array[Transform3D]) -> void:
	if xfs.is_empty():
		return
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = xfs.size()
	for i in xfs.size():
		mm.set_instance_transform(i, xfs[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.name = node_name
	mmi.multimesh = mm
	mmi.material_override = mat
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.visibility_range_end = 4200.0
	parent.add_child(mmi)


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
	_spawn_mm("AegisPines", pines, TreeMeshFactory.make_pine_lod_far(24.0, 32.0, tex_pine, sh_foliage, Color(0.60, 0.76, 0.56)), tex_pine, sh_foliage, Color(0.62, 0.78, 0.58))
	_spawn_mm("AegisBroadleaf", leafs, TreeMeshFactory.make_broadleaf_lod_far(24.0, 24.0, tex_broadleaf, sh_foliage, Color(0.70, 0.80, 0.54)), tex_broadleaf, sh_foliage, Color(0.74, 0.85, 0.58))


func _spawn_mm(node_name: String, rows: Array, mesh: ArrayMesh, _tex: Texture2D, _sh: Shader, _tint: Color) -> void:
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
	add_child(mmi)


func set_lighting_mode(idx: int) -> void:
	var w_sky := Color(0.48, 0.67, 0.86) if idx == 0 else (Color(0.42, 0.50, 0.66) if idx == 1 else Color(0.025, 0.045, 0.095))
	var w_deep := Color(0.014, 0.064, 0.138) if idx == 0 else (Color(0.010, 0.042, 0.095) if idx == 1 else Color(0.003, 0.008, 0.020))
	var w_nboost := 0.0 if idx == 0 else (0.025 if idx == 1 else 0.10)
	if ocean_mat != null:
		ocean_mat.set_shader_parameter("sky_reflect_tint", w_sky)
		ocean_mat.set_shader_parameter("deep_color", w_deep)
		ocean_mat.set_shader_parameter("night_rough_boost", w_nboost)
	var nf := 0.0 if idx == 0 else (0.38 if idx == 1 else 1.0)
	for cm in _city_mats:
		cm.set_shader_parameter("night_factor", nf)
	var lm := 1.6 if idx == 0 else (5.5 if idx == 1 else 24.0)
	for rm in _rwy_light_mats:
		rm.emission_energy_multiplier = lm
	for al in _apron_lights:
		al.visible = (idx != 0)
		al.light_energy = 12.0 if idx == 1 else 28.0


func _build_flat_runway_lights() -> void:
	var grp := Node3D.new()
	grp.name = "AegisFlatRunwayLights"
	add_child(grp)
	var green_mat := StandardMaterial3D.new()
	green_mat.albedo_color = Color(0.18, 0.96, 0.42)
	green_mat.emission_enabled = true
	green_mat.emission = Color(0.14, 0.98, 0.38)
	green_mat.emission_energy_multiplier = 2.0
	var white_mat := StandardMaterial3D.new()
	white_mat.albedo_color = Color(1.0, 0.96, 0.84)
	white_mat.emission_enabled = true
	white_mat.emission = Color(1.0, 0.94, 0.78)
	white_mat.emission_energy_multiplier = 2.0
	var red_mat := StandardMaterial3D.new()
	red_mat.albedo_color = Color(0.98, 0.16, 0.12)
	red_mat.emission_enabled = true
	red_mat.emission = Color(1.0, 0.14, 0.10)
	red_mat.emission_energy_multiplier = 2.0
	var amber_mat := StandardMaterial3D.new()
	amber_mat.albedo_color = Color(1.0, 0.78, 0.42)
	amber_mat.emission_enabled = true
	amber_mat.emission = Color(1.0, 0.74, 0.36)
	amber_mat.emission_energy_multiplier = 2.0
	_rwy_light_mats.append(green_mat)
	_rwy_light_mats.append(white_mat)
	_rwy_light_mats.append(red_mat)
	_rwy_light_mats.append(amber_mat)

	var g_xfs: Array[Transform3D] = []
	var w_xfs: Array[Transform3D] = []
	var r_xfs: Array[Transform3D] = []
	var a_xfs: Array[Transform3D] = []
	var pole_xfs: Array[Transform3D] = []

	for afr in meta.get("airfields", []):
		if not (afr is Dictionary):
			continue
		var nm := String(afr.get("name", ""))
		if nm.contains("Unlit") or nm.contains("Heliport") or nm.contains("Ice Shelf") or float(afr.get("grade_pct", 0.0)) >= 6.0:
			continue
		if not (nm.contains("Bay Intl") or nm.contains("Harbor City") or nm.contains("Prairie")):
			continue
		var cx := float(afr.get("x", 0.0))
		var cy := float(afr.get("y", 0.0)) + 1.25
		var cz := float(afr.get("z", 0.0))
		var l_m := float(afr.get("len_m", 1000.0))
		var w_m := float(afr.get("width_m", 30.0))
		var hdg := deg_to_rad(float(afr.get("hdg_deg", 0.0)))
		var fwd := Vector3(sin(hdg), 0.0, -cos(hdg))
		var right := Vector3(cos(hdg), 0.0, sin(hdg))
		var pa := Vector3(cx, cy, cz) - fwd * (l_m * 0.5)
		var pb := Vector3(cx, cy, cz) + fwd * (l_m * 0.5)
		var hw := w_m * 0.5 + 2.2
		for i in 10:
			var u: float = lerpf(-w_m * 0.46, w_m * 0.46, float(i) / 9.0)
			g_xfs.append(Transform3D(Basis.IDENTITY, pa + right * u))
			r_xfs.append(Transform3D(Basis.IDENTITY, pb + right * u))
		var n_edge := maxi(6, int(l_m / 65.0) + 1)
		for i in n_edge:
			var c: Vector3 = pa.lerp(pb, float(i) / float(n_edge - 1))
			for side: float in [-1.0, 1.0]:
				w_xfs.append(Transform3D(Basis.IDENTITY, c + right * (side * hw)))
		# Approach centerline lights extending 600 m off both thresholds on Bay Intl
		if nm.contains("Bay Intl"):
			for k in 10:
				var d := 60.0 * float(k + 1)
				a_xfs.append(Transform3D(Basis.IDENTITY, pa - fwd * d))
				a_xfs.append(Transform3D(Basis.IDENTITY, pb + fwd * d))

	# Warm floodlight masts illuminating Bay Intl central apron/terminal slab (x=15850, z=73500)
	for mz in [73150.0, 73500.0, 73850.0]:
		for mx in [15650.0, 16050.0]:
			pole_xfs.append(Transform3D(Basis.IDENTITY, Vector3(mx, 14.0, mz)))
			a_xfs.append(Transform3D(Basis.IDENTITY, Vector3(mx, 23.5, mz)))
		var ol := OmniLight3D.new()
		ol.position = Vector3(15850.0, 38.0, mz)
		ol.light_color = Color(1.0, 0.84, 0.62)
		ol.light_energy = 28.0
		ol.omni_range = 420.0
		ol.visible = false
		grp.add_child(ol)
		_apron_lights.append(ol)

	var bulb := SphereMesh.new()
	bulb.radius = 0.85
	bulb.height = 1.40
	bulb.radial_segments = 6
	bulb.rings = 3
	for pair in [["GreenThr", g_xfs, green_mat], ["WhiteEdge", w_xfs, white_mat], ["RedEnd", r_xfs, red_mat], ["AmberApp", a_xfs, amber_mat]]:
		var arr: Array[Transform3D] = pair[1]
		if arr.is_empty():
			continue
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = bulb
		mm.instance_count = arr.size()
		for i in arr.size():
			mm.set_instance_transform(i, arr[i])
		var mmi := MultiMeshInstance3D.new()
		mmi.name = String(pair[0])
		mmi.multimesh = mm
		mmi.material_override = pair[2]
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mmi.visibility_range_end = 18000.0
		grp.add_child(mmi)

	if not pole_xfs.is_empty():
		var pole_m := CylinderMesh.new()
		pole_m.top_radius = 0.25
		pole_m.bottom_radius = 0.35
		pole_m.height = 18.0
		var pm_mat := StandardMaterial3D.new()
		pm_mat.albedo_color = Color(0.28, 0.30, 0.32)
		pm_mat.metallic = 0.6
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = pole_m
		mm.instance_count = pole_xfs.size()
		for i in pole_xfs.size():
			mm.set_instance_transform(i, pole_xfs[i])
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "ApronMasts"
		mmi.multimesh = mm
		mmi.material_override = pm_mat
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		grp.add_child(mmi)


func _build_bay_intl_ground_overlay() -> void:
	var sh_bay := load("res://shaders/bay_intl_ground.gdshader") as Shader
	if sh_bay == null:
		return
	var wc := WorldCollider.new()
	wc.load_airport("intl_hub_v1")
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var step := 60.0
	var x0 := 13800.0; var x1 := 17940.0
	var z0 := 70960.0; var z1 := 76040.0
	var nx := int((x1 - x0) / step)
	var nz := int((z1 - z0) / step)
	var quads := 0
	var y_ov := 5.22 # Safely above plateau 5.00 m and safely under runways (5.65 m) & terminal apron (5.60 m)
	for iz in nz:
		var pz := z0 + float(iz) * step
		for ix in nx:
			var px := x0 + float(ix) * step
			if wc.sample_aegis_y(px, pz) < 4.92: continue
			if wc.sample_aegis_y(px + step, pz) < 4.92: continue
			if wc.sample_aegis_y(px + step, pz + step) < 4.92: continue
			if wc.sample_aegis_y(px, pz + step) < 4.92: continue
			var p00 := Vector3(px, y_ov, pz)
			var p10 := Vector3(px + step, y_ov, pz)
			var p11 := Vector3(px + step, y_ov, pz + step)
			var p01 := Vector3(px, y_ov, pz + step)
			st.set_normal(Vector3.UP); st.add_vertex(p00)
			st.set_normal(Vector3.UP); st.add_vertex(p10)
			st.set_normal(Vector3.UP); st.add_vertex(p11)
			st.set_normal(Vector3.UP); st.add_vertex(p00)
			st.set_normal(Vector3.UP); st.add_vertex(p11)
			st.set_normal(Vector3.UP); st.add_vertex(p01)
			quads += 1
	if quads == 0:
		return
	var mat := ShaderMaterial.new()
	mat.shader = sh_bay
	mat.set_shader_parameter("grass_alb", load("res://assets/pbr_cc0/grass_ground/grass_ground_diffuse_1k.png"))
	mat.set_shader_parameter("grass_nrm", load("res://assets/pbr_cc0/grass_ground/grass_ground_nor_gl_1k.png"))
	mat.set_shader_parameter("asphalt_alb", load("res://assets/pbr_cc0/aerial_asphalt_01/aerial_asphalt_01_diffuse_1k.png"))
	mat.set_shader_parameter("asphalt_nrm", load("res://assets/pbr_cc0/aerial_asphalt_01/aerial_asphalt_01_nor_gl_1k.png"))
	mat.set_shader_parameter("conc_alb", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png"))
	mat.set_shader_parameter("conc_nrm", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_nor_gl_1k.png"))
	mat.set_shader_parameter("night_factor", 0.0)
	_city_mats.append(mat)
	var mi := MeshInstance3D.new()
	mi.name = "BayIntlGroundOverlay"
	mi.mesh = st.commit()
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	print("AEGIS BayIntlGroundOverlay quads=%d" % quads)


func _build_riprap_seawalls() -> void:
	_ensure_airfield_pbr_mats()
	var grp := Node3D.new()
	grp.name = "AegisRiprapSeawalls"
	add_child(grp)

	var sh_rip := Shader.new()
	sh_rip.code = """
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
	vec2 ux = v_wp.zy * 0.16;
	vec2 uy = v_wp.xz * 0.16;
	vec2 uz = v_wp.xy * 0.16;
	vec3 c = texture(rock_alb, ux).rgb * w.x + texture(rock_alb, uy).rgb * w.y + texture(rock_alb, uz).rgb * w.z;
	float lum = dot(c, vec3(0.2126, 0.7152, 0.0722));
	float m = clamp(0.76 + (lum - 0.145) * 4.5, 0.28, 1.52);
	// Wet dark algae tide band along ocean waterline (-2.0..+2.2 m)
	float wet = 1.0 - smoothstep(0.4, 2.5, v_wp.y);
	vec3 dry_rock = vec3(0.30, 0.30, 0.28);
	vec3 wet_rock = vec3(0.08, 0.11, 0.09);
	ALBEDO = mix(dry_rock, wet_rock, wet) * m;
	vec2 n = (texture(rock_nrm, ux).xy * 2.0 - 1.0) * w.x
		+ (texture(rock_nrm, uy).xy * 2.0 - 1.0) * w.y
		+ (texture(rock_nrm, uz).xy * 2.0 - 1.0) * w.z;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(n.x * 1.65, n.y * 0.60, n.y * 1.15, 0.0)).xyz);
	ROUGHNESS = mix(0.92, 0.32, wet);
	SPECULAR = mix(0.18, 0.58, wet);
}
"""
	var rip_mat := ShaderMaterial.new()
	rip_mat.shader = sh_rip
	rip_mat.set_shader_parameter("rock_alb", load("res://assets/pbr_cc0/cliff_side/cliff_side_diffuse_1k.png"))
	rip_mat.set_shader_parameter("rock_nrm", load("res://assets/pbr_cc0/cliff_side/cliff_side_nor_gl_1k.png"))

	var sh_conc_wet := Shader.new()
	sh_conc_wet.code = """
shader_type spatial;
uniform sampler2D conc_alb : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D conc_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
varying vec3 v_wp;
varying vec3 v_wn;
void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}
void fragment() {
	vec3 wn = abs(normalize(v_wn));
	vec3 w = pow(wn, vec3(3.0)); w /= max(w.x + w.y + w.z, 0.0001);
	vec2 ux = v_wp.zy * 0.08;
	vec2 uy = v_wp.xz * 0.08;
	vec2 uz = v_wp.xy * 0.08;
	vec3 c = texture(conc_alb, ux).rgb * w.x + texture(conc_alb, uy).rgb * w.y + texture(conc_alb, uz).rgb * w.z;
	float wet = 1.0 - smoothstep(1.2, 3.8, v_wp.y);
	// Subtle vertical joint lines every 16 m along quay wall
	float joint = smoothstep(0.96, 0.995, abs(sin((v_wp.x + v_wp.z) * 0.19635)));
	vec3 base_c = mix(c * 1.18, c * 0.48, wet);
	ALBEDO = mix(base_c, base_c * 0.62, joint * 0.45);
	vec2 n = (texture(conc_nrm, ux).xy * 2.0 - 1.0) * w.x
		+ (texture(conc_nrm, uy).xy * 2.0 - 1.0) * w.y
		+ (texture(conc_nrm, uz).xy * 2.0 - 1.0) * w.z;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(n.x * 0.7, 0.0, n.y * 0.7, 0.0)).xyz);
	ROUGHNESS = mix(0.86, 0.42, wet);
}
"""
	var wall_mat := ShaderMaterial.new()
	wall_mat.shader = sh_conc_wet
	wall_mat.set_shader_parameter("conc_alb", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png"))
	wall_mat.set_shader_parameter("conc_nrm", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_nor_gl_1k.png"))

	var st_rip := SurfaceTool.new()
	st_rip.begin(Mesh.PRIMITIVE_TRIANGLES)
	var st_curb := SurfaceTool.new()
	st_curb.begin(Mesh.PRIMITIVE_TRIANGLES)
	var boulder_xfs: Array[Transform3D] = []
	var bollard_xfs: Array[Transform3D] = []
	var rng := RandomNumberGenerator.new()
	rng.seed = 42081

	var wc := WorldCollider.new()
	wc.load_airport("intl_hub_v1")

	# Exact marching-squares shoreline contour extraction (no hardcoded stale rectangles!)
	# [x0, x1, z0, z1, step_m, iso_y, top_y, curb_h, berm_out_m, seabed_out_m, north_only]
	var specs := [
		[13500.0, 18200.0, 70700.0, 76300.0, 60.0, 4.6, 5.05, 1.35, 18.0, 38.0, false], # Bay Intl
		[2200.0, 11800.0, 81600.0, 82600.0, 60.0, 4.3, 4.85, 1.05, 12.0, 28.0, true],   # Container Port north quay
		[17600.0, 18850.0, 91300.0, 92350.0, 24.0, 2.2, 2.65, 0.45, 11.0, 24.0, false], # Downtown Bay Heliport (low edge berm)
	]
	var seg_count := 0
	for sp in specs:
		seg_count += _emit_contour_seawall(wc, st_curb, st_rip, boulder_xfs, bollard_xfs, rng, sp)

	st_rip.generate_normals()
	var rip_mi := MeshInstance3D.new()
	rip_mi.name = "RiprapEmbankment"
	rip_mi.mesh = st_rip.commit()
	rip_mi.material_override = rip_mat
	rip_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	grp.add_child(rip_mi)

	st_curb.generate_normals()
	var curb_mi := MeshInstance3D.new()
	curb_mi.name = "SeawallCopingCurb"
	curb_mi.mesh = st_curb.commit()
	curb_mi.material_override = wall_mat
	curb_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	grp.add_child(curb_mi)

	# Instanced 3D angular granite armor boulders along the waterline riprap berm
	if not boulder_xfs.is_empty():
		var b_mesh := _make_armor_boulder_mesh(7731)
		var b_mm := MultiMesh.new()
		b_mm.transform_format = MultiMesh.TRANSFORM_3D
		b_mm.mesh = b_mesh
		b_mm.instance_count = boulder_xfs.size()
		for i in boulder_xfs.size():
			b_mm.set_instance_transform(i, boulder_xfs[i])
		var b_mmi := MultiMeshInstance3D.new()
		b_mmi.name = "RiprapArmorBoulders"
		b_mmi.multimesh = b_mm
		b_mmi.material_override = rip_mat
		b_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		grp.add_child(b_mmi)

	# Concrete quay edge bollards / safety fender posts for crisp 1:1 close-up scale
	if not bollard_xfs.is_empty():
		var p_mesh := CylinderMesh.new()
		p_mesh.top_radius = 0.55
		p_mesh.bottom_radius = 0.72
		p_mesh.height = 1.65
		p_mesh.radial_segments = 8
		var p_mm := MultiMesh.new()
		p_mm.transform_format = MultiMesh.TRANSFORM_3D
		p_mm.mesh = p_mesh
		p_mm.instance_count = bollard_xfs.size()
		for i in bollard_xfs.size():
			p_mm.set_instance_transform(i, bollard_xfs[i])
		var p_mmi := MultiMeshInstance3D.new()
		p_mmi.name = "SeawallBollards"
		p_mmi.multimesh = p_mm
		p_mmi.material_override = wall_mat
		p_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		grp.add_child(p_mmi)

	print("AEGIS seawalls emitted segs=%d boulders=%d bollards=%d" % [seg_count, boulder_xfs.size(), bollard_xfs.size()])


func _emit_contour_seawall(
	wc: WorldCollider,
	st_curb: SurfaceTool,
	st_rip: SurfaceTool,
	boulder_xfs: Array[Transform3D],
	bollard_xfs: Array[Transform3D],
	rng: RandomNumberGenerator,
	sp: Array
) -> int:
	var x0: float = sp[0]; var x1: float = sp[1]
	var z0: float = sp[2]; var z1: float = sp[3]
	var s: float = sp[4]; var iso: float = sp[5]
	var ty: float = sp[6]; var curb_h: float = sp[7]
	var berm_out: float = sp[8]; var sea_out: float = sp[9]
	var north_only: bool = sp[10]

	var nx := int((x1 - x0) / s)
	var nz := int((z1 - z0) / s)
	var segs := 0
	var accum_dist := 0.0
	for iz in nz:
		var cz := z0 + float(iz) * s
		for ix in nx:
			var cx := x0 + float(ix) * s
			var h00 := wc.sample_aegis_y(cx, cz)
			var h10 := wc.sample_aegis_y(cx + s, cz)
			var h11 := wc.sample_aegis_y(cx + s, cz + s)
			var h01 := wc.sample_aegis_y(cx, cz + s)
			var mask := 0
			if h00 >= iso: mask |= 1
			if h10 >= iso: mask |= 2
			if h11 >= iso: mask |= 4
			if h01 >= iso: mask |= 8
			if mask == 0 or mask == 15:
				continue
			# Edge crossings: 0=top(N), 1=right(E), 2=bottom(S), 3=left(W)
			var pts: Array[Vector2] = []
			if (h00 >= iso) != (h10 >= iso):
				var t := clampf((iso - h00) / (h10 - h00), 0.0, 1.0)
				pts.append(Vector2(cx + t * s, cz))
			if (h10 >= iso) != (h11 >= iso):
				var t := clampf((iso - h10) / (h11 - h10), 0.0, 1.0)
				pts.append(Vector2(cx + s, cz + t * s))
			if (h11 >= iso) != (h01 >= iso):
				var t := clampf((iso - h11) / (h01 - h11), 0.0, 1.0)
				pts.append(Vector2(cx + (1.0 - t) * s, cz + s))
			if (h01 >= iso) != (h00 >= iso):
				var t := clampf((iso - h01) / (h00 - h01), 0.0, 1.0)
				pts.append(Vector2(cx, cz + (1.0 - t) * s))
			if pts.size() < 2:
				continue
			var pairs := [[pts[0], pts[1]]]
			if pts.size() >= 4:
				pairs.append([pts[2], pts[3]])
			for pair in pairs:
				var a2: Vector2 = pair[0]; var b2: Vector2 = pair[1]
				var seg_len := a2.distance_to(b2)
				if seg_len < 1.5:
					continue
				var tang := (b2 - a2) / seg_len
				var out2 := Vector2(-tang.y, tang.x)
				var mid2 := (a2 + b2) * 0.5
				if wc.sample_aegis_y(mid2.x + out2.x * 12.0, mid2.y + out2.y * 12.0) > wc.sample_aegis_y(mid2.x - out2.x * 12.0, mid2.y - out2.y * 12.0):
					out2 = -out2
				if north_only and out2.y > -0.25:
					continue
				# Keep Downtown Bay Heliport west causeway/pier throat open
				if mid2.x > 17750.0 and mid2.x < 18020.0 and mid2.y > 91760.0 and mid2.y < 91920.0:
					continue
				var out_d := Vector3(out2.x, 0.0, out2.y)
				# Slight longitudinal overlap (+1.5 m) so adjacent grid cells weld with zero hairline crack
				var p0 := Vector3(a2.x - tang.x * 1.5, ty, a2.y - tang.y * 1.5)
				var p1 := Vector3(b2.x + tang.x * 1.5, ty, b2.y + tang.y * 1.5)
				# 1. Wide concrete coping cap sitting inland 6.5 m -> seaward 1.8 m (+curb_h lip)
				var c_in0 := p0 - out_d * 6.5 + Vector3(0.0, curb_h, 0.0)
				var c_in1 := p1 - out_d * 6.5 + Vector3(0.0, curb_h, 0.0)
				var c_out0 := p0 + out_d * 1.8 + Vector3(0.0, curb_h, 0.0)
				var c_out1 := p1 + out_d * 1.8 + Vector3(0.0, curb_h, 0.0)
				_add_outward_quad(st_curb, c_in0, c_in1, c_out1, c_out0, Vector3.UP)
				# Back step down to plateau so curb isn't open-backed from inland angle
				var bk0 := p0 - out_d * 6.5 - Vector3(0.0, 0.5, 0.0)
				var bk1 := p1 - out_d * 6.5 - Vector3(0.0, 0.5, 0.0)
				_add_outward_quad(st_curb, bk0, bk1, c_in1, c_in0, -out_d)
				# Vertical upper concrete seawall face down to +2.8 m
				var w_mid0 := p0 + out_d * 2.1; w_mid0.y = 2.8
				var w_mid1 := p1 + out_d * 2.1; w_mid1.y = 2.8
				_add_outward_quad(st_curb, c_out0, c_out1, w_mid1, w_mid0, out_d)
				# 2. Broad sloped granite riprap berm above waterline (+3.1 m -> +0.2 m)
				var b_toe0 := p0 + out_d * berm_out; b_toe0.y = 0.25
				var b_toe1 := p1 + out_d * berm_out; b_toe1.y = 0.25
				var rip_top0 := p0 + out_d * 1.8; rip_top0.y = 3.1
				var rip_top1 := p1 + out_d * 1.8; rip_top1.y = 3.1
				_add_outward_quad(st_rip, rip_top0, rip_top1, b_toe1, b_toe0, (out_d + Vector3(0.0, 2.5, 0.0)).normalized())
				# 3. Steep submerged armor toe down to -14.0 m seabed
				var s_bot0 := p0 + out_d * sea_out; s_bot0.y = -14.0
				var s_bot1 := p1 + out_d * sea_out; s_bot1.y = -14.0
				_add_outward_quad(st_rip, b_toe0, b_toe1, s_bot1, s_bot0, (out_d + Vector3(0.0, 0.7, 0.0)).normalized())
				# 4. Seeded 3D armor boulders along the riprap slope
				var nb := maxi(1, int(seg_len / 14.0))
				for bi in nb:
					var u := (float(bi) + rng.randf_range(0.15, 0.85)) / float(nb)
					var bp := p0.lerp(p1, u)
					var dist_out := rng.randf_range(3.5, berm_out - 1.5)
					var by := lerpf(2.55, 0.15, (dist_out - 2.0) / maxf(berm_out - 2.0, 1.0))
					var sx := rng.randf_range(2.6, 5.2)
					var sy := rng.randf_range(1.7, 3.2)
					var sz := rng.randf_range(2.6, 5.2)
					var basis := Basis.from_euler(Vector3(rng.randf_range(-0.35, 0.35), rng.randf() * TAU, rng.randf_range(-0.35, 0.35))).scaled(Vector3(sx, sy, sz))
					boulder_xfs.append(Transform3D(basis, bp + out_d * dist_out + Vector3(0.0, by - bp.y - 0.12 * sy, 0.0)))
				# 5. Concrete quay bollards every ~75 m
				accum_dist += seg_len
				if accum_dist >= 75.0:
					accum_dist = 0.0
					var bpos := (p0 + p1) * 0.5 - out_d * 0.8
					bpos.y = ty + curb_h + 0.78
					bollard_xfs.append(Transform3D(Basis.IDENTITY, bpos))
				segs += 1
	return segs


func _make_armor_boulder_mesh(seed_val: int) -> ArrayMesh:
	var rng := RandomNumberGenerator.new()
	rng.seed = seed_val
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var lat := 4
	var lon := 7
	var rings: Array = []
	for i in range(lat + 1):
		var v := float(i) / float(lat)
		var phi := v * PI
		var row: Array[Vector3] = []
		for j in lon:
			var theta := float(j) / float(lon) * TAU
			var d := Vector3(sin(phi) * cos(theta), cos(phi) * 0.72, sin(phi) * sin(theta))
			var jag := 1.0 if (i == 0 or i == lat) else rng.randf_range(0.62, 1.38)
			row.append(d * jag)
		rings.append(row)
	for i in lat:
		for j in lon:
			var jn := (j + 1) % lon
			var a: Vector3 = rings[i][j]
			var b: Vector3 = rings[i][jn]
			var c: Vector3 = rings[i + 1][jn]
			var d: Vector3 = rings[i + 1][j]
			var out_n := ((a + b + c + d) * 0.25).normalized()
			if i == 0:
				_add_outward_tri(st, a, c, d, out_n)
			elif i == lat - 1:
				_add_outward_tri(st, a, b, d, out_n)
			else:
				_add_outward_quad(st, a, b, c, d, out_n)
	st.generate_normals()
	return st.commit()


func _add_outward_tri(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, desired_n: Vector3) -> void:
	var n := (c - a).cross(b - a)
	if n.dot(desired_n) < 0.0:
		st.add_vertex(a); st.add_vertex(c); st.add_vertex(b)
	else:
		st.add_vertex(a); st.add_vertex(b); st.add_vertex(c)


func _add_outward_quad(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3, d: Vector3, desired_n: Vector3) -> void:
	# Enforce outward Godot CW front-face winding against desired_n
	var n := (c - a).cross(b - a)
	if n.dot(desired_n) < 0.0:
		st.add_vertex(a); st.add_vertex(d); st.add_vertex(c)
		st.add_vertex(a); st.add_vertex(c); st.add_vertex(b)
	else:
		st.add_vertex(a); st.add_vertex(b); st.add_vertex(c)
		st.add_vertex(a); st.add_vertex(c); st.add_vertex(d)
