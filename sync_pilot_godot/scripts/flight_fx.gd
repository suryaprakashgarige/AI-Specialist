extends Node3D
class_name FlightFX

# Physically gated visual FX (per Videos #07, #08, #05 — zero fake spam!):
# - Main-gear touchdown tire smoke puffs (only on airborne -> ground WOW transition)
# - Persistent dark rubber skid mark decals on runway at touchdown (ring-buffered 24 pairs)
# - Tailstrike amber sparks (strictly gated on real tailstrike event!)

const MAX_SKIDS := 24

var skid_mesh: QuadMesh
var skid_mat: StandardMaterial3D
var smoke_mesh: SphereMesh
var smoke_mat: StandardMaterial3D
var spark_mat: StandardMaterial3D
var skids: Array[MeshInstance3D] = []
var skid_idx := 0
var prev_on_ground := true
var last_landing_t := -1.0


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
	smoke_mesh.radial_segments = 8
	smoke_mesh.rings = 4
	smoke_mat = StandardMaterial3D.new()
	smoke_mat.albedo_color = Color(0.88, 0.88, 0.90, 0.42)
	smoke_mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	smoke_mat.roughness = 1.0
	smoke_mat.shading_mode = BaseMaterial3D.SHADING_MODE_PER_PIXEL

	spark_mat = StandardMaterial3D.new()
	spark_mat.albedo_color = Color(1.0, 0.62, 0.16, 1.0)
	spark_mat.emission_enabled = true
	spark_mat.emission = Color(1.0, 0.55, 0.12)
	spark_mat.emission_energy_multiplier = 4.0
	spark_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED


func reset_fx() -> void:
	prev_on_ground = true
	last_landing_t = -1.0


func clear_skids() -> void:
	for s in skids:
		if is_instance_valid(s):
			s.queue_free()
	skids.clear()
	skid_idx = 0


func update_fx(aircraft_id: String, pos: Vector3, heading_rad: float, speed_mps: float, on_ground: bool, last_landing: Variant, ground_y := 0.105) -> void:
	var is_airliner := (aircraft_id == "a320" or aircraft_id == "a320neo")
	var track_half := 3.67 if is_airliner else (1.185 if aircraft_id == "f16" else 1.486)
	var is_new_touchdown := on_ground and not prev_on_ground and speed_mps > 12.0
	prev_on_ground = on_ground

	if is_new_touchdown:
		var rgt := Basis(Vector3.UP, heading_rad) * Vector3(1.0, 0.0, 0.0)
		var g_pos := Vector3(pos.x, ground_y + 0.025, pos.z)
		_spawn_smoke(g_pos + rgt * track_half, 1.3 if is_airliner else 0.7)
		_spawn_smoke(g_pos - rgt * track_half, 1.3 if is_airliner else 0.7)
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


func _spawn_smoke(at: Vector3, scale_mul: float) -> void:
	var p := CPUParticles3D.new()
	p.one_shot = true
	p.explosiveness = 0.92
	p.amount = 14
	p.lifetime = 1.65
	p.mesh = smoke_mesh
	p.material_override = smoke_mat
	p.direction = Vector3(0.0, 0.35, 0.0)
	p.spread = 85.0
	p.initial_velocity_min = 1.8 * scale_mul
	p.initial_velocity_max = 4.6 * scale_mul
	p.gravity = Vector3(0.0, 0.8, 0.0)
	p.scale_amount_min = 0.65 * scale_mul
	p.scale_amount_max = 2.4 * scale_mul
	add_child(p)
	p.global_position = at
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
