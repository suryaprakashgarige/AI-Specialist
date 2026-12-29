extends Node3D

const JSBSIM_WS_URL := "ws://127.0.0.1:8765"

const AIRPORTS := {
	"modern_airport_v2": {
		"name": "Modern Airport v2 (960 m)",
		"short_label": "GA 960m",
		"path": "res://assets/Modern_Airport_v2.glb",
		"tdz_x": -380.0,
		"papi_x": -335.64,
		"rwy_cx": 0.0,
		"rwy_len_m": 960.0,
		"rwy_width_m": 45.0,
		"rwy_hdg_deg": 90.0,
		"rwy_z": 210.0,
		"spawns": {
			"runway09": {"label": "Runway 09", "x": -410.0, "groundY": 0.105, "z": 210.0, "altOffset": 0.0, "headingDeg": 90.0, "speedMps": 0.0, "airborne": false},
			"runway27": {"label": "Runway 27", "x": 410.0, "groundY": 0.105, "z": 210.0, "altOffset": 0.0, "headingDeg": 270.0, "speedMps": 0.0, "airborne": false},
			"gate3": {"label": "Gate 3 (Apron)", "x": 0.0, "groundY": 0.052, "z": 34.5, "altOffset": 0.0, "headingDeg": 0.0, "speedMps": 0.0, "airborne": false},
			"approach": {"label": "Final Approach (09)", "x": -1570.0, "groundY": 0.105, "z": 210.0, "altOffset": 65.0, "headingDeg": 90.0, "speedMps": 36.01, "airborne": true},
		},
	},
	"intl_hub_v1": {
		"name": "Intl Hub v1 (3000 m)",
		"short_label": "HUB 3km",
		"path": "res://assets/Intl_Hub_v1.glb",
		"tdz_x": -1220.0,
		"papi_x": -1355.66,
		"rwy_cx": 0.0,
		"rwy_len_m": 3000.0,
		"rwy_width_m": 45.0,
		"rwy_hdg_deg": 90.0,
		"rwy_z": 240.0,
		"spawns": {
			"runway09": {"label": "Runway 09", "x": -1430.0, "groundY": 0.105, "z": 240.0, "altOffset": 0.0, "headingDeg": 90.0, "speedMps": 0.0, "airborne": false},
			"runway27": {"label": "Runway 27", "x": 1430.0, "groundY": 0.105, "z": 240.0, "altOffset": 0.0, "headingDeg": 270.0, "speedMps": 0.0, "airborne": false},
			"gate3": {"label": "Gate 3 (Apron)", "x": 0.0, "groundY": 0.052, "z": 34.5, "altOffset": 0.0, "headingDeg": 0.0, "speedMps": 0.0, "airborne": false},
			"approach": {"label": "Final Approach (09)", "x": -2460.0, "groundY": 0.105, "z": 240.0, "altOffset": 65.0, "headingDeg": 90.0, "speedMps": 72.02, "airborne": true},
		},
	},
	"challenge_strip_v1": {
		"name": "Challenge Strip v1 (1600 m Coastal)",
		"short_label": "COAST 1.6km",
		"path": "res://assets/Challenge_Strip_v1.glb",
		"tdz_x": -650.0,
		"papi_x": -650.0,
		"rwy_cx": 0.0,
		"rwy_len_m": 1600.0,
		"rwy_width_m": 30.0,
		"rwy_hdg_deg": 90.0,
		"rwy_z": 0.0,
		"spawns": {
			"runway09": {"label": "Runway 09", "x": -715.0, "groundY": 0.105, "z": 0.0, "altOffset": 0.0, "headingDeg": 90.0, "speedMps": 0.0, "airborne": false},
			"runway27": {"label": "Runway 27", "x": 715.0, "groundY": 0.105, "z": 0.0, "altOffset": 0.0, "headingDeg": 270.0, "speedMps": 0.0, "airborne": false},
			"gate3": {"label": "Apron Stand 1", "x": -45.0, "groundY": 0.08, "z": -85.0, "altOffset": 0.0, "headingDeg": 180.0, "speedMps": 0.0, "airborne": false},
			"approach": {"label": "Final Approach (09)", "x": -1900.0, "groundY": 0.105, "z": 0.0, "altOffset": 65.0, "headingDeg": 90.0, "speedMps": 36.01, "airborne": true},
		},
	},
}

const AIRCRAFT_SPECS := {
	"da40": {
		"name": "Diamond DA40 NG",
		"path": "res://assets/DA40NG_Trainer_v4.glb",
		"default_airport": "modern_airport_v2",
		"gear_h": 1.02,
		"rest_agl": 0.9282,
		"cockpit_offset": Vector3(-0.28, 0.62, -0.15),
		"chase_dist": 14.0,
		"chase_height": 4.5,
		"orbit_dist": 16.0,
		"retractable": false,
		"idle_rpm": 650.0,
		"max_rpm": 2300.0,
		"stall_mps": 30.4,
		"approach_mps": 36.01,
		"approach_flap_deg": 15.0,
		"max_mps": 88.5,
		"accel": 5.5,
	},
	"a320": {
		"name": "Airbus A320 (neo mesh)",
		"path": "res://assets/Airbus_A320neo_v2.glb",
		"default_airport": "intl_hub_v1",
		"gear_h": 4.05,
		"rest_agl": 2.573,
		"cockpit_offset": Vector3(-0.52, 0.98, -16.1),
		"chase_dist": 52.0,
		"chase_height": 14.0,
		"orbit_dist": 56.0,
		"retractable": true,
		"idle_rpm": 500.0,
		"max_rpm": 3200.0,
		"stall_mps": 56.0,
		"approach_mps": 72.02,
		"approach_flap_deg": 30.0,
		"max_mps": 160.0,
		"accel": 6.2,
	},
	"a320neo": {
		"name": "Airbus A320neo (LEAP-1A26 + FBW)",
		"path": "res://assets/Airbus_A320neo_v2.glb",
		"default_airport": "intl_hub_v1",
		"gear_h": 4.05,
		"rest_agl": 2.573,
		"cockpit_offset": Vector3(-0.52, 0.98, -16.1),
		"chase_dist": 52.0,
		"chase_height": 14.0,
		"orbit_dist": 56.0,
		"retractable": true,
		"idle_rpm": 500.0,
		"max_rpm": 3200.0,
		"stall_mps": 56.0,
		"approach_mps": 72.02,
		"approach_flap_deg": 30.0,
		"max_mps": 180.0,
		"accel": 6.5,
	},
	"f16": {
		"name": "Lockheed Martin F-16C Block 50",
		"path": "res://assets/F16C_Block50_v4.glb",
		"default_airport": "intl_hub_v1",
		"gear_h": 0.0,
		"rest_agl": 1.6606,
		"cockpit_offset": Vector3(0.0, 2.32, -3.28),
		"chase_dist": 13.5,
		"chase_height": 3.8,
		"orbit_dist": 17.0,
		"retractable": true,
		"idle_rpm": 1920.0,
		"max_rpm": 3200.0,
		"stall_mps": 62.0,
		"approach_mps": 79.74,
		"approach_flap_deg": 0.0,
		"max_mps": 340.0,
		"accel": 14.5,
	},
}

const AIRCRAFT_KEYS := ["da40", "a320", "a320neo", "f16"]

const WEATHER_PRESETS := {
	"calm": {"label": "Calm", "windSpeedMps": 0.0, "windDirDeg": 0.0, "gustMps": 0.0, "turbulence01": 0.0, "windShear01": 0.0, "surfacePreset": "PAVED"},
	"crosswind15": {"label": "X-Wind 15kt", "windSpeedMps": 7.72, "windDirDeg": 360.0, "gustMps": 1.5, "turbulence01": 0.15, "windShear01": 0.0, "surfacePreset": "PAVED"},
	"gusty": {"label": "Gusty + Turb", "windSpeedMps": 6.0, "windDirDeg": 35.0, "gustMps": 5.5, "turbulence01": 0.65, "windShear01": 0.0, "surfacePreset": "PAVED"},
	"windshear": {"label": "Wind Shear", "windSpeedMps": 8.0, "windDirDeg": 15.0, "gustMps": 4.0, "turbulence01": 0.55, "windShear01": 0.9, "surfacePreset": "PAVED"},
}

const FAULTS := [
	{"id": "none", "label": "No Fault"},
	{"id": "engine_fail_1", "label": "Eng 1 Fail"},
	{"id": "engine_fail_2", "label": "Eng 2 Fail"},
	{"id": "flap_jam", "label": "Flap Jam"},
	{"id": "gear_jam", "label": "Gear Jam"},
	{"id": "adiru_fail_1", "label": "ADIRU 1 Fail"},
	{"id": "adiru_fail_2", "label": "ADIRU 2 Fail"},
	{"id": "pitot_block", "label": "Pitot Block"},
	{"id": "hyd_loss", "label": "Hyd Loss"},
	{"id": "dual_hyd_loss", "label": "Dual Hyd Loss"},
]

const ATC_POS := Vector3(255.0, 43.0, -35.0)
const FLAP_STEPS := [0.0, 15.0, 30.0, 40.0]
const SPAWN_KEYS := ["runway09", "runway27", "gate3", "approach"]
const AIRPORT_KEYS := ["modern_airport_v2", "intl_hub_v1", "challenge_strip_v1"]
const CAM_KEYS := ["chase", "cockpit", "orbit", "atc"]
const WEATHER_KEYS := ["calm", "crosswind15", "gusty", "windshear"]

@onready var airport_root: Node3D = $AirportRoot
@onready var aircraft_root: Node3D = $AircraftRoot
@onready var cam: Camera3D = $Camera3D
@onready var sun_light: DirectionalLight3D = $SunLight
@onready var world_env: WorldEnvironment = $WorldEnvironment

@onready var top_bar: PanelContainer = $HUD/TopBar
@onready var telemetry_bar: PanelContainer = $HUD/TelemetryBar
@onready var threat_bar: HBoxContainer = $HUD/ThreatBar
@onready var approach_map: ApproachMap = $HUD/ApproachMap
@onready var aircraft_select: OptionButton = $HUD/TopBar/HBox/AircraftSelect
@onready var airport_select: OptionButton = $HUD/TopBar/HBox/AirportSelect
@onready var spawn_select: OptionButton = $HUD/TopBar/HBox/SpawnSelect
@onready var camera_select: OptionButton = $HUD/TopBar/HBox/CameraSelect
@onready var lighting_btn: Button = $HUD/TopBar/HBox/LightingBtn
@onready var autopilot_btn: Button = $HUD/TopBar/HBox/AutopilotBtn
@onready var sim_panel_btn: Button = $HUD/TopBar/HBox/SimPanelBtn
@onready var reset_btn: Button = $HUD/TopBar/HBox/ResetBtn
@onready var physics_status: Label = $HUD/TopBar/HBox/PhysicsStatus
@onready var telemetry_label: Label = $HUD/TelemetryBar/TelemetryLabel
@onready var sim_panel: PanelContainer = $HUD/SimPanel
@onready var input_vis: InputVisualizer = $HUD/InputVisualizer
@onready var weather_select: OptionButton = $HUD/SimPanel/VBox/WeatherSelect
@onready var fault_select: OptionButton = $HUD/SimPanel/VBox/FaultSelect
@onready var scenario_select: OptionButton = $HUD/SimPanel/VBox/ScenarioSelect
@onready var seat_height_label: Label = $HUD/SimPanel/VBox/SeatHeightLabel
@onready var seat_height_slider: HSlider = $HUD/SimPanel/VBox/SeatHeightSlider
@onready var seat_tilt_label: Label = $HUD/SimPanel/VBox/SeatTiltLabel
@onready var seat_tilt_slider: HSlider = $HUD/SimPanel/VBox/SeatTiltSlider
@onready var deadzone_label: Label = $HUD/SimPanel/VBox/DeadzoneLabel
@onready var deadzone_slider: HSlider = $HUD/SimPanel/VBox/DeadzoneSlider
@onready var sens_label: Label = $HUD/SimPanel/VBox/SensLabel
@onready var sens_slider: HSlider = $HUD/SimPanel/VBox/SensSlider
@onready var record_btn: Button = $HUD/SimPanel/VBox/BtnGrid/RecordBtn
@onready var pfd_btn: Button = $HUD/SimPanel/VBox/BtnGrid/PfdBtn
@onready var audio_btn: Button = $HUD/SimPanel/VBox/BtnGrid/AudioBtn
@onready var input_vis_btn: Button = $HUD/SimPanel/VBox/BtnGrid/InputVisBtn
@onready var replay_btn: Button = $HUD/SimPanel/VBox/BtnGrid/ReplayBtn
@onready var close_panel_btn: Button = $HUD/SimPanel/VBox/BtnGrid/ClosePanelBtn
@onready var pfd_hud: PfdHud = $HUD/PfdHud
@onready var scorecard_modal: PanelContainer = $HUD/ScorecardModal
@onready var score_title: Label = $HUD/ScorecardModal/VBox/ScoreTitle
@onready var score_metrics: Label = $HUD/ScorecardModal/VBox/ScoreMetrics
@onready var fly_again_btn: Button = $HUD/ScorecardModal/VBox/BtnRow/FlyAgainBtn
@onready var setup_btn: Button = $HUD/ScorecardModal/VBox/BtnRow/SetupBtn
@onready var sim_audio: SimAudioEngine = $SimAudioEngine

var aircraft_id := "da40"
var airport_id := ""
var spawn_id := "runway09"
var camera_mode := "chase"
var lighting_idx := 0 # 0=Daylight, 1=Golden, 2=Night
var weather_id := "calm"
var fault_id := "none"
var recording := false
var autopilot_requested := false
var autopilot_mode_idx := 0 # 0=MANUAL, 1=SHARED, 2=ASSIST, 3=AUTOPILOT
const AUTOPILOT_CYCLE := [
	{"id": "MANUAL", "label": "AP: OFF"},
	{"id": "SHARED", "label": "AP: SHARE"},
	{"id": "ASSIST", "label": "AP: ASST"},
	{"id": "AUTOPILOT", "label": "AP: ILS"},
]
var autopilot_pending_t := 0.0
var seat_height_m := 0.0
var seat_tilt_deg := 0.0
var input_deadzone := 0.04
var input_sensitivity := 1.0
var raw_pitch_in := 0.0
var raw_roll_in := 0.0
var scenario_paths: Array[String] = []
var replay_frames: Array = []
var replay_ctrls: Array = []
var replay_times: Array[float] = []
var replay_active := false
var replay_time := 0.0
const REPLAY_DT := 0.10
var sync_ctrl_from_jsbsim := false
var custom_weather: Dictionary = {}

var world_enhancer: WorldEnhancer = null
var world_collider: WorldCollider = WorldCollider.new()
var flight_fx: FlightFX = null
var crash_shake_t := 0.0
var last_crash_t := -1.0
var cam_trauma := 0.0
var cam_trauma_last_us := 0
var cam_shake_t := 0.0
var cam_shake_strength := 1.0
var cam_head_off := Vector3.ZERO
var cam_head_vel := Vector3.ZERO
var cam_fov_cur := 58.0
var cam_chase_yaw := 0.0
var cam_chase_pitch := 0.0
var cam_chase_bank := 0.0
var cam_chase_pull := 0.0
var cam_chase_lead := Vector3.ZERO
var cam_chase_snap := true
var _prev_cam_on_ground := true
var active_airport: Node3D = null
var active_model: Node3D = null
var rig_nodes: Dictionary = {}
var rig_rest_quats: Dictionary = {}
var threat_pills: Dictionary = {}

# Live 3D cockpit SubViewport displays
var pfd_vp: SubViewport = null
var pfd_3d: PfdHud = null
var mfd_vp: SubViewport = null
var mfd_3d: ApproachMap = null
var ecam_u_vp: SubViewport = null
var ecam_u_lbl: Label = null
var ecam_l_vp: SubViewport = null
var ecam_l_lbl: Label = null
var ecam_timer := 0.0
var hud_draw_timer := 0.0
var world_map: WorldMapModal = null
var map_trail: PackedVector3Array = PackedVector3Array()
var map_wp_active := false
var map_wp_xz := Vector2.ZERO
var map_track_up := false
var map_show_sat := true

# Orbit camera state
var orbit_yaw := 0.7
var orbit_pitch := 0.25
var orbit_dist := 16.0
var orbiting := false

# Pilot inputs (NEVER overwritten by JSBSim telemetry packets)
var cmd := {
	"throttle01": 0.0,
	"pitchCmd": 0.0,
	"pitchTrim": 0.0,
	"rollCmd": 0.0,
	"yawCmd": 0.0,
	"flapDeg": 0.0,
	"gearTarget": 1.0,
	"brake": false,
	"leftBrake": 0.0,
	"rightBrake": 0.0,
}

# Physics telemetry state
var state := {
	"x": -410.0, "y": 1.125, "z": 210.0,
	"headingRad": -PI * 0.5, "headingDeg": 90.0, "pitchRad": 0.0, "rollRad": 0.0, "rollDeg": 0.0,
	"speedMps": 0.0, "groundSpeedMps": 0.0, "verticalSpeedFpm": 0.0, "aglM": 0.0,
	"aoaDeg": 0.0, "betaDeg": 0.0, "stallWarning": false, "onGround": true,
	"ilsLocErrDeg": 0.0, "ilsGsErrDeg": 0.0, "windNorthMps": 0.0, "windEastMps": 0.0,
	"surfaceType": "PAVED", "activeFault": "none", "engineStatus": [650.0],
	"autonomyMode": "MANUAL", "autonomyAlpha": 0.0, "autonomyPolicy": "", "workloadScore": 0.0, "overrideActive": false,
	"aileronLeftRad": 0.0, "aileronRightRad": 0.0, "elevatorRad": 0.0, "rudderRad": 0.0,
	"flapDeg": 0.0, "flapRad": 0.0, "gear01": 1.0, "propRpm": 650.0,
	"recorderActive": false, "lastLanding": null,
}
var flap_step := 0

var render_pos := Vector3(-410.0, 1.125, 210.0)
var render_quat := Quaternion.IDENTITY
var snap_next_frame := true

var ws := WebSocketPeer.new()
var ws_connected := false
var ws_reconnect_timer := 0.0
var ctrl_send_timer := 0.0
var latest_jsbsim := {}
var sim_epoch := 0
var _pkt_pos := Vector3.ZERO
var _pkt_vel := Vector3.ZERO
var _pkt_has_prev := false
var _pkt_prev_s := 0.0
var _pkt_age := 0.0


func _ready() -> void:
	world_enhancer = WorldEnhancer.new()
	world_enhancer.name = "WorldEnhancer"
	add_child(world_enhancer)
	flight_fx = FlightFX.new()
	flight_fx.name = "FlightFX"
	add_child(flight_fx)
	_apply_hud_theme()
	_setup_threat_pills()
	_setup_cockpit_viewports()
	_setup_world_map()
	_setup_ui()
	_configure_environment()
	var init_ac := "da40"
	var init_lt := 0
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--aircraft="):
			var req_ac := arg.trim_prefix("--aircraft=")
			if AIRCRAFT_SPECS.has(req_ac):
				init_ac = req_ac
		elif arg.begins_with("--lighting="):
			init_lt = clampi(int(arg.trim_prefix("--lighting=")), 0, 2)
		elif arg.begins_with("--camera="):
			var req_cam := arg.trim_prefix("--camera=")
			if CAM_KEYS.has(req_cam):
				camera_mode = req_cam
		elif arg == "--panel=1":
			sim_panel.visible = true
		elif arg == "--input_vis=1":
			input_vis.visible = true
	var cam_idx := CAM_KEYS.find(camera_mode)
	if cam_idx >= 0:
		camera_select.select(cam_idx)
	_apply_lighting(init_lt)
	_select_aircraft(init_ac)
	aircraft_select.select(maxi(0, AIRCRAFT_KEYS.find(init_ac)))
	_connect_ws()


func _make_glass_style(bg: Color, border: Color, radius := 8, pad_h := 10, pad_v := 6) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(1)
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = pad_h
	sb.content_margin_right = pad_h
	sb.content_margin_top = pad_v
	sb.content_margin_bottom = pad_v
	return sb


func _apply_hud_theme() -> void:
	var glass_bg := Color(0.04, 0.06, 0.10, 0.84)
	var border_col := Color(0.32, 0.48, 0.66, 0.68)
	var amber := Color(1.0, 0.55, 0.16, 0.90)

	top_bar.add_theme_stylebox_override("panel", _make_glass_style(glass_bg, border_col, 8, 8, 4))
	sim_panel.add_theme_stylebox_override("panel", _make_glass_style(glass_bg, border_col, 8, 10, 10))
	telemetry_bar.add_theme_stylebox_override("panel", _make_glass_style(glass_bg, border_col, 8, 10, 6))
	scorecard_modal.add_theme_stylebox_override("panel", _make_glass_style(Color(0.04, 0.06, 0.11, 0.92), amber, 10, 16, 12))

	var btn_normal := _make_glass_style(Color(0.09, 0.13, 0.20, 0.88), Color(0.34, 0.50, 0.68, 0.55), 5, 8, 4)
	var btn_hover := _make_glass_style(Color(0.14, 0.21, 0.31, 0.94), amber, 5, 8, 4)
	var btn_press := _make_glass_style(Color(0.24, 0.16, 0.08, 0.96), amber, 5, 8, 4)
	var controls: Array[BaseButton] = [
		aircraft_select, airport_select, spawn_select, camera_select,
		lighting_btn, autopilot_btn, sim_panel_btn, reset_btn,
		weather_select, fault_select, scenario_select,
		record_btn, pfd_btn, audio_btn, input_vis_btn, replay_btn, close_panel_btn,
		fly_again_btn, setup_btn,
	]
	var popup_bg := _make_glass_style(Color(0.05, 0.08, 0.13, 0.96), border_col, 6, 6, 6)
	var popup_hover := _make_glass_style(Color(0.16, 0.24, 0.36, 0.96), amber, 4, 6, 4)
	for b in controls:
		b.add_theme_stylebox_override("normal", btn_normal)
		b.add_theme_stylebox_override("hover", btn_hover)
		b.add_theme_stylebox_override("pressed", btn_press)
		b.add_theme_stylebox_override("focus", btn_hover)
		b.add_theme_color_override("font_color", Color(0.90, 0.94, 1.0))
		b.add_theme_color_override("font_hover_color", Color(1.0, 0.86, 0.62))
		b.add_theme_font_size_override("font_size", 12)
		if b is OptionButton:
			var pop := (b as OptionButton).get_popup()
			pop.add_theme_stylebox_override("panel", popup_bg)
			pop.add_theme_stylebox_override("hover", popup_hover)
			pop.add_theme_color_override("font_color", Color(0.90, 0.94, 1.0))
			pop.add_theme_color_override("font_hover_color", Color(1.0, 0.86, 0.62))
	fly_again_btn.add_theme_stylebox_override("normal", _make_glass_style(Color(0.60, 0.29, 0.06, 0.95), amber, 6, 12, 6))


func _setup_threat_pills() -> void:
	var specs := [
		["STALL", Color(0.88, 0.12, 0.14, 0.94)],
		["SINK", Color(0.90, 0.22, 0.08, 0.92)],
		["BANK", Color(0.86, 0.48, 0.06, 0.92)],
		["GRASS", Color(0.76, 0.50, 0.06, 0.90)],
		["ENG1", Color(0.88, 0.14, 0.12, 0.94)],
		["ENG2", Color(0.88, 0.14, 0.12, 0.94)],
		["CRASH", Color(0.92, 0.08, 0.10, 0.96)],
		["AP", Color(0.08, 0.56, 0.84, 0.94)],
		["SHARE", Color(0.06, 0.64, 0.62, 0.94)],
		["ASST", Color(0.14, 0.62, 0.34, 0.94)],
		["RECOV", Color(0.88, 0.16, 0.18, 0.96)],
	]
	for s in specs:
		var key: String = s[0]
		var col: Color = s[1]
		var pc := PanelContainer.new()
		pc.visible = false
		pc.mouse_filter = Control.MOUSE_FILTER_IGNORE
		pc.add_theme_stylebox_override("panel", _make_glass_style(col, Color(1.0, 1.0, 1.0, 0.72), 12, 12, 3))
		var lbl := Label.new()
		lbl.text = key
		lbl.add_theme_color_override("font_color", Color.WHITE)
		lbl.add_theme_font_size_override("font_size", 12)
		lbl.mouse_filter = Control.MOUSE_FILTER_IGNORE
		pc.add_child(lbl)
		threat_bar.add_child(pc)
		threat_pills[key] = pc


func _setup_cockpit_viewports() -> void:
	pfd_vp = SubViewport.new()
	pfd_vp.disable_3d = true
	pfd_vp.transparent_bg = false
	pfd_vp.handle_input_locally = false
	pfd_vp.size = Vector2i(360, 250)
	pfd_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	pfd_3d = PfdHud.new()
	pfd_3d.size = Vector2(360, 250)
	pfd_vp.add_child(pfd_3d)
	add_child(pfd_vp)

	mfd_vp = SubViewport.new()
	mfd_vp.disable_3d = true
	mfd_vp.transparent_bg = false
	mfd_vp.handle_input_locally = false
	mfd_vp.size = Vector2i(360, 250)
	mfd_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	mfd_3d = ApproachMap.new()
	mfd_3d.is_mfd = true
	mfd_3d.clip_contents = true
	mfd_3d.size = Vector2(360, 250)
	mfd_vp.add_child(mfd_3d)
	add_child(mfd_vp)

	var make_ecam := func(title: String) -> Array:
		var vp := SubViewport.new()
		vp.disable_3d = true
		vp.transparent_bg = false
		vp.handle_input_locally = false
		vp.size = Vector2i(256, 256)
		vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		var bg := ColorRect.new()
		bg.color = Color(0.02, 0.03, 0.05, 1.0)
		bg.size = Vector2(256, 256)
		vp.add_child(bg)
		var hdr := Label.new()
		hdr.text = title
		hdr.position = Vector2(12, 8)
		hdr.add_theme_color_override("font_color", Color(0.35, 0.85, 1.0))
		hdr.add_theme_font_size_override("font_size", 15)
		vp.add_child(hdr)
		var lbl := Label.new()
		lbl.position = Vector2(12, 34)
		lbl.size = Vector2(232, 212)
		lbl.add_theme_color_override("font_color", Color(0.45, 0.96, 0.60))
		lbl.add_theme_font_size_override("font_size", 13)
		vp.add_child(lbl)
		add_child(vp)
		return [vp, lbl]

	var eu: Array = make_ecam.call("ECAM E/WD")
	ecam_u_vp = eu[0]
	ecam_u_lbl = eu[1]
	var el: Array = make_ecam.call("ECAM SD / SYS")
	ecam_l_vp = el[0]
	ecam_l_lbl = el[1]


func _set_screen_viewport_mat(node_name: String, vp: SubViewport) -> void:
	var n = rig_nodes.get(node_name, null)
	if n is MeshInstance3D:
		var mi := n as MeshInstance3D
		var mat := StandardMaterial3D.new()
		mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		mat.albedo_texture = vp.get_texture()
		mat.roughness = 0.25
		mat.emission_enabled = false
		mat.cull_mode = BaseMaterial3D.CULL_BACK
		mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _is_a320(aid: String) -> bool:
	return aid == "a320" or aid == "a320neo"


func _is_f16(aid: String) -> bool:
	return aid == "f16"


func _setup_world_map() -> void:
	var hud_layer := $HUD as CanvasLayer
	world_map = WorldMapModal.new()
	world_map.name = "WorldMapModal"
	hud_layer.add_child(world_map)
	world_map.close_requested.connect(func(): _set_world_map_open(false))
	world_map.spawn_requested.connect(func(sp_id: String):
		if sp_id.begins_with("fs:"):
			_teleport_to_frostspine(sp_id.trim_prefix("fs:"))
		elif sp_id.begins_with("ih:"):
			_teleport_to_ironhorn(sp_id.trim_prefix("ih:"))
		elif sp_id.begins_with("va:"):
			_teleport_to_valencroft(sp_id.trim_prefix("va:"))
		elif sp_id.begins_with("ae:"):
			_teleport_to_aegis(sp_id.trim_prefix("ae:"))
		elif SPAWN_KEYS.has(sp_id):
			spawn_id = sp_id
			spawn_select.select(maxi(0, SPAWN_KEYS.find(sp_id)))
			_reset_aircraft(false)
	)
	world_map.waypoint_changed.connect(func(active: bool, xz: Vector2):
		map_wp_active = active
		map_wp_xz = xz
	)
	world_map.mode_changed.connect(func(t_up: bool, s_sat: bool):
		map_track_up = t_up
		map_show_sat = s_sat
		approach_map.track_up = t_up
		approach_map.show_sat = s_sat
		approach_map.queue_redraw()
	)
	approach_map.map_clicked.connect(func(): _set_world_map_open(not world_map.is_open()))


func _teleport_to_frostspine(dest: String) -> void:
	if airport_id != "intl_hub_v1":
		return
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]
	var spots := {
		"port_aurora": {"x": 31300.0, "y": 94.75 + float(spec["gear_h"]), "z": 6120.0, "hdg": 0.0, "spd": 0.0, "air": false, "gy": 94.75},
		"bridge": {"x": 23600.0, "y": 560.0, "z": -1900.0, "hdg": 115.0, "spd": float(spec["stall_mps"]) * 1.6, "air": true, "gy": 0.0},
		"isles": {"x": 41800.0, "y": 5200.0, "z": 3600.0, "hdg": 45.0, "spd": float(spec["stall_mps"]) * 1.7, "air": true, "gy": 0.0},
		"volcano": {"x": 14600.0, "y": 2100.0, "z": 21900.0, "hdg": 45.0, "spd": float(spec["stall_mps"]) * 1.65, "air": true, "gy": 0.0},
		"peaks": {"x": 33500.0, "y": 5400.0, "z": -8200.0, "hdg": 38.0, "spd": float(spec["stall_mps"]) * 1.8, "air": true, "gy": 0.0},
		"skyhold": {"x": 55800.0, "y": 4452.67 + float(spec["gear_h"]), "z": -22560.0, "hdg": 0.0, "spd": 0.0, "air": false, "gy": 4452.67},
	}
	if not spots.has(dest):
		return
	var s: Dictionary = spots[dest]
	state["x"] = float(s["x"])
	state["y"] = float(s["y"])
	state["z"] = float(s["z"])
	state["groundY"] = float(s["gy"])
	state["headingDeg"] = float(s["hdg"])
	state["headingRad"] = -deg_to_rad(float(s["hdg"]))
	state["pitchRad"] = 0.0
	state["rollRad"] = 0.0
	state["rollDeg"] = 0.0
	state["speedMps"] = float(s["spd"])
	state["groundSpeedMps"] = float(s["spd"])
	state["verticalSpeedFpm"] = 0.0
	state["onGround"] = not bool(s["air"])
	state["gear01"] = 0.0 if bool(s["air"]) else 1.0
	cmd["gearTarget"] = 0.0 if bool(s["air"]) else 1.0
	cmd["throttle01"] = 0.72 if bool(s["air"]) else 0.0
	state["throttle01"] = cmd["throttle01"]
	state["activeFault"] = "none"
	state["lastLanding"] = null
	scorecard_modal.visible = false
	map_trail.clear()
	crash_shake_t = 0.0
	render_pos = Vector3(state["x"], state["y"], state["z"])
	render_quat = Quaternion.from_euler(Vector3(state["pitchRad"], state["headingRad"], state["rollRad"]))
	snap_next_frame = true
	if ws_connected:
		var sp_out := {
			"label": dest, "x": state["x"], "groundY": state["groundY"], "z": state["z"],
			"altOffset": maxf(0.0, float(state["y"]) - float(state["groundY"]) - float(spec["gear_h"])),
			"headingDeg": state["headingDeg"], "speedMps": state["speedMps"], "airborne": bool(s["air"]),
		}
		_ws_send({"type": "reset", "airport": airport_id, "spawn": sp_out, "epoch": sim_epoch})


func _teleport_to_ironhorn(dest: String) -> void:
	if airport_id != "intl_hub_v1":
		return
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]
	var gh := float(spec["gear_h"])
	var spots := {
		"korshaven": {"x": -29800.0, "y": 9.8 + gh, "z": 4000.0, "hdg": 130.0, "spd": 0.0, "air": false, "gy": 9.8},
		"fjords": {"x": -64800.0, "y": 1350.0, "z": -42000.0, "hdg": 168.0, "spd": float(spec["stall_mps"]) * 1.75, "air": true, "gy": 0.0},
		"canyon": {"x": -73800.0, "y": 920.0, "z": 5200.0, "hdg": 45.0, "spd": float(spec["stall_mps"]) * 1.85, "air": true, "gy": 0.0},
		"dam": {"x": -57800.0, "y": 1220.0, "z": -3800.0, "hdg": 125.0, "spd": float(spec["stall_mps"]) * 1.55, "air": true, "gy": 0.0},
		"dry_lake": {"x": -64800.0, "y": 741.8 + gh, "z": 34000.0, "hdg": 40.0, "spd": 0.0, "air": false, "gy": 741.8},
		"cvn09": {"x": -100800.0, "y": 21.0 + gh, "z": 2000.0, "hdg": 70.0, "spd": 0.0, "air": false, "gy": 21.0},
		"karst": {"x": -40800.0, "y": 980.0, "z": 38000.0, "hdg": 45.0, "spd": float(spec["stall_mps"]) * 1.6, "air": true, "gy": 0.0},
		"glacier": {"x": -85800.0, "y": 2861.8 + gh, "z": -24000.0, "hdg": 60.0, "spd": 0.0, "air": false, "gy": 2861.8},
	}
	if not spots.has(dest):
		return
	var s: Dictionary = spots[dest]
	state["x"] = float(s["x"])
	state["y"] = float(s["y"])
	state["z"] = float(s["z"])
	state["groundY"] = float(s["gy"])
	state["headingDeg"] = float(s["hdg"])
	state["headingRad"] = -deg_to_rad(float(s["hdg"]))
	state["pitchRad"] = 0.0
	state["rollRad"] = 0.0
	state["rollDeg"] = 0.0
	state["speedMps"] = float(s["spd"])
	state["groundSpeedMps"] = float(s["spd"])
	state["verticalSpeedFpm"] = 0.0
	state["onGround"] = not bool(s["air"])
	state["gear01"] = 0.0 if bool(s["air"]) else 1.0
	cmd["gearTarget"] = 0.0 if bool(s["air"]) else 1.0
	cmd["throttle01"] = 0.72 if bool(s["air"]) else 0.0
	state["throttle01"] = cmd["throttle01"]
	state["activeFault"] = "none"
	state["lastLanding"] = null
	scorecard_modal.visible = false
	map_trail.clear()
	crash_shake_t = 0.0
	render_pos = Vector3(state["x"], state["y"], state["z"])
	render_quat = Quaternion.from_euler(Vector3(state["pitchRad"], state["headingRad"], state["rollRad"]))
	snap_next_frame = true
	if ws_connected:
		var sp_out := {
			"label": dest, "x": state["x"], "groundY": state["groundY"], "z": state["z"],
			"altOffset": maxf(0.0, float(state["y"]) - float(state["groundY"]) - gh),
			"headingDeg": state["headingDeg"], "speedMps": state["speedMps"], "airborne": bool(s["air"]),
		}
		_ws_send({"type": "reset", "airport": airport_id, "spawn": sp_out, "epoch": sim_epoch})


func _teleport_to_valencroft(dest: String) -> void:
	if airport_id != "intl_hub_v1":
		return
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]
	var gh := float(spec["gear_h"])
	var spots := {
		"lake_verena": {"x": -43280.0, "y": 420.0, "z": -123200.0, "hdg": 65.0, "spd": float(spec["stall_mps"]) * 1.8, "air": true, "gy": 0.0},
		"valley_afb": {"x": -16280.0, "y": 14.7 + gh, "z": -132000.0, "hdg": 65.0, "spd": 0.0, "air": false, "gy": 14.7},
		"gorge": {"x": -280.0, "y": 900.0, "z": -120500.0, "hdg": 145.0, "spd": float(spec["stall_mps"]) * 1.85, "air": true, "gy": 0.0},
		"dams": {"x": -1780.0, "y": 1580.0, "z": -136000.0, "hdg": 120.0, "spd": float(spec["stall_mps"]) * 1.65, "air": true, "gy": 0.0},
		"fjords": {"x": -61280.0, "y": 950.0, "z": -192000.0, "hdg": 195.0, "spd": float(spec["stall_mps"]) * 1.7, "air": true, "gy": 0.0},
		"castle": {"x": -62280.0, "y": 960.0, "z": -97800.0, "hdg": 45.0, "spd": float(spec["stall_mps"]) * 1.5, "air": true, "gy": 0.0},
		"city": {"x": 23720.0, "y": 12.7 + gh, "z": -78000.0, "hdg": 45.0, "spd": 0.0, "air": false, "gy": 12.7},
		"ski": {"x": -34280.0, "y": 3850.0, "z": -147000.0, "hdg": 55.0, "spd": float(spec["stall_mps"]) * 1.75, "air": true, "gy": 0.0},
	}
	if not spots.has(dest):
		return
	var s: Dictionary = spots[dest]
	state["x"] = float(s["x"])
	state["y"] = float(s["y"])
	state["z"] = float(s["z"])
	state["groundY"] = float(s["gy"])
	state["headingDeg"] = float(s["hdg"])
	state["headingRad"] = -deg_to_rad(float(s["hdg"]))
	state["pitchRad"] = 0.0
	state["rollRad"] = 0.0
	state["rollDeg"] = 0.0
	state["speedMps"] = float(s["spd"])
	state["groundSpeedMps"] = float(s["spd"])
	state["verticalSpeedFpm"] = 0.0
	state["onGround"] = not bool(s["air"])
	state["gear01"] = 0.0 if bool(s["air"]) else 1.0
	cmd["gearTarget"] = 0.0 if bool(s["air"]) else 1.0
	cmd["throttle01"] = 0.72 if bool(s["air"]) else 0.0
	state["throttle01"] = cmd["throttle01"]
	state["activeFault"] = "none"
	state["lastLanding"] = null
	scorecard_modal.visible = false
	map_trail.clear()
	crash_shake_t = 0.0
	render_pos = Vector3(state["x"], state["y"], state["z"])
	render_quat = Quaternion.from_euler(Vector3(state["pitchRad"], state["headingRad"], state["rollRad"]))
	snap_next_frame = true
	if ws_connected:
		var sp_out := {
			"label": dest, "x": state["x"], "groundY": state["groundY"], "z": state["z"],
			"altOffset": maxf(0.0, float(state["y"]) - float(state["groundY"]) - gh),
			"headingDeg": state["headingDeg"], "speedMps": state["speedMps"], "airborne": bool(s["air"]),
		}
		_ws_send({"type": "reset", "airport": airport_id, "spawn": sp_out, "epoch": sim_epoch})


func _teleport_to_aegis(dest: String) -> void:
	if airport_id != "intl_hub_v1":
		return
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]
	var gh := float(spec["gear_h"])
	var spots := {
		"bay_intl": {"x": 15200.0, "y": 5.72 + gh, "z": 73500.0, "hdg": 0.0, "spd": 0.0, "air": false, "gy": 5.72},
		"megacity": {"x": 21200.0, "y": 420.0, "z": 97000.0, "hdg": 295.0, "spd": float(spec["stall_mps"]) * 1.6, "air": true, "gy": 0.0},
		"port": {"x": 4200.0, "y": 240.0, "z": 78500.0, "hdg": 150.0, "spd": float(spec["stall_mps"]) * 1.5, "air": true, "gy": 0.0},
		"farmland": {"x": 29200.0, "y": 380.0, "z": 128000.0, "hdg": 70.0, "spd": float(spec["stall_mps"]) * 1.5, "air": true, "gy": 0.0},
		"atoll": {"x": 75500.0, "y": 240.0, "z": 77200.0, "hdg": 72.0, "spd": float(spec["stall_mps"]) * 1.6, "air": true, "gy": 0.0},
		"ridge6": {"x": 79400.0, "y": 185.72 + gh, "z": 111000.0, "hdg": 90.0, "spd": 0.0, "air": false, "gy": 185.72},
		"lukla16": {"x": 92000.0, "y": 820.0, "z": 131500.0, "hdg": 345.0, "spd": float(spec["stall_mps"]) * 1.4, "air": true, "gy": 0.0},
		"whiteout": {"x": 48700.0, "y": 18.72 + gh, "z": 153500.0, "hdg": 105.0, "spd": 0.0, "air": false, "gy": 18.72},
	}
	if not spots.has(dest):
		return
	var s: Dictionary = spots[dest]
	state["x"] = float(s["x"])
	state["y"] = float(s["y"])
	state["z"] = float(s["z"])
	state["groundY"] = float(s["gy"])
	state["headingDeg"] = float(s["hdg"])
	state["headingRad"] = -deg_to_rad(float(s["hdg"]))
	state["pitchRad"] = 0.0
	state["rollRad"] = 0.0
	state["rollDeg"] = 0.0
	state["speedMps"] = float(s["spd"])
	state["groundSpeedMps"] = float(s["spd"])
	state["verticalSpeedFpm"] = 0.0
	state["onGround"] = not bool(s["air"])
	state["gear01"] = 0.0 if bool(s["air"]) else 1.0
	cmd["gearTarget"] = 0.0 if bool(s["air"]) else 1.0
	cmd["throttle01"] = 0.72 if bool(s["air"]) else 0.0
	state["throttle01"] = cmd["throttle01"]
	state["activeFault"] = "none"
	state["lastLanding"] = null
	scorecard_modal.visible = false
	map_trail.clear()
	crash_shake_t = 0.0
	render_pos = Vector3(state["x"], state["y"], state["z"])
	render_quat = Quaternion.from_euler(Vector3(state["pitchRad"], state["headingRad"], state["rollRad"]))
	snap_next_frame = true
	if ws_connected:
		var sp_out := {
			"label": dest, "x": state["x"], "groundY": state["groundY"], "z": state["z"],
			"altOffset": maxf(0.0, float(state["y"]) - float(state["groundY"]) - gh),
			"headingDeg": state["headingDeg"], "speedMps": state["speedMps"], "airborne": bool(s["air"]),
		}
		_ws_send({"type": "reset", "airport": airport_id, "spawn": sp_out, "epoch": sim_epoch})


func _set_world_map_open(open_now: bool) -> void:
	if world_map == null:
		return
	if open_now:
		orbiting = false
		world_map.track_up = map_track_up
		world_map.show_sat = map_show_sat
		world_map.wp_active = map_wp_active
		world_map.wp_xz = map_wp_xz
		world_map.open_map(_build_map_data(), str(AIRPORTS[airport_id]["name"]))
	else:
		world_map.close_map()


func _build_map_data() -> Dictionary:
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]
	var ground_y := float(state.get("groundY", 0.105))
	var kt := float(state["speedMps"]) * 1.94384
	var alt_ft := maxf(0.0, (float(state["y"]) - (ground_y + float(spec["gear_h"]))) * 3.28084)
	var agl_ft := maxf(0.0, float(state.get("aglM", 0.0)) * 3.28084)
	var hdg := fposmod(rad_to_deg(-float(state["headingRad"])), 360.0)
	var gear_txt := ("DN" if float(state["gear01"]) > 0.9 else ("UP" if float(state["gear01"]) < 0.1 else "TR")) if spec["retractable"] else "FIX"
	var thr_pct := float(state.get("throttle01", cmd["throttle01"]) if (ws_connected or replay_active) else cmd["throttle01"]) * 100.0
	var ap_cfg: Dictionary = AIRPORTS[airport_id]
	var rwy_cx := float(ap_cfg.get("rwy_cx", 0.0))
	var rwy27_map := absf(fposmod(hdg - 270.0 + 180.0, 360.0) - 180.0) < 90.0
	var active_tdz_x := (2.0 * rwy_cx - float(ap_cfg["tdz_x"])) if rwy27_map else float(ap_cfg["tdz_x"])
	return {
		"airport_id": airport_id,
		"aircraft_id": aircraft_id,
		"short_label": str(ap_cfg.get("short_label", "")),
		"rwy_cx": rwy_cx,
		"rwy_len_m": float(ap_cfg["rwy_len_m"]),
		"rwy_width_m": float(ap_cfg.get("rwy_width_m", 45.0)),
		"rwy_hdg_deg": float(ap_cfg.get("rwy_hdg_deg", 90.0)),
		"rwy_z": float(ap_cfg["rwy_z"]),
		"tdz_x": active_tdz_x,
		"x": float(state["x"]),
		"z": float(state["z"]),
		"hdg_deg": hdg,
		"wind_n_mps": float(state.get("windNorthMps", 0.0)),
		"wind_e_mps": float(state.get("windEastMps", 0.0)),
		"ils_loc_deg": float(state.get("ilsLocErrDeg", 0.0)),
		"ils_gs_deg": float(state.get("ilsGsErrDeg", 0.0)),
		"agl_ft": agl_ft,
		"alt_ft": alt_ft,
		"ias_kt": kt,
		"vs_fpm": float(state.get("verticalSpeedFpm", 0.0)),
		"thr_pct": thr_pct,
		"flap_deg": float(state["flapDeg"]),
		"gear_txt": gear_txt,
		"on_ground": bool(state["onGround"]),
		"surface": str(state.get("surfaceType", "PAVED")),
		"trail": map_trail,
		"waypoint_active": map_wp_active,
		"waypoint_xz": map_wp_xz,
		"track_up": map_track_up,
		"show_sat": map_show_sat,
	}


func _bind_cockpit_screens() -> void:
	if _is_f16(aircraft_id):
		ecam_u_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		ecam_l_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		pfd_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		mfd_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		return
	if _is_a320(aircraft_id):
		pfd_vp.size = Vector2i(288, 288)
		pfd_3d.size = Vector2(288, 288)
		mfd_vp.size = Vector2i(288, 288)
		mfd_3d.size = Vector2(288, 288)
		_set_screen_viewport_mat("screen_pfd_capt", pfd_vp)
		_set_screen_viewport_mat("screen_pfd_fo", pfd_vp)
		_set_screen_viewport_mat("screen_nd_capt", mfd_vp)
		_set_screen_viewport_mat("screen_nd_fo", mfd_vp)
		_set_screen_viewport_mat("screen_ecam_upper", ecam_u_vp)
		_set_screen_viewport_mat("screen_ecam_lower", ecam_l_vp)
		ecam_u_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		ecam_l_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	else:
		pfd_vp.size = Vector2i(360, 250)
		pfd_3d.size = Vector2(360, 250)
		mfd_vp.size = Vector2i(360, 250)
		mfd_3d.size = Vector2(360, 250)
		ecam_u_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		ecam_l_vp.render_target_update_mode = SubViewport.UPDATE_DISABLED
		_set_screen_viewport_mat("screen_pfd_glass", pfd_vp)
		_set_screen_viewport_mat("screen_mfd_glass", mfd_vp)
	pfd_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	mfd_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
	hud_draw_timer = 1.0
	ecam_timer = 1.0


func _setup_ui() -> void:
	aircraft_select.add_item("Diamond DA40 NG", 0)
	aircraft_select.add_item("Airbus A320 (neo mesh)", 1)
	aircraft_select.add_item("Airbus A320neo (LEAP + FBW)", 2)
	aircraft_select.add_item("F-16C Block 50 (JSBSim F110)", 3)
	aircraft_select.item_selected.connect(func(idx: int): _select_aircraft(AIRCRAFT_KEYS[clampi(idx, 0, AIRCRAFT_KEYS.size() - 1)]))

	for i in AIRPORT_KEYS.size():
		airport_select.add_item(AIRPORTS[AIRPORT_KEYS[i]]["name"], i)
	airport_select.item_selected.connect(func(idx: int):
		_select_airport(AIRPORT_KEYS[idx])
	)

	var spawn_labels := ["Runway 09", "Runway 27", "Gate 3 (Apron)", "Final Approach (09)"]
	for i in spawn_labels.size():
		spawn_select.add_item(spawn_labels[i], i)
	spawn_select.item_selected.connect(func(idx: int):
		spawn_id = SPAWN_KEYS[idx]
		_reset_aircraft(false)
	)

	var cam_labels := ["Chase", "Cockpit POV", "Orbit", "ATC Tower"]
	for i in cam_labels.size():
		camera_select.add_item(cam_labels[i], i)
	camera_select.item_selected.connect(func(idx: int):
		camera_mode = CAM_KEYS[idx]
		orbit_dist = float(AIRCRAFT_SPECS[aircraft_id]["orbit_dist"])
	)

	for i in WEATHER_KEYS.size():
		weather_select.add_item(WEATHER_PRESETS[WEATHER_KEYS[i]]["label"], i)
	weather_select.item_selected.connect(func(idx: int):
		weather_id = WEATHER_KEYS[idx]
		custom_weather.clear()
		scenario_select.select(0)
		_send_weather()
	)

	for i in FAULTS.size():
		fault_select.add_item(FAULTS[i]["label"], i)
	fault_select.item_selected.connect(func(idx: int):
		fault_id = FAULTS[idx]["id"]
		_ws_send({"type": "fault", "fault": fault_id})
	)

	_scan_scenarios()
	scenario_select.item_selected.connect(func(idx: int):
		if idx > 0 and (idx - 1) < scenario_paths.size():
			_load_scenario_file(scenario_paths[idx - 1])
	)

	lighting_btn.pressed.connect(func(): _apply_lighting((lighting_idx + 1) % 3))
	autopilot_btn.pressed.connect(_toggle_autopilot)
	sim_panel_btn.pressed.connect(func(): sim_panel.visible = not sim_panel.visible)
	close_panel_btn.pressed.connect(func(): sim_panel.visible = false)
	reset_btn.pressed.connect(func(): _reset_aircraft(false))
	fly_again_btn.pressed.connect(func(): _reset_aircraft(false))
	setup_btn.pressed.connect(func(): sim_panel.visible = true)
	seat_height_slider.value_changed.connect(func(v: float):
		seat_height_m = v
		seat_height_label.text = "Seat Height: %+.2f m" % v
	)
	seat_tilt_slider.value_changed.connect(func(v: float):
		seat_tilt_deg = v
		seat_tilt_label.text = "Seat Tilt: %+.1f°" % v
	)
	deadzone_slider.value_changed.connect(func(v: float):
		input_deadzone = v
		deadzone_label.text = "Input Deadzone: %.2f" % v
	)
	sens_slider.value_changed.connect(func(v: float):
		input_sensitivity = v
		sens_label.text = "Input Sensitivity: %.2fx" % v
	)
	record_btn.pressed.connect(_toggle_recording)
	pfd_btn.pressed.connect(func(): pfd_hud.visible = not pfd_hud.visible)
	input_vis_btn.pressed.connect(func(): input_vis.visible = not input_vis.visible)
	replay_btn.pressed.connect(_toggle_replay)
	audio_btn.pressed.connect(func():
		sim_audio.muted = not sim_audio.muted
		audio_btn.text = "Audio: OFF" if sim_audio.muted else "Audio: ON"
	)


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
	var sp: Dictionary = AIRPORTS[airport_id]["spawns"][spawn_id].duplicate()
	if sp["airborne"]:
		sp["speedMps"] = AIRCRAFT_SPECS[aircraft_id]["approach_mps"]
	return sp


func _select_airport(id: String, reset_pose := true) -> void:
	if id == airport_id and active_airport != null:
		return
	airport_id = id
	var a_idx := AIRPORT_KEYS.find(id)
	if a_idx >= 0:
		airport_select.select(a_idx)
	if active_airport:
		active_airport.queue_free()
		active_airport = null
	active_airport = _load_glb_into(AIRPORTS[id]["path"], airport_root)
	if world_enhancer != null and active_airport != null:
		world_enhancer.enhance_airport(active_airport, id, AIRPORTS[id])
	var gov := get_node_or_null("/root/QualityGovernor")
	if gov != null:
		gov.call("apply")
	if world_collider != null:
		world_collider.load_airport(id)
	if flight_fx != null:
		flight_fx.clear_skids()
	if reset_pose:
		_reset_aircraft(false)


func _select_aircraft(id: String) -> void:
	aircraft_id = id
	var ac_idx := AIRCRAFT_KEYS.find(id)
	if ac_idx >= 0:
		aircraft_select.select(ac_idx)
	orbit_dist = float(AIRCRAFT_SPECS[id]["orbit_dist"])
	_select_airport(str(AIRCRAFT_SPECS[id].get("default_airport", "modern_airport_v2")), false)
	if active_model:
		active_model.queue_free()
		active_model = null
	rig_nodes.clear()
	rig_rest_quats.clear()
	active_model = _load_glb_into(AIRCRAFT_SPECS[id]["path"], aircraft_root)
	if active_model:
		_index_nodes(active_model)
		_bind_cockpit_screens()
		_apply_aircraft_clearcoat(active_model)
		_apply_da40_gear_clearance(id)
	_reset_aircraft(true)


func _apply_da40_gear_clearance(id: String) -> void:
	if id != "da40":
		return
	# Eliminate -2.3 cm main / -3.6 cm nose tire-to-pant intersections inside DA40NG_Trainer_v4.glb
	for nm in ["WheelPant_Main_L", "WheelPant_Main_L_WellTrim", "WheelPant_Main_R", "WheelPant_Main_R_WellTrim"]:
		if rig_nodes.has(nm):
			(rig_nodes[nm] as Node3D).position.y += 0.032
	for nm in ["WheelPant_Nose", "WheelPant_Nose_WellTrim"]:
		if rig_nodes.has(nm):
			(rig_nodes[nm] as Node3D).position.y += 0.038


func _apply_aircraft_clearcoat(node: Node) -> void:
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var mi := node as MeshInstance3D
		var nn := String(mi.name).to_lower()
		var skip_node := nn.contains("screen") or nn.contains("glass") or nn.contains("canopy") or nn.contains("tire") or nn.contains("wheel") or nn.contains("prop") or nn.contains("blade") or nn.contains("cockpit") or nn.contains("seat") or nn.contains("dial") or nn.contains("panel")
		if not skip_node:
			for s in mi.mesh.get_surface_count():
				var mat := mi.mesh.surface_get_material(s)
				if mat is StandardMaterial3D:
					var sm := mat as StandardMaterial3D
					var mn := String(sm.resource_name).to_lower()
					if sm.metallic < 0.2 and sm.roughness >= 0.16 and sm.roughness <= 0.60 and sm.transparency == BaseMaterial3D.TRANSPARENCY_DISABLED and not mn.contains("tire") and not mn.contains("rubber") and not mn.contains("glass") and not mn.contains("screen"):
						var dup := sm.duplicate() as StandardMaterial3D
						dup.clearcoat_enabled = true
						dup.clearcoat = 0.72
						dup.clearcoat_roughness = 0.12
						mi.set_surface_override_material(s, dup)
	for ch in node.get_children():
		_apply_aircraft_clearcoat(ch)


func _index_nodes(node: Node) -> void:
	rig_nodes[node.name] = node
	if node is Node3D:
		rig_rest_quats[node.name] = (node as Node3D).quaternion
	for child in node.get_children():
		_index_nodes(child)


func _reset_aircraft(reload_model := false, send_weather_now := true) -> void:
	sim_epoch += 1
	latest_jsbsim.clear()
	fault_id = "none"
	fault_select.select(0)
	autopilot_requested = false
	autopilot_mode_idx = 0
	autopilot_pending_t = 0.0
	autopilot_btn.text = "AP: OFF"
	state["autonomyMode"] = "MANUAL"
	state["autonomyAlpha"] = 0.0
	state["autonomyPolicy"] = ""
	state["workloadScore"] = 0.0
	state["fbwLaw"] = ""
	state["ecamAlert"] = ""
	state["overrideActive"] = false
	var sp := _build_spawn_payload()
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]

	flap_step = (2 if _is_a320(aircraft_id) else 1) if sp["airborne"] else 0
	cmd["throttle01"] = 0.45 if sp["airborne"] else 0.0
	cmd["pitchCmd"] = 0.0
	cmd["rollCmd"] = 0.0
	cmd["yawCmd"] = 0.0
	cmd["flapDeg"] = float(spec["approach_flap_deg"]) if sp["airborne"] else 0.0
	cmd["gearTarget"] = 1.0
	cmd["brake"] = false
	cmd["leftBrake"] = 0.0
	cmd["rightBrake"] = 0.0
	sync_ctrl_from_jsbsim = bool(sp["airborne"])
	replay_active = false
	replay_btn.text = "Replay Log"
	_update_physics_status_label()

	state["x"] = sp["x"]
	state["y"] = sp["groundY"] + spec["gear_h"] + sp["altOffset"]
	state["z"] = sp["z"]
	state["groundY"] = sp["groundY"]
	state["throttle01"] = cmd["throttle01"]
	state["headingRad"] = -deg_to_rad(sp["headingDeg"])
	state["headingDeg"] = sp["headingDeg"]
	state["pitchRad"] = 0.0
	state["rollRad"] = 0.0
	state["rollDeg"] = 0.0
	state["speedMps"] = sp["speedMps"]
	state["groundSpeedMps"] = 0.0 if sp["airborne"] else sp["speedMps"]
	state["verticalSpeedFpm"] = 0.0
	state["aglM"] = sp["altOffset"]
	state["onGround"] = not sp["airborne"]
	state["flapDeg"] = cmd["flapDeg"]
	state["flapRad"] = deg_to_rad(cmd["flapDeg"])
	state["gear01"] = 1.0
	state["propRpm"] = spec["idle_rpm"]
	state["stallWarning"] = false
	state["activeFault"] = "none"
	state["lastLanding"] = null
	_compute_offline_ils()
	scorecard_modal.visible = false
	map_trail.clear()
	crash_shake_t = 0.0
	last_crash_t = -1.0
	sim_audio.reset_callouts()
	if flight_fx != null:
		flight_fx.reset_fx()

	render_pos = Vector3(state["x"], state["y"], state["z"])
	render_quat = Quaternion.from_euler(Vector3(state["pitchRad"], state["headingRad"], state["rollRad"]))
	snap_next_frame = true

	if ws_connected:
		if reload_model:
			_ws_send({"type": "aircraft", "aircraft": aircraft_id, "airport": airport_id, "spawn": sp, "epoch": sim_epoch})
		else:
			_ws_send({"type": "reset", "airport": airport_id, "spawn": sp, "epoch": sim_epoch})
		if send_weather_now:
			_send_weather()


func _send_weather() -> void:
	var w: Dictionary = custom_weather.duplicate() if not custom_weather.is_empty() else WEATHER_PRESETS[weather_id].duplicate()
	if not w.has("surfacePreset"):
		w["surfacePreset"] = "PAVED"
	w["type"] = "weather"
	_ws_send(w)


func _toggle_recording() -> void:
	recording = not recording
	record_btn.text = "REC: ON" if recording else "REC: OFF"
	_ws_send({"type": "record", "enabled": recording})


func _resolve_external_dir(folder: String) -> String:
	var dev_path := ProjectSettings.globalize_path("res://../" + folder)
	if DirAccess.dir_exists_absolute(dev_path):
		return dev_path
	return OS.get_executable_path().get_base_dir().path_join(folder)


func _update_physics_status_label() -> void:
	if replay_active:
		physics_status.text = "REPLAY (%d)  " % replay_frames.size()
		physics_status.add_theme_color_override("font_color", Color(0.55, 0.85, 1.0))
	elif ws_connected:
		physics_status.text = "JSBSim 6-DOF  "
		physics_status.add_theme_color_override("font_color", Color(0.52, 0.94, 0.67))
	else:
		physics_status.text = "Local Physics  "
		physics_status.add_theme_color_override("font_color", Color(0.99, 0.88, 0.28))


func _scan_scenarios() -> void:
	scenario_paths.clear()
	scenario_select.clear()
	scenario_select.add_item("— Select Scenario —", 0)
	var dir_path := _resolve_external_dir("scenarios")
	var d := DirAccess.open(dir_path)
	if d == null:
		return
	var files := Array(d.get_files())
	files.sort()
	var idx := 1
	for f in files:
		if str(f).ends_with(".json"):
			var full := dir_path.path_join(str(f))
			var parsed = JSON.parse_string(FileAccess.get_file_as_string(full))
			var label := str(parsed.get("name", f)) if parsed is Dictionary else str(f)
			scenario_paths.append(full)
			scenario_select.add_item(label, idx)
			idx += 1


func _load_scenario_file(full_path: String) -> void:
	var txt := FileAccess.get_file_as_string(full_path)
	var sc = JSON.parse_string(txt)
	if not (sc is Dictionary):
		return
	var ac := str(sc.get("aircraft", aircraft_id))
	if not AIRCRAFT_SPECS.has(ac):
		ac = "da40"
	var ap := str(sc.get("airport", AIRCRAFT_SPECS[ac]["default_airport"]))
	var sp := str(sc.get("spawn", "runway09"))
	var lt := clampi(int(sc.get("lighting", lighting_idx)), 0, 2)
	spawn_id = sp if SPAWN_KEYS.has(sp) else "runway09"
	spawn_select.select(max(0, SPAWN_KEYS.find(spawn_id)))
	_apply_lighting(lt)
	if AIRPORTS.has(ap):
		_select_airport(ap, false)
	if ac != aircraft_id:
		aircraft_id = ac
		aircraft_select.select(max(0, AIRCRAFT_KEYS.find(ac)))
		orbit_dist = float(AIRCRAFT_SPECS[ac]["orbit_dist"])
		if active_model:
			active_model.queue_free()
			active_model = null
		rig_nodes.clear()
		active_model = _load_glb_into(AIRCRAFT_SPECS[ac]["path"], aircraft_root)
		if active_model:
			_index_nodes(active_model)
			_bind_cockpit_screens()
		_reset_aircraft(true, false)
	else:
		_reset_aircraft(false, false)
	var w = sc.get("weather", null)
	if w is Dictionary:
		var w_preset := str(w.get("preset", "calm"))
		if WEATHER_KEYS.has(w_preset):
			weather_id = w_preset
			weather_select.select(WEATHER_KEYS.find(w_preset))
		custom_weather = WEATHER_PRESETS[weather_id].duplicate()
		for k in w.keys():
			custom_weather[k] = w[k]
		_send_weather()
	else:
		custom_weather.clear()
		_send_weather()
	var flt := str(sc.get("fault", "none"))
	fault_id = flt
	for i in FAULTS.size():
		if FAULTS[i]["id"] == flt:
			fault_select.select(i)
	_ws_send({"type": "fault", "fault": flt})


func _toggle_replay() -> void:
	if replay_active:
		replay_active = false
		state["lastLanding"] = null
		scorecard_modal.visible = false
		replay_btn.text = "Replay Log"
		_update_physics_status_label()
		return
	var logs_dir := _resolve_external_dir("logs")
	var d := DirAccess.open(logs_dir)
	if d == null:
		replay_btn.text = "No Logs Found"
		return
	var files: Array = []
	for f in d.get_files():
		if str(f).ends_with(".jsonl"):
			files.append(str(f))
	if files.is_empty():
		replay_btn.text = "No Logs Found"
		return
	var latest := ""
	var latest_mtime := -1
	for f in files:
		var fp_s := logs_dir.path_join(str(f))
		var mt := FileAccess.get_modified_time(fp_s)
		if mt > latest_mtime or (mt == latest_mtime and str(f) > latest.get_file()):
			latest_mtime = mt
			latest = fp_s
	replay_frames.clear()
	replay_ctrls.clear()
	replay_times.clear()
	var fp := FileAccess.open(latest, FileAccess.READ)
	if fp == null:
		return
	var base_t := -1.0
	while not fp.eof_reached():
		var line := fp.get_line().strip_edges()
		if line.is_empty():
			continue
		var obj = JSON.parse_string(line)
		if obj is Dictionary and str(obj.get("type", "")) == "telemetry" and obj.get("data") is Dictionary:
			replay_frames.append(obj["data"])
			replay_ctrls.append(obj.get("ctrl", {}) if obj.get("ctrl") is Dictionary else {})
			var st_val := float(obj.get("simTime", -1.0))
			if st_val >= 0.0:
				if base_t < 0.0:
					base_t = st_val
				replay_times.append(st_val - base_t)
			else:
				replay_times.append(float(replay_times.size()) * REPLAY_DT)
	fp.close()
	if replay_frames.is_empty():
		replay_btn.text = "Empty Log"
		return
	var first_ap := str(replay_frames[0].get("airportId", airport_id))
	if first_ap != airport_id and AIRPORTS.has(first_ap):
		_select_airport(first_ap, false)
	var first_ac := str(replay_frames[0].get("aircraftId", aircraft_id))
	if first_ac != aircraft_id and AIRCRAFT_SPECS.has(first_ac):
		aircraft_id = first_ac
		aircraft_select.select(max(0, AIRCRAFT_KEYS.find(aircraft_id)))
		orbit_dist = float(AIRCRAFT_SPECS[first_ac]["orbit_dist"])
		if active_model:
			active_model.queue_free()
			active_model = null
		rig_nodes.clear()
		active_model = _load_glb_into(AIRCRAFT_SPECS[first_ac]["path"], aircraft_root)
		if active_model:
			_index_nodes(active_model)
			_bind_cockpit_screens()
	state["lastLanding"] = null
	scorecard_modal.visible = false
	map_trail.clear()
	if flight_fx != null:
		flight_fx.reset_fx()
		flight_fx.clear_skids()
	replay_time = 0.0
	replay_active = true
	snap_next_frame = true
	replay_btn.text = "Stop Replay"
	_update_physics_status_label()


func _step_replay(dt: float) -> void:
	if replay_frames.size() < 2:
		replay_active = false
		replay_btn.text = "Replay Log"
		_update_physics_status_label()
		return
	replay_time += dt
	var total_t := replay_times[-1]
	if replay_time >= total_t:
		replay_active = false
		state["lastLanding"] = null
		scorecard_modal.visible = false
		replay_btn.text = "Replay Log"
		_update_physics_status_label()
		return
	var i0 := 0
	while i0 < replay_times.size() - 2 and replay_times[i0 + 1] <= replay_time:
		i0 += 1
	var t0 := replay_times[i0]
	var t1 := replay_times[i0 + 1]
	var alpha := clampf((replay_time - t0) / maxf(0.001, t1 - t0), 0.0, 1.0)
	var f0: Dictionary = replay_frames[i0]
	var f1: Dictionary = replay_frames[i0 + 1]
	state["activeFault"] = "none"
	state["fbwLaw"] = ""
	state["ecamAlert"] = ""
	state["surfaceType"] = "PAVED"
	state["stallWarning"] = false
	for k in f0.keys():
		if f0[k] != null:
			state[k] = f0[k]
	for k in ["x", "y", "z", "speedMps", "groundSpeedMps", "verticalSpeedFpm", "aglM", "aoaDeg", "betaDeg", "pitchRad", "rollRad", "rollDeg", "propRpm", "flapDeg", "flapRad", "gear01", "ilsLocErrDeg", "ilsGsErrDeg", "windNorthMps", "windEastMps", "throttle01"]:
		if f0.get(k, null) != null and f1.get(k, null) != null:
			state[k] = lerpf(float(f0[k]), float(f1[k]), alpha)
	if f0.get("headingRad", null) != null and f1.get("headingRad", null) != null:
		state["headingRad"] = lerp_angle(float(f0["headingRad"]), float(f1["headingRad"]), alpha)
		state["headingDeg"] = fposmod(rad_to_deg(-float(state["headingRad"])), 360.0)
	var c0: Dictionary = replay_ctrls[i0]
	if not c0.is_empty():
		for ck in ["throttle01", "pitchCmd", "rollCmd", "yawCmd", "leftBrake", "rightBrake", "flapDeg", "gearTarget"]:
			if c0.get(ck, null) != null:
				cmd[ck] = float(c0[ck])
		if c0.has("brake"):
			cmd["brake"] = bool(c0["brake"])
	else:
		cmd["throttle01"] = float(state.get("throttle01", 0.0))


func _shape_axis(raw: float) -> float:
	var a := absf(raw)
	if a <= input_deadzone:
		return 0.0
	var scaled := (a - input_deadzone) / maxf(0.05, 1.0 - input_deadzone)
	return clampf(signf(raw) * scaled * input_sensitivity, -1.0, 1.0)


func _configure_environment() -> void:
	var env := world_env.environment
	var sky_sh := ShaderMaterial.new()
	sky_sh.shader = load("res://shaders/airport_sky.gdshader")
	var sky_res := Sky.new()
	sky_res.sky_material = sky_sh
	sky_res.process_mode = Sky.PROCESS_MODE_INCREMENTAL
	sky_res.radiance_size = Sky.RADIANCE_SIZE_128
	env.sky = sky_res
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 1.02
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_sky_contribution = 0.90
	env.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	env.ssao_enabled = true
	env.ssao_radius = 1.35
	env.ssao_intensity = 1.45
	env.ssao_power = 1.45
	env.ssao_horizon = 0.08
	env.ssr_enabled = true
	env.ssr_max_steps = 48
	env.ssil_enabled = false
	env.glow_enabled = true
	env.glow_intensity = 0.16
	env.glow_hdr_threshold = 1.25
	env.adjustment_enabled = true
	env.adjustment_contrast = 1.02
	env.adjustment_saturation = 1.06
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.fog_aerial_perspective = 0.44
	env.fog_sun_scatter = 0.18
	env.fog_sky_affect = 0.06
	env.fog_height_density = 0.0
	env.volumetric_fog_enabled = true
	env.volumetric_fog_density = 0.000026
	env.volumetric_fog_albedo = Color(0.84, 0.90, 0.98)
	env.volumetric_fog_anisotropy = 0.50
	env.volumetric_fog_length = 1100.0
	env.volumetric_fog_detail_spread = 2.0
	env.volumetric_fog_sky_affect = 0.02
	sun_light.light_angular_distance = 0.53
	sun_light.shadow_bias = 0.018
	sun_light.shadow_normal_bias = 0.9
	sun_light.shadow_blur = 1.65
	sun_light.shadow_opacity = 0.82
	sun_light.directional_shadow_max_distance = 650.0
	sun_light.directional_shadow_split_1 = 0.04
	sun_light.directional_shadow_split_2 = 0.13
	sun_light.directional_shadow_split_3 = 0.38
	RenderingServer.directional_shadow_atlas_set_size(4096, true)


func _apply_lighting(idx: int) -> void:
	lighting_idx = idx
	var env := world_env.environment
	var sky_mat := env.sky.sky_material as ShaderMaterial
	var gov := get_node_or_null("/root/QualityGovernor")
	var is_low := gov != null and int(gov.get("tier")) == 0
	var is_high := gov == null or int(gov.get("tier")) == 2
	var cloud_slices := 1 if is_low else (3 if is_high else 2)
	if idx == 0:
		lighting_btn.text = "Daylight"
		sun_light.light_color = Color(1.0, 0.96, 0.90)
		sun_light.light_energy = 2.75
		sun_light.rotation_degrees = Vector3(-34, 52, 0)
		sun_light.shadow_opacity = 0.82
		env.tonemap_exposure = 1.02
		env.fog_light_color = Color(0.68, 0.80, 0.94)
		env.fog_density = 0.000007 if airport_id == "intl_hub_v1" else 0.000009
		env.fog_aerial_perspective = 0.0 if is_low else 0.22
		env.fog_sun_scatter = 0.0 if is_low else 0.10
		env.fog_sky_affect = 0.04
		env.fog_height = 60.0
		env.fog_height_density = 0.0
		env.volumetric_fog_enabled = is_high
		env.volumetric_fog_density = 0.000024
		env.volumetric_fog_albedo = Color(0.86, 0.92, 0.99)
		env.volumetric_fog_anisotropy = 0.50
		env.volumetric_fog_length = 1100.0
		env.volumetric_fog_sky_affect = 0.02
		env.ambient_light_energy = 0.82
		env.glow_intensity = 0.14
		env.glow_hdr_threshold = 1.35
		env.adjustment_contrast = 1.02
		env.adjustment_saturation = 1.05
		if sky_mat:
			sky_mat.set_shader_parameter("sky_top_color", Color(0.11, 0.30, 0.68))
			sky_mat.set_shader_parameter("sky_mid_color", Color(0.42, 0.64, 0.88))
			sky_mat.set_shader_parameter("sky_horizon_color", Color(0.70, 0.82, 0.95))
			sky_mat.set_shader_parameter("ground_color", Color(0.14, 0.22, 0.32))
			sky_mat.set_shader_parameter("sun_color", Color(1.0, 0.95, 0.86))
			sky_mat.set_shader_parameter("cloud_lit_color", Color(1.0, 1.0, 1.0))
			sky_mat.set_shader_parameter("cloud_shadow_color", Color(0.56, 0.66, 0.82))
			sky_mat.set_shader_parameter("cloud_coverage", 0.44)
			sky_mat.set_shader_parameter("horizon_pow", 0.56)
			sky_mat.set_shader_parameter("cloud_slices", cloud_slices)
			sky_mat.set_shader_parameter("star_strength", 0.0)
			sky_mat.set_shader_parameter("sky_energy", 1.18)
	elif idx == 1:
		lighting_btn.text = "Golden"
		sun_light.light_color = Color(1.0, 0.85, 0.66)
		sun_light.light_energy = 2.60
		sun_light.rotation_degrees = Vector3(-9.5, 42, 0)
		sun_light.shadow_opacity = 0.78
		env.tonemap_exposure = 1.08
		env.fog_light_color = Color(0.76, 0.69, 0.72)
		env.fog_density = 0.000008 if airport_id == "intl_hub_v1" else 0.000010
		env.fog_aerial_perspective = 0.0 if is_low else 0.18
		env.fog_sun_scatter = 0.0 if is_low else 0.18
		env.fog_sky_affect = 0.03
		env.fog_height = 50.0
		env.fog_height_density = 0.0
		env.volumetric_fog_enabled = is_high
		env.volumetric_fog_density = 0.000022
		env.volumetric_fog_albedo = Color(0.95, 0.82, 0.74)
		env.volumetric_fog_anisotropy = 0.66
		env.volumetric_fog_length = 1200.0
		env.volumetric_fog_sky_affect = 0.02
		env.ambient_light_energy = 0.78
		env.glow_intensity = 0.18
		env.glow_hdr_threshold = 1.22
		env.adjustment_contrast = 1.02
		env.adjustment_saturation = 1.06
		if sky_mat:
			sky_mat.set_shader_parameter("sky_top_color", Color(0.22, 0.28, 0.48))
			sky_mat.set_shader_parameter("sky_mid_color", Color(0.64, 0.54, 0.64))
			sky_mat.set_shader_parameter("sky_horizon_color", Color(0.94, 0.72, 0.58))
			sky_mat.set_shader_parameter("ground_color", Color(0.14, 0.17, 0.25))
			sky_mat.set_shader_parameter("sun_color", Color(1.0, 0.82, 0.56))
			sky_mat.set_shader_parameter("cloud_lit_color", Color(1.0, 0.84, 0.68))
			sky_mat.set_shader_parameter("cloud_shadow_color", Color(0.42, 0.36, 0.48))
			sky_mat.set_shader_parameter("cloud_coverage", 0.48)
			sky_mat.set_shader_parameter("horizon_pow", 0.62)
			sky_mat.set_shader_parameter("cloud_slices", cloud_slices)
			sky_mat.set_shader_parameter("star_strength", 0.0)
			sky_mat.set_shader_parameter("sky_energy", 1.08)
	else:
		lighting_btn.text = "Night"
		sun_light.light_color = Color(0.56, 0.68, 0.96)
		sun_light.light_energy = 0.52
		sun_light.rotation_degrees = Vector3(-32, 118, 0)
		env.tonemap_exposure = 1.14
		env.fog_light_color = Color(0.04, 0.06, 0.12)
		env.fog_density = 0.000028
		env.fog_aerial_perspective = 0.0 if is_low else 0.18
		env.fog_sun_scatter = 0.0 if is_low else 0.06
		env.fog_sky_affect = 0.05
		env.fog_height = 40.0
		env.fog_height_density = 0.0
		env.volumetric_fog_enabled = is_high
		env.volumetric_fog_density = 0.000038
		env.volumetric_fog_albedo = Color(0.45, 0.56, 0.78)
		env.volumetric_fog_anisotropy = 0.35
		env.volumetric_fog_length = 950.0
		env.volumetric_fog_sky_affect = 0.02
		env.ambient_light_energy = 0.46
		env.glow_intensity = 0.26
		env.glow_hdr_threshold = 1.15
		env.adjustment_contrast = 1.05
		env.adjustment_saturation = 1.04
		if sky_mat:
			sky_mat.set_shader_parameter("sky_top_color", Color(0.018, 0.032, 0.085))
			sky_mat.set_shader_parameter("sky_mid_color", Color(0.042, 0.072, 0.155))
			sky_mat.set_shader_parameter("sky_horizon_color", Color(0.08, 0.13, 0.24))
			sky_mat.set_shader_parameter("ground_color", Color(0.025, 0.03, 0.045))
			sky_mat.set_shader_parameter("sun_color", Color(0.68, 0.78, 0.98))
			sky_mat.set_shader_parameter("cloud_lit_color", Color(0.14, 0.18, 0.28))
			sky_mat.set_shader_parameter("cloud_shadow_color", Color(0.03, 0.04, 0.08))
			sky_mat.set_shader_parameter("cloud_coverage", 0.34)
			sky_mat.set_shader_parameter("horizon_pow", 0.42)
			sky_mat.set_shader_parameter("cloud_slices", cloud_slices)
			sky_mat.set_shader_parameter("star_strength", 0.85)
			sky_mat.set_shader_parameter("sky_energy", 0.68)
	if world_enhancer != null:
		world_enhancer.set_lighting_mode(idx)


func _connect_ws() -> void:
	ws.connect_to_url(JSBSIM_WS_URL)


func _ws_send(payload: Dictionary) -> void:
	if ws_connected:
		ws.send_text(JSON.stringify(payload))


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo and event.keycode == KEY_F9:
		var gov := get_node_or_null("/root/QualityGovernor")
		if gov != null:
			var cur := int(gov.get("tier"))
			var nxt := (cur + 2) % 3 # HIGH(2)->MED(1)->LOW(0)->HIGH(2)
			gov.call("select", nxt)
			var labels := ["LOW", "MEDIUM", "HIGH"]
			print("Quality tier set to: %s" % labels[nxt])
			return
	if event is InputEventMouseButton:
		if world_map != null and world_map.is_open():
			orbiting = false
			return
		if event.button_index == MOUSE_BUTTON_LEFT:
			orbiting = event.pressed
		elif event.button_index == MOUSE_BUTTON_WHEEL_UP and camera_mode == "orbit":
			orbit_dist = maxf(6.0, orbit_dist * 0.9)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN and camera_mode == "orbit":
			orbit_dist = minf(160.0, orbit_dist * 1.1)
	elif event is InputEventMouseMotion and orbiting and camera_mode == "orbit":
		orbit_yaw -= event.relative.x * 0.008
		orbit_pitch = clampf(orbit_pitch + event.relative.y * 0.006, -0.3, 1.3)
	elif event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_F:
				if not replay_active and str(state.get("activeFault", "none")) != "crash_press_R" and fault_id != "flap_jam":
					flap_step = (flap_step + 1) % FLAP_STEPS.size()
					cmd["flapDeg"] = FLAP_STEPS[flap_step]
					state["flapDeg"] = cmd["flapDeg"]
					state["flapRad"] = deg_to_rad(cmd["flapDeg"])
			KEY_G:
				if not replay_active and str(state.get("activeFault", "none")) != "crash_press_R" and AIRCRAFT_SPECS[aircraft_id]["retractable"] and fault_id != "gear_jam" and (not bool(state.get("onGround", true)) or float(cmd["gearTarget"]) < 0.5):
					cmd["gearTarget"] = 0.0 if cmd["gearTarget"] > 0.5 else 1.0
			KEY_R:
				_reset_aircraft(false)
			KEY_C:
				var next_idx := (maxi(0, CAM_KEYS.find(camera_mode)) + 1) % CAM_KEYS.size()
				camera_select.select(next_idx)
				camera_mode = CAM_KEYS[next_idx]
				orbit_dist = float(AIRCRAFT_SPECS[aircraft_id]["orbit_dist"])
			KEY_P:
				pfd_hud.visible = not pfd_hud.visible
			KEY_M:
				if event.shift_pressed:
					sim_audio.muted = not sim_audio.muted
					audio_btn.text = "Audio: OFF" if sim_audio.muted else "Audio: ON"
				elif world_map != null:
					_set_world_map_open(not world_map.is_open())
			KEY_TAB:
				if world_map != null:
					_set_world_map_open(not world_map.is_open())
			KEY_ESCAPE:
				if world_map != null and world_map.is_open():
					_set_world_map_open(false)
			KEY_N:
				sim_audio.muted = not sim_audio.muted
				audio_btn.text = "Audio: OFF" if sim_audio.muted else "Audio: ON"
			KEY_U:
				_toggle_autopilot()


func _toggle_autopilot() -> void:
	if replay_active or not ws_connected:
		return
	var next_idx := (autopilot_mode_idx + 1) % AUTOPILOT_CYCLE.size()
	if next_idx != 0 and bool(state.get("onGround", true)):
		autopilot_btn.text = "AP: AIR!"
		return
	autopilot_mode_idx = next_idx
	var item: Dictionary = AUTOPILOT_CYCLE[autopilot_mode_idx]
	var mode_id := str(item["id"])
	autopilot_btn.text = str(item["label"])
	if mode_id == "MANUAL":
		autopilot_requested = false
		autopilot_pending_t = 0.0
		_ws_send({"type": "autonomy", "mode": "MANUAL"})
	else:
		autopilot_requested = true
		autopilot_pending_t = 0.6
		_ws_send({"type": "autonomy", "mode": mode_id, "task": "ils_approach"})


func _process(delta: float) -> void:
	var dt := minf(delta, 0.05)
	_poll_ws(dt)
	_step_local_or_controls(dt)
	_apply_transform_and_rig(dt)
	_update_camera(dt)
	_update_hud_and_audio(dt)


func _poll_ws(dt: float) -> void:
	ws.poll()
	var st := ws.get_ready_state()
	if st == WebSocketPeer.STATE_OPEN:
		if not ws_connected:
			ws_connected = true
			sim_epoch += 1
			latest_jsbsim.clear()
			_update_physics_status_label()
			var sp := _build_spawn_payload()
			sync_ctrl_from_jsbsim = bool(sp["airborne"])
			_ws_send({"type": "aircraft", "aircraft": aircraft_id, "airport": airport_id, "spawn": sp, "epoch": sim_epoch})
			_send_weather()
			if fault_id != "none":
				_ws_send({"type": "fault", "fault": fault_id})
			if recording:
				_ws_send({"type": "record", "enabled": true})
		var got_pkt := false
		while ws.get_available_packet_count() > 0:
			var raw := ws.get_packet().get_string_from_utf8()
			var parsed = JSON.parse_string(raw)
			if parsed is Dictionary and int(parsed.get("epoch", -1)) == sim_epoch:
				latest_jsbsim = parsed
				got_pkt = true
		if got_pkt and not latest_jsbsim.is_empty():
			var now_s := Time.get_ticks_usec() * 0.000001
			var new_p := Vector3(float(latest_jsbsim.get("x", 0.0)), float(latest_jsbsim.get("y", 0.0)), float(latest_jsbsim.get("z", 0.0)))
			if new_p.is_finite():
				if _pkt_has_prev:
					var pdt := now_s - _pkt_prev_s
					var d := new_p.distance_to(_pkt_pos)
					if pdt >= 0.005 and pdt <= 0.15 and d < 120.0:
						var est_v := (new_p - _pkt_pos) / pdt
						var max_v := maxf(float(latest_jsbsim.get("speedMps", 0.0)) * 1.25 + 25.0, 40.0)
						if est_v.length() > max_v:
							est_v = est_v.normalized() * max_v
						_pkt_vel = _pkt_vel.lerp(est_v, 0.55) if _pkt_vel.length_squared() > 0.01 else est_v
					elif d >= 80.0:
						_pkt_vel = Vector3.ZERO
				if float(latest_jsbsim.get("speedMps", 0.0)) < 0.5:
					_pkt_vel = Vector3.ZERO
				_pkt_pos = new_p
				_pkt_prev_s = now_s
				_pkt_age = 0.0
				_pkt_has_prev = true
	else:
		if ws_connected:
			ws_connected = false
			latest_jsbsim.clear()
			autopilot_requested = false
			autopilot_mode_idx = 0
			autopilot_pending_t = 0.0
			autopilot_btn.text = "AP: OFF"
			state["autonomyMode"] = "MANUAL"
			state["autonomyAlpha"] = 0.0
			state["fbwLaw"] = ""
			state["ecamAlert"] = ""
			state["overrideActive"] = false
			_update_physics_status_label()
		ws_reconnect_timer += dt
		if ws_reconnect_timer >= 3.0 and st == WebSocketPeer.STATE_CLOSED:
			ws_reconnect_timer = 0.0
			_connect_ws()


func _step_local_or_controls(dt: float) -> void:
	if replay_active:
		_step_replay(dt)
		return
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]
	var thr_key_held := Input.is_key_pressed(KEY_E) or Input.is_key_pressed(KEY_Q)
	if Input.is_key_pressed(KEY_E):
		cmd["throttle01"] = minf(1.0, float(cmd["throttle01"]) + dt * 0.55)
	if Input.is_key_pressed(KEY_Q):
		cmd["throttle01"] = maxf(0.0, float(cmd["throttle01"]) - dt * 0.55)
	if thr_key_held and sync_ctrl_from_jsbsim:
		sync_ctrl_from_jsbsim = false

	var pitch_in := (1.0 if Input.is_key_pressed(KEY_S) or Input.is_key_pressed(KEY_DOWN) else 0.0) \
		- (1.0 if Input.is_key_pressed(KEY_W) or Input.is_key_pressed(KEY_UP) else 0.0)
	var roll_in := (1.0 if Input.is_key_pressed(KEY_D) or Input.is_key_pressed(KEY_RIGHT) else 0.0) \
		- (1.0 if Input.is_key_pressed(KEY_A) or Input.is_key_pressed(KEY_LEFT) else 0.0)
	raw_pitch_in = pitch_in
	raw_roll_in = roll_in
	var sp_pitch := _shape_axis(pitch_in)
	var sp_roll := _shape_axis(roll_in)
	var yaw_in := (1.0 if Input.is_key_pressed(KEY_PERIOD) else 0.0) \
		- (1.0 if Input.is_key_pressed(KEY_COMMA) else 0.0)
	var sp_yaw := _shape_axis(yaw_in) if absf(yaw_in) > 0.01 else (sp_roll if state["onGround"] else 0.0)
	cmd["pitchTrim"] = float(Input.is_key_pressed(KEY_BRACKETRIGHT)) - float(Input.is_key_pressed(KEY_BRACKETLEFT))
	cmd["brake"] = Input.is_key_pressed(KEY_SPACE)
	cmd["leftBrake"] = 1.0 if (Input.is_key_pressed(KEY_SPACE) or Input.is_key_pressed(KEY_Z)) else 0.0
	cmd["rightBrake"] = 1.0 if (Input.is_key_pressed(KEY_SPACE) or Input.is_key_pressed(KEY_X)) else 0.0

	# Speed-sensitive exponential control shaping (responsive near stall/approach, heavier & smoother at high qbar)
	var qbar_ctrl := float(state.get("qbarPsf", 0.0))
	var ctrl_rate := clampf(7.2 - qbar_ctrl * 0.0085, 3.4, 7.2)
	var ctrl_alpha := 1.0 - exp(-ctrl_rate * dt)
	cmd["pitchCmd"] = lerpf(float(cmd["pitchCmd"]), sp_pitch, ctrl_alpha)
	cmd["rollCmd"] = lerpf(float(cmd["rollCmd"]), sp_roll, ctrl_alpha)
	cmd["yawCmd"] = lerpf(float(cmd["yawCmd"]), sp_yaw, ctrl_alpha)

	if ws_connected:
		if not latest_jsbsim.is_empty():
			for k in latest_jsbsim.keys():
				state[k] = latest_jsbsim[k]
			if sync_ctrl_from_jsbsim and latest_jsbsim.has("throttle01"):
				cmd["throttle01"] = clampf(float(latest_jsbsim["throttle01"]), 0.0, 1.0)
				sync_ctrl_from_jsbsim = false
		var ap_mode := str(state.get("autonomyMode", "MANUAL"))
		var ap_active := ap_mode != "MANUAL"
		var full_ap := autopilot_mode_idx == 3 and ap_active
		if ap_active:
			autopilot_requested = true
			autopilot_pending_t = 0.0
			if full_ap:
				autopilot_btn.text = "AP: ILS"
				cmd["throttle01"] = clampf(float(state.get("throttle01", cmd["throttle01"])), 0.0, 1.0)
				if absf(raw_pitch_in) > 0.01 or absf(raw_roll_in) > 0.01:
					autopilot_requested = false
					autopilot_mode_idx = 0
					autopilot_btn.text = "AP: OFF"
					_ws_send({
						"type": "controls",
						"pitchCmd": sp_pitch,
						"pitchTrim": cmd["pitchTrim"],
						"rollCmd": sp_roll,
						"yawCmd": sp_yaw,
						"throttle01": cmd["throttle01"],
						"brake": cmd["brake"],
						"leftBrake": cmd["leftBrake"],
						"rightBrake": cmd["rightBrake"],
						"flapDeg": cmd["flapDeg"],
						"gearTarget": cmd["gearTarget"],
						"override_flag": true,
					})
			else:
				ctrl_send_timer += dt
				if ctrl_send_timer >= 0.016:
					ctrl_send_timer = 0.0
					_ws_send({
						"type": "controls",
						"throttle01": cmd["throttle01"],
						"pitchCmd": cmd["pitchCmd"],
						"pitchTrim": cmd["pitchTrim"],
						"rollCmd": cmd["rollCmd"],
						"yawCmd": cmd["yawCmd"],
						"brake": cmd["brake"],
						"leftBrake": cmd["leftBrake"],
						"rightBrake": cmd["rightBrake"],
						"flapDeg": cmd["flapDeg"],
						"gearTarget": cmd["gearTarget"],
					})
		else:
			if autopilot_pending_t > 0.0:
				autopilot_pending_t = maxf(0.0, autopilot_pending_t - dt)
			elif autopilot_requested:
				autopilot_requested = false
				autopilot_mode_idx = 0
				autopilot_btn.text = "AP: OFF"
			elif not bool(state.get("onGround", true)) and autopilot_btn.text == "AP: AIR!":
				autopilot_btn.text = "AP: OFF"
			if not autopilot_requested and not sync_ctrl_from_jsbsim:
				ctrl_send_timer += dt
				if ctrl_send_timer >= 0.016:
					ctrl_send_timer = 0.0
					_ws_send({
						"type": "controls",
						"throttle01": cmd["throttle01"],
						"pitchCmd": cmd["pitchCmd"],
						"pitchTrim": cmd["pitchTrim"],
						"rollCmd": cmd["rollCmd"],
						"yawCmd": cmd["yawCmd"],
						"brake": cmd["brake"],
						"leftBrake": cmd["leftBrake"],
						"rightBrake": cmd["rightBrake"],
						"flapDeg": cmd["flapDeg"],
						"gearTarget": cmd["gearTarget"],
					})
		return

	# Offline fallback when JSBSim server is not running
	if str(state.get("activeFault", "none")) == "crash_press_R":
		return
	var prev_pos := Vector3(float(state["x"]), float(state["y"]), float(state["z"]))
	var drag: float = pow(float(state["speedMps"]) / float(spec["max_mps"]), 2.0) * float(spec["accel"]) * 0.92
	var avg_brk := 0.5 * (float(cmd["leftBrake"]) + float(cmd["rightBrake"]))
	var brake_decel := 10.0 * avg_brk if state["onGround"] else 0.0
	var fric := 0.45 if state["onGround"] else 0.0
	state["speedMps"] = clampf(float(state["speedMps"]) + (float(cmd["throttle01"]) * float(spec["accel"]) - drag - brake_decel - fric) * dt, 0.0, float(spec["max_mps"]))
	var eff_pitch: float = maxf(0.0, float(cmd["pitchCmd"])) * 0.24 if state["onGround"] else float(cmd["pitchCmd"]) * 0.52
	state["pitchRad"] = lerpf(float(state["pitchRad"]), eff_pitch, minf(1.0, dt * 2.5))
	if state["onGround"]:
		state["rollRad"] = float(state["rollRad"]) * maxf(0.0, 1.0 - dt * 5.0)
		var diff_brk := float(cmd["rightBrake"]) - float(cmd["leftBrake"])
		state["headingRad"] = float(state["headingRad"]) - (sp_yaw + diff_brk * 0.65) * clampf(float(state["speedMps"]) / 15.0, 0.0, 1.0) * 0.65 * dt
	else:
		state["rollRad"] = lerpf(float(state["rollRad"]), -float(cmd["rollCmd"]) * 0.65, minf(1.0, dt * 3.0))
		state["headingRad"] = float(state["headingRad"]) + (sin(float(state["rollRad"])) * 0.55 - float(cmd["yawCmd"]) * 0.25) * dt
	state["headingDeg"] = fposmod(rad_to_deg(-float(state["headingRad"])), 360.0)
	state["rollDeg"] = -rad_to_deg(float(state["rollRad"]))
	state["x"] = float(state["x"]) - sin(float(state["headingRad"])) * float(state["speedMps"]) * dt
	state["z"] = float(state["z"]) - cos(float(state["headingRad"])) * float(state["speedMps"]) * dt
	if world_collider != null and airport_id == "intl_hub_v1" and float(state["x"]) >= 12800.0:
		var fs_rwy_y := world_collider.get_frostspine_runway_elev(float(state["x"]), float(state["z"]))
		if fs_rwy_y > -9000.0:
			state["groundY"] = fs_rwy_y
		elif state["onGround"]:
			state["groundY"] = maxf(0.0, world_collider.sample_frostspine_y(float(state["x"]), float(state["z"])))
	elif world_collider != null and airport_id == "intl_hub_v1" and float(state["z"]) <= -50000.0:
		var va_rwy_y := world_collider.get_valencroft_runway_elev(float(state["x"]), float(state["z"]))
		if va_rwy_y > -9000.0:
			state["groundY"] = va_rwy_y
		elif state["onGround"]:
			state["groundY"] = maxf(0.0, world_collider.sample_valencroft_y(float(state["x"]), float(state["z"])))
	elif world_collider != null and airport_id == "intl_hub_v1" and float(state["z"]) >= 50000.0 and float(state["x"]) >= -12800.0:
		var ae_rwy_y := world_collider.get_aegis_runway_elev(float(state["x"]), float(state["z"]))
		if ae_rwy_y > -9000.0:
			state["groundY"] = ae_rwy_y
		elif state["onGround"]:
			state["groundY"] = maxf(0.0, world_collider.sample_aegis_y(float(state["x"]), float(state["z"])))
	elif world_collider != null and airport_id == "intl_hub_v1" and float(state["x"]) <= -12800.0:
		var ih_rwy_y := world_collider.get_ironhorn_runway_elev(float(state["x"]), float(state["z"]))
		if ih_rwy_y > -9000.0:
			state["groundY"] = ih_rwy_y
		elif state["onGround"]:
			state["groundY"] = maxf(0.0, world_collider.sample_ironhorn_y(float(state["x"]), float(state["z"])))
	var floor_y: float = float(state.get("groundY", 0.105)) + float(spec["gear_h"])
	var lift_ready: bool = float(state["speedMps"]) >= float(spec["stall_mps"]) * (1.0 - float(cmd["flapDeg"]) * 0.004)
	if state["onGround"]:
		if lift_ready and float(state["pitchRad"]) > 0.06:
			state["onGround"] = false
		state["y"] = floor_y
		state["verticalSpeedFpm"] = 0.0
	else:
		var vy := sin(float(state["pitchRad"])) * float(state["speedMps"]) * 0.38 + (0.5 if lift_ready else -6.0)
		state["y"] = float(state["y"]) + vy * dt
		state["verticalSpeedFpm"] = vy * 196.85
		if float(state["y"]) <= floor_y:
			state["y"] = floor_y
			state["onGround"] = true
			state["verticalSpeedFpm"] = 0.0
			state["pitchRad"] = 0.0
			state["rollRad"] = 0.0
			state["rollDeg"] = 0.0
	if world_collider != null and world_collider.loaded:
		var curr_pos := Vector3(float(state["x"]), float(state["y"]), float(state["z"]))
		var gy_here := float(state.get("groundY", 0.105))
		var gres := world_collider.check_ground_contact(aircraft_id, curr_pos, float(state["pitchRad"]), float(state["headingRad"]), float(state["rollRad"]), gy_here, float(state["gear01"]))
		var min_y_allowed := float(gres["min_y"])
		state["y"] = maxf(float(state["y"]), min_y_allowed)
		curr_pos.y = float(state["y"])
		var hit := world_collider.check_motion(aircraft_id, prev_pos, curr_pos, float(state["pitchRad"]), float(state["headingRad"]), float(state["rollRad"]), float(state["gear01"]))
		if hit.is_empty() and not (gres["hit"] as Dictionary).is_empty():
			hit = gres["hit"]
		if not hit.is_empty():
			var sp_safe: Vector3 = hit["safe_pos"]
			sp_safe.y = maxf(sp_safe.y, min_y_allowed)
			var impact_kt := float(state["speedMps"]) * 1.94384
			state["x"] = sp_safe.x
			state["y"] = sp_safe.y
			state["z"] = sp_safe.z
			state["speedMps"] = 0.0
			state["groundSpeedMps"] = 0.0
			state["verticalSpeedFpm"] = 0.0
			state["propRpm"] = 0.0
			state["engineStatus"] = [0.0, 0.0] if _is_a320(aircraft_id) else [0.0]
			state["throttle01"] = 0.0
			state["onGround"] = true
			state["activeFault"] = "crash_press_R"
			state["lastLanding"] = {
				"rating": "CRASH",
				"crashCause": str(hit["category"]),
				"hitObstacle": str(hit["obstacle_name"]),
				"hitPart": str(hit["part"]),
				"impactSpeedKts": snappedf(impact_kt, 0.1),
				"impactPoint": hit["impact_point"],
				"touchdownFpm": 0.0,
				"centerlineErrM": snappedf(sp_safe.z - float(AIRPORTS[airport_id]["rwy_z"]), 0.1),
				"tdzDistM": snappedf(sp_safe.x - float(AIRPORTS[airport_id]["tdz_x"]), 0.1),
				"tailstrike": true,
				"hardLanding": true,
				"t": Time.get_ticks_msec() * 0.001,
			}
			crash_shake_t = 0.85
			return
	state["aglM"] = maxf(0.0, float(state["y"]) - floor_y)
	state["groundSpeedMps"] = state["speedMps"] if state["onGround"] else 0.0
	state["propRpm"] = lerpf(float(state["propRpm"]), float(spec["idle_rpm"]) + float(cmd["throttle01"]) * (float(spec["max_rpm"]) - float(spec["idle_rpm"])), minf(1.0, dt * 3.0))
	state["engineStatus"] = [state["propRpm"] / 32.0, state["propRpm"] / 32.0] if _is_a320(aircraft_id) else ([state["propRpm"] / 32.0] if _is_f16(aircraft_id) else [state["propRpm"]])
	state["gear01"] = move_toward(float(state["gear01"]), float(cmd["gearTarget"]), dt * 0.45)
	state["aileronLeftRad"] = float(cmd["rollCmd"]) * 0.35
	state["aileronRightRad"] = -float(cmd["rollCmd"]) * 0.35
	state["elevatorRad"] = -float(cmd["pitchCmd"]) * 0.35
	state["rudderRad"] = -float(cmd["yawCmd"]) * 0.32
	_compute_offline_ils()


func _compute_offline_ils() -> void:
	# Local ILS geometry relative to active runway end registered per airport
	var ap_cfg: Dictionary = AIRPORTS[airport_id]
	var rwy_cx := float(ap_cfg.get("rwy_cx", 0.0))
	var tdz_x := float(ap_cfg["tdz_x"])
	var rwy_z := float(ap_cfg["rwy_z"])
	var rwy27 := absf(fposmod(float(state["headingDeg"]) - 270.0 + 180.0, 360.0) - 180.0) < 90.0
	var active_tdz := (2.0 * rwy_cx - tdz_x) if rwy27 else tdz_x
	var dx := maxf(50.0, (float(state["x"]) - active_tdz) if rwy27 else (active_tdz - float(state["x"])))
	var lat_err := (rwy_z - float(state["z"])) if rwy27 else (float(state["z"]) - rwy_z)
	state["ilsLocErrDeg"] = rad_to_deg(atan2(lat_err, dx))
	state["ilsGsErrDeg"] = rad_to_deg(atan2(maxf(0.0, float(state["aglM"])), dx)) - 3.0


func _apply_local_rot(node_name: String, axis: Vector3, angle_rad: float) -> void:
	if not rig_nodes.has(node_name):
		return
	var n := rig_nodes[node_name] as Node3D
	var rest: Quaternion = rig_rest_quats.get(node_name, Quaternion.IDENTITY)
	n.quaternion = rest * Quaternion(axis, angle_rad)


func _apply_transform_and_rig(dt: float) -> void:
	var target_pos := Vector3(float(state["x"]), float(state["y"]), float(state["z"]))
	var target_quat := Quaternion.from_euler(Vector3(float(state["pitchRad"]), float(state["headingRad"]), float(state["rollRad"])))
	if not target_pos.is_finite() or not target_quat.is_finite():
		return
	var gr_min_y := -1e9
	if world_collider != null:
		var gr := world_collider.check_ground_contact(aircraft_id, target_pos, float(state["pitchRad"]), float(state["headingRad"]), float(state["rollRad"]), float(state.get("groundY", 0.105)), float(state["gear01"]))
		gr_min_y = float(gr["min_y"])
		target_pos.y = maxf(target_pos.y, gr_min_y)

	if snap_next_frame:
		render_pos = target_pos
		render_quat = target_quat
		_pkt_pos = target_pos
		_pkt_vel = Vector3.ZERO
		_pkt_age = 0.0
		_pkt_has_prev = false
		cam_chase_snap = true
		snap_next_frame = false
	else:
		if ws_connected and not replay_active and _pkt_has_prev:
			_pkt_age = minf(_pkt_age + dt, 0.045)
			var pred_pos := _pkt_pos + _pkt_vel * _pkt_age
			if pred_pos.distance_to(render_pos) > 80.0:
				render_pos = target_pos
			else:
				pred_pos.y = maxf(pred_pos.y, gr_min_y)
				var alpha_p := 1.0 - exp(-24.0 * dt)
				var alpha_q := 1.0 - exp(-18.0 * dt)
				render_pos = render_pos.lerp(pred_pos, alpha_p)
				render_quat = render_quat.slerp(target_quat, alpha_q)
		else:
			var alpha := 1.0 - exp(-24.0 * dt)
			render_pos = render_pos.lerp(target_pos, alpha)
			render_quat = render_quat.slerp(target_quat, alpha)

	aircraft_root.position = render_pos
	aircraft_root.quaternion = render_quat

	var gs: float = float(state["groundSpeedMps"]) if bool(state["onGround"]) else 0.0
	if _is_f16(aircraft_id):
		var ail_l := float(state["aileronLeftRad"])
		var ail_r := float(state["aileronRightRad"])
		var flap := float(state["flapRad"])
		var elev := float(state["elevatorRad"])
		var rud := float(state["rudderRad"])
		var lef := float(state.get("lefRad", flap * 0.45))
		var sb := float(state.get("speedbrakeRad", 0.0))
		var steer := float(state.get("steerRad", -float(cmd["yawCmd"]) * deg_to_rad(32.0)))
		var ret := 1.0 - float(state["gear01"])
		_apply_local_rot("Flaperon_L", Vector3.RIGHT, -(ail_l + flap * 0.65))
		_apply_local_rot("Flaperon_R", Vector3.RIGHT, ail_r + flap * 0.65)
		_apply_local_rot("LEF_L", Vector3.RIGHT, lef)
		_apply_local_rot("LEF_R", Vector3.RIGHT, -lef)
		_apply_local_rot("Stabilator_L", Vector3.RIGHT, -elev)
		_apply_local_rot("Stabilator_R", Vector3.RIGHT, elev)
		_apply_local_rot("Rudder", Vector3.UP, -rud)
		_apply_local_rot("Speedbrake_UL", Vector3.RIGHT, -sb)
		_apply_local_rot("Speedbrake_LL", Vector3.RIGHT, sb)
		_apply_local_rot("Speedbrake_UR", Vector3.RIGHT, sb)
		_apply_local_rot("Speedbrake_LR", Vector3.RIGHT, -sb)
		_apply_local_rot("Gear_Nose_Pivot", Vector3.RIGHT, ret * 1.56)
		_apply_local_rot("Gear_Main_L_Pivot", Vector3.BACK, -ret * 1.50)
		_apply_local_rot("Gear_Main_R_Pivot", Vector3.BACK, ret * 1.50)
		_apply_local_rot("Gear_Nose_Steer", Vector3.UP, -steer if bool(state["onGround"]) else 0.0)
		if gs > 0.0:
			if rig_nodes.has("Wheel_Nose"): (rig_nodes["Wheel_Nose"] as Node3D).rotation.x += (gs / 0.2285) * dt
			if rig_nodes.has("Wheel_Main_L"): (rig_nodes["Wheel_Main_L"] as Node3D).rotation.x += (gs / 0.3525) * dt
			if rig_nodes.has("Wheel_Main_R"): (rig_nodes["Wheel_Main_R"] as Node3D).rotation.x += (gs / 0.3525) * dt
		if rig_nodes.has("Afterburner_Plume"):
			# Legacy GLB cone kept tucked; FlightFX renders animated shock-diamond plasma plume + tail OmniLight3D
			(rig_nodes["Afterburner_Plume"] as Node3D).scale = Vector3(0.001, 0.001, 0.001)
		return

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

	if _is_a320(aircraft_id):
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


func _safe_look_at(target: Vector3, up: Vector3) -> void:
	if not cam.global_position.is_finite() or not target.is_finite():
		return
	var diff := target - cam.global_position
	if diff.length_squared() < 0.0001:
		return
	var use_up := up.normalized() if up.is_finite() and up.length_squared() > 0.0001 else Vector3.UP
	if absf(diff.normalized().dot(use_up)) > 0.998:
		use_up = Vector3.FORWARD
	cam.look_at(target, use_up)


func _add_cam_trauma(amount: float) -> void:
	if cam_trauma <= 0.0:
		cam_trauma_last_us = Time.get_ticks_usec()
	cam_trauma = minf(cam_trauma + maxf(0.0, amount), 1.0)


func _update_camera(dt: float) -> void:
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]
	var nz_g := clampf(float(state.get("nzG", state.get("nz_g", 1.0))), -4.0, 9.0)
	var nx_g := clampf(float(state.get("nxG", 0.0)), -3.0, 3.0)
	var ny_g := clampf(float(state.get("nyG", 0.0)), -3.0, 3.0)
	var mach := clampf(float(state.get("mach", float(state["speedMps"]) / 340.3)), 0.0, 2.5)
	var qbar_psf := maxf(0.0, float(state.get("qbarPsf", 0.0)))
	var buffet := clampf(float(state.get("buffet01", 0.0)), 0.0, 1.0)
	var turb := clampf(float(state.get("turbIntensity01", 0.0)), 0.0, 1.0)
	var gcomp := clampf(float(state.get("gearCompress01", 0.0)), 0.0, 1.0)
	var on_ground := bool(state["onGround"])
	var gs := float(state.get("groundSpeedMps", 0.0)) if on_ground else 0.0
	var surf := str(state.get("surfaceType", "PAVED"))
	var thr := float(state.get("throttle01", cmd["throttle01"]))

	# Touchdown jolt (one-shot trauma impulse proportional to sink rate)
	if on_ground and not _prev_cam_on_ground:
		var sink_mps := maxf(0.0, -float(state.get("verticalSpeedFpm", 0.0)) / 196.85)
		_add_cam_trauma(clampf(0.16 + sink_mps * 0.14, 0.16, 0.72))
	_prev_cam_on_ground = on_ground

	# Real-time trauma decay (independent of Engine.time_scale) + continuous feel sources
	if cam_trauma > 0.0:
		var now_us := Time.get_ticks_usec()
		var real_dt := clampf((now_us - cam_trauma_last_us) / 1000000.0, 0.0, 0.1)
		cam_trauma_last_us = now_us
		cam_trauma = maxf(cam_trauma - 1.65 * real_dt, 0.0)
	var surf_rough := 1.0 if surf == "PAVED" else (2.4 if surf == "GRASS" else 1.25)
	var roll_vib := clampf((gs / 75.0) * 0.12 * surf_rough, 0.0, 0.28) if on_ground else 0.0
	var air_vib := clampf(buffet * 0.34 + turb * clampf(qbar_psf / 140.0, 0.25, 1.0) * 0.16, 0.0, 0.42)
	if camera_mode == "chase":
		# Keep high-speed chase framing smooth; reserve strong buffet buzz for cockpit POV & impacts
		roll_vib *= 0.45
		air_vib = clampf(buffet * 0.11 + turb * clampf(qbar_psf / 180.0, 0.15, 0.8) * 0.08, 0.0, 0.16)
	var eff_trauma := clampf(maxf(cam_trauma, maxf(roll_vib, air_vib)), 0.0, 1.0)
	var shake := eff_trauma * eff_trauma * cam_shake_strength
	cam_shake_t += dt * (18.0 if camera_mode == "chase" else 32.0)

	# Dynamic FOV driven by airspeed, Mach, afterburner thrust & load factor
	var ab_boost := 3.5 if (_is_f16(aircraft_id) and thr > 0.80) else 0.0
	var base_fov := 58.0
	var target_fov := base_fov
	if camera_mode == "chase":
		target_fov = clampf(base_fov + clampf(float(state["speedMps"]) / 280.0, 0.0, 1.0) * 5.0 + ab_boost + clampf((nz_g - 1.0) * 0.45, -1.0, 2.0), 54.0, 67.0)
	elif camera_mode == "cockpit":
		target_fov = clampf(base_fov + clampf(mach * 4.0, 0.0, 4.0) + ab_boost * 0.45, 56.0, 65.0)
	cam_fov_cur = lerpf(cam_fov_cur, target_fov, 1.0 - exp(-3.6 * dt))
	cam.fov = cam_fov_cur

	# Critically damped spring-damper pilot head inertia (cockpit POV)
	var target_head := Vector3(
		clampf(-ny_g * 0.055, -0.075, 0.075),
		clampf(-(nz_g - 1.0) * 0.032 - gcomp * 0.045, -0.095, 0.075),
		clampf(nx_g * 0.042, -0.065, 0.065)
	)
	var k_spring := 68.0
	var c_damp := 15.0
	cam_head_vel += ((target_head - cam_head_off) * k_spring - cam_head_vel * c_damp) * dt
	cam_head_off += cam_head_vel * dt
	cam_head_off = cam_head_off.clamp(Vector3(-0.085, -0.105, -0.075), Vector3(0.085, 0.085, 0.075))

	var s_vec := Vector3(
		sin(cam_shake_t * 1.73) * 0.65 + sin(cam_shake_t * 3.11) * 0.35,
		cos(cam_shake_t * 2.29) * 0.70 + sin(cam_shake_t * 4.07) * 0.30,
		sin(cam_shake_t * 1.37) * 0.55
	)

	if camera_mode == "atc":
		cam.global_position = ATC_POS
		_safe_look_at(aircraft_root.global_position, Vector3.UP)
	elif camera_mode == "cockpit":
		var off: Vector3 = (spec["cockpit_offset"] as Vector3) + Vector3(0.0, seat_height_m, 0.0) + cam_head_off + s_vec * (shake * 0.045)
		var aim_dy := -0.04 + tan(deg_to_rad(seat_tilt_deg)) * 25.0
		cam.global_position = aircraft_root.to_global(off)
		_safe_look_at(aircraft_root.to_global(off + Vector3(0.0, aim_dy, -25.0)), aircraft_root.global_transform.basis.y)
	elif camera_mode == "orbit":
		var target := aircraft_root.global_position + Vector3(0, 1.4, 0)
		var off := Vector3(
			cos(orbit_pitch) * sin(orbit_yaw) * orbit_dist,
			sin(orbit_pitch) * orbit_dist,
			cos(orbit_pitch) * cos(orbit_yaw) * orbit_dist
		)
		cam.global_position = target + off
		_safe_look_at(target, Vector3.UP)
	else:
		# Relative-frame smooth chase rig: zero speed-proportional v/rate lag, silky follow at any Mach/FPS
		var rq_euler := render_quat.get_euler(EULER_ORDER_YXZ)
		var yaw_goal := rq_euler.y
		var pitch_goal := 0.0 if on_ground else clampf(rq_euler.x * 0.65, -0.85, 0.85)
		var roll_goal := 0.0 if on_ground else clampf(rq_euler.z * 0.22, -0.45, 0.45)
		var speed_mps := float(state["speedMps"])
		var ab_pull := 0.9 if (_is_f16(aircraft_id) and thr > 0.80) else 0.0
		var pull_goal := clampf(speed_mps * 0.003 + ab_pull + clampf(nx_g * 0.35, -0.4, 0.9), -0.4, 2.4)
		var aim_y := 1.85 if _is_f16(aircraft_id) else (1.5 if _is_a320(aircraft_id) else 1.0)
		if cam_chase_snap or not cam.global_position.is_finite() or cam.global_position.distance_to(aircraft_root.global_position) > 120.0:
			cam_chase_yaw = yaw_goal
			cam_chase_pitch = pitch_goal
			cam_chase_bank = roll_goal
			cam_chase_pull = pull_goal
			cam_chase_snap = false
		else:
			cam_chase_yaw = lerp_angle(cam_chase_yaw, yaw_goal, 1.0 - exp(-7.5 * dt))
			cam_chase_pitch = lerp_angle(cam_chase_pitch, pitch_goal, 1.0 - exp(-6.5 * dt))
			cam_chase_bank = lerp_angle(cam_chase_bank, roll_goal, 1.0 - exp(-4.8 * dt))
			cam_chase_pull = lerpf(cam_chase_pull, pull_goal, 1.0 - exp(-3.5 * dt))
		var chase_basis := Basis(Vector3.UP, cam_chase_yaw) * Basis(Vector3.RIGHT, cam_chase_pitch)
		# Keep look-ahead aligned in the smoothed chase frame so high speed never shoves the jet off-screen
		var lead_goal := (-chase_basis.z) * clampf(speed_mps * 0.02, 0.0, 5.5)
		if cam_chase_lead.distance_to(lead_goal) > 20.0:
			cam_chase_lead = lead_goal
		else:
			cam_chase_lead = cam_chase_lead.lerp(lead_goal, 1.0 - exp(-6.0 * dt))
		var anchor := aircraft_root.global_position + Vector3(0.0, aim_y, 0.0)
		var offset := chase_basis * Vector3(0.0, float(spec["chase_height"]) - aim_y, float(spec["chase_dist"]) + cam_chase_pull)
		var desired := anchor + offset
		var min_cam_y := float(state.get("groundY", 0.0)) + 1.4
		if desired.y < min_cam_y:
			desired.y = min_cam_y
		cam.global_position = desired + s_vec * (shake * 0.14)
		var bank_up := Basis((-chase_basis.z).normalized(), cam_chase_bank) * Vector3.UP
		_safe_look_at(anchor + cam_chase_lead, bank_up)
	if crash_shake_t > 0.0:
		crash_shake_t = maxf(0.0, crash_shake_t - dt)
		var amp := crash_shake_t * 0.45
		cam.global_position += Vector3(sin(Time.get_ticks_msec() * 0.071) * amp, cos(Time.get_ticks_msec() * 0.089) * amp, sin(Time.get_ticks_msec() * 0.053) * amp)


func _update_hud_and_audio(dt: float) -> void:
	var spec: Dictionary = AIRCRAFT_SPECS[aircraft_id]
	var ground_y := float(state.get("groundY", 0.105))
	var live := ws_connected and not replay_active
	var kt := float(state.get("measuredSpeedMps", state["speedMps"]) if live else state["speedMps"]) * 1.94384
	var alt_ft := maxf(0.0, (float(state["y"]) - (ground_y + float(spec["gear_h"]))) * 3.28084)
	var agl_ft := maxf(0.0, float(state.get("aglM", 0.0)) * 3.28084)
	var hdg := fposmod(rad_to_deg(-float(state["headingRad"])), 360.0)
	var gear_txt := ("DN" if float(state["gear01"]) > 0.9 else ("UP" if float(state["gear01"]) < 0.1 else "TR")) if spec["retractable"] else "FIX"
	var thr_pct := float(state.get("throttle01", cmd["throttle01"]) if (ws_connected or replay_active) else cmd["throttle01"]) * 100.0
	var surf := str(state.get("surfaceType", "PAVED"))
	var vs_fpm := float(state.get("verticalSpeedFpm", 0.0))
	var roll_deg := float(state.get("measuredRollDeg", state["rollDeg"]) if live else state["rollDeg"])
	var on_ground := bool(state["onGround"])
	var stall_warn := bool(state.get("stallWarning", false))
	var active_fault := str(state.get("activeFault", "none"))
	var last_lnd = state.get("lastLanding", null)
	var surf_disp := surf if (on_ground and agl_ft < 10.0) else "AIR"

	telemetry_label.text = "IAS %d kt  |  ALT %d ft  |  VS %+d  |  HDG %03d°\nTHR %d%%  |  FLAPS %d°  |  GEAR %s  |  %s" % [
		roundi(kt), roundi(alt_ft), roundi(vs_fpm), roundi(hdg),
		roundi(thr_pct), roundi(float(state["flapDeg"])), gear_txt, surf_disp
	]

	var pfd_data := {
		"aircraft_id": aircraft_id,
		"ias_kt": kt,
		"alt_ft": alt_ft,
		"agl_ft": agl_ft,
		"vs_fpm": vs_fpm,
		"hdg_deg": hdg,
		"pitch_deg": rad_to_deg(float(state.get("measuredPitchRad", state["pitchRad"]) if live else state["pitchRad"])),
		"roll_deg": roll_deg,
		"aoa_deg": float(state.get("aoaDeg", 0.0)),
		"beta_deg": float(state.get("betaDeg", 0.0)),
		"stall_mps": float(spec["stall_mps"]),
		"stall_warning": stall_warn,
		"on_ground": on_ground,
		"ils_loc_deg": float(state.get("ilsLocErrDeg", 0.0)),
		"ils_gs_deg": float(state.get("ilsGsErrDeg", 0.0)),
		"wind_n_mps": float(state.get("windNorthMps", 0.0)),
		"wind_e_mps": float(state.get("windEastMps", 0.0)),
		"surface": surf_disp,
		"active_fault": active_fault,
		"eng_status": state.get("engineStatus", [spec["idle_rpm"]]),
		"thr_pct": thr_pct,
		"flap_deg": float(state["flapDeg"]),
		"gear_txt": gear_txt,
		"rec_active": bool(state.get("recorderActive", recording)),
		"last_landing": last_lnd,
		"jsbsim_online": ws_connected,
		"autonomy_mode": str(state.get("autonomyMode", "MANUAL")),
		"autonomy_alpha": float(state.get("autonomyAlpha", 0.0)),
		"workload_score": float(state.get("workloadScore", 0.0)),
		"fbw_law": str(state.get("fbwLaw", "")),
		"ecam_alert": str(state.get("ecamAlert", "")),
	}
	# Record breadcrumb flight trail for minimap & tactical map (every >= 15 m movement)
	var cur_xz := Vector2(float(state["x"]), float(state["z"]))
	if map_trail.is_empty() or Vector2(map_trail[map_trail.size() - 1].x, map_trail[map_trail.size() - 1].y).distance_to(cur_xz) >= 15.0:
		map_trail.append(Vector3(cur_xz.x, cur_xz.y, alt_ft))
		if map_trail.size() > 500:
			map_trail.remove_at(0)

	var map_data := _build_map_data()

	if ws_connected and state.has("recorderActive"):
		var rec_on := bool(state.get("recorderActive", recording))
		if rec_on != recording:
			recording = rec_on
			record_btn.text = "REC: ON" if recording else "REC: OFF"

	# Throttle 2D vector displays to 30 Hz and 3D cockpit SubViewports to on-demand / 20 Hz
	hud_draw_timer += dt
	if hud_draw_timer >= 0.033:
		hud_draw_timer = 0.0
		pfd_hud.update_telemetry(pfd_data, 0.033)
		approach_map.update_map(map_data)
		if world_map != null and world_map.is_open():
			world_map.update_map(map_data, str(AIRPORTS[airport_id]["name"]))
		if pfd_3d != null and (camera_mode == "cockpit" or pfd_vp.render_target_update_mode == SubViewport.UPDATE_ONCE):
			pfd_3d.update_telemetry(pfd_data, 0.033)
			mfd_3d.update_map(map_data)
			pfd_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
			mfd_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
		if input_vis != null and input_vis.visible:
			var ap_on := str(state.get("autonomyMode", "MANUAL")) != "MANUAL"
			input_vis.update_inputs({
				"source": "REPLAY" if replay_active else ("AI: PPO" if ap_on else "KEYBOARD"),
				"clutch": (not replay_active) and (not ap_on),
				"raw_pitch": raw_pitch_in,
				"raw_roll": raw_roll_in,
				"pitch": float(cmd["pitchCmd"]),
				"roll": float(cmd["rollCmd"]),
				"yaw": float(cmd["yawCmd"]),
				"throttle": float(cmd["throttle01"]),
				"left_brake": float(cmd["leftBrake"]),
				"right_brake": float(cmd["rightBrake"]),
				"deadzone": input_deadzone,
				"sensitivity": input_sensitivity,
			})

	# 1-word threat pills (only shown when active)
	var is_crash := active_fault == "crash_press_R" or (last_lnd is Dictionary and str(last_lnd.get("rating", "")) == "CRASH")
	threat_pills["STALL"].visible = stall_warn
	threat_pills["SINK"].visible = (not on_ground) and vs_fpm < -1200.0 and agl_ft < 500.0
	threat_pills["BANK"].visible = absf(roll_deg) > 45.0
	threat_pills["GRASS"].visible = on_ground and agl_ft < 10.0 and surf != "PAVED"
	threat_pills["ENG1"].visible = active_fault == "engine_fail_1"
	threat_pills["ENG2"].visible = active_fault == "engine_fail_2"
	threat_pills["CRASH"].visible = is_crash
	var am := str(state.get("autonomyMode", "MANUAL"))
	threat_pills["AP"].visible = (am == "AUTO_RECOVER" and autopilot_mode_idx == 3)
	threat_pills["SHARE"].visible = (am == "SHARED")
	threat_pills["ASST"].visible = (am == "ASSIST")
	threat_pills["RECOV"].visible = (am == "AUTO_RECOVER" and autopilot_mode_idx != 3)

	# Post-flight Landing / Crash Scorecard modal (shown after touchdown or obstacle impact)
	if (on_ground or is_crash) and last_lnd is Dictionary and not last_lnd.is_empty():
		var rating := str(last_lnd.get("rating", "UNKNOWN"))
		var rcol := Color(0.32, 0.92, 0.56) if rating in ["BUTTER", "SMOOTH"] else (Color(1.0, 0.78, 0.25) if rating == "FIRM" else Color(1.0, 0.30, 0.26))
		if rating == "CRASH" and last_lnd.has("hitObstacle"):
			var lt := float(last_lnd.get("t", -1.0))
			if lt != last_crash_t:
				last_crash_t = lt
				crash_shake_t = 0.85
			score_title.text = "IMPACT: %s" % str(last_lnd.get("hitObstacle", "OBSTACLE")).to_upper()
			score_title.add_theme_color_override("font_color", rcol)
			score_metrics.text = "Part: %s   •   Impact: %d kt   •   Press R to Reset" % [
				str(last_lnd.get("hitPart", "FUSELAGE")),
				roundi(float(last_lnd.get("impactSpeedKts", 0.0))),
			]
		else:
			score_title.text = "LANDING: %s" % rating
			score_title.add_theme_color_override("font_color", rcol)
			score_metrics.text = "VS: %d fpm   •   CL: %+.1f m   •   TDZ: %+.0f m" % [
				roundi(float(last_lnd.get("touchdownFpm", 0.0))),
				float(last_lnd.get("centerlineErrM", 0.0)),
				float(last_lnd.get("tdzDistM", 0.0)),
			]
		# Keep Cockpit POV MFDs/HUD unobstructed by docking scorecard at top-center
		if camera_mode == "cockpit":
			scorecard_modal.anchor_top = 0.0
			scorecard_modal.anchor_bottom = 0.0
			scorecard_modal.offset_top = 98.0
			scorecard_modal.offset_bottom = 226.0
		else:
			scorecard_modal.anchor_top = 1.0
			scorecard_modal.anchor_bottom = 1.0
			scorecard_modal.offset_top = -178.0
			scorecard_modal.offset_bottom = -20.0
		scorecard_modal.visible = true
	else:
		scorecard_modal.visible = false

	# Throttled A320/A320neo ECAM 3D screens (only re-rendered while in cockpit or once on load)
	if _is_a320(aircraft_id):
		ecam_timer += dt
		if ecam_timer >= 0.1 and (camera_mode == "cockpit" or ecam_u_vp.render_target_update_mode == SubViewport.UPDATE_ONCE):
			ecam_timer = 0.0
			var raw_eng = state.get("engineStatus", [0.0, 0.0])
			var eng_arr: Array = raw_eng if raw_eng is Array else [0.0, 0.0]
			var n1_1 := float(eng_arr[0]) if eng_arr.size() >= 1 else 0.0
			var n1_2 := float(eng_arr[1]) if eng_arr.size() >= 2 else n1_1
			var law_txt := str(state.get("fbwLaw", ""))
			if law_txt == "":
				law_txt = "NORM LAW"
			var ecam_msg := str(state.get("ecamAlert", ""))
			ecam_u_lbl.text = "ENG 1 N1: %5.1f%%\nENG 2 N1: %5.1f%%\nTHR CMD : %5.1f%%\nFLAPS   : %5.0f°\nGEAR    : %s\n\nFAULT: %s\n%s%s" % [
				n1_1, n1_2, thr_pct, float(state["flapDeg"]), gear_txt, active_fault.to_upper(),
				"STALL WARNING" if stall_warn else law_txt,
				("\n" + ecam_msg) if ecam_msg != "" else ""
			]
			ecam_l_lbl.text = "IAS  : %3d kt\nALT  : %4d ft\nAGL  : %4d ft\nVS   : %+5d fpm\nLOC  : %+5.1f°\nGS   : %+5.1f°\nSURF : %s\nREC  : %s" % [
				roundi(kt), roundi(alt_ft), roundi(agl_ft), roundi(vs_fpm),
				float(state.get("ilsLocErrDeg", 0.0)), float(state.get("ilsGsErrDeg", 0.0)),
				surf, "ON" if bool(state.get("recorderActive", recording)) else "OFF"
			]
			ecam_u_vp.render_target_update_mode = SubViewport.UPDATE_ONCE
			ecam_l_vp.render_target_update_mode = SubViewport.UPDATE_ONCE

	if world_enhancer != null:
		world_enhancer.update_papi(float(state["x"]), float(state.get("aglM", 0.0)), hdg)
	if flight_fx != null:
		flight_fx.update_fx(
			aircraft_id, aircraft_root.global_position, float(state["headingRad"]),
			float(state["speedMps"]), on_ground, last_lnd, ground_y,
			aircraft_root, float(state.get("aoaDeg", 0.0)), float(state.get("nz_g", 1.0)),
			thr_pct / 100.0, float(state.get("aglM", 0.0)), float(state.get("altM", 0.0)), airport_id
		)

	sim_audio.update_state(aircraft_id, thr_pct / 100.0, kt, agl_ft, on_ground, stall_warn, dt, {
		"qbar_psf": float(state.get("qbarPsf", 0.0)),
		"mach": float(state.get("mach", float(state["speedMps"]) / 340.3)),
		"buffet01": float(state.get("buffet01", 0.0)),
		"ground_speed_mps": float(state.get("groundSpeedMps", 0.0)),
		"vs_fpm": vs_fpm,
		"surface": surf,
		"gear01": float(state.get("gear01", 1.0)),
		"flap_deg": float(state.get("flapDeg", 0.0)),
		"turb01": float(state.get("turbIntensity01", 0.0)),
	})
