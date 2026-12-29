extends Node
class_name SimAudioEngine

# Procedural aviation audio synthesizer using Godot AudioStreamGenerator:
# - DA40 NG multi-harmonic piston/prop blade-pass + exhaust OR jet rumble + dual N1 whine + F-16 AB roar
# - Filtered pink/low-pass slipstream wind rush driven by dynamic pressure (qbarPsf / IAS)
# - Runway rolling rumble (heavier on grass) + periodic concrete expansion-joint bump ticks
# - Low-frequency stall / transonic buffet shudder (buffet01)
# - Velocity-scaled touchdown strut thump + band-passed tire chirp
# - Subtle hydraulic/electric servo hum while gear or flaps are moving
# - Intermittent stall warning horn & GPWS proximity alert chimes

var player: AudioStreamPlayer = null
var playback: AudioStreamGeneratorPlayback = null
var muted := false

var sample_rate := 22050.0
var phase_eng := 0.0
var phase_fan := 0.0
var phase_stall := 0.0
var phase_chirp := 0.0
var phase_thump := 0.0
var phase_callout := 0.0
var phase_buffet := 0.0
var phase_servo := 0.0
var rng := RandomNumberGenerator.new()

# 1-pole / pink filter states (eliminates raw white-noise radio static)
var lp_wind := 0.0
var lp_wind2 := 0.0
var lp_jet := 0.0
var lp_roll := 0.0
var lp_chirp := 0.0
var pink_b0 := 0.0
var pink_b1 := 0.0
var pink_b2 := 0.0

var is_jet := false
var is_f16 := false
var thr01 := 0.0
var thr_smooth := 0.0
var ias_kt := 0.0
var qbar_psf := 0.0
var buffet01 := 0.0
var gs_mps := 0.0
var surf_rough := 1.0
var on_ground_cur := true
var servo_gain := 0.0
var prev_gear01 := 1.0
var prev_flap_deg := 0.0
var joint_dist_m := 0.0
var joint_env := 0.0
var stall_warn := false
var chirp_env := 0.0
var thump_env := 0.0
var td_scale := 0.6
var callout_env := 0.0
var callout_freq := 880.0
var last_agl_ft := 9999.0
var prev_on_ground := true
var stall_timer := 0.0
var fired_callouts := {}


func _ready() -> void:
	rng.randomize()
	var stream := AudioStreamGenerator.new()
	stream.mix_rate = sample_rate
	stream.buffer_length = 0.12
	player = AudioStreamPlayer.new()
	player.stream = stream
	player.volume_db = -7.0
	add_child(player)
	player.play()
	playback = player.get_stream_playback() as AudioStreamGeneratorPlayback


func _exit_tree() -> void:
	playback = null
	if is_instance_valid(player):
		player.stop()
		player.stream = null


func reset_callouts() -> void:
	fired_callouts.clear()
	last_agl_ft = 9999.0
	prev_on_ground = true
	joint_dist_m = 0.0
	joint_env = 0.0


func update_state(
	aircraft_id: String,
	thr: float,
	ias: float,
	agl_ft: float,
	on_ground: bool,
	stall: bool,
	dt: float,
	extra: Dictionary = {}
) -> void:
	is_f16 = (aircraft_id == "f16")
	is_jet = (aircraft_id == "a320" or aircraft_id == "a320neo" or is_f16)
	thr01 = clampf(thr, 0.0, 1.0)
	var spool_rate := 1.6 if (aircraft_id == "a320" or aircraft_id == "a320neo") else 4.2
	thr_smooth = lerpf(thr_smooth, thr01, 1.0 - exp(-spool_rate * dt))
	ias_kt = maxf(0.0, ias)
	qbar_psf = maxf(0.0, float(extra.get("qbar_psf", ias_kt * ias_kt * 0.00338)))
	buffet01 = clampf(float(extra.get("buffet01", 0.0)), 0.0, 1.0)
	on_ground_cur = on_ground
	gs_mps = maxf(0.0, float(extra.get("ground_speed_mps", 0.0))) if on_ground else 0.0
	var surf := str(extra.get("surface", "PAVED"))
	surf_rough = 1.0 if surf == "PAVED" else (2.2 if surf == "GRASS" else 1.25)
	stall_warn = stall

	var gear_now := float(extra.get("gear01", prev_gear01))
	var flap_now := float(extra.get("flap_deg", prev_flap_deg))
	var moving := (absf(gear_now - prev_gear01) > 0.002) or (absf(flap_now - prev_flap_deg) > 0.05)
	servo_gain = lerpf(servo_gain, 1.0 if moving else 0.0, 1.0 - exp(-10.0 * dt))
	prev_gear01 = gear_now
	prev_flap_deg = flap_now

	# Runway concrete expansion-joint bump ticks every ~18 m traveled
	if on_ground and gs_mps > 2.5:
		joint_dist_m += gs_mps * dt
		if joint_dist_m >= 18.0:
			joint_dist_m = fmod(joint_dist_m, 18.0)
			joint_env = clampf((gs_mps / 55.0) * 0.65 * surf_rough, 0.0, 0.9)
	else:
		joint_dist_m = 0.0

	if on_ground and not prev_on_ground:
		var sink_mps := maxf(0.0, -float(extra.get("vs_fpm", -250.0)) / 196.85)
		td_scale = clampf(0.45 + sink_mps * 0.22, 0.45, 1.3)
		chirp_env = 1.0
		thump_env = 1.0
		fired_callouts.clear()
	prev_on_ground = on_ground

	if not on_ground and agl_ft < last_agl_ft:
		for mark in [500, 200, 100, 50, 30, 20, 10]:
			if agl_ft <= float(mark) and not fired_callouts.has(mark):
				fired_callouts[mark] = true
				callout_env = 0.9
				callout_freq = 1040.0 if mark <= 50 else 740.0
				break
	last_agl_ft = agl_ft
	stall_timer += dt

	_fill_buffer()


func _fill_buffer() -> void:
	if playback == null:
		return
	var frames := playback.get_frames_available()
	if frames <= 0:
		return
	if muted:
		chirp_env = 0.0
		thump_env = 0.0
		joint_env = 0.0
		callout_env = 0.0
		for _i in frames:
			playback.push_frame(Vector2.ZERO)
		return

	var eng_freq := (58.0 + thr_smooth * 98.0) if is_jet else (46.0 + thr_smooth * 72.0)
	var fan_freq := (290.0 + thr_smooth * 640.0) if is_jet else (eng_freq * 3.0)
	var ab_on := is_f16 and thr_smooth > 0.80
	var ab_gain := clampf((thr_smooth - 0.80) / 0.20, 0.0, 1.0) if ab_on else 0.0
	var q_norm := clampf(sqrt(qbar_psf) / 18.0, 0.0, 1.0)
	var wind_gain := q_norm * 0.28
	var wind_a := clampf(0.055 + q_norm * 0.34, 0.055, 0.42)
	var eng_gain := 0.14 + thr_smooth * 0.22
	var roll_gain := clampf(gs_mps / 65.0, 0.0, 1.0) * 0.16 * surf_rough if on_ground_cur else 0.0
	var stall_on := stall_warn and (fposmod(stall_timer, 0.55) < 0.28)
	var inv_sr := 1.0 / sample_rate

	for _i in frames:
		phase_eng = fposmod(phase_eng + eng_freq * inv_sr, 1.0)
		phase_fan = fposmod(phase_fan + fan_freq * inv_sr, 1.0)
		phase_stall = fposmod(phase_stall + 860.0 * inv_sr, 1.0)
		phase_chirp = fposmod(phase_chirp + 1480.0 * inv_sr, 1.0)
		phase_thump = fposmod(phase_thump + 68.0 * inv_sr, 1.0)
		phase_callout = fposmod(phase_callout + callout_freq * inv_sr, 1.0)
		phase_buffet = fposmod(phase_buffet + 23.0 * inv_sr, 1.0)
		phase_servo = fposmod(phase_servo + 215.0 * inv_sr, 1.0)

		var white := rng.randf_range(-1.0, 1.0)
		# Paul Kellet pink-noise approximation (warm aerodynamic airflow)
		pink_b0 = 0.997 * pink_b0 + white * 0.029
		pink_b1 = 0.985 * pink_b1 + white * 0.032
		pink_b2 = 0.950 * pink_b2 + white * 0.048
		var pink := (pink_b0 + pink_b1 + pink_b2 + white * 0.08) * 1.4

		# 2-pole low-pass slipstream wind rush
		lp_wind += wind_a * (pink - lp_wind)
		lp_wind2 += wind_a * (lp_wind - lp_wind2)
		# Deep low-pass rumble for jet exhaust & ground roll
		lp_jet += 0.065 * (white - lp_jet)
		lp_roll += 0.035 * (pink - lp_roll)

		var sig := 0.0
		if is_jet:
			sig += (sin(phase_eng * TAU) * 0.30 + lp_jet * 1.35) * eng_gain
			sig += (sin(phase_fan * TAU) * 0.65 + sin(phase_fan * TAU * 1.97) * 0.35) * (0.025 + thr_smooth * 0.065)
			if ab_gain > 0.005:
				sig += (lp_jet * 1.85 + sin(phase_eng * TAU * 0.5) * 0.35) * ab_gain * 0.28
		else:
			# DA40 AE300 harmonic blade-pass growl + exhaust pulse
			var prop_mod := 0.85 + 0.15 * sin(phase_eng * TAU * 0.5)
			sig += (
				sin(phase_eng * TAU) * 0.52
				+ sin(phase_eng * TAU * 2.0) * 0.26
				+ sin(phase_eng * TAU * 3.0) * 0.14
				+ sin(phase_eng * TAU * 4.0) * 0.08
				+ lp_jet * 0.45
			) * eng_gain * prop_mod

		# Aerodynamic wind rush
		sig += lp_wind2 * wind_gain

		# Runway rumble + concrete expansion-joint bumps
		if roll_gain > 0.002:
			sig += lp_roll * roll_gain
		if joint_env > 0.005:
			sig += (sin(phase_thump * TAU) * 0.75 + lp_roll * 0.5) * joint_env * 0.18
			joint_env *= 0.9965

		# Stall / transonic buffet low-frequency airframe shudder
		if buffet01 > 0.02:
			sig += lp_roll * (0.65 + 0.35 * sin(phase_buffet * TAU)) * buffet01 * 0.42

		# Hydraulic / electric gear & flap servo hum
		if servo_gain > 0.01:
			sig += (sin(phase_servo * TAU) * 0.7 + sin(phase_servo * TAU * 2.0) * 0.3) * servo_gain * 0.045

		if stall_on:
			sig += (1.0 if phase_stall < 0.5 else -1.0) * 0.11

		if thump_env > 0.003:
			sig += sin(phase_thump * TAU) * thump_env * 0.32 * td_scale
			thump_env *= 0.9986

		if chirp_env > 0.003:
			lp_chirp += 0.32 * (white - lp_chirp)
			sig += (sin(phase_chirp * TAU) * 0.45 + lp_chirp * 0.55) * chirp_env * 0.22 * td_scale
			chirp_env *= 0.9990

		if callout_env > 0.002:
			sig += sin(phase_callout * TAU) * callout_env * 0.15
			callout_env *= 0.9995

		sig = clampf(sig, -0.92, 0.92)
		playback.push_frame(Vector2(sig, sig))
