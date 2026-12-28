# SYNC-PILOT — Godot 4.8 Forward+ MultiMesh & Day/Night Emissive Helper
# Attach to a WorldPropsManager Node3D and point `props_glb` to res://assets/World_Props_v1.glb
class_name WorldPropsManager
extends Node3D

@export var props_glb: PackedScene

## Extracted ArrayMesh resources keyed by exact Blender object name (16 roots + rotor)
var mesh_library: Dictionary = {}
## Shared Lights_* StandardMaterial3D instances keyed by exact material name
var light_materials: Dictionary = {}
## Base emission energy multipliers captured on import
var _base_energy: Dictionary = {}

const TURBINE_ROTOR_OFFSET := Vector3(0.0, 80.0, 3.55) # Blender (0, -3.55, 80) -> Godot Y-up

func _ready() -> void:
	if props_glb:
		extract_from_glb(props_glb)

func extract_from_glb(scene: PackedScene) -> void:
	mesh_library.clear()
	light_materials.clear()
	_base_energy.clear()

	var root := scene.instantiate()
	_walk_extract(root)
	root.queue_free()

func _walk_extract(node: Node) -> void:
	if node is MeshInstance3D and node.mesh != null:
		var m: Mesh = node.mesh
		mesh_library[node.name] = m
		for surf_idx in range(m.get_surface_count()):
			var mat := m.surface_get_material(surf_idx)
			if mat and mat.resource_name.begins_with("Lights_"):
				if not light_materials.has(mat.resource_name):
					light_materials[mat.resource_name] = mat
					if mat is BaseMaterial3D:
						_base_energy[mat.resource_name] = mat.emission_energy_multiplier
	for child in node.get_children():
		_walk_extract(child)

## Create a configured MultiMeshInstance3D for any prop by name (e.g. "Prop_Power_Pylon")
func create_prop_multimesh(prop_name: String, transforms: Array[Transform3D]) -> MultiMeshInstance3D:
	assert(mesh_library.has(prop_name), "Unknown prop: %s" % prop_name)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh_library[prop_name]
	mm.instance_count = transforms.size()
	for i in range(transforms.size()):
		mm.set_instance_transform(i, transforms[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "MM_" + prop_name
	mmi.multimesh = mm
	add_child(mmi)
	return mmi

## Scale Lights_* materials cleanly across day (0.0), golden hour (0.5), and night (1.0)
func update_lighting_regime(night_factor: float, elapsed_sec: float) -> void:
	# ICAO red obstacle beacons blink at ~0.5 Hz (visible in dusk/night/IMC)
	var beacon_pulse := 1.0 if fmod(elapsed_sec, 2.0) < 0.8 else 0.08
	var regimes := {
		"Lights_Highway_LEDs": clampf((night_factor - 0.30) * 1.8, 0.0, 1.0),
		"Lights_Aviation_Red": maxf(0.35, night_factor) * beacon_pulse,
		"Lights_House_Win":    clampf((night_factor - 0.35) * 1.7, 0.0, 1.0),
		"Lights_Apt_Win":      clampf((night_factor - 0.30) * 1.6, 0.0, 1.0),
		"Lights_Vehicle_Head": clampf((night_factor - 0.20) * 1.5, 0.15, 1.0),
	}
	for mat_name in regimes:
		if light_materials.has(mat_name):
			var mat := light_materials[mat_name] as BaseMaterial3D
			if mat:
				mat.emission_energy_multiplier = _base_energy.get(mat_name, 1.0) * regimes[mat_name]
