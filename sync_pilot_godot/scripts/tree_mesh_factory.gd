extends RefCounted
class_name TreeMeshFactory

# Procedural multi-part 3D tree kit (LOD0 close-up + LOD_far regional silhouettes).
# Uses pine_bough.png horizontally (UV.x=0 stem at trunk, UV.x=1 branch tip!) and
# broadleaf_cluster.png on overlapping arched cluster canopies + fluted bark trunks/limbs.
# Inner-crown AO is baked into vertex COLOR; MultiMesh instance colors multiply on top for natural variation.

static var _bark_pine_mat: StandardMaterial3D = null
static var _bark_birch_mat: StandardMaterial3D = null


static func _ensure_bark_mats() -> void:
	if _bark_pine_mat != null:
		return
	var cliff_nrm := load("res://assets/pbr_cc0/cliff_side/cliff_side_nor_gl_1k.png") as Texture2D
	_bark_pine_mat = StandardMaterial3D.new()
	_bark_pine_mat.albedo_color = Color(0.24, 0.16, 0.11)
	_bark_pine_mat.roughness = 0.94
	_bark_pine_mat.metallic_specular = 0.12
	if cliff_nrm != null:
		_bark_pine_mat.normal_enabled = true
		_bark_pine_mat.normal_texture = cliff_nrm
		_bark_pine_mat.normal_scale = 1.35
	_bark_pine_mat.uv1_scale = Vector3(3.5, 0.35, 3.5)

	_bark_birch_mat = StandardMaterial3D.new()
	_bark_birch_mat.albedo_color = Color(0.46, 0.43, 0.38)
	_bark_birch_mat.roughness = 0.90
	_bark_birch_mat.metallic_specular = 0.15
	if cliff_nrm != null:
		_bark_birch_mat.normal_enabled = true
		_bark_birch_mat.normal_texture = cliff_nrm
		_bark_birch_mat.normal_scale = 1.05
	_bark_birch_mat.uv1_scale = Vector3(2.8, 0.45, 2.8)


static func make_foliage_mat(
	sh_foliage: Shader,
	tex: Texture2D,
	tint: Color,
	wind_strength: float = 0.08,
	tree_h: float = 28.0
) -> ShaderMaterial:
	var sm := ShaderMaterial.new()
	sm.shader = sh_foliage
	sm.set_shader_parameter("foliage_tex", tex)
	sm.set_shader_parameter("tint_color", tint)
	sm.set_shader_parameter("normal_lift", 0.58)
	sm.set_shader_parameter("wind_strength", wind_strength)
	sm.set_shader_parameter("wind_height_scale", 1.0 / maxf(tree_h, 4.0))
	sm.set_shader_parameter("alpha_cutoff", 0.36)
	return sm


# Builds a 2-surface ArrayMesh (surface 0 = bark trunk/limbs, surface 1 = alpha-tested boughs/leaves).
# variant: 0=Alpine Spruce (tall narrow), 1=Coastal Douglas Fir (full), 2=Weathered Ridge Pine (asymmetric)
static func make_pine_lod0(variant: int, tex_pine: Texture2D, sh_foliage: Shader) -> ArrayMesh:
	_ensure_bark_mats()
	var rng := RandomNumberGenerator.new()
	rng.seed = 3100 + variant * 7919

	var height := 29.0 if variant == 0 else (25.5 if variant == 1 else 22.0)
	var base_rad := 7.4 if variant == 0 else (9.2 if variant == 1 else 8.2)
	var r_base := 0.54 if variant == 0 else (0.66 if variant == 1 else 0.60)
	var tiers := 13 if variant == 0 else (11 if variant == 1 else 9)
	var crown_start := height * (0.14 if variant == 0 else (0.16 if variant == 1 else 0.25))
	var lean_x := rng.randf_range(-0.35, 0.35) if variant != 2 else 1.25
	var lean_z := rng.randf_range(-0.35, 0.35) if variant != 2 else -0.55

	var st_bark := SurfaceTool.new()
	st_bark.begin(Mesh.PRIMITIVE_TRIANGLES)
	var st_leaf := SurfaceTool.new()
	st_leaf.begin(Mesh.PRIMITIVE_TRIANGLES)

	# 3-segment curved, flared trunk buried -2.2 m underground so slopes never float
	var pts: Array[Vector3] = [
		Vector3(0.0, -2.2, 0.0),
		Vector3(lean_x * 0.2, height * 0.28, lean_z * 0.2),
		Vector3(lean_x * 0.6, height * 0.64, lean_z * 0.6),
		Vector3(lean_x, height * 0.96, lean_z),
	]
	var rads := [r_base * 1.48, r_base * 0.78, r_base * 0.42, 0.09]
	for si in 3:
		_add_taper_tube(st_bark, pts[si], pts[si + 1], rads[si], rads[si + 1], 6, float(si) * 0.8)

	# Dead stub twigs on lower trunk for Weathered Ridge Pine close-up storytelling
	if variant == 2:
		for st_i in 2:
			var ang := rng.randf() * TAU
			var base_p := Vector3(lean_x * 0.14, rng.randf_range(3.2, 5.4), lean_z * 0.14)
			var tip_p := base_p + Vector3(cos(ang) * 2.4, rng.randf_range(-0.6, 0.3), sin(ang) * 2.4)
			_add_taper_tube(st_bark, base_p, tip_p, 0.16, 0.04, 4, 0.0)

	# Drooping V-folded bough whorls (golden-angle offset kills vertical stripes!)
	var golden := 2.3999632
	var phase := rng.randf() * TAU
	for ti in tiers:
		var u := float(ti) / float(maxi(tiers - 1, 1))
		var ty := lerpf(crown_start, height * 0.88, u)
		var trunk_c := _sample_trunk(pts, ty / height)
		var tier_len := base_rad * pow(1.0 - u * 0.78, 0.72) * rng.randf_range(0.92, 1.08)
		var n_br := (6 if u < 0.62 else 5) if variant != 2 else (5 if u < 0.55 else 4)
		var droop := lerpf(0.56, 0.22, u) * tier_len
		var hw := maxf(tier_len * 0.68, 2.05)
		for bi in n_br:
			var ang := phase + float(ti * 7 + bi) * (TAU / float(n_br)) + float(ti) * golden * 0.42 + rng.randf_range(-0.20, 0.20)
			var bl := tier_len * rng.randf_range(0.84, 1.15)
			var ao_in := lerpf(0.56, 0.76, u)
			var ao_out := lerpf(0.86, 1.14, u)
			var roll := rng.randf_range(-0.36, 0.36)
			_add_pine_bough_vfold(st_leaf, trunk_c, ang, bl, hw, droop, roll, ao_in, ao_out)
			# Angled intersecting needle fin on lower 75% whorls so side silhouettes read dense & layered
			if u < 0.78 and bi % 2 == 0:
				_add_pine_bough_vfold(st_leaf, trunk_c + Vector3(0.0, 0.55, 0.0), ang + 0.14, bl * 0.88, hw * 0.78, droop * 0.72, 0.58 if bi % 4 == 0 else -0.58, ao_in * 0.96, ao_out * 1.02)

	# Full crown leader needle spire (5 crossed upright tip fans so apex fills out naturally!)
	var apex_base: Vector3 = pts[3] - Vector3(0.0, height * 0.24, 0.0)
	for li in 5:
		var ang := phase + float(li) * (TAU / 5.0)
		var b_dir := Vector3(cos(ang) * 0.30, 0.95, sin(ang) * 0.30).normalized()
		var side := Vector3(-sin(ang), 0.0, cos(ang)) * 2.15
		var p_top: Vector3 = apex_base + b_dir * (height * 0.27)
		var c_lo := Color(0.74, 0.82, 0.70)
		var c_hi := Color(1.06, 1.12, 0.98)
		_add_leaf_quad(st_leaf, apex_base - side, apex_base + side, p_top + side * 0.28, p_top - side * 0.28,
			Vector2(0.05, 0.0), Vector2(0.05, 1.0), Vector2(1.0, 1.0), Vector2(1.0, 0.0),
			(b_dir + Vector3(0.0, 0.5, 0.0)).normalized(), c_lo, c_hi)

	var mesh := ArrayMesh.new()
	st_bark.generate_normals()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, st_bark.commit_to_arrays())
	mesh.surface_set_material(0, _bark_pine_mat)

	var leaf_mat := make_foliage_mat(sh_foliage, tex_pine, Color(0.78, 0.94, 0.68) if variant != 1 else Color(0.70, 0.88, 0.64), 0.065, height)
	leaf_mat.set_shader_parameter("normal_lift", 0.70)
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, st_leaf.commit_to_arrays())
	mesh.surface_set_material(1, leaf_mat)
	return mesh


# variant: 0=Oak/Maple (full dome + 4 main limbs), 1=Birch/Alder (slimmer airy crown)
static func make_broadleaf_lod0(variant: int, tex_leaf: Texture2D, sh_foliage: Shader) -> ArrayMesh:
	_ensure_bark_mats()
	var rng := RandomNumberGenerator.new()
	rng.seed = 9200 + variant * 4903

	var height := 20.5 if variant == 0 else 18.0
	var crown_r := 8.8 if variant == 0 else 6.6
	var r_base := 0.68 if variant == 0 else 0.44
	var fork_y := height * (0.28 if variant == 0 else 0.36)
	var bark_m := _bark_pine_mat if variant == 0 else _bark_birch_mat

	var st_bark := SurfaceTool.new()
	st_bark.begin(Mesh.PRIMITIVE_TRIANGLES)
	var st_leaf := SurfaceTool.new()
	st_leaf.begin(Mesh.PRIMITIVE_TRIANGLES)

	var base_p := Vector3(0.0, -2.2, 0.0)
	var fork_p := Vector3(rng.randf_range(-0.3, 0.3), fork_y, rng.randf_range(-0.3, 0.3))
	_add_taper_tube(st_bark, base_p, fork_p + Vector3(0.0, 1.1, 0.0), r_base * 1.42, r_base * 0.56, 6, 0.0)

	var n_limbs := 4 if variant == 0 else 3
	var phase := rng.randf() * TAU
	for li in n_limbs:
		var ang := phase + float(li) * (TAU / float(n_limbs)) + rng.randf_range(-0.25, 0.25)
		var out_r := crown_r * rng.randf_range(0.45, 0.66)
		var tip_y := height * rng.randf_range(0.60, 0.78)
		var limb_start := fork_p - Vector3(0.0, 0.45, 0.0)
		var tip := Vector3(cos(ang) * out_r, tip_y, sin(ang) * out_r) + Vector3(fork_p.x * 0.4, 0.0, fork_p.z * 0.4)
		_add_taper_tube(st_bark, limb_start, tip, r_base * 0.44, r_base * 0.14, 5, 0.6)

		# Mid-limb foliage collar so no limb looks bare sticking out of the crown
		var mid_l := limb_start.lerp(tip, 0.68)
		_add_broadleaf_cluster(st_leaf, mid_l, ang + 0.5, rng.randf_range(-0.25, 0.25), crown_r * 0.80, crown_r * 0.74, 0.52, 0.86)

		# 3-4 overlapping V-folded broadleaf cluster sprays around each main limb tip
		var n_cards := 4 if variant == 0 else 3
		for ci in n_cards:
			var c_ang := ang + rng.randf_range(-1.1, 1.1)
			var off := Vector3(rng.randf_range(-2.4, 2.4), rng.randf_range(-1.8, 2.2), rng.randf_range(-2.4, 2.4))
			var center := tip + off
			var cw := crown_r * rng.randf_range(0.80, 1.06)
			var ch := cw * rng.randf_range(0.86, 1.10)
			var ao_lo := clampf(0.50 + (center.y / height) * 0.28, 0.48, 0.82)
			var ao_hi := clampf(0.78 + (center.y / height) * 0.30, 0.74, 1.10)
			_add_broadleaf_cluster(st_leaf, center, c_ang, rng.randf_range(-0.35, 0.35), cw, ch, ao_lo, ao_hi)

	# Upper central crown dome + lower fork filler cluster hiding hard branch joins
	var top_p := Vector3(fork_p.x * 0.5, height * 0.83, fork_p.z * 0.5)
	_add_taper_tube(st_bark, fork_p, top_p - Vector3(0.0, 2.2, 0.0), r_base * 0.40, 0.12, 5, 0.4)
	_add_broadleaf_cluster(st_leaf, fork_p + Vector3(0.0, height * 0.22, 0.0), phase, 0.0, crown_r * 1.05, crown_r * 0.90, 0.50, 0.88)
	for ti in 3:
		var ang := phase + float(ti) * (TAU / 3.0) + 0.45
		_add_broadleaf_cluster(st_leaf, top_p + Vector3(cos(ang) * 1.6, rng.randf_range(-0.8, 0.9), sin(ang) * 1.6),
			ang, rng.randf_range(-0.2, 0.25), crown_r * 0.98, crown_r * 0.92, 0.68, 1.08)

	var mesh := ArrayMesh.new()
	st_bark.generate_normals()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, st_bark.commit_to_arrays())
	mesh.surface_set_material(0, bark_m)

	var tint := Color(0.60, 0.72, 0.46) if variant == 0 else Color(0.70, 0.78, 0.48)
	var leaf_mat := make_foliage_mat(sh_foliage, tex_leaf, tint, 0.095, height)
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, st_leaf.commit_to_arrays())
	mesh.surface_set_material(1, leaf_mat)
	return mesh


# Lightweight LOD1/LOD2 pine silhouette for distant regional scatter (3.6 - 60 km)
# Fixes the old vertical sideways pine_bough.png toothbrush bug across all 4 outer worlds!
static func make_pine_lod_far(w: float, h: float, tex_pine: Texture2D, sh_foliage: Shader, tint: Color) -> ArrayMesh:
	_ensure_bark_mats()
	var st_bark := SurfaceTool.new()
	st_bark.begin(Mesh.PRIMITIVE_TRIANGLES)
	var st_leaf := SurfaceTool.new()
	st_leaf.begin(Mesh.PRIMITIVE_TRIANGLES)
	_add_taper_tube(st_bark, Vector3(0.0, -2.5, 0.0), Vector3(0.0, h * 0.90, 0.0), maxf(w * 0.032, 0.45), 0.14, 5, 0.0)
	for ti in 7:
		var u := float(ti) / 6.0
		var ty := lerpf(h * 0.18, h * 0.82, u)
		var bl := w * 0.52 * lerpf(1.0, 0.34, u)
		var hw := maxf(bl * 0.72, 2.2)
		var droop := bl * lerpf(0.50, 0.18, u)
		for bi in 4:
			var ang := float(ti) * 1.15 + float(bi) * (TAU / 4.0)
			_add_pine_bough_vfold(st_leaf, Vector3(0.0, ty, 0.0), ang, bl, hw, droop, 0.25 if bi % 2 == 0 else -0.25, lerpf(0.56, 0.80, u), lerpf(0.88, 1.12, u))
	var mesh := ArrayMesh.new()
	st_bark.generate_normals()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, st_bark.commit_to_arrays())
	mesh.surface_set_material(0, _bark_pine_mat)
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, st_leaf.commit_to_arrays())
	var fmat := make_foliage_mat(sh_foliage, tex_pine, tint.lightened(0.18), 0.07, h)
	fmat.set_shader_parameter("normal_lift", 0.70)
	mesh.surface_set_material(1, fmat)
	return mesh


static func make_broadleaf_lod_far(w: float, h: float, tex_leaf: Texture2D, sh_foliage: Shader, tint: Color) -> ArrayMesh:
	_ensure_bark_mats()
	var st_bark := SurfaceTool.new()
	st_bark.begin(Mesh.PRIMITIVE_TRIANGLES)
	var st_leaf := SurfaceTool.new()
	st_leaf.begin(Mesh.PRIMITIVE_TRIANGLES)
	_add_taper_tube(st_bark, Vector3(0.0, -2.5, 0.0), Vector3(0.0, h * 0.48, 0.0), maxf(w * 0.036, 0.48), 0.22, 5, 0.0)
	for ti in 3:
		var ang := float(ti) * (TAU / 3.0)
		_add_broadleaf_cluster(st_leaf, Vector3(cos(ang) * w * 0.08, h * 0.54, sin(ang) * w * 0.08), ang, 0.0, w * 0.68, h * 0.78, 0.52, 1.02)
	var mesh := ArrayMesh.new()
	st_bark.generate_normals()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, st_bark.commit_to_arrays())
	mesh.surface_set_material(0, _bark_pine_mat)
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, st_leaf.commit_to_arrays())
	mesh.surface_set_material(1, make_foliage_mat(sh_foliage, tex_leaf, tint, 0.10, h))
	return mesh


static func _sample_trunk(pts: Array, t: float) -> Vector3:
	var ft := clampf(t, 0.0, 1.0) * float(pts.size() - 1)
	var idx := mini(int(floor(ft)), pts.size() - 2)
	var f := ft - float(idx)
	return (pts[idx] as Vector3).lerp(pts[idx + 1] as Vector3, f)


static func _add_pine_bough_vfold(
	st: SurfaceTool,
	root: Vector3,
	ang: float,
	length: float,
	hw: float,
	droop: float,
	roll: float,
	ao_in: float,
	ao_out: float
) -> void:
	var b_dir := Vector3(cos(ang), 0.0, sin(ang))
	var s_dir := Vector3(-sin(ang), 0.0, cos(ang))
	if absf(roll) > 0.001:
		var rb := Basis(b_dir, roll)
		s_dir = rb * s_dir
	var up_n := Vector3.UP.lerp(b_dir, 0.25).normalized()
	var mid := root + b_dir * (length * 0.55) - Vector3(0.0, droop * 0.25, 0.0)
	var tip := root + b_dir * length - Vector3(0.0, droop, 0.0)
	var v_lift := Vector3(0.0, hw * 0.22, 0.0)
	var v_drop := -s_dir * hw - Vector3(0.0, hw * 0.14, 0.0)
	var v_drop_r := s_dir * hw - Vector3(0.0, hw * 0.14, 0.0)
	var c_in := Color(ao_in, ao_in * 1.02, ao_in * 0.96)
	var c_mid := Color((ao_in + ao_out) * 0.5, (ao_in + ao_out) * 0.52, (ao_in + ao_out) * 0.48)
	var c_out := Color(ao_out, ao_out * 1.03, ao_out * 0.95)
	# Segment 1 (trunk -> mid): left half + right half (cupped V-fold, UV.x=0.04->0.55)
	_add_leaf_quad(st, root + v_drop * 0.72, root + v_lift * 0.75, mid + v_lift, mid + v_drop,
		Vector2(0.04, 0.08), Vector2(0.04, 0.50), Vector2(0.55, 0.50), Vector2(0.55, 0.0),
		(up_n - s_dir * 0.28).normalized(), c_in, c_mid)
	_add_leaf_quad(st, root + v_lift * 0.75, root + v_drop_r * 0.72, mid + v_drop_r, mid + v_lift,
		Vector2(0.04, 0.50), Vector2(0.04, 0.92), Vector2(0.55, 1.0), Vector2(0.55, 0.50),
		(up_n + s_dir * 0.28).normalized(), c_in, c_mid)
	# Segment 2 (mid -> tip): tapering tip (UV.x=0.55->1.0)
	_add_leaf_quad(st, mid + v_drop, mid + v_lift, tip + v_lift * 0.35, tip + v_drop * 0.55,
		Vector2(0.55, 0.0), Vector2(0.55, 0.50), Vector2(1.0, 0.50), Vector2(1.0, 0.05),
		(up_n - s_dir * 0.25).normalized(), c_mid, c_out)
	_add_leaf_quad(st, mid + v_lift, mid + v_drop_r, tip + v_drop_r * 0.55, tip + v_lift * 0.35,
		Vector2(0.55, 0.50), Vector2(0.55, 1.0), Vector2(1.0, 0.95), Vector2(1.0, 0.50),
		(up_n + s_dir * 0.25).normalized(), c_mid, c_out)


static func _add_broadleaf_cluster(
	st: SurfaceTool,
	center: Vector3,
	yaw: float,
	tilt: float,
	w: float,
	h: float,
	ao_lo: float,
	ao_hi: float
) -> void:
	var basis := Basis(Vector3.UP, yaw) * Basis(Vector3.RIGHT, tilt)
	var hw := w * 0.5
	var hh := h * 0.5
	# Crossed cupped 2-plane canopy spray so silhouette stays spherical from pilot aerial + ground views
	for sub in [0.0, 68.0]:
		var b := basis * Basis(Vector3.UP, deg_to_rad(sub))
		var p_l := center + b * Vector3(-hw, -hh, -hw * 0.14)
		var p_m := center + b * Vector3(0.0, -hh * 0.85, hw * 0.16)
		var p_r := center + b * Vector3(hw, -hh, -hw * 0.14)
		var t_l := center + b * Vector3(-hw, hh, -hw * 0.14)
		var t_m := center + b * Vector3(0.0, hh, hw * 0.16)
		var t_r := center + b * Vector3(hw, hh, -hw * 0.14)
		var n1 := (b * Vector3(-0.22, 0.35, 1.0)).normalized()
		var n2 := (b * Vector3(0.22, 0.35, 1.0)).normalized()
		var c_lo := Color(ao_lo, ao_lo * 1.02, ao_lo * 0.92)
		var c_hi := Color(ao_hi, ao_hi * 1.04, ao_hi * 0.90)
		_add_leaf_quad(st, p_l, p_m, t_m, t_l, Vector2(0.0, 1.0), Vector2(0.5, 1.0), Vector2(0.5, 0.0), Vector2(0.0, 0.0), n1, c_lo, c_hi)
		_add_leaf_quad(st, p_m, p_r, t_r, t_m, Vector2(0.5, 1.0), Vector2(1.0, 1.0), Vector2(1.0, 0.0), Vector2(0.5, 0.0), n2, c_lo, c_hi)


static func _add_leaf_quad(
	st: SurfaceTool,
	a: Vector3, b: Vector3, c: Vector3, d: Vector3,
	ua: Vector2, ub: Vector2, uc: Vector2, ud: Vector2,
	n: Vector3, c_ab: Color, c_cd: Color
) -> void:
	st.set_color(c_ab); st.set_normal(n); st.set_uv(ua); st.add_vertex(a)
	st.set_color(c_ab); st.set_normal(n); st.set_uv(ub); st.add_vertex(b)
	st.set_color(c_cd); st.set_normal(n); st.set_uv(uc); st.add_vertex(c)
	st.set_color(c_ab); st.set_normal(n); st.set_uv(ua); st.add_vertex(a)
	st.set_color(c_cd); st.set_normal(n); st.set_uv(uc); st.add_vertex(c)
	st.set_color(c_cd); st.set_normal(n); st.set_uv(ud); st.add_vertex(d)


static func _add_taper_tube(
	st: SurfaceTool,
	p_bot: Vector3,
	p_top: Vector3,
	r_bot: float,
	r_top: float,
	segs: int,
	v_off: float
) -> void:
	var axis := (p_top - p_bot)
	var len_m := axis.length()
	if len_m < 0.01:
		return
	var up := axis / len_m
	var ref := Vector3.RIGHT if absf(up.x) < 0.85 else Vector3.FORWARD
	var tx := up.cross(ref).normalized()
	var tz := up.cross(tx).normalized()
	var v1 := v_off + len_m * 0.25
	for i in segs:
		var a0 := float(i) / float(segs) * TAU
		var a1 := float(i + 1) / float(segs) * TAU
		var u0 := float(i) / float(segs)
		var u1 := float(i + 1) / float(segs)
		var d0 := tx * cos(a0) + tz * sin(a0)
		var d1 := tx * cos(a1) + tz * sin(a1)
		var v_b0 := p_bot + d0 * r_bot
		var v_b1 := p_bot + d1 * r_bot
		var v_t1 := p_top + d1 * r_top
		var v_t0 := p_top + d0 * r_top
		var desired := (d0 + d1) * 0.5
		var n := (v_t1 - v_b0).cross(v_b1 - v_b0)
		if n.dot(desired) < 0.0:
			st.set_uv(Vector2(u0, v_off)); st.add_vertex(v_b0)
			st.set_uv(Vector2(u0, v1)); st.add_vertex(v_t0)
			st.set_uv(Vector2(u1, v1)); st.add_vertex(v_t1)
			st.set_uv(Vector2(u0, v_off)); st.add_vertex(v_b0)
			st.set_uv(Vector2(u1, v1)); st.add_vertex(v_t1)
			st.set_uv(Vector2(u1, v_off)); st.add_vertex(v_b1)
		else:
			st.set_uv(Vector2(u0, v_off)); st.add_vertex(v_b0)
			st.set_uv(Vector2(u1, v_off)); st.add_vertex(v_b1)
			st.set_uv(Vector2(u1, v1)); st.add_vertex(v_t1)
			st.set_uv(Vector2(u0, v_off)); st.add_vertex(v_b0)
			st.set_uv(Vector2(u1, v1)); st.add_vertex(v_t1)
			st.set_uv(Vector2(u0, v1)); st.add_vertex(v_t0)
