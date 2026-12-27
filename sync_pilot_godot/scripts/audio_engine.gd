extends Node
class_name SimAudioEngine

# 100% procedural aviation audio synthesizer using Godot AudioStreamGenerator:
# - DA40 NG piston/prop hum + blade-pass chop OR A320neo twin-turbofan rumble + N1 whine
# - Slipstream wind noise scaling smoothly with airspeed (IAS)
# - Intermittent stall warning horn (AoA/stallWarning)
# - Touchdown tire chirp/thump burst on airborne -> ground transition
# - GPWS proximity alert chime ticks (500/200/100/50/30/20/10 ft AGL descending)

var player: AudioStreamPlayer = null
var playback: AudioStreamGeneratorPlayback = null
var muted := false

var sample_rate := 22050.0
var phase_eng := 0.0
var phase_fan := 0.0
var phase_stall := 0.0
var phase_chirp := 0.0
var phase_callout := 0.0
var rng := RandomNumberGenerator.new()

var is_jet := false
var thr01 := 0.0
var ias_kt := 0.0
var stall_warn := false
var chirp_env := 0.0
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
	player.volume_db = -8.0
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


func update_state(aircraft_id: String, thr: float, ias: float, agl_ft: float, on_ground: bool, stall: bool, dt: float) -> void:
	is_jet = (aircraft_id == "a320" or aircraft_id == "a320neo" or aircraft_id == "f16")
	thr01 = clampf(thr, 0.0, 1.0)
	ias_kt = maxf(0.0, ias)
	stall_warn = stall

	if on_ground and not prev_on_ground:
		chirp_env = 1.0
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
		callout_env = 0.0
		for _i in frames:
			playback.push_frame(Vector2.ZERO)
		return

	var eng_freq := (62.0 + thr01 * 95.0) if is_jet else (48.0 + thr01 * 68.0)
	var fan_freq := (280.0 + thr01 * 620.0) if is_jet else (eng_freq * 3.0)
	var wind_gain := clampf(ias_kt / 190.0, 0.0, 0.35)
	var eng_gain := 0.14 + thr01 * 0.22
	var stall_on := stall_warn and (fposmod(stall_timer, 0.55) < 0.28)
	var inv_sr := 1.0 / sample_rate

	for _i in frames:
		phase_eng = fposmod(phase_eng + eng_freq * inv_sr, 1.0)
		phase_fan = fposmod(phase_fan + fan_freq * inv_sr, 1.0)
		phase_stall = fposmod(phase_stall + 860.0 * inv_sr, 1.0)
		phase_chirp = fposmod(phase_chirp + 1634.0 * inv_sr, 1.0)
		phase_callout = fposmod(phase_callout + callout_freq * inv_sr, 1.0)

		var noise := rng.randf_range(-1.0, 1.0)
		var sig := 0.0
		if is_jet:
			sig += (sin(phase_eng * TAU) * 0.55 + noise * 0.35) * eng_gain
			sig += sin(phase_fan * TAU) * (0.04 + thr01 * 0.08)
		else:
			sig += (sin(phase_eng * TAU) * 0.65 + sin(phase_eng * TAU * 2.0) * 0.25 + sin(phase_fan * TAU) * 0.15) * eng_gain

		sig += noise * wind_gain * 0.55

		if stall_on:
			sig += (1.0 if phase_stall < 0.5 else -1.0) * 0.12

		if chirp_env > 0.002:
			sig += (sin(phase_chirp * TAU) * 0.4 + noise * 0.6) * chirp_env * 0.32
			chirp_env *= 0.9992

		if callout_env > 0.002:
			sig += sin(phase_callout * TAU) * callout_env * 0.16
			callout_env *= 0.9995

		sig = clampf(sig, -0.9, 0.9)
		playback.push_frame(Vector2(sig, sig))
