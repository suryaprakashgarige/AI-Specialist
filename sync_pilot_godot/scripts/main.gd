extends Node3D

const JSBSIM_WS_URL := "ws://127.0.0.1:8765"

const AIRPORT_PATH := "res://assets/Modern_Airport_v2.glb"
const AIRCRAFT_SPECS := {
	"da40": {
		"name": "Diamond DA40 NG",
		"path": "res://assets/DA40NG_Trainer_v4.glb",
		"gear_h": 1.02,
		"cockpit_offset": Vector3(-0.28, 0.62, -0.15),
		"chase_dist": 14.0,
		"chase_height": 4.5,
		"retractable": false,
		"idle_rpm": 650.0,
		"max_rpm": 2300.0,
		"stall_mps": 27.0,
		"approach_mps": 36.01,
		"approach_flap_deg": 15.0,
		"max_mps": 85.0,
		"accel": 5.5,
	},
	"a320": {
		"name": "Airbus A320neo",
		"path": "res://assets/Airbus_A320neo_v2.glb",
		"gear_h": 4.05,
		"cockpit_offset": Vector3(-0.52, 0.98, -16.1),
		"chase_dist": 52.0,
		"chase_height": 14.0,
		"retractable": true,
		"idle_rpm": 500.0,
		"max_rpm": 3200.0,
		"stall_mps": 56.0,
		"approach_mps": 72.02,
		"approach_flap_deg": 30.0,
		"max_mps": 160.0,
		"accel": 6.2,
	},
}

const SPAWNS := {
	"runway09": {"label": "Runway 09", "x": -410.0, "groundY": 0.105, "z": 210.0, "altOffset": 0.0, "headingDeg": 90.0, "speedMps": 0.0, "airborne": false},
	"runway27": {"label": "Runway 27", "x": 410.0, "groundY": 0.105, "z": 210.0, "altOffset": 0.0, "headingDeg": 270.0, "speedMps": 0.0, "airborne": false},
	"gate3": {"label": "Gate 3 (Apron)", "x": 0.0, "groundY": 0.052, "z": 28.0, "altOffset": 0.0, "headingDeg": 0.0, "speedMps": 0.0, "airborne": false},
	"approach": {"label": "Final Approach (09)", "x": -1570.0, "groundY": 0.105, "z": 210.0, "altOffset": 65.0, "headingDeg": 90.0, "speedMps": 36.01, "airborne": true},
}

const ATC_POS := Vector3(255.0, 43.0, -35.0)
const FLAP_STEPS := [0.0, 15.0, 30.0, 40.0]

@onready var airport_root: Node3D = $AirportRoot
@onready var aircraft_root: Node3D = $AircraftRoot
@onready var cam: Camera3D = $Camera3D
@onready var sun_light: DirectionalLight3D = $SunLight
@onready var world_env: WorldEnvironment = $WorldEnvironment

@onready var aircraft_select: OptionButton = $HUD/TopBar/HBox/AircraftSelect
@onready var spawn_select: OptionButton = $HUD/TopBar/HBox/SpawnSelect
@onready var camera_select: OptionButton = $HUD/TopBar/HBox/CameraSelect
@onready var lighting_btn: Button = $HUD/TopBar/HBox/LightingBtn
@onready var reset_btn: Button = $HUD/TopBar/HBox/ResetBtn
@onready var physics_status: Label = $HUD/TopBar/HBox/PhysicsStatus
@onready var telemetry_label: Label = $HUD/TelemetryBar/TelemetryLabel

var aircraft_id := "da40"
var spawn_id := "runway09"
var camera_mode := "chase"
var is_daylight := true

var active_model: Node3D = null
var rig_nodes: Dictionary = {}

# Pilot inputs (NEVER overwritten by JSBSim telemetry packets)
var cmd := {
	"throttle01": 0.0,
	"pitchCmd": 0.0,
	"rollCmd": 0.0,
	"yawCmd": 0.0,
	"flapDeg": 0.0,
	"gearTarget": 1.0,
	"brake": false,
}

# Physics telemetry state (target pose from JSBSim or local fallback)
var state := {
	"x": -410.0, "y": 1.125, "z": 210.0,
	"headingRad": -PI * 0.5, "pitchRad": 0.0, "rollRad": 0.0, "rollDeg": 0.0,
	"speedMps": 0.0, "groundSpeedMps": 0.0, "onGround": true,
	"aileronLeftRad": 0.0, "aileronRightRad": 0.0, "elevatorRad": 0.0, "rudderRad": 0.0,
	"flapDeg": 0.0, "flapRad": 0.0, "gear01": 1.0, "propRpm": 650.0,
}
var flap_step := 0

# Smooth visual interpolation state to eliminate network micro-jitter
var render_pos := Vector3(-410.0, 1.125, 210.0)
var render_quat := Quaternion.IDENTITY
var snap_next_frame := true

# JSBSim WebSocket
var ws := WebSocketPeer.new()
var ws_connected := false
var ws_reconnect_timer := 0.0
var ctrl_send_timer := 0.0
var latest_jsbsim := {}
var sim_epoch := 0


func _ready() -> void:
	_setup_ui()
	_load_glb_into(AIRPORT_PATH, airport_root)
	_select_aircraft("da40")
	_connect_ws()


func _setup_ui() -> void:
	aircraft_select.add_item("Diamond DA40 NG", 0)
	aircraft_select.add_item("Airbus A320neo", 1)
	aircraft_select.item_selected.connect(func(idx: int): _select_aircraft("da40" if idx == 0 else "a320"))

	var spawn_keys := ["runway09", "runway27", "gate3", "approach"]
	for i in spawn_keys.size():
		spawn_select.add_item(SPAWNS[spawn_keys[i]]["label"], i)
	spawn_select.item_selected.connect(func(idx: int):
		spawn_id = spawn_keys[idx]
		_reset_aircraft()
	)

	var cam_labels := ["Chase", "Cockpit POV", "ATC Tower"]
	var cam_keys := ["chase", "cockpit", "atc"]
	for i in cam_labels.size():
		camera_select.add_item(cam_labels[i], i)
	camera_select.item_selected.connect(func(idx: int): camera_mode = cam_keys[idx])

	lighting_btn.pressed.connect(_toggle_lighting)
	reset_btn.pressed.connect(_reset_aircraft)


func _load_glb_into(path: String, parent: Node3D) -> Node3D:
	var packed := load(path) as PackedScene
	if packed == null:
		push_error("Failed to load GLB resource: %s" % path)
		return null
	var root := packed.instantiate() as Node3D
	if root:
		parent.add_child(root)
	return root


func _build_spawn_payload() -> Dictionary:
	var sp: Dictionary = SPAWNS[spawn_id].duplicate()
	if sp["airborne"]:
		sp["speedMps"] = AIRCRAFT_SPECS[aircraft_id]["approach_mps"]
	return sp


func _select_aircraft(id: String) -> void:
	aircraft_id = id
	if active_model:
		active_model.queue_free()
		active_model = null
	rig_nodes.clear()
	active_model = _load_glb_into(AIRCRAFT_SPECS[id]["path"], aircraft_root)
	if active_model:
		_index_nodes(active_model)
	_reset_aircraft(true)


func _index_nodes(node: Node) -> void:
	rig_nodes[node.name] = node
	for child in node.get_children():
		_index_nodes(child)


func _reset_aircraft(reload_model := false) -> void:
	sim_epoch += 1
	latest_jsbsim.clear()
	var sp := _build_spawn_payload()
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]

	flap_step = (2 if aircraft_id == "a320" else 1) if sp["airborne"] else 0
	cmd["throttle01"] = 0.55 if sp["airborne"] else 0.0
	cmd["pitchCmd"] = 0.0
	cmd["rollCmd"] = 0.0
	cmd["yawCmd"] = 0.0
	cmd["flapDeg"] = float(spec["approach_flap_deg"]) if sp["airborne"] else 0.0
	cmd["gearTarget"] = 1.0
	cmd["brake"] = false

	state["x"] = sp["x"]
	state["y"] = sp["groundY"] + spec["gear_h"] + sp["altOffset"]
	state["z"] = sp["z"]
	state["headingRad"] = -deg_to_rad(sp["headingDeg"])
	state["pitchRad"] = 0.0
	state["rollRad"] = 0.0
	state["rollDeg"] = 0.0
	state["speedMps"] = sp["speedMps"]
	state["groundSpeedMps"] = 0.0 if sp["airborne"] else sp["speedMps"]
	state["onGround"] = not sp["airborne"]
	state["flapDeg"] = cmd["flapDeg"]
	state["flapRad"] = deg_to_rad(cmd["flapDeg"])
	state["gear01"] = 1.0
	state["propRpm"] = spec["idle_rpm"]

	render_pos = Vector3(state["x"], state["y"], state["z"])
	render_quat = Quaternion.from_euler(Vector3(state["pitchRad"], state["headingRad"], state["rollRad"]))
	snap_next_frame = true

	if ws_connected:
		if reload_model:
			_ws_send({"type": "aircraft", "aircraft": aircraft_id, "spawn": sp, "epoch": sim_epoch})
		else:
			_ws_send({"type": "reset", "spawn": sp, "epoch": sim_epoch})


func _toggle_lighting() -> void:
	is_daylight = not is_daylight
	lighting_btn.text = "Daylight" if is_daylight else "Golden Hour"
	if is_daylight:
		sun_light.light_color = Color(1.0, 0.96, 0.89)
		sun_light.light_energy = 1.6
		sun_light.rotation_degrees = Vector3(-24, 36, 0)
		world_env.environment.fog_light_color = Color(0.8, 0.86, 0.94)
	else:
		sun_light.light_color = Color(1.0, 0.7, 0.42)
		sun_light.light_energy = 1.4
		sun_light.rotation_degrees = Vector3(-8, 18, 0)
		world_env.environment.fog_light_color = Color(0.85, 0.63, 0.48)


func _connect_ws() -> void:
	ws.connect_to_url(JSBSIM_WS_URL)


func _ws_send(payload: Dictionary) -> void:
	if ws_connected:
		ws.send_text(JSON.stringify(payload))


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_F:
				flap_step = (flap_step + 1) % FLAP_STEPS.size()
				cmd["flapDeg"] = FLAP_STEPS[flap_step]
				state["flapDeg"] = cmd["flapDeg"]
				state["flapRad"] = deg_to_rad(cmd["flapDeg"])
			KEY_G:
				if AIRCRAFT_SPECS[aircraft_id]["retractable"]:
					cmd["gearTarget"] = 0.0 if cmd["gearTarget"] > 0.5 else 1.0
			KEY_R:
				_reset_aircraft(false)
			KEY_C:
				var next_idx := (camera_select.selected + 1) % 3
				camera_select.select(next_idx)
				camera_mode = ["chase", "cockpit", "atc"][next_idx]


func _process(delta: float) -> void:
	var dt := minf(delta, 0.05)
	_poll_ws(dt)
	_step_local_or_controls(dt)
	_apply_transform_and_rig(dt)
	_update_camera(dt)
	_update_hud()


func _poll_ws(dt: float) -> void:
	ws.poll()
	var st := ws.get_ready_state()
	if st == WebSocketPeer.STATE_OPEN:
		if not ws_connected:
			ws_connected = true
			sim_epoch += 1
			latest_jsbsim.clear()
			physics_status.text = "JSBSim 6-DOF  "
			physics_status.add_theme_color_override("font_color", Color(0.52, 0.94, 0.67))
			_ws_send({"type": "aircraft", "aircraft": aircraft_id, "spawn": _build_spawn_payload(), "epoch": sim_epoch})
		while ws.get_available_packet_count() > 0:
			var raw := ws.get_packet().get_string_from_utf8()
			var parsed = JSON.parse_string(raw)
			if parsed is Dictionary:
				# Discard stale packets from before the latest Reset / aircraft switch
				if int(parsed.get("epoch", -1)) == sim_epoch:
					latest_jsbsim = parsed
	else:
		if ws_connected:
			ws_connected = false
			latest_jsbsim.clear()
			physics_status.text = "Local Physics  "
			physics_status.add_theme_color_override("font_color", Color(0.99, 0.88, 0.28))
		ws_reconnect_timer += dt
		if ws_reconnect_timer >= 3.0 and st == WebSocketPeer.STATE_CLOSED:
			ws_reconnect_timer = 0.0
			_connect_ws()


func _step_local_or_controls(dt: float) -> void:
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]
	if Input.is_key_pressed(KEY_E):
		cmd["throttle01"] = minf(1.0, float(cmd["throttle01"]) + dt * 0.55)
	if Input.is_key_pressed(KEY_Q):
		cmd["throttle01"] = maxf(0.0, float(cmd["throttle01"]) - dt * 0.55)

	var pitch_in := (1.0 if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN) else 0.0) \
		- (1.0 if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP) else 0.0)
	var roll_in := (1.0 if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT) else 0.0) \
		- (1.0 if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT) else 0.0)
	cmd["brake"] = Input.is_key_pressed(KEY_SPACE)

	# Smooth keyboard filtering for natural stick feel
	cmd["pitchCmd"] = lerpf(float(cmd["pitchCmd"]), pitch_in, minf(1.0, dt * 6.5))
	cmd["rollCmd"] = lerpf(float(cmd["rollCmd"]), roll_in, minf(1.0, dt * 6.5))
	cmd["yawCmd"] = lerpf(float(cmd["yawCmd"]), roll_in * (1.0 if state["onGround"] else 0.35), minf(1.0, dt * 6.5))

	if ws_connected:
		ctrl_send_timer += dt
		if ctrl_send_timer >= 0.016:
			ctrl_send_timer = 0.0
			_ws_send({
				"type": "controls",
				"throttle01": cmd["throttle01"],
				"pitchCmd": cmd["pitchCmd"],
				"rollCmd": cmd["rollCmd"],
				"yawCmd": cmd["yawCmd"],
				"brake": cmd["brake"],
				"flapDeg": cmd["flapDeg"],
				"gearTarget": cmd["gearTarget"],
			})
		if not latest_jsbsim.is_empty():
			for k in ["x", "y", "z", "headingRad", "pitchRad", "rollRad", "rollDeg", "speedMps", "groundSpeedMps", "onGround", "aileronLeftRad", "aileronRightRad", "elevatorRad", "rudderRad", "gear01", "propRpm"]:
				if latest_jsbsim.has(k):
					state[k] = latest_jsbsim[k]
		return

	# Lightweight local fallback when JSBSim server isn't running
	var drag: float = pow(float(state["speedMps"]) / float(spec["max_mps"]), 2.0) * float(spec["accel"]) * 0.92
	var brake_decel := 10.0 if (state["onGround"] and cmd["brake"]) else 0.0
	var fric := 0.45 if state["onGround"] else 0.0
	state["speedMps"] = clampf(float(state["speedMps"]) + (float(cmd["throttle01"]) * float(spec["accel"]) - drag - brake_decel - fric) * dt, 0.0, float(spec["max_mps"]))
	var eff_pitch: float = maxf(0.0, float(cmd["pitchCmd"])) * 0.24 if state["onGround"] else float(cmd["pitchCmd"]) * 0.52
	state["pitchRad"] = lerpf(float(state["pitchRad"]), eff_pitch, minf(1.0, dt * 2.5))
	if state["onGround"]:
		state["rollRad"] = float(state["rollRad"]) * maxf(0.0, 1.0 - dt * 5.0)
		state["headingRad"] = float(state["headingRad"]) - roll_in * clampf(float(state["speedMps"]) / 15.0, 0.0, 1.0) * 0.65 * dt
	else:
		state["rollRad"] = lerpf(float(state["rollRad"]), -float(cmd["rollCmd"]) * 0.65, minf(1.0, dt * 3.0))
		state["headingRad"] = float(state["headingRad"]) + sin(float(state["rollRad"])) * 0.55 * dt
	state["rollDeg"] = -rad_to_deg(float(state["rollRad"]))
	state["x"] = float(state["x"]) - sin(float(state["headingRad"])) * float(state["speedMps"]) * dt
	state["z"] = float(state["z"]) - cos(float(state["headingRad"])) * float(state["speedMps"]) * dt
	var floor_y: float = 0.105 + float(spec["gear_h"])
	var lift_ready: bool = float(state["speedMps"]) >= float(spec["stall_mps"]) * (1.0 - float(cmd["flapDeg"]) * 0.004)
	if state["onGround"]:
		if lift_ready and float(state["pitchRad"]) > 0.06:
			state["onGround"] = false
		state["y"] = floor_y
	else:
		state["y"] = float(state["y"]) + (sin(float(state["pitchRad"])) * float(state["speedMps"]) * 0.38 + (0.5 if lift_ready else -6.0)) * dt
		if float(state["y"]) <= floor_y:
			state["y"] = floor_y
			state["onGround"] = true
			state["pitchRad"] = 0.0
			state["rollRad"] = 0.0
			state["rollDeg"] = 0.0
	state["groundSpeedMps"] = state["speedMps"] if state["onGround"] else 0.0
	state["propRpm"] = lerpf(float(state["propRpm"]), float(spec["idle_rpm"]) + float(cmd["throttle01"]) * (float(spec["max_rpm"]) - float(spec["idle_rpm"])), minf(1.0, dt * 3.0))
	state["gear01"] = move_toward(float(state["gear01"]), float(cmd["gearTarget"]), dt * 0.45)
	state["aileronLeftRad"] = float(cmd["rollCmd"]) * 0.35
	state["aileronRightRad"] = -float(cmd["rollCmd"]) * 0.35
	state["elevatorRad"] = -float(cmd["pitchCmd"]) * 0.35
	state["rudderRad"] = -float(cmd["yawCmd"]) * 0.32


func _apply_transform_and_rig(dt: float) -> void:
	var target_pos := Vector3(float(state["x"]), float(state["y"]), float(state["z"]))
	var target_quat := Quaternion.from_euler(Vector3(float(state["pitchRad"]), float(state["headingRad"]), float(state["rollRad"])))

	if snap_next_frame:
		render_pos = target_pos
		render_quat = target_quat
		snap_next_frame = false
	else:
		var alpha := 1.0 - exp(-22.0 * dt)
		render_pos = render_pos.lerp(target_pos, alpha)
		render_quat = render_quat.slerp(target_quat, alpha)

	aircraft_root.position = render_pos
	aircraft_root.quaternion = render_quat

	var spin: float = (float(state["propRpm"]) * TAU / 60.0) * dt
	for n in ["propeller_hub", "fan_L", "fan_R"]:
		if rig_nodes.has(n):
			(rig_nodes[n] as Node3D).rotation.z -= spin

	if rig_nodes.has("aileron_L"): (rig_nodes["aileron_L"] as Node3D).rotation.x = float(state["aileronLeftRad"])
	if rig_nodes.has("aileron_R"): (rig_nodes["aileron_R"] as Node3D).rotation.x = float(state["aileronRightRad"])
	if rig_nodes.has("flap_L"): (rig_nodes["flap_L"] as Node3D).rotation.x = float(state["flapRad"])
	if rig_nodes.has("flap_R"): (rig_nodes["flap_R"] as Node3D).rotation.x = float(state["flapRad"])
	if rig_nodes.has("slat_L"): (rig_nodes["slat_L"] as Node3D).rotation.x = -float(state["flapRad"]) * 0.5
	if rig_nodes.has("slat_R"): (rig_nodes["slat_R"] as Node3D).rotation.x = -float(state["flapRad"]) * 0.5
	if rig_nodes.has("elevator"): (rig_nodes["elevator"] as Node3D).rotation.x = float(state["elevatorRad"])
	if rig_nodes.has("rudder"): (rig_nodes["rudder"] as Node3D).rotation.y = -float(state["rudderRad"])

	var gs: float = float(state["groundSpeedMps"]) if bool(state["onGround"]) else 0.0
	if aircraft_id == "a320":
		var ret: float = 1.0 - float(state["gear01"])
		if rig_nodes.has("gear_nose"): (rig_nodes["gear_nose"] as Node3D).rotation.x = -ret * 1.62
		if rig_nodes.has("gear_main_L"): (rig_nodes["gear_main_L"] as Node3D).rotation.z = ret * 1.48
		if rig_nodes.has("gear_main_R"): (rig_nodes["gear_main_R"] as Node3D).rotation.z = -ret * 1.48
		var door_ang: float = float(state["gear01"]) * 1.45
		if rig_nodes.has("gear_door_nose_L"): (rig_nodes["gear_door_nose_L"] as Node3D).rotation.z = -door_ang
		if rig_nodes.has("gear_door_nose_R"): (rig_nodes["gear_door_nose_R"] as Node3D).rotation.z = door_ang
		if rig_nodes.has("gear_door_main_L"): (rig_nodes["gear_door_main_L"] as Node3D).rotation.z = -door_ang
		if rig_nodes.has("gear_door_main_R"): (rig_nodes["gear_door_main_R"] as Node3D).rotation.z = door_ang
		if gs > 0.0:
			if rig_nodes.has("wheel_nose"): (rig_nodes["wheel_nose"] as Node3D).rotation.x += (gs / 0.38) * dt
			if rig_nodes.has("wheel_main_L"): (rig_nodes["wheel_main_L"] as Node3D).rotation.x += (gs / 0.585) * dt
			if rig_nodes.has("wheel_main_R"): (rig_nodes["wheel_main_R"] as Node3D).rotation.x += (gs / 0.585) * dt
		if rig_nodes.has("sidestick_capt"):
			var sc := rig_nodes["sidestick_capt"] as Node3D
			sc.rotation.x = -float(cmd["pitchCmd"]) * 0.28
			sc.rotation.z = -float(cmd["rollCmd"]) * 0.28
			if rig_nodes.has("sidestick_fo"):
				(rig_nodes["sidestick_fo"] as Node3D).rotation = sc.rotation
		if rig_nodes.has("thrust_lever_1"): (rig_nodes["thrust_lever_1"] as Node3D).rotation.x = (float(cmd["throttle01"]) - 0.35) * 0.95
		if rig_nodes.has("thrust_lever_2"): (rig_nodes["thrust_lever_2"] as Node3D).rotation.x = (float(cmd["throttle01"]) - 0.35) * 0.95
	else:
		if gs > 0.0:
			if rig_nodes.has("wheel_nose"): (rig_nodes["wheel_nose"] as Node3D).rotation.x += (gs / 0.185) * dt
			if rig_nodes.has("wheel_main_L"): (rig_nodes["wheel_main_L"] as Node3D).rotation.x += (gs / 0.205) * dt
			if rig_nodes.has("wheel_main_R"): (rig_nodes["wheel_main_R"] as Node3D).rotation.x += (gs / 0.205) * dt
		if rig_nodes.has("control_stick"):
			var stk := rig_nodes["control_stick"] as Node3D
			stk.rotation.x = -float(cmd["pitchCmd"]) * 0.32
			stk.rotation.z = -float(cmd["rollCmd"]) * 0.32
			if rig_nodes.has("control_stick_copilot"):
				(rig_nodes["control_stick_copilot"] as Node3D).rotation = stk.rotation
		if rig_nodes.has("throttle_lever"): (rig_nodes["throttle_lever"] as Node3D).rotation.x = (float(cmd["throttle01"]) - 0.5) * 1.05


func _update_camera(dt: float) -> void:
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]
	if camera_mode == "atc":
		cam.global_position = ATC_POS
		cam.look_at(aircraft_root.global_position, Vector3.UP)
	elif camera_mode == "cockpit":
		var off: Vector3 = spec["cockpit_offset"]
		cam.global_position = aircraft_root.to_global(off)
		cam.look_at(aircraft_root.to_global(off + Vector3(0, -0.04, -25.0)), aircraft_root.global_transform.basis.y)
	else:
		# Follow yaw/position rigidly behind aircraft with gentle damping to prevent jitter
		var yaw_basis := Basis(Vector3.UP, float(state["headingRad"]))
		var offset := yaw_basis * Vector3(0.0, float(spec["chase_height"]), float(spec["chase_dist"]))
		var desired := aircraft_root.global_position + offset
		if cam.global_position.distance_to(desired) > 120.0:
			cam.global_position = desired
		else:
			cam.global_position = cam.global_position.lerp(desired, 1.0 - exp(-10.0 * dt))
		cam.look_at(aircraft_root.global_position + Vector3(0, 1.2, 0), Vector3.UP)


func _update_hud() -> void:
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]
	var kt := roundi(float(state["speedMps"]) * 1.94384)
	var alt_ft := maxi(0, roundi((float(state["y"]) - (0.105 + float(spec["gear_h"]))) * 3.28084))
	var hdg := fposmod(rad_to_deg(-float(state["headingRad"])), 360.0)
	var gear_txt := ("DN" if float(state["gear01"]) > 0.9 else ("UP" if float(state["gear01"]) < 0.1 else "TR")) if spec["retractable"] else "FIX"
	telemetry_label.text = "IAS %d kt   |   ALT %d ft   |   HDG %03d°   |   THR %d%%   |   PITCH %.1f°   |   ROLL %.1f°   |   FLAPS %d°   |   GEAR %s" % [
		kt, alt_ft, roundi(hdg), roundi(float(cmd["throttle01"]) * 100.0),
		rad_to_deg(float(state["pitchRad"])), float(state["rollDeg"]),
		roundi(float(cmd["flapDeg"])), gear_txt
	]
