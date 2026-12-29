extends RefCounted
class_name CityUrbanBuilder

# Builds real terrain-conforming urban street-grid ground pads, concrete tower podiums,
# rooftop HVAC penthouses, aviation masts, and dense low-rise infill city blocks around
# Korshaven, Valencroft, and Aegis Bay megacities.

const GRID_STEP_M := 68.0
const PAD_RADIUS_M := 190.0


static func find_and_build(
	parent: Node3D,
	search_root: Node,
	root_xf: Transform3D,
	target_name: String,
	sample_y_fn: Callable,
	tower_surfs: Array,
	verts_per_box: int,
	sh_facade: Shader,
	exclusions: Array
) -> Array[ShaderMaterial]:
	var found := _find_mesh_and_xf(search_root, root_xf, target_name)
	if found.is_empty():
		print("CITY_URBAN %s not found under %s" % [target_name, search_root.name])
		var empty: Array[ShaderMaterial] = []
		return empty
	return build_for_city(parent, target_name, found[0] as MeshInstance3D, found[1] as Transform3D, sample_y_fn, tower_surfs, verts_per_box, sh_facade, exclusions)


static func _find_mesh_and_xf(node: Node, parent_xf: Transform3D, target_name: String) -> Array:
	var xf := parent_xf * ((node as Node3D).transform if node is Node3D else Transform3D.IDENTITY)
	if node is MeshInstance3D and String(node.name) == target_name:
		return [node, xf]
	for ch in node.get_children():
		var r := _find_mesh_and_xf(ch, xf, target_name)
		if not r.is_empty():
			return r
	return []


static func build_for_city(
	parent: Node3D,
	city_name: String,
	city_mi: MeshInstance3D,
	city_xf: Transform3D,
	sample_y_fn: Callable,
	tower_surfs: Array,
	verts_per_box: int,
	sh_facade: Shader,
	exclusions: Array
) -> Array[ShaderMaterial]:
	var out_mats: Array[ShaderMaterial] = []
	if city_mi == null or city_mi.mesh == null:
		return out_mats

	var wc_towers := _extract_tower_boxes(city_mi.mesh, city_xf, tower_surfs, verts_per_box)
	if wc_towers.is_empty():
		print("CITY_URBAN %s extracted 0 towers" % city_name)
		return out_mats

	var min_x := 1e9; var max_x := -1e9
	var min_z := 1e9; var max_z := -1e9
	for t in wc_towers:
		var aabb: AABB = t
		min_x = minf(min_x, aabb.position.x)
		max_x = maxf(max_x, aabb.end.x)
		min_z = minf(min_z, aabb.position.z)
		max_z = maxf(max_z, aabb.end.z)

	var grp := Node3D.new()
	grp.name = city_name + "_UrbanKit"
	parent.add_child(grp)

	# 1. Procedural terrain-conforming urban street-grid ground pad
	var sh_grid := load("res://shaders/city_ground_grid.gdshader") as Shader
	if sh_grid != null:
		var gmat := ShaderMaterial.new()
		gmat.shader = sh_grid
		gmat.set_shader_parameter("asphalt_alb", load("res://assets/pbr_cc0/aerial_asphalt_01/aerial_asphalt_01_diffuse_1k.png"))
		gmat.set_shader_parameter("conc_alb", load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png"))
		gmat.set_shader_parameter("night_factor", 0.0)
		var pad_mesh := _build_urban_pad_mesh(wc_towers, min_x, max_x, min_z, max_z, sample_y_fn, exclusions)
		if pad_mesh != null:
			var pad_mi := MeshInstance3D.new()
			pad_mi.name = city_name + "_StreetGridPad"
			pad_mi.mesh = pad_mesh
			pad_mi.material_override = gmat
			pad_mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			grp.add_child(pad_mi)
			out_mats.append(gmat)

	# 2. Shared concrete podium + penthouse materials (subtle world variation, zero tiling dots)
	var conc_mat := StandardMaterial3D.new()
	conc_mat.albedo_color = Color(0.42, 0.43, 0.44)
	conc_mat.albedo_texture = load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png")
	conc_mat.normal_enabled = true
	conc_mat.normal_texture = load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_nor_gl_1k.png")
	conc_mat.roughness = 0.88
	conc_mat.uv1_triplanar = true
	conc_mat.uv1_world_triplanar = true
	conc_mat.uv1_scale = Vector3(0.025, 0.025, 0.025)

	var roof_mat := StandardMaterial3D.new()
	roof_mat.albedo_color = Color(0.28, 0.29, 0.31)
	roof_mat.roughness = 0.86
	roof_mat.metallic = 0.14

	var spire_mat := StandardMaterial3D.new()
	spire_mat.albedo_color = Color(0.55, 0.56, 0.58)
	spire_mat.metallic = 0.72
	spire_mat.roughness = 0.38

	var pod_xfs: Array[Transform3D] = []
	var ph_xfs: Array[Transform3D] = []
	var sp_xfs: Array[Transform3D] = []
	var rng := RandomNumberGenerator.new()
	rng.seed = city_name.hash()

	for t in wc_towers:
		var ab: AABB = t
		var cx := (ab.position.x + ab.end.x) * 0.5
		var cz := (ab.position.z + ab.end.z) * 0.5
		var w := clampf(ab.size.x, 12.0, 140.0)
		var d := clampf(ab.size.z, 12.0, 140.0)
		var h := ab.size.y
		var gy := float(sample_y_fn.call(cx, cz))
		if gy < 1.8:
			continue
		var base_y := maxf(gy, ab.position.y)
		# Concrete lobby podium wrapping base cleanly (-8 m buried -> +8.5 m above base)
		var pod_h := 16.5
		pod_xfs.append(Transform3D(Basis.IDENTITY.scaled(Vector3(w + 10.0, pod_h, d + 10.0)), Vector3(cx, base_y + 0.25, cz)))
		# Rooftop mechanical/HVAC penthouse box seated flush on roof
		if h > 28.0:
			var ph_w := maxf(w * rng.randf_range(0.42, 0.62), 6.0)
			var ph_d := maxf(d * rng.randf_range(0.42, 0.62), 6.0)
			var ph_h := rng.randf_range(3.6, 7.2)
			ph_xfs.append(Transform3D(Basis.IDENTITY.scaled(Vector3(ph_w, ph_h, ph_d)), Vector3(cx, ab.end.y + ph_h * 0.5 - 0.5, cz)))
		# Antenna mast on tallest hero skyscrapers (> 115 m)
		if h > 115.0 and rng.randf() < 0.65:
			var sh_m := rng.randf_range(16.0, 34.0)
			sp_xfs.append(Transform3D(Basis.IDENTITY.scaled(Vector3(1.1, sh_m, 1.1)), Vector3(cx, ab.end.y + sh_m * 0.5, cz)))

	_spawn_box_mm(grp, city_name + "_TowerPodiums", pod_xfs, conc_mat, true)
	_spawn_box_mm(grp, city_name + "_TowerPenthouses", ph_xfs, roof_mat, false)
	if not sp_xfs.is_empty():
		var cm := CylinderMesh.new()
		cm.top_radius = 0.25
		cm.bottom_radius = 0.9
		cm.height = 1.0
		cm.radial_segments = 6
		var smm := MultiMesh.new()
		smm.transform_format = MultiMesh.TRANSFORM_3D
		smm.mesh = cm
		smm.instance_count = sp_xfs.size()
		for i in sp_xfs.size():
			smm.set_instance_transform(i, sp_xfs[i])
		var smmi := MultiMeshInstance3D.new()
		smmi.name = city_name + "_TowerSpires"
		smmi.multimesh = smm
		smmi.material_override = spire_mat
		smmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		grp.add_child(smmi)

	# 3. Low-rise urban infill blocks (apartments, offices, warehouses) filling empty grass/mud between towers!
	if sh_facade != null:
		var lr_mat := ShaderMaterial.new()
		lr_mat.shader = sh_facade
		lr_mat.set_shader_parameter("facade_tint", Color(0.46, 0.44, 0.40))
		lr_mat.set_shader_parameter("glass_tint", Color(0.14, 0.19, 0.25))
		lr_mat.set_shader_parameter("roof_tint", Color(0.27, 0.26, 0.25))
		lr_mat.set_shader_parameter("glass_ratio", 0.46)
		lr_mat.set_shader_parameter("bay_w_m", 3.6)
		lr_mat.set_shader_parameter("floor_h_m", 3.4)
		lr_mat.set_shader_parameter("night_factor", 0.0)
		var infill_xfs := _build_infill_xfs(wc_towers, min_x, max_x, min_z, max_z, sample_y_fn, exclusions, rng)
		_spawn_box_mm(grp, city_name + "_LowriseInfill", infill_xfs, lr_mat, false)
		out_mats.append(lr_mat)

	print("CITY_URBAN %s towers=%d podiums=%d penthouses=%d spires=%d" % [
		city_name, wc_towers.size(), pod_xfs.size(), ph_xfs.size(), sp_xfs.size()
	])
	return out_mats


static func _extract_tower_boxes(
	mesh: Mesh,
	xf: Transform3D,
	tower_surfs: Array,
	verts_per_box: int
) -> Array[AABB]:
	var boxes: Array[AABB] = []
	for si in tower_surfs:
		var s_idx := int(si)
		if s_idx < 0 or s_idx >= mesh.get_surface_count():
			continue
		var arr := mesh.surface_get_arrays(s_idx)
		var verts: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
		if verts.is_empty():
			continue
		if verts_per_box > 0 and (verts.size() % verts_per_box == 0):
			var n_boxes := verts.size() / verts_per_box
			for bi in n_boxes:
				var p0 := xf * verts[bi * verts_per_box]
				var ab := AABB(p0, Vector3.ZERO)
				for vi in range(1, verts_per_box):
					ab = ab.expand(xf * verts[bi * verts_per_box + vi])
				if ab.size.y >= 16.0 and ab.size.x >= 8.0 and ab.size.z >= 8.0 and ab.size.x <= 180.0 and ab.size.z <= 180.0:
					boxes.append(ab)
		else:
			# Connected-component Union-Find over shared/welded vertices (handles indexed or variable-vert skyscrapers!)
			var idxs: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
			var n_v := verts.size()
			var parent := PackedInt32Array()
			parent.resize(n_v)
			for i in n_v:
				parent[i] = i
			# Weld coincident split-normal verts within 0.5 m
			var weld := {}
			for i in n_v:
				var w := xf * verts[i]
				var key := Vector3i(int(round(w.x * 2.0)), int(round(w.y * 2.0)), int(round(w.z * 2.0)))
				if weld.has(key):
					_uf_union(parent, i, int(weld[key]))
				else:
					weld[key] = i
			if not idxs.is_empty():
				for ti in range(0, idxs.size() - 2, 3):
					var a := idxs[ti]; var b := idxs[ti + 1]; var c := idxs[ti + 2]
					_uf_union(parent, a, b)
					_uf_union(parent, b, c)
			else:
				for ti in range(0, n_v - 2, 3):
					_uf_union(parent, ti, ti + 1)
					_uf_union(parent, ti + 1, ti + 2)
			var comps := {}
			for i in n_v:
				var r := _uf_find(parent, i)
				var wp := xf * verts[i]
				if comps.has(r):
					var ab: AABB = comps[r]
					comps[r] = ab.expand(wp)
				else:
					comps[r] = AABB(wp, Vector3.ZERO)
			for k in comps:
				var ab: AABB = comps[k]
				if ab.size.y >= 16.0 and ab.size.x >= 8.0 and ab.size.z >= 8.0 and ab.size.x <= 180.0 and ab.size.z <= 180.0:
					boxes.append(ab)
	return boxes


static func _uf_find(parent: PackedInt32Array, x: int) -> int:
	var r := x
	while parent[r] != r:
		r = parent[r]
	var cur := x
	while parent[cur] != r:
		var nxt := parent[cur]
		parent[cur] = r
		cur = nxt
	return r


static func _uf_union(parent: PackedInt32Array, a: int, b: int) -> void:
	var ra := _uf_find(parent, a)
	var rb := _uf_find(parent, b)
	if ra != rb:
		parent[ra] = rb


static func _build_urban_pad_mesh(
	towers: Array[AABB],
	min_x: float, max_x: float,
	min_z: float, max_z: float,
	sample_y_fn: Callable,
	exclusions: Array
) -> ArrayMesh:
	var pad_x0: float = floor((min_x - PAD_RADIUS_M) / GRID_STEP_M) * GRID_STEP_M
	var pad_x1: float = ceil((max_x + PAD_RADIUS_M) / GRID_STEP_M) * GRID_STEP_M
	var pad_z0: float = floor((min_z - PAD_RADIUS_M) / GRID_STEP_M) * GRID_STEP_M
	var pad_z1: float = ceil((max_z + PAD_RADIUS_M) / GRID_STEP_M) * GRID_STEP_M
	var nx := int((pad_x1 - pad_x0) / GRID_STEP_M)
	var nz := int((pad_z1 - pad_z0) / GRID_STEP_M)
	if nx <= 0 or nz <= 0 or nx * nz > 180000:
		return null

	# Stamp fast boolean coverage grid around every real tower (O(towers * radius^2), instant!)
	var occ := PackedByteArray()
	occ.resize(nx * nz)
	var r_cells := int(ceil(PAD_RADIUS_M / GRID_STEP_M))
	for ab in towers:
		var cx := (ab.position.x + ab.end.x) * 0.5
		var cz := (ab.position.z + ab.end.z) * 0.5
		var icx := int(round((cx - pad_x0) / GRID_STEP_M))
		var icz := int(round((cz - pad_z0) / GRID_STEP_M))
		for dz in range(-r_cells, r_cells + 1):
			var iz := icz + dz
			if iz < 0 or iz >= nz: continue
			for dx in range(-r_cells, r_cells + 1):
				var ix := icx + dx
				if ix < 0 or ix >= nx: continue
				if dx * dx + dz * dz <= r_cells * r_cells:
					occ[iz * nx + ix] = 1

	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var quads := 0
	for iz in nz:
		var z0: float = pad_z0 + float(iz) * GRID_STEP_M
		for ix in nx:
			if occ[iz * nx + ix] == 0:
				continue
			var x0: float = pad_x0 + float(ix) * GRID_STEP_M
			var mx: float = x0 + GRID_STEP_M * 0.5
			var mz: float = z0 + GRID_STEP_M * 0.5
			if _is_excluded(mx, mz, exclusions):
				continue
			var h00 := float(sample_y_fn.call(x0, z0))
			var h10 := float(sample_y_fn.call(x0 + GRID_STEP_M, z0))
			var h11 := float(sample_y_fn.call(x0 + GRID_STEP_M, z0 + GRID_STEP_M))
			var h01 := float(sample_y_fn.call(x0, z0 + GRID_STEP_M))
			if minf(minf(h00, h10), minf(h11, h01)) < 2.2:
				continue
			# Slight offset above terrain prevents z-fighting while conforming smoothly to rolling valleys
			var lift := 0.55
			var p00 := Vector3(x0, h00 + lift, z0)
			var p10 := Vector3(x0 + GRID_STEP_M, h10 + lift, z0)
			var p11 := Vector3(x0 + GRID_STEP_M, h11 + lift, z0 + GRID_STEP_M)
			var p01 := Vector3(x0, h01 + lift, z0 + GRID_STEP_M)
			st.set_normal(Vector3.UP); st.add_vertex(p00)
			st.set_normal(Vector3.UP); st.add_vertex(p10)
			st.set_normal(Vector3.UP); st.add_vertex(p11)
			st.set_normal(Vector3.UP); st.add_vertex(p00)
			st.set_normal(Vector3.UP); st.add_vertex(p11)
			st.set_normal(Vector3.UP); st.add_vertex(p01)
			quads += 1
	if quads == 0:
		return null
	return st.commit()


static func _build_infill_xfs(
	towers: Array[AABB],
	min_x: float, max_x: float,
	min_z: float, max_z: float,
	sample_y_fn: Callable,
	exclusions: Array,
	rng: RandomNumberGenerator
) -> Array[Transform3D]:
	var xfs: Array[Transform3D] = []
	# Place mid-block low-rise buildings strictly on 70 m city blocks matching city_ground_grid.gdshader!
	var bx0 := int(floor((min_x - 140.0) / 70.0))
	var bx1 := int(ceil((max_x + 140.0) / 70.0))
	var bz0 := int(floor((min_z - 140.0) / 70.0))
	var bz1 := int(ceil((max_z + 140.0) / 70.0))
	var cap := 1800
	var used_cells := {}
	for ab in towers:
		var cx := (ab.position.x + ab.end.x) * 0.5
		var cz := (ab.position.z + ab.end.z) * 0.5
		var ibx := int(round(cx / 70.0))
		var ibz := int(round(cz / 70.0))
		used_cells[Vector2i(ibx, ibz)] = true
		# Check immediate neighboring urban block cells to pack believable city fabric around every tower cluster
		for dz in range(-2, 3):
			for dx in range(-2, 3):
				var key := Vector2i(ibx + dx, ibz + dz)
				if used_cells.has(key) or xfs.size() >= cap:
					continue
				if key.x < bx0 or key.x > bx1 or key.y < bz0 or key.y > bz1:
					continue
				used_cells[key] = true
				if rng.randf() > 0.62:
					continue
				var wcx := float(key.x) * 70.0
				var wcz := float(key.y) * 70.0
				if _is_excluded(wcx, wcz, exclusions):
					continue
				var gy := float(sample_y_fn.call(wcx, wcz))
				if gy < 3.0:
					continue
				# Keep clear of major/minor roads (block center stays inside [+-24 m] footprint!)
				var bw := rng.randf_range(20.0, 36.0)
				var bd := rng.randf_range(18.0, 34.0)
				var bh := rng.randf_range(8.5, 24.0)
				var jitter_x := rng.randf_range(-4.0, 4.0)
				var jitter_z := rng.randf_range(-4.0, 4.0)
				xfs.append(Transform3D(Basis.IDENTITY.scaled(Vector3(bw, bh + 5.0, bd)), Vector3(wcx + jitter_x, gy + (bh - 5.0) * 0.5, wcz + jitter_z)))
	return xfs


static func _is_excluded(x: float, z: float, exclusions: Array) -> bool:
	for e in exclusions:
		var v: Vector3 = e
		var dx := x - v.x
		var dz := z - v.y
		if dx * dx + dz * dz < v.z * v.z:
			return true
	return false


static func _spawn_box_mm(parent: Node3D, nm: String, xfs: Array[Transform3D], mat: Material, shadow: bool) -> void:
	if xfs.is_empty():
		return
	var bm := BoxMesh.new()
	bm.size = Vector3.ONE
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = bm
	mm.instance_count = xfs.size()
	for i in xfs.size():
		mm.set_instance_transform(i, xfs[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.name = nm
	mmi.multimesh = mm
	mmi.material_override = mat
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	parent.add_child(mmi)
