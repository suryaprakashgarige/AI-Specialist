extends Node3D
class_name IronhornRegion

# Runtime loader for the attached 100 x 100 km Ironhorn Reach world west of Intl Hub v1.
# Coordinate system: +X East [-112800..-12800 m], +Y Up (VEX=1.0, sea=0.0 m), Z [-50000..50000 m].

const ASSET_DIR := "res://assets/ironhorn"
const ORIGIN_X := -112800.0
const ORIGIN_Z := -50000.0
const CENTER_X := -62800.0
const CENTER_Z := 0.0
const WORLD_SIZE := 100000.0

var meta: Dictionary = {}
var ocean_mat: ShaderMaterial = null
var _rwy_asphalt_mat: ShaderMaterial = null
var _rwy_conc_mat: StandardMaterial3D = null
var _city_mats: Array[ShaderMaterial] = []
var _crater_light: OmniLight3D = null
var _loaded := false


func build(
	tex_pine: Texture2D,
	tex_broadleaf: Texture2D,
	tex_ocean_nrm: Texture2D,
	sh_foliage: Shader
) -> bool:
	var meta_path := ASSET_DIR.path_join("ironhorn_meta.json")
	if not FileAccess.file_exists(meta_path):
		push_warning("IronhornRegion missing %s" % meta_path)
		return false
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(meta_path))
	if not (parsed is Dictionary):
		return false
	meta = parsed

	var alb_tex := load(ASSET_DIR.path_join("ironhorn_albedo.png")) as Texture2D
	var nrm_tex := load(ASSET_DIR.path_join("ironhorn_normal.png")) as Texture2D
	var msk_tex := load(ASSET_DIR.path_join("ironhorn_masks.png")) as Texture2D
	var sh_terr := load("res://shaders/ironhorn_terrain.gdshader") as Shader
	var sh_sea := load("res://shaders/frostspine_ocean.gdshader") as Shader

	# 1. Tiled 1:1 terrain mesh (8x8 = 64 tiles, seamless global normals, frustum-culled)
	var terr_path := ASSET_DIR.path_join("ironhorn_terrain_lod0.glb")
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
			tinst.name = "IronhornTerrain"
			tinst.position = Vector3(CENTER_X, 0.0, CENTER_Z)
			_apply_terrain_mat(tinst, tmat)
			_despike_north_edge(tinst, Transform3D(Basis.IDENTITY, Vector3(CENTER_X, 0.0, CENTER_Z)))
			add_child(tinst)

	# 2. Landmarks: 11 airfields (incl. CVN-09), Megacity, Harbor Bridge, 2 Viaducts, Dam, Lighthouse, Rigs/Turbines
	var land_path := ASSET_DIR.path_join("ironhorn_landmarks.glb")
	if ResourceLoader.exists(land_path):
		var land_scene := load(land_path) as PackedScene
		if land_scene != null:
			var linst := land_scene.instantiate()
			linst.name = "IronhornLandmarks"
			linst.position = Vector3(CENTER_X, 0.0, CENTER_Z)
			_strip_sidewinder_viaduct(linst, Transform3D.IDENTITY)
			_apply_landmark_fixups(linst)
			_build_korshaven_wharves(linst, Transform3D.IDENTITY)
			add_child(linst)

	# 3. Flush sea plane + non-overlapping outer horizon aprons (connects flush to Hub & Frostspine!)
	if sh_sea != null:
		ocean_mat = ShaderMaterial.new()
		ocean_mat.shader = sh_sea
		ocean_mat.set_shader_parameter("masks_map", msk_tex)
		ocean_mat.set_shader_parameter("wave_normal_map", tex_ocean_nrm)
		ocean_mat.set_shader_parameter("origin_xz", Vector2(ORIGIN_X, ORIGIN_Z))
		ocean_mat.set_shader_parameter("world_size_m", WORLD_SIZE)
		var sea_mesh := PlaneMesh.new()
		sea_mesh.size = Vector2(WORLD_SIZE, WORLD_SIZE)
		sea_mesh.subdivide_width = 1
		sea_mesh.subdivide_depth = 1
		var sea := MeshInstance3D.new()
		sea.name = "IronhornSea"
		sea.mesh = sea_mesh
		sea.position = Vector3(CENTER_X, 0.0, CENTER_Z)
		sea.material_override = ocean_mat
		sea.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(sea)

		# Non-overlapping aprons (z < -50000 is Valencroft, x >= -12800 & z >= 50000 is Aegis!)
		# HubSea fills the 25.6 x 25.6 km box beneath Intl Hub v1 so its tapered shoreline meets real ocean (zero green square hole!).
		var apron_specs := [
			["IronhornOceanWest", Vector3(-162800.0, -0.05, 45000.0), Vector2(100000.0, 190000.0)],
			["IronhornOceanSouth", Vector3(-62800.0, -0.05, 125000.0), Vector2(100000.0, 150000.0)],
			["HubNorthGap", Vector3(0.0, -0.05, -31400.0), Vector2(25600.0, 37200.0)],
			["HubSouthGap", Vector3(0.0, -0.05, 31400.0), Vector2(25600.0, 37200.0)],
			["HubSea", Vector3(0.0, -0.35, 0.0), Vector2(25600.0, 25600.0)],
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

	# 4. Ironhorn Caldera volcano ash plume + crater glow
	var vc: Array = meta.get("volcano_crater", [-32800.0, 1770.0, -37000.0])
	_build_volcano_plume(Vector3(float(vc[0]), float(vc[1]), float(vc[2])))

	# 4B. Translucent animated Kelvin V-wake replacing flat opaque FoamWake rectangle behind CVN-09
	_build_cvn_wake()

	# 5. Instanced conifer pines + SE karst broadleaf trees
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


# Smooth needle-pyramid spikes along the northern Ironhorn coast (wz < -41.5 km, zero airfields nearby).
# Uses full accumulated Transform3D because ironhorn_terrain_lod0.glb stores vertices in km scaled 1000x.
func _despike_north_edge(node: Node, parent_xf: Transform3D) -> void:
	var xf := parent_xf * ((node as Node3D).transform if node is Node3D else Transform3D.IDENTITY)
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh is ArrayMesh:
			var arr_mesh := mi.mesh as ArrayMesh
			var bb := arr_mesh.get_aabb()
			var min_wz := (xf * bb.position).z
			var max_wz := (xf * (bb.position + bb.size)).z
			if minf(min_wz, max_wz) < -41500.0 and arr_mesh.get_surface_count() > 0:
				var arrays := arr_mesh.surface_get_arrays(0)
				var vs: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
				var idxs: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
				if vs.size() > 0 and idxs.size() > 0:
					var adj_sum := PackedFloat32Array()
					var adj_cnt := PackedInt32Array()
					adj_sum.resize(vs.size())
					adj_cnt.resize(vs.size())
					var changed := false
					var inv_xf := xf.affine_inverse()
					for _pass in 6:
						adj_sum.fill(0.0)
						adj_cnt.fill(0)
						for ti in range(0, idxs.size(), 3):
							var i0 := idxs[ti]
							var i1 := idxs[ti + 1]
							var i2 := idxs[ti + 2]
							var y0 := vs[i0].y
							var y1 := vs[i1].y
							var y2 := vs[i2].y
							adj_sum[i0] += y1 + y2; adj_cnt[i0] += 2
							adj_sum[i1] += y0 + y2; adj_cnt[i1] += 2
							adj_sum[i2] += y0 + y1; adj_cnt[i2] += 2
						for vi in vs.size():
							var w := xf * vs[vi]
							if w.z < -41500.0 and adj_cnt[vi] > 0:
								var avg := adj_sum[vi] / float(adj_cnt[vi])
								var v := vs[vi]
								var avg_wy := (xf * Vector3(v.x, avg, v.z)).y
								var k := clampf((-41500.0 - w.z) / 5000.0, 0.0, 1.0)
								# Collapse razor needle spires AND choppy coastal cliff spikes into natural low headlands
								if (w.y > 40.0 and w.y - avg_wy > 22.0) or (w.z < -44800.0 and w.y > 80.0):
									var target_y := avg if not (w.z < -44800.0 and w.y > 80.0) else minf(avg, (inv_xf * Vector3(w.x, 45.0, w.z)).y)
									v.y = lerpf(v.y, target_y, 0.65 + 0.30 * k)
									vs[vi] = v
									changed = true
					if changed:
						arrays[Mesh.ARRAY_VERTEX] = vs
						var nm := ArrayMesh.new()
						nm.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
						var st := SurfaceTool.new()
						st.create_from(nm, 0)
						st.generate_normals()
						mi.mesh = st.commit()
	for ch in node.get_children():
		_despike_north_edge(ch, xf)


func _apply_landmark_fixups(node: Node) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		var nm := String(mi.name)
		if nm.begins_with("Airfields_"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			# Hide the opaque flat white placeholder wake box (FoamWake) — replaced by cvn_wake.gdshader
			if mi.mesh != null:
				var hidden := StandardMaterial3D.new()
				hidden.albedo_color = Color(0.0, 0.0, 0.0, 0.0)
				hidden.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
				hidden.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
				hidden.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
				for si in mi.mesh.get_surface_count():
					var mat := mi.get_active_material(si)
					if mat != null and String(mat.resource_name) == "FoamWake":
						mi.set_surface_override_material(si, hidden)
			_apply_airfield_pbr(mi)
		elif nm == "Korshaven_Megacity" and mi.mesh != null:
			_apply_city_facades(mi)
		elif nm == "Landmarks_All" and mi.mesh != null:
			_apply_dam_pbr(mi)
	for ch in node.get_children():
		_apply_landmark_fixups(ch)


func _apply_dam_pbr(mi: MeshInstance3D) -> void:
	_ensure_airfield_pbr_mats()
	var wet_m := _rwy_conc_mat.duplicate() as StandardMaterial3D
	wet_m.albedo_color = Color(0.42, 0.46, 0.42)
	wet_m.roughness = 0.36
	for si in mi.mesh.get_surface_count():
		var m := mi.get_active_material(si)
		if m == null:
			continue
		var rn := String(m.resource_name)
		if rn == "Concrete" and _rwy_conc_mat != null:
			mi.set_surface_override_material(si, _rwy_conc_mat)
		elif rn == "WetConcrete":
			mi.set_surface_override_material(si, wet_m)


# Remove misplaced floating concrete viaduct arch near Sidewinder Forward (D10: zero canyon/road underneath)
func _strip_sidewinder_viaduct(node: Node, parent_xf: Transform3D) -> void:
	var xf := parent_xf * ((node as Node3D).transform if node is Node3D else Transform3D.IDENTITY)
	if node is MeshInstance3D and String(node.name) == "Landmarks_All":
		var mi := node as MeshInstance3D
		if mi.mesh is ArrayMesh:
			var src := mi.mesh as ArrayMesh
			var c_idx := -1
			for si in src.get_surface_count():
				var m := mi.get_active_material(si)
				if m != null and String(m.resource_name) == "Concrete":
					c_idx = si
					break
			if c_idx >= 0:
				var arrays := src.surface_get_arrays(c_idx)
				var vs: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
				var idxs: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
				var keep := PackedInt32Array()
				for ti in range(0, idxs.size(), 3):
					var w := xf * vs[idxs[ti]]
					if w.x > -73200.0 and w.x < -71000.0 and w.z > 2500.0 and w.z < 4000.0:
						continue
					keep.append(idxs[ti]); keep.append(idxs[ti + 1]); keep.append(idxs[ti + 2])
				if keep.size() < idxs.size() and keep.size() > 0:
					var out := ArrayMesh.new()
					for si in src.get_surface_count():
						var sa := src.surface_get_arrays(si)
						if si == c_idx:
							sa[Mesh.ARRAY_INDEX] = keep
						out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, sa)
						out.surface_set_material(si, src.surface_get_material(si))
					mi.mesh = out
	for ch in node.get_children():
		_strip_sidewinder_viaduct(ch, xf)


# Ground Korshaven's 6 offshore orange gantry cranes + barges on solid concrete pier wharves (fixes X14/D14!)
func _build_korshaven_wharves(node: Node, parent_xf: Transform3D) -> void:
	var xf := parent_xf * ((node as Node3D).transform if node is Node3D else Transform3D.IDENTITY)
	if node is MeshInstance3D and String(node.name) == "Korshaven_Megacity":
		var mi := node as MeshInstance3D
		if mi.mesh is ArrayMesh:
			var am := mi.mesh as ArrayMesh
			var crane_idx := -1
			for si in am.get_surface_count():
				var m := mi.get_active_material(si)
				if m != null and String(m.resource_name) == "CraneOrange":
					crane_idx = si
					break
			if crane_idx >= 0:
				var vs: PackedVector3Array = am.surface_get_arrays(crane_idx)[Mesh.ARRAY_VERTEX]
				var centers: Array[Vector2] = []
				for v in vs:
					var w := xf * v
					var pt := Vector2(w.x, w.z)
					var merged := false
					for ci in centers.size():
						if centers[ci].distance_to(pt) < 160.0:
							centers[ci] = centers[ci].lerp(pt, 0.25)
							merged = true
							break
					if not merged:
						centers.append(pt)
				if not centers.is_empty():
					_ensure_airfield_pbr_mats()
					var root := Node3D.new()
					root.name = "KorshavenWharves"
					add_child(root)
					var bm := BoxMesh.new()
					bm.size = Vector3(135.0, 10.0, 105.0)
					var mmi := MultiMeshInstance3D.new()
					mmi.name = "KorshavenPierPads"
					var mm := MultiMesh.new()
					mm.transform_format = MultiMesh.TRANSFORM_3D
					mm.mesh = bm
					mm.instance_count = centers.size()
					for i in centers.size():
						mm.set_instance_transform(i, Transform3D(Basis.IDENTITY, Vector3(centers[i].x, -2.2, centers[i].y)))
					mmi.multimesh = mm
					if _rwy_conc_mat != null:
						mmi.material_override = _rwy_conc_mat
					mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
					root.add_child(mmi)
					var p_left := centers[0]
					var p_right := centers[0]
					for c in centers:
						if c.x < p_left.x: p_left = c
						if c.x > p_right.x: p_right = c
					var span_len := p_left.distance_to(p_right) + 220.0
					var deck := BoxMesh.new()
					deck.size = Vector3(span_len, 9.0, 220.0)
					var deck_mi := MeshInstance3D.new()
					deck_mi.name = "KorshavenQuayDeck"
					deck_mi.mesh = deck
					var mid_xz := (p_left + p_right) * 0.5
					var dir := (p_right - p_left).normalized()
					# Perpendicular pointing inland (toward city center x=-34300, z=-4000)
					var perp := Vector2(-dir.y, dir.x)
					if perp.dot(Vector2(-34300.0 - mid_xz.x, -4000.0 - mid_xz.y)) < 0.0:
						perp = -perp
					deck_mi.position = Vector3(mid_xz.x + perp.x * 75.0, -3.4, mid_xz.y + perp.y * 75.0)
					deck_mi.rotation.y = -atan2(p_right.y - p_left.y, maxf(p_right.x - p_left.x, 1.0))
					if _rwy_conc_mat != null:
						deck_mi.material_override = _rwy_conc_mat
					deck_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
					root.add_child(deck_mi)
	for ch in node.get_children():
		_build_korshaven_wharves(ch, xf)


func _apply_city_facades(mi: MeshInstance3D) -> void:
	var sh_city := load("res://shaders/skyscraper_facade.gdshader") as Shader
	if sh_city == null:
		return
	var hidden := StandardMaterial3D.new()
	hidden.albedo_color = Color(0.0, 0.0, 0.0, 0.0)
	hidden.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	hidden.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
	hidden.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var conc_m := ShaderMaterial.new()
	conc_m.shader = sh_city
	conc_m.set_shader_parameter("facade_tint", Color(0.50, 0.51, 0.53))
	conc_m.set_shader_parameter("glass_tint", Color(0.11, 0.17, 0.25))
	conc_m.set_shader_parameter("glass_ratio", 0.48)
	var glass_m := ShaderMaterial.new()
	glass_m.shader = sh_city
	glass_m.set_shader_parameter("facade_tint", Color(0.24, 0.29, 0.36))
	glass_m.set_shader_parameter("glass_tint", Color(0.12, 0.23, 0.35))
	glass_m.set_shader_parameter("glass_ratio", 0.80)
	_city_mats.append(conc_m)
	_city_mats.append(glass_m)
	for si in mi.mesh.get_surface_count():
		var m := mi.get_active_material(si)
		if m == null:
			continue
		var rn := String(m.resource_name)
		if rn == "WindowGlow":
			mi.set_surface_override_material(si, hidden)
		elif rn == "GlassTower":
			mi.set_surface_override_material(si, glass_m)
		elif rn == "CityConc":
			mi.set_surface_override_material(si, conc_m)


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
		if rn == "asphalt" and _rwy_asphalt_mat != null:
			mi.set_surface_override_material(si, _rwy_asphalt_mat)
		elif rn == "concrete" and _rwy_conc_mat != null:
			mi.set_surface_override_material(si, _rwy_conc_mat)


func _build_cvn_wake() -> void:
	var sh_wake := load("res://shaders/cvn_wake.gdshader") as Shader
	if sh_wake == null:
		return
	var cx := -100800.0
	var cz := 2000.0
	var hdg_deg := 70.0
	for afr in meta.get("airfields", []):
		if afr is Dictionary and String((afr as Dictionary).get("name", "")).contains("Carrier"):
			cx = float(afr.get("x", cx))
			cz = float(afr.get("z", cz))
			hdg_deg = float(afr.get("hdg_deg", hdg_deg))
			break
	var hdg := deg_to_rad(hdg_deg)
	var fwd := Vector3(sin(hdg), 0.0, -cos(hdg))
	var right := Vector3(cos(hdg), 0.0, sin(hdg))
	var wake_len := 880.0
	var wake_hw_stern := 48.0
	var wake_hw_tail := 215.0
	var p_stern := Vector3(cx, 0.35, cz) - fwd * 145.0
	var p_tail := p_stern - fwd * wake_len

	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var segs := 12
	for i in segs:
		var t0 := float(i) / float(segs)
		var t1 := float(i + 1) / float(segs)
		var c0 := p_stern.lerp(p_tail, t0)
		var c1 := p_stern.lerp(p_tail, t1)
		var hw0 := lerpf(wake_hw_stern, wake_hw_tail, t0)
		var hw1 := lerpf(wake_hw_stern, wake_hw_tail, t1)
		var a0 := c0 - right * hw0
		var b0 := c0 + right * hw0
		var a1 := c1 - right * hw1
		var b1 := c1 + right * hw1
		st.set_normal(Vector3.UP)
		st.set_uv(Vector2(0.0, t0)); st.add_vertex(a0)
		st.set_uv(Vector2(0.0, t1)); st.add_vertex(a1)
		st.set_uv(Vector2(1.0, t1)); st.add_vertex(b1)
		st.set_uv(Vector2(0.0, t0)); st.add_vertex(a0)
		st.set_uv(Vector2(1.0, t1)); st.add_vertex(b1)
		st.set_uv(Vector2(1.0, t0)); st.add_vertex(b0)

	var mi := MeshInstance3D.new()
	mi.name = "CVN09_KelvinWake"
	mi.mesh = st.commit()
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	var wm := ShaderMaterial.new()
	wm.shader = sh_wake
	mi.material_override = wm
	add_child(mi)


func _build_volcano_plume(crater_pos: Vector3) -> void:
	var root := Node3D.new()
	root.name = "IronhornVolcanoPlume"
	add_child(root)

	_crater_light = OmniLight3D.new()
	_crater_light.position = crater_pos + Vector3(0.0, 120.0, 0.0)
	_crater_light.light_color = Color(1.0, 0.34, 0.08)
	_crater_light.light_energy = 18.0
	_crater_light.omni_range = 2800.0
	root.add_child(_crater_light)

	var sh_smoke := load("res://shaders/volumetric_smoke.gdshader") as Shader
	for i in 10:
		var k := float(i) / 9.0
		var sz := 920.0 + k * 2800.0
		var qm := QuadMesh.new()
		qm.size = Vector2(sz, sz)
		var mi := MeshInstance3D.new()
		mi.name = "IH_AshPuff_%d" % i
		mi.mesh = qm
		mi.position = crater_pos + Vector3(k * k * 5400.0, 420.0 + k * 3400.0, -k * 2600.0 + sin(float(i) * 1.9) * k * 480.0)
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if sh_smoke != null:
			var sm := ShaderMaterial.new()
			sm.shader = sh_smoke
			sm.set_shader_parameter("smoke_color", Color(0.42, 0.39, 0.37).lerp(Color(0.68, 0.65, 0.63), k))
			sm.set_shader_parameter("base_alpha", 0.65 - 0.32 * k)
			mi.material_override = sm
		else:
			var bm := StandardMaterial3D.new()
			bm.albedo_color = Color(0.56, 0.52, 0.49, 0.40 - 0.25 * k)
			bm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			bm.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
			bm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
			mi.material_override = bm
		root.add_child(mi)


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
	var tpath := ASSET_DIR.path_join("ironhorn_trees.json")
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
	_spawn_tree_mm("IronhornPines", pines, _make_tree_card_mesh(28.0, 42.0), tex_pine, sh_foliage, Color(0.74, 0.86, 0.70))
	_spawn_tree_mm("IronhornBroadleaf", leafs, _make_tree_card_mesh(34.0, 32.0), tex_broadleaf, sh_foliage, Color(0.80, 0.88, 0.66))


func _spawn_tree_mm(node_name: String, rows: Array, mesh: ArrayMesh, tex: Texture2D, sh: Shader, tint: Color) -> void:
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
	mmi.visibility_range_end = 26000.0
	var mat := ShaderMaterial.new()
	mat.shader = sh
	mat.set_shader_parameter("foliage_tex", tex)
	mat.set_shader_parameter("tint_color", tint)
	mat.set_shader_parameter("normal_lift", 0.55)
	mmi.material_override = mat
	add_child(mmi)


func set_lighting_mode(idx: int) -> void:
	var w_sky := Color(0.50, 0.69, 0.88) if idx == 0 else (Color(0.42, 0.50, 0.66) if idx == 1 else Color(0.025, 0.045, 0.095))
	var w_deep := Color(0.018, 0.082, 0.150) if idx == 0 else (Color(0.010, 0.042, 0.095) if idx == 1 else Color(0.003, 0.008, 0.020))
	var w_nboost := 0.0 if idx == 0 else (0.025 if idx == 1 else 0.10)
	if ocean_mat != null:
		ocean_mat.set_shader_parameter("sky_reflect_tint", w_sky)
		ocean_mat.set_shader_parameter("deep_color", w_deep)
		ocean_mat.set_shader_parameter("night_rough_boost", w_nboost)
	if is_instance_valid(_crater_light):
		_crater_light.light_energy = 16.0 if idx == 0 else (30.0 if idx == 1 else 64.0)
	var nf := 0.0 if idx == 0 else (0.38 if idx == 1 else 1.0)
	for cm in _city_mats:
		cm.set_shader_parameter("night_factor", nf)
