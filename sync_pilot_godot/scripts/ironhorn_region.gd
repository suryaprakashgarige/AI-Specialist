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
var _crater_base_energy := 18.0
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
		var vc_u: Array = meta.get("volcano_crater", [-32800.0, 1770.0, -37000.0])
		tmat.set_shader_parameter("volcano_crater_xz", Vector2(float(vc_u[0]), float(vc_u[2])))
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
		sea_mesh.subdivide_width = 96
		sea_mesh.subdivide_depth = 96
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

	# 4C. Reinforced concrete pier caissons + shore abutment ramps grounding Korshaven Harbor Bridge (IC_06)
	_build_harbor_bridge_foundations()

	# 4D. Animated cascading spillway waterfall, plunge-pool whitewater foam & rising mist on Ironhorn Arch Dam (IC_01)
	_build_arch_dam_spillway_fx()

	# 5. Instanced conifer pines + SE karst broadleaf trees
	_build_forests(tex_pine, tex_broadleaf, sh_foliage)

	# 5B. Urban street-grid pad, concrete podiums, rooftop penthouses & low-rise infill blocks around Korshaven
	var linst_city := get_node_or_null("IronhornLandmarks")
	if linst_city != null:
		var wc_u := WorldCollider.new()
		wc_u.load_airport("intl_hub_v1")
		var ex_u: Array = []
		for afr in meta.get("airfields", []):
			if afr is Dictionary:
				ex_u.append(Vector3(float(afr.get("x", 0.0)), float(afr.get("z", 0.0)), maxf(float(afr.get("len_m", 1000.0)) * 0.65, 950.0)))
		var sh_c := load("res://shaders/skyscraper_facade.gdshader") as Shader
		var umats := CityUrbanBuilder.find_and_build(self, linst_city, Transform3D.IDENTITY, "Korshaven_Megacity", Callable(wc_u, "sample_ironhorn_y"), [0, 1], 24, sh_c, ex_u)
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
	var sh_conc := load("res://shaders/weathered_concrete.gdshader") as Shader
	var dam_m: Material = _rwy_conc_mat
	var spill_m: Material = _rwy_conc_mat
	if sh_conc != null:
		var dm := ShaderMaterial.new()
		dm.shader = sh_conc
		dm.set_shader_parameter("conc_alb", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png"))
		dm.set_shader_parameter("conc_nrm", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_nor_gl_1k.png"))
		dm.set_shader_parameter("base_tint", Color(0.51, 0.50, 0.48))
		dm.set_shader_parameter("uv_scale", 0.015)
		dm.set_shader_parameter("wet_bottom_y", 500.0)
		dm.set_shader_parameter("wet_top_y", 516.0)
		dm.set_shader_parameter("wet_strength", 0.85)
		dam_m = dm
		var sm := ShaderMaterial.new()
		sm.shader = sh_conc
		sm.set_shader_parameter("conc_alb", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png"))
		sm.set_shader_parameter("conc_nrm", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_nor_gl_1k.png"))
		sm.set_shader_parameter("base_tint", Color(0.40, 0.44, 0.43))
		sm.set_shader_parameter("uv_scale", 0.017)
		sm.set_shader_parameter("is_spillway", 1.0)
		sm.set_shader_parameter("wet_strength", 1.0)
		spill_m = sm
	for si in mi.mesh.get_surface_count():
		var m := mi.get_active_material(si)
		if m == null:
			continue
		var rn := String(m.resource_name)
		if rn == "Concrete" and dam_m != null:
			mi.set_surface_override_material(si, dam_m)
		elif rn == "WetConcrete" and spill_m != null:
			mi.set_surface_override_material(si, spill_m)


func _build_arch_dam_spillway_fx() -> void:
	var linst := get_node_or_null("IronhornLandmarks")
	if linst == null:
		return
	var found := _find_lm_mesh(linst, Transform3D.IDENTITY, "Landmarks_All")
	if found.is_empty():
		return
	var mi := found[0] as MeshInstance3D
	var xf: Transform3D = found[1]
	if mi.mesh == null:
		return

	# Extract exact downstream-facing WetConcrete spillway chute triangles in world coordinates
	var st_fall := SurfaceTool.new()
	st_fall.begin(Mesh.PRIMITIVE_TRIANGLES)
	var tri_cnt := 0
	var base_pts: Array[Vector3] = []
	var avg_n := Vector3.ZERO
	for si in mi.mesh.get_surface_count():
		var mat := mi.mesh.surface_get_material(si)
		if mat == null or String(mat.resource_name) != "WetConcrete":
			continue
		var arr := mi.mesh.surface_get_arrays(si)
		var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		var norms: PackedVector3Array = arr[Mesh.ARRAY_NORMAL]
		var idxs: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
		var count := idxs.size() if not idxs.is_empty() else verts.size()
		for k in range(0, count - 2, 3):
			var i0 := idxs[k] if not idxs.is_empty() else k
			var i1 := idxs[k + 1] if not idxs.is_empty() else k + 1
			var i2 := idxs[k + 2] if not idxs.is_empty() else k + 2
			var w0 := xf * verts[i0]
			var w1 := xf * verts[i1]
			var w2 := xf * verts[i2]
			var c := (w0 + w1 + w2) / 3.0
			if c.x < -56150.0 or c.x > -55650.0 or c.z < -6050.0 or c.z > -5700.0:
				continue
			var fn := (w2 - w0).cross(w1 - w0).normalized()
			if norms.size() == verts.size():
				var an := ((xf.basis * norms[i0]) + (xf.basis * norms[i1]) + (xf.basis * norms[i2])).normalized()
				if fn.dot(an) < 0.0: fn = -fn
			if fn.z < 0.30:
				continue
			avg_n += fn
			var tri_pts: Array[Vector3] = []
			var tri_uvs: Array[Vector2] = []
			for wp_v in [w0, w1, w2]:
				var wp: Vector3 = wp_v
				tri_pts.append(wp)
				tri_uvs.append(Vector2(clampf((wp.x + 56016.0) / 288.0, 0.0, 1.0), 1.0 - clampf((wp.y - 500.0) / 230.0, 0.0, 1.0)))
			# Keep non-overlapping curtain pushed strictly along shared outward normal (kills double-alpha vertical seams!)
			var push_d := Vector3(-0.4065, 0.0, 0.9137)
			for ti in 3:
				var wp: Vector3 = tri_pts[ti]
				var ty := clampf((wp.y - 500.0) / 230.0, 0.0, 1.0)
				var push := 2.6 + pow(1.0 - ty, 1.85) * 16.0
				var vp := wp + push_d * push
				if vp.y < 504.0:
					base_pts.append(vp)
				st_fall.set_normal(push_d)
				st_fall.set_uv(tri_uvs[ti])
				st_fall.add_vertex(vp)
			tri_cnt += 1
	if tri_cnt == 0:
		return

	var grp := Node3D.new()
	grp.name = "IronhornDamSpillwayFX"
	add_child(grp)
	var out_n := Vector3(avg_n.x, 0.0, avg_n.z).normalized()
	if out_n.length() < 0.1:
		out_n = Vector3(-0.4065, 0.0, 0.9137)
	var side_n := Vector3(-out_n.z, 0.0, out_n.x)

	# 1. Animated cascading whitewater spillway curtain (smooth scrolling texture noise — zero grid blocks!)
	var noise_tex := load("res://assets/pbr_cc0/cliff_side/cliff_side_diffuse_1k.png") as Texture2D
	var wave_tex := load("res://assets/foliage/tex_ocean_wave_normal.png") as Texture2D
	var sh_fall := Shader.new()
	sh_fall.code = """
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, unshaded;
uniform sampler2D streak_tex : filter_linear_mipmap, repeat_enable;
uniform sampler2D ripple_tex : filter_linear_mipmap, repeat_enable;
varying vec3 v_wp;
varying vec2 v_uv;
void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_uv = UV;
}
void fragment() {
	float t = TIME * 0.42;
	float s1 = texture(streak_tex, vec2(v_uv.x * 3.8, v_wp.y * 0.0055 + t)).g;
	float s2 = texture(streak_tex, vec2(v_uv.x * 7.5 + 0.37, v_wp.y * 0.0115 + t * 1.48)).r;
	float s3 = texture(ripple_tex, vec2(v_uv.x * 5.2 - 0.19, v_wp.y * 0.0080 + t * 1.12)).g;
	float flow = clamp(s1 * 0.44 + s2 * 0.32 + s3 * 0.34, 0.0, 1.0);
	float ribbon = smoothstep(0.18, 0.72, flow);
	float fine_str = smoothstep(0.32, 0.85, sin(v_uv.x * 95.0 + s3 * 8.0) * 0.25 + flow * 0.85);
	float crest_foam = smoothstep(0.0, 0.10, 1.0 - v_uv.y);
	float plunge_foam = smoothstep(0.72, 1.0, v_uv.y);
	float side_fade = smoothstep(0.0, 0.14, v_uv.x) * (1.0 - smoothstep(0.86, 1.0, v_uv.x));
	float white_mix = clamp(ribbon * 0.65 + fine_str * 0.35 + crest_foam * 0.4 + plunge_foam * 0.6, 0.0, 1.0);
	ALBEDO = mix(vec3(0.42, 0.64, 0.74), vec3(0.92, 0.96, 1.0), white_mix);
	ALPHA = clamp((0.34 + ribbon * 0.48 + plunge_foam * 0.36) * side_fade, 0.0, 0.88);
}
"""
	var fall_mat := ShaderMaterial.new()
	fall_mat.shader = sh_fall
	if noise_tex != null:
		fall_mat.set_shader_parameter("streak_tex", noise_tex)
	if wave_tex != null:
		fall_mat.set_shader_parameter("ripple_tex", wave_tex)
	var fall_mi := MeshInstance3D.new()
	fall_mi.name = "SpillwayCurtain"
	fall_mi.mesh = st_fall.commit()
	fall_mi.material_override = fall_mat
	fall_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	grp.add_child(fall_mi)

	# 2. Compute plunge center right below the spillway arc
	var plunge_c := Vector3(-55872.0, 500.4, -5835.0)
	if not base_pts.is_empty():
		var sum_p := Vector3.ZERO
		for p in base_pts:
			sum_p += p
		plunge_c = sum_p / float(base_pts.size())
		plunge_c.y = 500.4

	# 3. Churning plunge-pool whitewater foam apron extending 240 m downstream along canyon river
	var st_foam := SurfaceTool.new()
	st_foam.begin(Mesh.PRIMITIVE_TRIANGLES)
	var half_w := 160.0
	var len_d := 230.0
	var f0 := plunge_c - side_n * half_w - out_n * 18.0
	var f1 := plunge_c + side_n * half_w - out_n * 18.0
	var f2 := plunge_c + side_n * (half_w * 1.10) + out_n * len_d
	var f3 := plunge_c - side_n * (half_w * 1.10) + out_n * len_d
	st_foam.set_normal(Vector3.UP); st_foam.set_uv(Vector2(0, 0)); st_foam.add_vertex(f0)
	st_foam.set_normal(Vector3.UP); st_foam.set_uv(Vector2(1, 0)); st_foam.add_vertex(f1)
	st_foam.set_normal(Vector3.UP); st_foam.set_uv(Vector2(1, 1)); st_foam.add_vertex(f2)
	st_foam.set_normal(Vector3.UP); st_foam.set_uv(Vector2(0, 0)); st_foam.add_vertex(f0)
	st_foam.set_normal(Vector3.UP); st_foam.set_uv(Vector2(1, 1)); st_foam.add_vertex(f2)
	st_foam.set_normal(Vector3.UP); st_foam.set_uv(Vector2(0, 1)); st_foam.add_vertex(f3)
	var sh_foam := Shader.new()
	sh_foam.code = """
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, unshaded;
uniform sampler2D foam_tex : filter_linear_mipmap, repeat_enable;
uniform sampler2D wave_tex : filter_linear_mipmap, repeat_enable;
varying vec2 v_uv;
void vertex() { v_uv = UV; }
void fragment() {
	float t = TIME * 0.22;
	float f1 = texture(foam_tex, vec2(v_uv.x * 3.0, v_uv.y * 2.4 - t)).r;
	float f2 = texture(wave_tex, vec2(v_uv.x * 4.8 + 0.31, v_uv.y * 3.6 - t * 1.55)).g;
	float boil = smoothstep(0.18, 0.78, f1 * 0.56 + f2 * 0.52);
	float side_fade = smoothstep(0.0, 0.28, v_uv.x) * (1.0 - smoothstep(0.72, 1.0, v_uv.x));
	float down_fade = (1.0 - smoothstep(0.16, 0.96, v_uv.y)) * smoothstep(0.0, 0.08, v_uv.y);
	float core_boil = (1.0 - smoothstep(0.0, 0.30, v_uv.y)) * 0.58;
	ALBEDO = mix(vec3(0.64, 0.78, 0.84), vec3(0.95, 0.97, 1.0), clamp(boil + core_boil, 0.0, 1.0));
	ALPHA = clamp((boil * 0.76 + core_boil) * side_fade * down_fade, 0.0, 0.82);
}
"""
	var foam_mat := ShaderMaterial.new()
	foam_mat.shader = sh_foam
	if noise_tex != null:
		foam_mat.set_shader_parameter("foam_tex", noise_tex)
	if wave_tex != null:
		foam_mat.set_shader_parameter("wave_tex", wave_tex)
	var foam_mi := MeshInstance3D.new()
	foam_mi.name = "SpillwayPlungeFoam"
	foam_mi.mesh = st_foam.commit()
	foam_mi.material_override = foam_mat
	foam_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	grp.add_child(foam_mi)

	# 4. Soft rising spray mist sheets at the plunge base (smooth texture FBM + radial UV fade)
	var sh_mist := Shader.new()
	sh_mist.code = """
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, unshaded;
uniform sampler2D mist_tex : filter_linear_mipmap, repeat_enable;
varying vec2 v_uv;
void vertex() { v_uv = UV; }
void fragment() {
	vec2 centered = v_uv * 2.0 - 1.0;
	float rad = 1.0 - smoothstep(0.15, 0.95, length(centered));
	float w = texture(mist_tex, vec2(v_uv.x * 1.4, v_uv.y * 1.1 + TIME * 0.09)).r * 0.62
		+ texture(mist_tex, vec2(v_uv.x * 2.8 + 0.43, v_uv.y * 2.2 + TIME * 0.14)).g * 0.48;
	ALBEDO = vec3(0.86, 0.90, 0.94);
	ALPHA = clamp(rad * smoothstep(0.14, 0.72, w) * 0.62, 0.0, 0.56);
}
"""
	var mist_mat := ShaderMaterial.new()
	mist_mat.shader = sh_mist
	if noise_tex != null:
		mist_mat.set_shader_parameter("mist_tex", noise_tex)
	var dam_yaw := -atan2(out_n.z, out_n.x) + PI * 0.5
	for mi_i in 3:
		var q := QuadMesh.new()
		q.size = Vector2(310.0 - float(mi_i) * 35.0, 82.0 + float(mi_i) * 14.0)
		var m_mi := MeshInstance3D.new()
		m_mi.name = "SpillwayMist_%d" % mi_i
		m_mi.mesh = q
		m_mi.position = plunge_c + out_n * (18.0 + float(mi_i) * 28.0) + Vector3(0.0, 26.0 + float(mi_i) * 8.0, 0.0)
		m_mi.rotation.y = dam_yaw + (float(mi_i) - 1.0) * 0.14
		m_mi.material_override = mist_mat
		m_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		grp.add_child(m_mi)

	# 5. Live GPUParticles3D rising spray mist bursting continuously out of the plunge pool
	var spray := GPUParticles3D.new()
	spray.name = "SpillwaySprayParticles"
	spray.position = plunge_c + out_n * 18.0 + Vector3(0.0, 4.0, 0.0)
	spray.rotation.y = dam_yaw
	spray.amount = 64
	spray.lifetime = 3.8
	spray.preprocess = 3.8
	spray.randomness = 0.45
	var pmat := ParticleProcessMaterial.new()
	pmat.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pmat.emission_box_extents = Vector3(135.0, 2.5, 16.0)
	pmat.direction = Vector3(0.0, 0.72, 0.69)
	pmat.spread = 32.0
	pmat.initial_velocity_min = 9.0
	pmat.initial_velocity_max = 19.0
	pmat.gravity = Vector3(0.0, -2.2, 0.0)
	pmat.scale_min = 0.85
	pmat.scale_max = 1.65
	var grad := Gradient.new()
	grad.set_color(0, Color(0.92, 0.96, 1.0, 0.0))
	grad.add_point(0.22, Color(0.92, 0.96, 1.0, 0.34))
	grad.set_color(grad.get_point_count() - 1, Color(0.88, 0.93, 0.97, 0.0))
	var gtex := GradientTexture1D.new()
	gtex.gradient = grad
	pmat.color_ramp = gtex
	spray.process_material = pmat
	var sp_q := QuadMesh.new()
	sp_q.size = Vector2(36.0, 32.0)
	var sp_sm := ShaderMaterial.new()
	var sh_sp := Shader.new()
	sh_sp.code = """
shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, unshaded;
void vertex() {
	float sx = length(MODEL_MATRIX[0].xyz);
	float sy = length(MODEL_MATRIX[1].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(
		vec4(INV_VIEW_MATRIX[0].xyz * sx, 0.0),
		vec4(INV_VIEW_MATRIX[1].xyz * sy, 0.0),
		vec4(INV_VIEW_MATRIX[2].xyz * sx, 0.0),
		MODEL_MATRIX[3]
	);
}
void fragment() {
	float r = length(UV * 2.0 - 1.0);
	float soft = pow(clamp(1.0 - r * r, 0.0, 1.0), 2.1);
	ALBEDO = COLOR.rgb;
	ALPHA = soft * COLOR.a;
}
"""
	sp_sm.shader = sh_sp
	spray.draw_pass_1 = sp_q
	spray.material_override = sp_sm
	spray.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	grp.add_child(spray)
	print("IRONHORN spillway VFX emitted tris=%d plunge=%s" % [tri_cnt, plunge_c])


func _find_lm_mesh(n: Node, px: Transform3D, target: String) -> Array:
	var xf := px * ((n as Node3D).transform if n is Node3D else Transform3D.IDENTITY)
	if n is MeshInstance3D and String(n.name) == target:
		return [n, xf]
	for ch in n.get_children():
		var r := _find_lm_mesh(ch, xf, target)
		if not r.is_empty():
			return r
	return []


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


func _build_harbor_bridge_foundations() -> void:
	_ensure_airfield_pbr_mats()
	var grp := Node3D.new()
	grp.name = "HarborBridgeFoundations"
	add_child(grp)

	var sh_wet := Shader.new()
	sh_wet.code = """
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
	vec2 ux1 = v_wp.zy * 0.022; vec2 ux2 = mat2(vec2(0.8, -0.6), vec2(0.6, 0.8)) * (v_wp.zy * 0.0073);
	vec2 uy1 = v_wp.xz * 0.022; vec2 uy2 = mat2(vec2(0.8, -0.6), vec2(0.6, 0.8)) * (v_wp.xz * 0.0073);
	vec2 uz1 = v_wp.xy * 0.022; vec2 uz2 = mat2(vec2(0.8, -0.6), vec2(0.6, 0.8)) * (v_wp.xy * 0.0073);
	vec3 c1 = texture(conc_alb, ux1).rgb * w.x + texture(conc_alb, uy1).rgb * w.y + texture(conc_alb, uz1).rgb * w.z;
	vec3 c2 = texture(conc_alb, ux2).rgb * w.x + texture(conc_alb, uy2).rgb * w.y + texture(conc_alb, uz2).rgb * w.z;
	float l1 = dot(c1, vec3(0.2126, 0.7152, 0.0722));
	float l2 = dot(c2, vec3(0.2126, 0.7152, 0.0722));
	float m = clamp(0.84 + (mix(l1, l2, 0.52) - 0.55) * 0.65, 0.62, 1.14);
	// Subtle vertical rainwater streaks & poured-lift panel seams
	float lift = smoothstep(0.95, 0.996, abs(sin(v_wp.y * 0.52)));
	float streak = 0.94 + 0.06 * sin(v_wp.x * 0.45 + v_wp.z * 0.41 + l2 * 5.0);
	float wet = 1.0 - smoothstep(1.2, 4.2, v_wp.y);
	vec3 dry_c = vec3(0.50, 0.50, 0.48) * m * streak;
	dry_c = mix(dry_c, dry_c * 0.78, lift * 0.35);
	ALBEDO = mix(dry_c, dry_c * 0.42 * vec3(0.84, 0.96, 0.86), wet);
	vec2 n = (texture(conc_nrm, ux1).xy * 2.0 - 1.0) * w.x
		+ (texture(conc_nrm, uy1).xy * 2.0 - 1.0) * w.y
		+ (texture(conc_nrm, uz1).xy * 2.0 - 1.0) * w.z;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(n.x * 0.6, 0.0, n.y * 0.6, 0.0)).xyz);
	ROUGHNESS = mix(0.88, 0.36, wet);
}
"""
	var conc_wet := ShaderMaterial.new()
	conc_wet.shader = sh_wet
	conc_wet.set_shader_parameter("conc_alb", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png"))
	conc_wet.set_shader_parameter("conc_nrm", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_nor_gl_1k.png"))

	# Exact deck ends verified from Landmarks_All RedSteel (y=52.0..60.3, width=34 m)
	var p_left := Vector2(-31846.0, 1421.9)
	var p_right := Vector2(-30819.5, 1694.1)
	var span_vec := p_right - p_left
	var dir2 := span_vec.normalized()
	var perp2 := Vector2(-dir2.y, dir2.x)
	var yaw := -atan2(dir2.y, dir2.x)
	var basis_b := Basis(Vector3.UP, yaw)

	var wc := WorldCollider.new()
	wc.load_airport("intl_hub_v1")

	# 1. Offshore suspension tower caissons + stepped plinth caps + pointed cutwater noses
	var caisson := BoxMesh.new()
	caisson.size = Vector3(38.0, 20.0, 62.0)
	var plinth := BoxMesh.new()
	plinth.size = Vector3(44.0, 3.4, 68.0)
	var nose := CylinderMesh.new()
	nose.top_radius = 19.0
	nose.bottom_radius = 22.0
	nose.height = 18.0
	nose.radial_segments = 8
	var apron := CylinderMesh.new()
	apron.top_radius = 30.0
	apron.bottom_radius = 48.0
	apron.height = 14.0
	apron.radial_segments = 12
	for pt in [Vector2(-31681.4, 1460.4), Vector2(-30991.7, 1645.3)]:
		var cmi := MeshInstance3D.new()
		cmi.mesh = caisson
		cmi.position = Vector3(pt.x, -2.0, pt.y)
		cmi.rotation.y = yaw
		cmi.material_override = conc_wet
		grp.add_child(cmi)
		var pmi := MeshInstance3D.new()
		pmi.mesh = plinth
		pmi.position = Vector3(pt.x, 7.6, pt.y)
		pmi.rotation.y = yaw
		pmi.material_override = conc_wet
		grp.add_child(pmi)
		for side in [-1.0, 1.0]:
			var np: Vector2 = pt + perp2 * (float(side) * 28.0)
			var nmi := MeshInstance3D.new()
			nmi.mesh = nose
			nmi.position = Vector3(np.x, -2.0, np.y)
			nmi.material_override = conc_wet
			grp.add_child(nmi)
		var ami := MeshInstance3D.new()
		ami.mesh = apron
		ami.position = Vector3(pt.x, -5.5, pt.y)
		ami.material_override = conc_wet
		grp.add_child(ami)

	# 2. Full-height stepped concrete shore abutments, cable anchorages & sloping approach ramps
	var base_box := BoxMesh.new()
	base_box.size = Vector3(60.0, 44.0, 50.0)
	var seat_box := BoxMesh.new()
	seat_box.size = Vector3(48.0, 19.0, 42.0)
	var anchor_box := BoxMesh.new()
	anchor_box.size = Vector3(44.0, 16.0, 12.0)
	var parapet_m := BoxMesh.new()
	parapet_m.size = Vector3(260.0, 2.2, 1.4)
	var ramp_len := 260.0
	var ramp_slab := BoxMesh.new()
	ramp_slab.size = Vector3(ramp_len, 3.6, 34.0)
	var ramp_road := BoxMesh.new()
	ramp_road.size = Vector3(ramp_len, 0.35, 30.0)
	var pier_col := CylinderMesh.new()
	pier_col.top_radius = 2.6
	pier_col.bottom_radius = 3.4
	pier_col.height = 1.0
	pier_col.radial_segments = 10
	var pier_cap := BoxMesh.new()
	pier_cap.size = Vector3(6.5, 2.8, 32.0)

	var ends := [
		[p_left, -dir2],
		[p_right, dir2],
	]
	for e in ends:
		var ep: Vector2 = e[0]
		var out_dir: Vector2 = e[1]
		var ac := ep + out_dir * 16.0
		var b_mi := MeshInstance3D.new()
		b_mi.mesh = base_box
		b_mi.position = Vector3(ac.x, 16.0, ac.y)
		b_mi.rotation.y = yaw
		b_mi.material_override = conc_wet
		grp.add_child(b_mi)
		# Upper abutment pier seat meeting deck soffit y=52.0 cleanly (embedded to y=53.0)
		var s_mi := MeshInstance3D.new()
		s_mi.mesh = seat_box
		s_mi.position = Vector3(ac.x, 43.5, ac.y)
		s_mi.rotation.y = yaw
		s_mi.material_override = conc_wet
		grp.add_child(s_mi)
		# Twin cable anchorage cheek blocks capturing the red suspension cables
		for side in [-1.0, 1.0]:
			var cp: Vector2 = ac + perp2 * (float(side) * 19.5)
			var a_mi := MeshInstance3D.new()
			a_mi.mesh = anchor_box
			a_mi.position = Vector3(cp.x, 58.0, cp.y)
			a_mi.rotation.y = yaw
			a_mi.material_override = conc_wet
			grp.add_child(a_mi)

		# Sloping approach viaduct ramp descending from y=54.2 m down to ground
		var r_start := ep + out_dir * 38.0
		var r_end := r_start + out_dir * ramp_len
		var ground_end := wc.sample_ironhorn_y(r_end.x, r_end.y)
		var y_top := 54.0
		var y_bot := ground_end - 0.3
		var pitch_ang := atan2(y_top - y_bot, ramp_len)
		var r_yaw := -atan2(out_dir.y, out_dir.x)
		var r_basis := Basis(Vector3.UP, r_yaw) * Basis(Vector3.BACK, -pitch_ang)
		var r_mid2 := (r_start + r_end) * 0.5
		var r_mid_y := (y_top + y_bot) * 0.5
		var slab_mi := MeshInstance3D.new()
		slab_mi.mesh = ramp_slab
		slab_mi.transform = Transform3D(r_basis, Vector3(r_mid2.x, r_mid_y - 1.8, r_mid2.y))
		slab_mi.material_override = _rwy_conc_mat
		grp.add_child(slab_mi)
		var road_mi := MeshInstance3D.new()
		road_mi.mesh = ramp_road
		road_mi.transform = Transform3D(r_basis, Vector3(r_mid2.x, r_mid_y + 0.1, r_mid2.y))
		if _rwy_asphalt_mat != null:
			road_mi.material_override = _rwy_asphalt_mat
		grp.add_child(road_mi)
		for side in [-1.0, 1.0]:
			var pp: Vector2 = r_mid2 + perp2 * (float(side) * 16.0)
			var par_mi := MeshInstance3D.new()
			par_mi.mesh = parapet_m
			par_mi.transform = Transform3D(r_basis, Vector3(pp.x, r_mid_y + 0.9, pp.y))
			par_mi.material_override = _rwy_conc_mat
			grp.add_child(par_mi)
		# Intermediate concrete pier bents under the sloping approach viaduct
		for f in [0.25, 0.50, 0.75]:
			var pier_p := r_start.lerp(r_end, float(f))
			var pier_top_y := lerpf(y_top, y_bot, float(f)) - 3.0
			var pier_gy := wc.sample_ironhorn_y(pier_p.x, pier_p.y) - 6.0
			var ph := pier_top_y - pier_gy
			if ph > 2.5:
				var cap_mi := MeshInstance3D.new()
				cap_mi.mesh = pier_cap
				cap_mi.transform = Transform3D(basis_b, Vector3(pier_p.x, pier_top_y - 0.8, pier_p.y))
				cap_mi.material_override = conc_wet
				grp.add_child(cap_mi)
				for side in [-1.0, 1.0]:
					var col_p: Vector2 = pier_p + perp2 * (float(side) * 11.5)
					var col_mi := MeshInstance3D.new()
					col_mi.mesh = pier_col
					col_mi.position = Vector3(col_p.x, (pier_top_y + pier_gy) * 0.5, col_p.y)
					col_mi.scale = Vector3(1.0, ph, 1.0)
					col_mi.material_override = conc_wet
					grp.add_child(col_mi)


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
	_crater_pos = crater_pos
	_plume_puffs.clear()
	_plume_mats.clear()
	var root := Node3D.new()
	root.name = "IronhornVolcanoPlume"
	add_child(root)

	_crater_light = OmniLight3D.new()
	_crater_light.position = crater_pos + Vector3(0.0, 120.0, 0.0)
	_crater_light.light_color = Color(1.0, 0.34, 0.08)
	_crater_light.light_energy = _crater_base_energy
	_crater_light.omni_range = 3000.0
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
		var sz := 780.0 + k * 2400.0
		var qm := QuadMesh.new()
		qm.size = Vector2(sz, sz)
		var mi := MeshInstance3D.new()
		mi.name = "IH_AshPuff_%d" % i
		mi.mesh = qm
		mi.position = crater_pos + Vector3(k * k * 5400.0, 280.0 + k * 3400.0, -k * 2600.0 + sin(float(i) * 1.9) * k * 480.0)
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
			sm.set_shader_parameter("soft_fade_m", 260.0)
			mi.material_override = sm
			_plume_mats.append(sm)
		root.add_child(mi)
		_plume_puffs.append(mi)

	var embers := GPUParticles3D.new()
	embers.name = "IH_CraterEmbers"
	embers.position = crater_pos + Vector3(0.0, 26.0, 0.0)
	embers.amount = 72
	embers.lifetime = 5.5
	embers.preprocess = 5.5
	embers.randomness = 0.65
	var pmat := ParticleProcessMaterial.new()
	pmat.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_RING
	pmat.emission_ring_axis = Vector3.UP
	pmat.emission_ring_height = 24.0
	pmat.emission_ring_radius = 220.0
	pmat.emission_ring_inner_radius = 25.0
	pmat.direction = Vector3(0.36, 0.90, -0.22)
	pmat.spread = 28.0
	pmat.initial_velocity_min = 45.0
	pmat.initial_velocity_max = 105.0
	pmat.gravity = Vector3(14.0, -4.5, -6.0)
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
	em_q.size = Vector2(20.0, 20.0)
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
		var k := fposmod(float(i) / float(n) + _plume_time * 0.052, 1.0)
		var mi := _plume_puffs[i]
		mi.position = _crater_pos + Vector3(k * k * 5400.0, 280.0 + k * 3400.0, -k * 2600.0 + sin(float(i) * 1.9 + _plume_time * 0.32) * k * 480.0)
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
	_spawn_tree_mm("IronhornPines", pines, TreeMeshFactory.make_pine_lod_far(24.0, 36.0, tex_pine, sh_foliage, Color(0.66, 0.78, 0.62)), tex_pine, sh_foliage, Color(0.74, 0.86, 0.70))
	_spawn_tree_mm("IronhornBroadleaf", leafs, TreeMeshFactory.make_broadleaf_lod_far(26.0, 26.0, tex_broadleaf, sh_foliage, Color(0.72, 0.82, 0.60)), tex_broadleaf, sh_foliage, Color(0.80, 0.88, 0.66))


func _spawn_tree_mm(node_name: String, rows: Array, mesh: ArrayMesh, _tex: Texture2D, _sh: Shader, _tint: Color) -> void:
	if rows.is_empty():
		return
	var dry: Array = []
	for r in rows:
		if float(r[1]) >= 2.8:
			dry.append(r)
	if dry.is_empty():
		return
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = dry.size()
	for i in dry.size():
		var r: Array = dry[i]
		var sc := float(r[3])
		var yaw := float(r[4])
		var b := Basis(Vector3.UP, yaw).scaled(Vector3(sc, sc, sc))
		mm.set_instance_transform(i, Transform3D(b, Vector3(float(r[0]), float(r[1]), float(r[2]))))
	var mmi := MultiMeshInstance3D.new()
	mmi.name = node_name
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.visibility_range_end = 26000.0
	add_child(mmi)


func set_lighting_mode(idx: int) -> void:
	var w_sky := Color(0.50, 0.69, 0.88) if idx == 0 else (Color(0.42, 0.50, 0.66) if idx == 1 else Color(0.025, 0.045, 0.095))
	var w_deep := Color(0.018, 0.082, 0.150) if idx == 0 else (Color(0.010, 0.042, 0.095) if idx == 1 else Color(0.003, 0.008, 0.020))
	var w_nboost := 0.0 if idx == 0 else (0.025 if idx == 1 else 0.10)
	if ocean_mat != null:
		ocean_mat.set_shader_parameter("sky_reflect_tint", w_sky)
		ocean_mat.set_shader_parameter("deep_color", w_deep)
		ocean_mat.set_shader_parameter("night_rough_boost", w_nboost)
	_crater_base_energy = 16.0 if idx == 0 else (30.0 if idx == 1 else 64.0)
	if is_instance_valid(_crater_light):
		_crater_light.light_energy = _crater_base_energy
	var nf := 0.0 if idx == 0 else (0.38 if idx == 1 else 1.0)
	for cm in _city_mats:
		cm.set_shader_parameter("night_factor", nf)
