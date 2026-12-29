extends Node3D

# Places all 8 vehicles from World_GSE_Kit_v1.glb on the shared apron (Y=0.052 m)
# leaving Stand 3 (X=0) completely clear for spawned aircraft, pulses amber/red
# strobes, and patrols GSE_FollowMe_Van along the apron service road (Z=+72 m).

const GSE_GLB_PATH := "res://assets/World_GSE_Kit_v1.glb"

var _templates: Dictionary = {}
var _amber_mats: Array[StandardMaterial3D] = []
var _red_mats: Array[StandardMaterial3D] = []
var _head_mats: Array[StandardMaterial3D] = []
var _tail_mats: Array[StandardMaterial3D] = []
var _patrol_node: Node3D = null
var _patrol_wheels: Array[Node3D] = []
var _patrol_dir := 1.0
var _patrol_x := -140.0
var _elapsed := 0.0
var _lighting_idx := 0


func build() -> void:
	if _templates.is_empty():
		_load_glb()
	if _templates.is_empty():
		return

	# Shared apron stands: X = [-128, -64, 0 (Gate 3 FREE!), +64, +128], Z in [-20, +80]
	# Forward axis in Godot = +Z (yaw 0 faces runway, yaw PI faces terminal, yaw PI*0.5 faces +X)
	var placements: Array = [
		["GSE_Jet_Fuel_Tanker", Vector3(-110.0, 0.052, 28.0), -0.35],
		["GSE_Pushback_Tug", Vector3(-128.0, 0.052, 56.0), PI],
		["GSE_Catering_Truck", Vector3(-48.0, 0.052, 42.0), -0.18],
		["GSE_Belt_Loader", Vector3(-78.0, 0.052, 34.0), 0.25],
		["GSE_Baggage_Tractor_Train", Vector3(88.0, 0.052, 30.0), -PI * 0.48],
		["GSE_Passenger_Bus", Vector3(48.0, 0.052, 16.0), PI * 0.5],
		["GSE_Catering_Truck", Vector3(114.0, 0.052, 24.0), 0.15],
		["GSE_Jet_Fuel_Tanker", Vector3(146.0, 0.052, 28.0), 0.30],
		["GSE_ARFF_Fire_Truck", Vector3(186.0, 0.052, 52.0), 0.0],
	]
	for item: Array in placements:
		var vname: String = String(item[0])
		if not _templates.has(vname):
			continue
		var inst := (_templates[vname] as Node3D).duplicate() as Node3D
		inst.position = item[1]
		inst.rotation.y = float(item[2])
		add_child(inst)
		_collect_light_mats(inst)

	# Gently patrolling Follow-Me van along head-of-stand apron road (Z = +72 m)
	if _templates.has("GSE_FollowMe_Van"):
		_patrol_node = (_templates["GSE_FollowMe_Van"] as Node3D).duplicate() as Node3D
		_patrol_node.position = Vector3(_patrol_x, 0.052, 72.0)
		_patrol_node.rotation.y = PI * 0.5
		add_child(_patrol_node)
		_collect_light_mats(_patrol_node)
		for ch in _patrol_node.get_children():
			if ch is Node3D and String(ch.name).begins_with("Wheel_"):
				_patrol_wheels.append(ch as Node3D)

	set_lighting_mode(_lighting_idx)


func _load_glb() -> void:
	if not ResourceLoader.exists(GSE_GLB_PATH):
		push_warning("WorldGSEFleet: missing %s" % GSE_GLB_PATH)
		return
	var packed := load(GSE_GLB_PATH) as PackedScene
	if packed == null:
		return
	var root := packed.instantiate()
	for ch in root.get_children():
		if ch is Node3D:
			var copy := ch.duplicate() as Node3D
			_fix_glass(copy)
			_templates[String(ch.name)] = copy
	root.queue_free()


func _fix_glass(node: Node) -> void:
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var mi := node as MeshInstance3D
		for s in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(s)
			if mat is BaseMaterial3D and String(mat.resource_name) == "Mat_Vehicle_Glass":
				var gdup := mat.duplicate() as BaseMaterial3D
				gdup.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
				mi.set_surface_override_material(s, gdup)
	for c in node.get_children():
		_fix_glass(c)


func _collect_light_mats(node: Node) -> void:
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var mi := node as MeshInstance3D
		for s in mi.mesh.get_surface_count():
			var mat := mi.mesh.surface_get_material(s)
			if mat is BaseMaterial3D:
				var mn := String(mat.resource_name)
				if mn.begins_with("Lights_"):
					mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
					var dup := mat.duplicate() as StandardMaterial3D
					dup.emission_enabled = true
					mi.set_surface_override_material(s, dup)
					if mn == "Lights_Amber_Beacon":
						_amber_mats.append(dup)
					elif mn == "Lights_Red_Strobe":
						_red_mats.append(dup)
					elif mn == "Lights_Vehicle_Head":
						_head_mats.append(dup)
					elif mn == "Lights_Vehicle_Tail":
						_tail_mats.append(dup)
	for c in node.get_children():
		_collect_light_mats(c)


func set_lighting_mode(idx: int) -> void:
	_lighting_idx = idx
	var h_e := 0.25 if idx == 0 else (1.8 if idx == 1 else 3.2)
	var t_e := 0.20 if idx == 0 else (1.2 if idx == 1 else 2.2)
	for m in _head_mats:
		m.emission_energy_multiplier = h_e
	for m in _tail_mats:
		m.emission_energy_multiplier = t_e


func _process(delta: float) -> void:
	_elapsed += delta
	var night_b := 1.0 if _lighting_idx == 0 else (2.2 if _lighting_idx == 1 else 4.5)
	var amber_p := 1.0 if fmod(_elapsed, 0.9) < 0.35 else 0.12
	var red_p := 1.0 if fmod(_elapsed + 0.45, 0.9) < 0.25 else 0.12
	for m in _amber_mats:
		m.emission_energy_multiplier = night_b * amber_p
	for m in _red_mats:
		m.emission_energy_multiplier = night_b * 1.3 * red_p

	if _patrol_node != null:
		var spd := 6.5
		_patrol_x += _patrol_dir * spd * delta
		if _patrol_x > 180.0:
			_patrol_x = 180.0
			_patrol_dir = -1.0
		elif _patrol_x < -180.0:
			_patrol_x = -180.0
			_patrol_dir = 1.0
		_patrol_node.position.x = _patrol_x
		_patrol_node.rotation.y = PI * 0.5 if _patrol_dir > 0.0 else -PI * 0.5
		var d_ang := (spd * delta) / 0.36
		for w in _patrol_wheels:
			w.rotate_x(d_ang)
		var p := get_parent()
		while p != null:
			var wc = p.get("world_collider")
			if wc != null and wc.has_method("set_dynamic_box"):
				wc.call("set_dynamic_box", "followme_van", _patrol_x - 2.45, 0.052, 70.80, _patrol_x + 2.45, 2.56, 73.20, "VEHICLE", "Follow-Me Van")
				break
			p = p.get_parent()


func _exit_tree() -> void:
	for k in _templates:
		var t: Node3D = _templates[k]
		if is_instance_valid(t) and not t.is_inside_tree():
			t.free()
	_templates.clear()
