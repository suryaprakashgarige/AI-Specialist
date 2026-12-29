extends Node3D
class_name OuterDetailRing

# Camera-centered streaming MultiMesh detail ring for the 4 outer worlds (Frostspine, Ironhorn, Valencroft, Aegis).
# Solves sparse 1-tree/km^2 deserts (#15) and smooth low-density clay hills/pyramids (#12) with zero VRAM bloat.

const RADIUS_M := 3600.0
const STEP_TREE_M := 130.0
const STEP_ROCK_M := 175.0
const REBUILD_DIST_M := 280.0
const MAX_PINES := 4200
const MAX_LEAFS := 1600
const MAX_ROCKS := 1100

var _wc: WorldCollider = null
var _exclusions: Array[Vector3] = [] # Vector3(x, z, radius_m)
var _last_anchor := Vector2(1e9, 1e9)
var _timer := 0.0

var _mm_pine: MultiMesh = null
var _mm_leaf: MultiMesh = null
var _mm_rock: MultiMesh = null
var _mmi_pine: MultiMeshInstance3D = null
var _mmi_leaf: MultiMeshInstance3D = null
var _mmi_rock: MultiMeshInstance3D = null


func setup(
	tex_pine: Texture2D,
	tex_broadleaf: Texture2D,
	sh_foliage: Shader,
	tex_cliff_alb: Texture2D,
	tex_cliff_nrm: Texture2D,
	metas: Array
) -> void:
	_wc = WorldCollider.new()
	_wc.load_airport("intl_hub_v1")

	# Build exclusion zones from all outer airfields + cities + container port + castle
	for md in metas:
		if md is Dictionary:
			for afr in (md as Dictionary).get("airfields", []):
				if afr is Dictionary:
					var rad := maxf(float(afr.get("len_m", 1000.0)) * 0.65, 650.0)
					_exclusions.append(Vector3(float(afr.get("x", 0.0)), float(afr.get("z", 0.0)), rad))
	_exclusions.append(Vector3(-34300.0, -4000.0, 2600.0))   # Korshaven
	_exclusions.append(Vector3(25720.0, -84000.0, 2800.0))   # Valencroft City
	_exclusions.append(Vector3(15200.0, 91000.0, 2800.0))    # Aegis Megacity
	_exclusions.append(Vector3(6800.0, 83500.0, 3800.0))     # Aegis Container Port
	_exclusions.append(Vector3(-60280.0, -100000.0, 260.0))  # Valencroft Castle (keep surrounding hillside forested!)
	_exclusions.append(Vector3(39800.0, -2080.0, 620.0))     # Frostspine Mirror Lake Dam
	_exclusions.append(Vector3(-55908.0, -5952.0, 850.0))    # Ironhorn Canyon Arch Dam
	_exclusions.append(Vector3(4720.0, -142000.0, 1200.0))   # Valencroft Twin Dams

	if sh_foliage != null:
		_mm_pine = MultiMesh.new()
		_mm_pine.transform_format = MultiMesh.TRANSFORM_3D
		_mm_pine.use_colors = false
		_mm_pine.mesh = _make_tree_card_mesh(24.0, 34.0)
		_mm_pine.instance_count = MAX_PINES
		_mm_pine.visible_instance_count = 0
		_mmi_pine = _make_mmi("OuterRingPines", _mm_pine, _make_foliage_mat(sh_foliage, tex_pine, Color(0.56, 0.72, 0.54)), 4800.0)
		add_child(_mmi_pine)

		_mm_leaf = MultiMesh.new()
		_mm_leaf.transform_format = MultiMesh.TRANSFORM_3D
		_mm_leaf.use_colors = false
		_mm_leaf.mesh = _make_tree_card_mesh(28.0, 25.0)
		_mm_leaf.instance_count = MAX_LEAFS
		_mm_leaf.visible_instance_count = 0
		_mmi_leaf = _make_mmi("OuterRingBroadleaf", _mm_leaf, _make_foliage_mat(sh_foliage, tex_broadleaf, Color(0.56, 0.68, 0.44)), 4600.0)
		add_child(_mmi_leaf)

	_mm_rock = MultiMesh.new()
	_mm_rock.transform_format = MultiMesh.TRANSFORM_3D
	_mm_rock.use_colors = false
	_mm_rock.mesh = _make_boulder_mesh()
	_mm_rock.instance_count = MAX_ROCKS
	_mm_rock.visible_instance_count = 0
	_mmi_rock = _make_mmi("OuterRingBoulders", _mm_rock, _make_rock_mat(tex_cliff_alb, tex_cliff_nrm), 5400.0)
	add_child(_mmi_rock)


func _make_mmi(nm: String, mm: MultiMesh, mat: Material, vis_end: float) -> MultiMeshInstance3D:
	var mmi := MultiMeshInstance3D.new()
	mmi.name = nm
	mmi.multimesh = mm
	mmi.material_override = mat
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	mmi.extra_cull_margin = RADIUS_M + 1000.0
	mmi.visibility_range_end = vis_end
	return mmi


func _make_foliage_mat(sh: Shader, tex: Texture2D, tint: Color) -> ShaderMaterial:
	var sm := ShaderMaterial.new()
	sm.shader = sh
	sm.set_shader_parameter("foliage_tex", tex)
	sm.set_shader_parameter("tint_color", tint)
	sm.set_shader_parameter("normal_lift", 0.56)
	sm.set_shader_parameter("wind_strength", 0.14)
	return sm


func _make_rock_mat(tex_alb: Texture2D, tex_nrm: Texture2D) -> ShaderMaterial:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
uniform sampler2D rock_alb : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform vec3 rock_tint : source_color = vec3(0.46, 0.48, 0.47);
varying vec3 v_wp;
varying vec3 v_wn;
void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}
void fragment() {
	vec3 wn = abs(normalize(v_wn));
	vec3 w = pow(wn, vec3(3.0));
	w /= max(w.x + w.y + w.z, 0.0001);
	vec2 ux = v_wp.zy * 0.032;
	vec2 uy = v_wp.xz * 0.032;
	vec2 uz = v_wp.xy * 0.032;
	vec3 c = texture(rock_alb, ux).rgb * w.x + texture(rock_alb, uy).rgb * w.y + texture(rock_alb, uz).rgb * w.z;
	float lum = dot(c, vec3(0.2126, 0.7152, 0.0722));
	float m = clamp(0.82 + (lum - 0.145) * 3.4, 0.40, 1.48);
	// Slight mossy top weathering on flat faces
	float moss = smoothstep(0.68, 0.90, normalize(v_wn).y);
	ALBEDO = mix(rock_tint, vec3(0.18, 0.24, 0.14), moss * 0.28) * m;
	vec2 n = (texture(rock_nrm, ux).xy * 2.0 - 1.0) * w.x
		+ (texture(rock_nrm, uy).xy * 2.0 - 1.0) * w.y
		+ (texture(rock_nrm, uz).xy * 2.0 - 1.0) * w.z;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(n.x * 0.55, 0.0, n.y * 0.55, 0.0)).xyz);
	ROUGHNESS = 0.93;
	SPECULAR = 0.14;
}
"""
	var sm := ShaderMaterial.new()
	sm.shader = sh
	if tex_alb != null:
		sm.set_shader_parameter("rock_alb", tex_alb)
	if tex_nrm != null:
		sm.set_shader_parameter("rock_nrm", tex_nrm)
	return sm


func _make_tree_card_mesh(w: float, h: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var hw := w * 0.5
	for rot_deg in [0.0, 60.0, 120.0]:
		var basis := Basis(Vector3.UP, deg_to_rad(rot_deg))
		var p0 := basis * Vector3(-hw, -2.5, 0.0)
		var p1 := basis * Vector3(hw, -2.5, 0.0)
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


func _make_boulder_mesh() -> ArrayMesh:
	# Craggy faceted granite rock outcrop (Godot CW outward winding!)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rings := 5
	var segs := 8
	var grid: Array = []
	for ri in (rings + 1):
		var v := float(ri) / float(rings)
		var phi := lerpf(0.18, PI * 0.72, v)
		var row: Array[Vector3] = []
		for si in (segs + 1):
			var u := float(si % segs) / float(segs)
			var theta := u * TAU
			var dir := Vector3(sin(phi) * cos(theta), cos(phi) * 0.72, sin(phi) * sin(theta))
			var crag := 0.78 + 0.34 * sin(theta * 3.0 + phi * 2.1) + 0.18 * cos(theta * 5.0 - phi * 3.7)
			if ri == rings:
				dir.y = -0.35
			row.append(dir * crag)
		grid.append(row)
	for ri in rings:
		for si in segs:
			var p00: Vector3 = grid[ri][si]
			var p01: Vector3 = grid[ri][si + 1]
			var p10: Vector3 = grid[ri + 1][si]
			var p11: Vector3 = grid[ri + 1][si + 1]
			_add_outward_tri(st, p00, p01, p11)
			_add_outward_tri(st, p00, p11, p10)
	var top := Vector3(0.0, 0.78, 0.0)
	var bot := Vector3(0.0, -0.35, 0.0)
	for si in segs:
		var a: Vector3 = grid[0][si]
		var b: Vector3 = grid[0][si + 1]
		_add_outward_tri(st, top, a, b)
		var ba: Vector3 = grid[rings][si]
		var bb: Vector3 = grid[rings][si + 1]
		_add_outward_tri(st, bot, ba, bb)
	st.generate_normals()
	return st.commit()


func _add_outward_tri(st: SurfaceTool, a: Vector3, b: Vector3, c: Vector3) -> void:
	# Enforce outward clockwise winding in Godot regardless of parametric orientation
	var n := (c - a).cross(b - a)
	var mid := (a + b + c) / 3.0
	if n.dot(mid) < 0.0:
		st.add_vertex(a); st.add_vertex(c); st.add_vertex(b)
	else:
		st.add_vertex(a); st.add_vertex(b); st.add_vertex(c)


func _hash2(ix: int, iz: int) -> float:
	var n := float((ix * 374761393 + iz * 668265263) ^ ((ix * 1274126177) >> 3))
	return fposmod(sin(n * 0.00017) * 43758.5453, 1.0)


func _sample_outer_y(x: float, z: float) -> float:
	if x >= 12800.0 and x <= 74240.0 and z >= -30720.0 and z <= 30720.0:
		return _wc.sample_frostspine_y(x, z)
	if x >= -112800.0 and x <= -12800.0 and z >= -50000.0 and z <= 50000.0:
		return _wc.sample_ironhorn_y(x, z)
	if x >= -94280.0 and x <= 55720.0 and z >= -200000.0 and z <= -50000.0:
		return _wc.sample_valencroft_y(x, z)
	if x >= -12800.0 and x <= 107200.0 and z >= 50000.0 and z <= 170000.0:
		return _wc.sample_aegis_y(x, z)
	return -999.0


func _is_excluded(x: float, z: float) -> bool:
	if absf(x) <= 13200.0 and absf(z) <= 13200.0:
		return true
	for e in _exclusions:
		var dx := x - e.x
		var dz := z - e.y
		if dx * dx + dz * dz < e.z * e.z:
			return true
	return false


func _process(delta: float) -> void:
	if _wc == null:
		return
	var cam := get_viewport().get_camera_3d()
	if cam == null:
		return
	var cp := cam.global_position
	var c_xz := Vector2(cp.x, cp.z)
	if c_xz.distance_to(_last_anchor) >= REBUILD_DIST_M:
		_timer = 0.0
		_rebuild_around(cp)
		return
	_timer += delta
	if _timer < 0.25:
		return
	_timer = 0.0


func _rebuild_around(cp: Vector3) -> void:
	_last_anchor = Vector2(cp.x, cp.z)
	if absf(cp.x) <= 12800.0 and absf(cp.z) <= 12800.0:
		if _mm_pine != null: _mm_pine.visible_instance_count = 0
		if _mm_leaf != null: _mm_leaf.visible_instance_count = 0
		if _mm_rock != null: _mm_rock.visible_instance_count = 0
		return
	var cam_g := _sample_outer_y(cp.x, cp.z)
	if cam_g < -900.0 or (cp.y - maxf(cam_g, 0.0)) > 4200.0:
		if _mm_pine != null: _mm_pine.visible_instance_count = 0
		if _mm_leaf != null: _mm_leaf.visible_instance_count = 0
		if _mm_rock != null: _mm_rock.visible_instance_count = 0
		return

	var p_cnt := 0
	var l_cnt := 0
	var r_cnt := 0

	# 1. Dense trees ring (115 m cell jittered)
	var ix0 := int(floor((cp.x - RADIUS_M) / STEP_TREE_M))
	var ix1 := int(ceil((cp.x + RADIUS_M) / STEP_TREE_M))
	var iz0 := int(floor((cp.z - RADIUS_M) / STEP_TREE_M))
	var iz1 := int(ceil((cp.z + RADIUS_M) / STEP_TREE_M))
	var rad2 := RADIUS_M * RADIUS_M
	for iz in range(iz0, iz1 + 1):
		for ix in range(ix0, ix1 + 1):
			if p_cnt >= MAX_PINES and l_cnt >= MAX_LEAFS:
				break
			var h1 := _hash2(ix, iz)
			var h2 := _hash2(ix + 17, iz - 29)
			var wx := (float(ix) + h1) * STEP_TREE_M
			var wz := (float(iz) + h2) * STEP_TREE_M
			if (wx - cp.x) * (wx - cp.x) + (wz - cp.z) * (wz - cp.z) > rad2:
				continue
			if wz > 142000.0: # Skip Aegis Arctic ice sheet
				continue
			if _is_excluded(wx, wz):
				continue
			var h := _sample_outer_y(wx, wz)
			if h < 3.5 or h > 1780.0:
				continue
			var patch := 0.5 + 0.5 * sin(wx * 0.0014 + cos(wz * 0.0011) * 1.8)
			if patch < 0.28 and _hash2(ix * 3, iz * 5) > 0.25:
				continue
			var hx := _sample_outer_y(wx + 24.0, wz)
			var hz := _sample_outer_y(wx, wz + 24.0)
			var slope := Vector2(hx - h, hz - h).length() / 24.0
			if slope > 0.44:
				continue
			# Spawn 2-3 clustered grove trees per cell so forests read as natural groves instead of lonely pins
			var grove_n := 3 if patch > 0.62 else (2 if patch > 0.36 else 1)
			var is_broad := h < 320.0 and _hash2(ix + 5, iz + 9) > 0.62
			for gi in grove_n:
				var gx := wx + (_hash2(ix * 7 + gi * 13, iz * 11 - gi * 5) - 0.5) * 44.0
				var gz := wz + (_hash2(ix * 5 - gi * 19, iz * 17 + gi * 7) - 0.5) * 44.0
				var gh := _sample_outer_y(gx, gz)
				if gh < 3.5 or gh > 1780.0:
					continue
				var sc := lerpf(0.85, 1.72, _hash2(ix - 11 + gi * 3, iz + 41 - gi * 5))
				var yaw := _hash2(ix + 71 + gi * 23, iz - 13 + gi * 11) * TAU
				var xf := Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3(sc, sc, sc)), Vector3(gx, gh - 1.4, gz))
				if is_broad and l_cnt < MAX_LEAFS:
					_mm_leaf.set_instance_transform(l_cnt, xf)
					l_cnt += 1
				elif p_cnt < MAX_PINES:
					_mm_pine.set_instance_transform(p_cnt, xf)
					p_cnt += 1

	# 2. Jagged rock outcrops & granite boulders on slopes, ridges & coasts (breaks up smooth 120-293 m clay silhouettes!)
	var rx0 := int(floor((cp.x - RADIUS_M) / STEP_ROCK_M))
	var rx1 := int(ceil((cp.x + RADIUS_M) / STEP_ROCK_M))
	var rz0 := int(floor((cp.z - RADIUS_M) / STEP_ROCK_M))
	var rz1 := int(ceil((cp.z + RADIUS_M) / STEP_ROCK_M))
	for iz in range(rz0, rz1 + 1):
		for ix in range(rx0, rx1 + 1):
			if r_cnt >= MAX_ROCKS:
				break
			var h1 := _hash2(ix + 101, iz - 53)
			var h2 := _hash2(ix - 43, iz + 89)
			var wx := (float(ix) + h1) * STEP_ROCK_M
			var wz := (float(iz) + h2) * STEP_ROCK_M
			if (wx - cp.x) * (wx - cp.x) + (wz - cp.z) * (wz - cp.z) > rad2:
				continue
			if _is_excluded(wx, wz):
				continue
			var h := _sample_outer_y(wx, wz)
			if h < 1.5:
				continue
			if wz > 142000.0 and h < 45.0: # Keep flat Arctic ice shelf pristine!
				continue
			var hx := _sample_outer_y(wx + 28.0, wz)
			var hz := _sample_outer_y(wx, wz + 28.0)
			var slope := Vector2(hx - h, hz - h).length() / 28.0
			var is_coast := h < 22.0
			# Cap slope <= 0.42 so boulders never float off sheer vertical canyon/dam walls!
			if slope > 0.42 or (slope < 0.14 and not is_coast and _hash2(ix * 7, iz * 3) > 0.18):
				continue
			var sz_base := lerpf(10.0, 38.0, pow(_hash2(ix + 31, iz + 67), 1.4))
			var sx := sz_base * lerpf(0.85, 1.55, _hash2(ix - 7, iz - 19))
			var sy := sz_base * lerpf(0.45, 1.05, _hash2(ix + 47, iz - 37))
			var sz := sz_base * lerpf(0.85, 1.45, _hash2(ix + 13, iz + 23))
			var yaw := _hash2(ix - 91, iz + 17) * TAU
			var xf := Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3(sx, sy, sz)), Vector3(wx, h - sy * 0.62, wz))
			_mm_rock.set_instance_transform(r_cnt, xf)
			r_cnt += 1

	if _mm_pine != null: _mm_pine.visible_instance_count = p_cnt
	if _mm_leaf != null: _mm_leaf.visible_instance_count = l_cnt
	if _mm_rock != null: _mm_rock.visible_instance_count = r_cnt
