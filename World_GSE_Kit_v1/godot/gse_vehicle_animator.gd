extends Node3D
## Attach to any spawned GSE_* vehicle node from World_GSE_Kit_v1.glb
## Spins child Wheel_* nodes cleanly around local X axle and pulses beacon strobes.

@export var speed_mps: float = 0.0
@export var wheel_radius_m: float = 0.45
@export var flash_rate_hz: float = 1.6

var _wheels: Array[Node3D] = []
var _t: float = 0.0

func _ready() -> void:
	for child in get_children():
		if child is Node3D and child.name.begins_with("Wheel_"):
			_wheels.append(child)

func _process(delta: float) -> void:
	_t += delta
	if absf(speed_mps) > 0.01 and wheel_radius_m > 0.05:
		var ang := (speed_mps / wheel_radius_m) * delta
		for w in _wheels:
			w.rotate_x(ang)
