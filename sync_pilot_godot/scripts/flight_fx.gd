extends Node3D
class_name FlightFX

# Physically gated visual FX (zero fake spam — every cue driven by live JSBSim telemetry):
# - Main-gear touchdown tire smoke puffs (only on airborne -> ground WOW transition)
# - Persistent dark rubber skid mark decals on runway at touchdown (ring-buffered 24 pairs)
# - Tailstrike amber sparks (strictly gated on real tailstrike event!)
# - F-16C shock-diamond afterburner plasma plume + warm tail/runway OmniLight3D (thr > 0.80)
# - Exhaust heat-haze refractive shimmer cones (F-16 nozzle & A320neo LEAP-1A, QualityGovernor-gated)
# - Wingtip vortex ribbon trails (strictly gated on |aoaDeg| > 6.5 or nz_g > 1.8 while airborne)
# - F-16C transonic Prandtl-Glauert condensation vapor cone (Mach 0.94..1.06)
# - Low-altitude coastal ocean spray mist (challenge_strip_v1, x < -820, agl < 18 m, speed > 25 m/s)

const MAX_SKIDS := 24
const TRAIL_MAX_PTS := 30

var skid_mesh: QuadMesh
var skid_mat: StandardMaterial3D
var smoke_mesh: SphereMesh
var smoke_puff_mesh: QuadMesh
var smoke_mat: Material
var spark_mat: StandardMaterial3D
var skids: Array[MeshInstance3D] = []
var skid_idx := 0
var prev_on_ground := true
var last_landing_t := -1.0

var _bound_aircraft: Node3D = null
var _bound_id := ""
var _ab_mesh: MeshInstance3D = null
var _ab_mat: ShaderMaterial = null
var _ab_light: OmniLight3D = null
var _haze_nodes: Array[MeshInstance3D] = []
var _haze_mat: ShaderMaterial = null
var _vapor_mesh: MeshInstance3D = null
var _vapor_mat: ShaderMaterial = null
var _trail_l: MeshInstance3D = null
var _trail_r: MeshInstance3D = null
var _trail_l_im: ImmediateMesh = null
var _trail_r_im: ImmediateMesh = null
var _trail_pts_l: Array[Vector3] = []
var _trail_pts_r: Array[Vector3] = []
var _trail_mat: StandardMaterial3D = null
var _spray_fx: CPUParticles3D = null
var _spray_mat: StandardMaterial3D = null
var _low_tier := false


func _ready() -> void:
	skid_mesh = QuadMesh.new()
	skid_mesh.size = Vector2(5.5, 0.52)
	skid_mat = StandardMaterial3D.new()
	skid_mat.albedo_color = Color(0.03, 0.03, 0.035, 0.62)
	skid_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	skid_mat.roughness = 0.92
	skid_mat.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED

	smoke_mesh = SphereMesh.new()
	smoke_mesh.radius = 0.55
	smoke_mesh.height = 1.1
	smoke_mesh.radial_segments = 12
	smoke_mesh.rings = 6
	smoke_puff_mesh = QuadMesh.new()
	smoke_puff_mesh.size = Vector2(2.6, 2.6)
	var sh_smoke := load("res://shaders/volumetric_smoke.gdshader") as Shader
	if sh_smoke != null:
		var sm := ShaderMaterial.new()
		sm.shader = sh_smoke
		var fn := FastNoiseLite.new()
		fn.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
		fn.fractal_type = FastNoiseLite.FRACTAL_FBM
		fn.fractal_octaves = 4
		fn.frequency = 0.024
		var ctex := NoiseTexture2D.new()
		ctex.width = 128
		ctex.height = 128
		ctex.seamless = true
		ctex.seamless_blend_skirt = 0.18
		ctex.noise = fn
		sm.set_shader_parameter("cloud_tex", ctex)
		sm.set_shader_parameter("has_cloud_tex", 1.0)
		smoke_mat = sm
	else:
		var fb := StandardMaterial3D.new()
		fb.albedo_color = Color(0.88, 0.88, 0.90, 0.42)
		fb.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		fb.roughness = 1.0
		fb.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
		smoke_mat = fb

	spark_mat = StandardMaterial3D.new()
	spark_mat.albedo_color = Color(1.0, 0.62, 0.16, 1.0)
	spark_mat.emission_enabled = true
	spark_mat.emission = Color(1.0, 0.55, 0.12)
	spark_mat.emission_energy_multiplier = 4.0
	spark_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	var sh_ab := load("res://shaders/afterburner_plume.gdshader") as Shader
	if sh_ab != null:
		_ab_mat = ShaderMaterial.new()
		_ab_mat.shader = sh_ab
	var sh_haze := load("res://shaders/heat_haze.gdshader") as Shader
	if sh_haze != null:
		_haze_mat = ShaderMaterial.new()
		_haze_mat.shader = sh_haze
	var sh_vap := load("res://shaders/vapor_cone.gdshader") as Shader
	if sh_vap != null:
		_vapor_mat = ShaderMaterial.new()
		_vapor_mat.shader = sh_vap

	_trail_mat = StandardMaterial3D.new()
	_trail_mat.vertex_color_use_as_albedo = true
	_trail_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_trail_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_trail_mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	_trail_mat.no_depth_test = false

	_trail_l_im = ImmediateMesh.new()
	_trail_l = MeshInstance3D.new()
	_trail_l.name = "WingtipTrail_L"
	_trail_l.mesh = _trail_l_im
	_trail_l.material_override = _trail_mat
	_trail_l.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_trail_l.visible = false
	add_child(_trail_l)

	_trail_r_im = ImmediateMesh.new()
	_trail_r = MeshInstance3D.new()
	_trail_r.name = "WingtipTrail_R"
	_trail_r.mesh = _trail_r_im
	_trail_r.material_override = _trail_mat
	_trail_r.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_trail_r.visible = false
	add_child(_trail_r)

	_spray_mat = StandardMaterial3D.new()
	_spray_mat.albedo_color = Color(0.86, 0.91, 0.95, 0.28)
	_spray_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_spray_mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL
	_spray_fx = CPUParticles3D.new()
	_spray_fx.name = "OceanSprayMist"
	_spray_fx.emitting = false
	_spray_fx.amount = 24
	_spray_fx.lifetime = 1.15
	_spray_fx.mesh = smoke_mesh
	_spray_fx.material_override = _spray_mat
	_spray_fx.direction = Vector3(0.0, 1.0, 0.0)
	_spray_fx.spread = 70.0
	_spray_fx.initial_velocity_min = 3.0
	_spray_fx.initial_velocity_max = 8.0
	_spray_fx.gravity = Vector3(0.0, -4.5, 0.0)
	_spray_fx.scale_amount_min = 1.4
	_spray_fx.scale_amount_max = 4.2
	add_child(_spray_fx)

	var gov := get_node_or_null("/root/QualityGovernor")
	if gov != null:
		_low_tier = int(gov.get("tier")) == 0
		if gov.has_signal("tier_changed"):
			gov.connect("tier_changed", func(t: int): _low_tier = (t == 0))


func reset_fx() -> void:
	prev_on_ground = true
	last_landing_t = -1.0
	_clear_trails()
	if _spray_fx != null:
		_spray_fx.emitting = false


func _clear_trails() -> void:
	_trail_pts_l.clear()
	_trail_pts_r.clear()
	if _trail_l_im != null: _trail_l_im.clear_surfaces()
	if _trail_r_im != null: _trail_r_im.clear_surfaces()
	if _trail_l != null: _trail_l.visible = false
	if _trail_r != null: _trail_r.visible = false


func _unbind_aircraft_fx() -> void:
	for n in _haze_nodes:
		if is_instance_valid(n): n.queue_free()
	_haze_nodes.clear()
	if is_instance_valid(_ab_mesh): _ab_mesh.queue_free()
	if is_instance_valid(_ab_light): _ab_light.queue_free()
	if is_instance_valid(_vapor_mesh): _vapor_mesh.queue_free()
	_ab_mesh = null
	_ab_light = null
	_vapor_mesh = null
	_bound_aircraft = null
	_bound_id = ""
	_clear_trails()


func _ensure_aircraft_fx(aircraft_node: Node3D, aircraft_id: String) -> void:
	if aircraft_node == null or (aircraft_node == _bound_aircraft and aircraft_id == _bound_id):
		return
	_unbind_aircraft_fx()
	_bound_aircraft = aircraft_node
	_bound_id = aircraft_id

	if aircraft_id == "f16":
		# Tapered shock-diamond afterburner cone + warm tail/runway OmniLight3D
		if _ab_mat != null:
			var cm := CylinderMesh.new()
			cm.top_radius = 0.08
			cm.bottom_radius = 0.42
			cm.height = 4.2
			cm.radial_segments = 16
			cm.rings = 8
			cm.cap_top = false
			cm.cap_bottom = false
			_ab_mesh = MeshInstance3D.new()
			_ab_mesh.name = "FX_F16_Afterburner"
			_ab_mesh.mesh = cm
			_ab_mesh.material_override = _ab_mat
			_ab_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			# Rotate -90 deg X so Cylinder +Y tip points +Z aft
			_ab_mesh.rotation = Vector3(PI * 0.5, 0.0, 0.0)
			_ab_mesh.position = Vector3(0.0, 1.62, 9.05)
			_ab_mesh.visible = false
			aircraft_node.add_child(_ab_mesh)
		_ab_light = OmniLight3D.new()
		_ab_light.name = "FX_F16_AfterburnerLight"
		_ab_light.light_color = Color(1.0, 0.54, 0.16)
		_ab_light.light_energy = 0.0
		_ab_light.omni_range = 18.0
		_ab_light.omni_attenuation = 1.6
		_ab_light.shadow_enabled = false
		_ab_light.position = Vector3(0.0, 1.62, 8.2)
		_ab_light.visible = false
		aircraft_node.add_child(_ab_light)
		if _haze_mat != null:
			_add_haze_cone(aircraft_node, Vector3(0.0, 1.62, 9.35), 0.58, 0.92, 4.6)
		if _vapor_mat != null:
			var vm := CylinderMesh.new()
			vm.top_radius = 0.70
			vm.bottom_radius = 3.55
			vm.height = 3.8
			vm.radial_segments = 24
			vm.cap_top = false
			vm.cap_bottom = false
			_vapor_mesh = MeshInstance3D.new()
			_vapor_mesh.name = "FX_F16_VaporCone"
			_vapor_mesh.mesh = vm
			_vapor_mesh.material_override = _vapor_mat
			_vapor_mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			_vapor_mesh.rotation = Vector3(-PI * 0.5, 0.0, 0.0)
			_vapor_mesh.position = Vector3(0.0, 1.62, 2.25)
			_vapor_mesh.visible = false
			aircraft_node.add_child(_vapor_mesh)
	elif aircraft_id == "a320" or aircraft_id == "a320neo":
		if _haze_mat != null:
			_add_haze_cone(aircraft_node, Vector3(-5.75, -2.26, 3.65), 0.85, 1.35, 5.2)
			_add_haze_cone(aircraft_node, Vector3(5.75, -2.26, 3.65), 0.85, 1.35, 5.2)


func _add_haze_cone(parent: Node3D, pos: Vector3, r_start: float, r_end: float, length: float) -> void:
	var cm := CylinderMesh.new()
	cm.top_radius = r_end
	cm.bottom_radius = r_start
	cm.height = length
	cm.radial_segments = 12
	cm.cap_top = false
	cm.cap_bottom = false
	var mi := MeshInstance3D.new()
	mi.mesh = cm
	var mat_dup := _haze_mat.duplicate() as ShaderMaterial
	mat_dup.set_shader_parameter("cone_half_h", length * 0.5)
	mi.material_override = mat_dup
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.rotation = Vector3(PI * 0.5, 0.0, 0.0)
	mi.position = pos
	mi.visible = false
	parent.add_child(mi)
	_haze_nodes.append(mi)


func clear_skids() -> void:
	for s in skids:
		if is_instance_valid(s):
			s.queue_free()
	skids.clear()
	skid_idx = 0


func update_fx(
	aircraft_id: String,
	pos: Vector3,
	heading_rad: float,
	speed_mps: float,
	on_ground: bool,
	last_landing: Variant,
	ground_y := 0.105,
	aircraft_node: Node3D = null,
	aoa_deg := 0.0,
	nz_g := 1.0,
	throttle01 := 0.0,
	agl_m := 0.0,
	alt_msl_m := 0.0,
	airport_id := ""
) -> void:
	var is_airliner := (aircraft_id == "a320" or aircraft_id == "a320neo")
	var is_f16 := (aircraft_id == "f16")
	var track_half := 3.67 if is_airliner else (1.185 if is_f16 else 1.486)
	var is_new_touchdown := on_ground and not prev_on_ground and speed_mps > 12.0
	prev_on_ground = on_ground

	if is_new_touchdown:
		var rgt := Basis(Vector3.UP, heading_rad) * Vector3(1.0, 0.0, 0.0)
		var aft_dir := Basis(Vector3.UP, heading_rad) * Vector3(0.0, 0.0, 1.0)
		var g_pos := Vector3(pos.x, ground_y + 0.025, pos.z)
		_spawn_smoke(g_pos + rgt * track_half, 1.3 if is_airliner else 0.7, aft_dir)
		_spawn_smoke(g_pos - rgt * track_half, 1.3 if is_airliner else 0.7, aft_dir)
		_spawn_skid(g_pos + rgt * track_half, heading_rad, is_airliner)
		_spawn_skid(g_pos - rgt * track_half, heading_rad, is_airliner)

	if last_landing is Dictionary and bool(last_landing.get("tailstrike", false)):
		var lt := float(last_landing.get("t", -1.0))
		if lt != last_landing_t:
			last_landing_t = lt
			if str(last_landing.get("rating", "")) == "CRASH" and last_landing.has("impactPoint"):
				var ip: Array = last_landing["impactPoint"]
				var hit_pos := Vector3(float(ip[0]), float(ip[1]), float(ip[2]))
				_spawn_sparks(hit_pos)
				_spawn_smoke(hit_pos, 2.2)
			else:
				var aft := Basis(Vector3.UP, heading_rad) * Vector3(0.0, 0.0, 14.0 if is_airliner else 3.6)
				_spawn_sparks(Vector3(pos.x, ground_y + 0.14, pos.z) + aft)

	# --- Physically gated jet / aero FX ---
	_ensure_aircraft_fx(aircraft_node, aircraft_id)
	var ab_amt := clampf((throttle01 - 0.80) / 0.20, 0.0, 1.0) if is_f16 else 0.0
	if is_instance_valid(_ab_mesh) and _ab_mat != null:
		_ab_mesh.visible = (ab_amt > 0.02)
		if _ab_mesh.visible:
			var sc_len := 0.65 + 0.72 * ab_amt
			var sc_rad := 0.82 + 0.22 * ab_amt
			_ab_mesh.scale = Vector3(sc_rad, sc_len, sc_rad)
			_ab_mesh.position = Vector3(0.0, 1.62, 6.95 + 2.1 * sc_len)
			_ab_mat.set_shader_parameter("ab_amount", ab_amt)
			_ab_mat.set_shader_parameter("speed_flicker", clampf(speed_mps / 180.0, 0.4, 2.0))
	if is_instance_valid(_ab_light):
		_ab_light.visible = (ab_amt > 0.02 and not _low_tier)
		_ab_light.light_energy = ab_amt * 14.0

	var haze_amt := 0.0
	if not _low_tier and (is_f16 or is_airliner) and throttle01 > 0.15:
		haze_amt = clampf((throttle01 - 0.12) * 1.15, 0.0, 1.0) * (1.0 - smoothstep(45.0, 145.0, speed_mps))
	if _haze_mat != null:
		_haze_mat.set_shader_parameter("haze_strength", haze_amt)
	for hn in _haze_nodes:
		if is_instance_valid(hn):
			hn.visible = (haze_amt > 0.02)
			if hn.material_override is ShaderMaterial:
				(hn.material_override as ShaderMaterial).set_shader_parameter("haze_strength", haze_amt)

	# ISA speed-of-sound approximation for live Mach Prandtl-Glauert vapor cone
	if is_instance_valid(_vapor_mesh) and _vapor_mat != null:
		var temp_k := maxf(216.65, 288.15 - 0.0065 * clampf(alt_msl_m, 0.0, 11000.0))
		var mach := speed_mps / sqrt(1.4 * 287.05 * temp_k)
		var vap_w := 0.0
		if not on_ground and mach > 0.93 and mach < 1.07:
			vap_w = sin(clampf((mach - 0.93) / 0.14, 0.0, 1.0) * PI)
		_vapor_mesh.visible = (vap_w > 0.03)
		if _vapor_mesh.visible:
			_vapor_mat.set_shader_parameter("vapor_amount", vap_w)

	# AoA / G-load gated wingtip vortex ribbons
	var trail_on := (not on_ground) and (not _low_tier) and aircraft_node != null and speed_mps > 35.0 and (is_f16 or is_airliner) and (absf(aoa_deg) > 6.5 or nz_g > 1.8)
	if trail_on:
		var intensity := clampf(maxf((absf(aoa_deg) - 6.5) / 10.0, (nz_g - 1.8) / 3.0), 0.0, 1.0)
		var tip_l_loc := Vector3(-4.70, 1.60, 3.96) if is_f16 else Vector3(-17.21, 0.15, 4.75)
		var tip_r_loc := Vector3(4.70, 1.60, 3.96) if is_f16 else Vector3(17.21, 0.15, 4.75)
		_trail_pts_l.push_back(aircraft_node.to_global(tip_l_loc))
		_trail_pts_r.push_back(aircraft_node.to_global(tip_r_loc))
		while _trail_pts_l.size() > TRAIL_MAX_PTS:
			_trail_pts_l.pop_front()
		while _trail_pts_r.size() > TRAIL_MAX_PTS:
			_trail_pts_r.pop_front()
		var cam_p := get_viewport().get_camera_3d().global_position if get_viewport().get_camera_3d() != null else pos
		_rebuild_trail_mesh(_trail_l_im, _trail_pts_l, cam_p, intensity, 0.14 if is_f16 else 0.24)
		_rebuild_trail_mesh(_trail_r_im, _trail_pts_r, cam_p, intensity, 0.14 if is_f16 else 0.24)
		_trail_l.visible = _trail_pts_l.size() >= 2
		_trail_r.visible = _trail_pts_r.size() >= 2
	elif not _trail_pts_l.is_empty():
		_trail_pts_l.pop_front()
		if not _trail_pts_r.is_empty():
			_trail_pts_r.pop_front()
		if _trail_pts_l.size() < 2:
			_clear_trails()
		else:
			var cam_p2 := get_viewport().get_camera_3d().global_position if get_viewport().get_camera_3d() != null else pos
			_rebuild_trail_mesh(_trail_l_im, _trail_pts_l, cam_p2, 0.35, 0.14 if is_f16 else 0.24)
			_rebuild_trail_mesh(_trail_r_im, _trail_pts_r, cam_p2, 0.35, 0.14 if is_f16 else 0.24)

	# Low-altitude coastal water spray mist (strictly over water on Challenge Strip)
	if _spray_fx != null:
		var over_water := (airport_id == "challenge_strip_v1") and pos.x < -820.0
		var spray_on := over_water and (not on_ground) and (not _low_tier) and agl_m < 18.0 and speed_mps > 25.0
		_spray_fx.emitting = spray_on
		if spray_on:
			_spray_fx.global_position = Vector3(pos.x, -47.6, pos.z)


func _rebuild_trail_mesh(im: ImmediateMesh, pts: Array[Vector3], cam_pos: Vector3, intensity: float, half_w: float) -> void:
	im.clear_surfaces()
	var cnt := pts.size()
	if cnt < 2:
		return
	im.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	for i in cnt:
		var p := pts[i]
		var tang := (pts[min(i + 1, cnt - 1)] - pts[max(i - 1, 0)]).normalized()
		if tang.length_squared() < 1e-4:
			tang = Vector3.FORWARD
		var to_cam := (cam_pos - p).normalized()
		var side := tang.cross(to_cam).normalized()
		if side.length_squared() < 1e-4:
			side = Vector3.RIGHT
		var t := float(i) / float(cnt - 1)
		var alpha := t * t * intensity * 0.42
		var col := Color(0.94, 0.96, 1.0, alpha)
		im.surface_set_color(col)
		im.surface_add_vertex(p - side * (half_w * (0.4 + 0.6 * t)))
		im.surface_set_color(col)
		im.surface_add_vertex(p + side * (half_w * (0.4 + 0.6 * t)))
	im.surface_end()


func _spawn_smoke(at: Vector3, scale_mul: float, aft_dir := Vector3(0.0, 0.0, 1.0)) -> void:
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.explosiveness = 0.72
	p.amount = 18
	p.lifetime = 1.85
	p.mesh = smoke_puff_mesh if smoke_puff_mesh != null else smoke_mesh
	p.material_override = smoke_mat
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
	p.emission_box_extents = Vector3(0.85 * scale_mul, 0.18, 0.85 * scale_mul)
	p.direction = (aft_dir * 0.82 + Vector3(0.0, 0.24, 0.0)).normalized()
	p.spread = 48.0
	p.initial_velocity_min = 1.6 * scale_mul
	p.initial_velocity_max = 5.4 * scale_mul
	p.damping_min = 1.8
	p.damping_max = 3.2
	p.gravity = Vector3(0.0, 0.42, 0.0)
	p.scale_amount_min = 0.65 * scale_mul
	p.scale_amount_max = 1.35 * scale_mul
	var sc_curve := Curve.new()
	sc_curve.add_point(Vector2(0.0, 0.45))
	sc_curve.add_point(Vector2(0.28, 1.0))
	sc_curve.add_point(Vector2(1.0, 1.65))
	p.scale_amount_curve = sc_curve
	var ramp := Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, 0.15, 0.55, 1.0])
	ramp.colors = PackedColorArray([Color(1.0, 1.0, 1.0, 0.92), Color(0.95, 0.96, 0.98, 0.74), Color(0.89, 0.91, 0.94, 0.30), Color(0.85, 0.87, 0.91, 0.0)])
	p.color_ramp = ramp
	add_child(p)
	p.global_position = at + Vector3(0.0, 0.75 * scale_mul, 0.0)
	p.emitting = true
	get_tree().create_timer(2.2).timeout.connect(func():
		if is_instance_valid(p):
			p.queue_free()
	)


func _spawn_sparks(at: Vector3) -> void:
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.explosiveness = 0.95
	p.amount = 22
	p.lifetime = 0.65
	var m := BoxMesh.new()
	m.size = Vector3(0.08, 0.08, 0.38)
	p.mesh = m
	p.material_override = spark_mat
	p.direction = Vector3(0.0, 0.35, 1.0)
	p.spread = 55.0
	p.initial_velocity_min = 6.0
	p.initial_velocity_max = 16.0
	p.gravity = Vector3(0.0, -9.8, 0.0)
	add_child(p)
	p.global_position = at
	p.emitting = true
	get_tree().create_timer(1.2).timeout.connect(func():
		if is_instance_valid(p):
			p.queue_free()
	)


func _spawn_skid(at: Vector3, heading_rad: float, is_heavy: bool) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = skid_mesh
	mi.material_override = skid_mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.rotation = Vector3(-PI * 0.5, heading_rad + PI * 0.5, 0.0)
	mi.scale = Vector3(1.5 if is_heavy else 0.75, 1.35 if is_heavy else 0.75, 1.0)
	add_child(mi)
	mi.global_position = at
	if skids.size() < MAX_SKIDS:
		skids.append(mi)
	else:
		if is_instance_valid(skids[skid_idx]):
			skids[skid_idx].queue_free()
		skids[skid_idx] = mi
		skid_idx = (skid_idx + 1) % MAX_SKIDS
