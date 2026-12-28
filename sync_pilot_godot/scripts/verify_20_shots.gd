# Deterministic 20-shot 1920x1080 verifier driven from claude_verify_shots/manifest.json.
# Invoked automatically by FixedShots when --verify-manifest=<path> is passed.
extends Node

const MIN_SECONDS := 3.0

var _camera: Camera3D = null
var _game_3d: Camera3D = null


func _process(_delta: float) -> void:
	if is_instance_valid(_camera):
		_camera.make_current()


func run_manifest(manifest_path: String, out_dir: String, warmup_frames := 60, timed_frames := 600) -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	process_priority = 1001
	var parsed = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
	if not (parsed is Array):
		push_error("verify_20_shots: expected JSON array in " + manifest_path)
		get_tree().quit(1)
		return

	DirAccess.make_dir_recursive_absolute(out_dir)
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps = 0

	# Wait for Main scene to finish _ready() and initial asset loads
	await get_tree().process_frame
	await get_tree().process_frame
	var main := get_tree().current_scene
	if main == null:
		push_error("verify_20_shots: no current_scene")
		get_tree().quit(1)
		return
	_game_3d = get_viewport().get_camera_3d()
	var gov := get_node_or_null("/root/QualityGovernor")
	var vp := get_viewport()

	var rows := PackedStringArray(["name,median_ms,worst_ms,triangles,draw_calls,slow1_ms,vram_mb,width,height"])
	var med_list: Array[float] = []

	for shot_v in parsed:
		if not (shot_v is Dictionary):
			continue
		var shot: Dictionary = shot_v
		var sid := str(shot.get("id", "shot"))
		var ac := str(shot.get("ac", ""))
		var ap := str(shot.get("ap", ""))
		var light := int(shot.get("light", 0))
		var tier := int(shot.get("tier", 2))
		var fov := float(shot.get("fov", 58.0))
		var pos_a: Array = shot["pos"]
		var look_a: Array = shot["look"]
		var switched := false

		if gov != null:
			gov.set("tier", clampi(tier, 0, 2))
			gov.set("locked", true)
			gov.call("apply")

		if ac != "" and str(main.get("aircraft_id")) != ac:
			main.call("_select_aircraft", ac)
			switched = true
		if ap != "" and str(main.get("airport_id")) != ap:
			main.call("_select_airport", ap)
			switched = true
		main.call("_apply_lighting", light)

		# Re-apply tier-scaled shadow distance/splits after scene/light switches
		if gov != null:
			gov.call("apply")

		# Keep UI dropdowns in sync with shot lighting/state (without writing saved config)
		_place_camera(pos_a, look_a, fov)

		var wu := warmup_frames + (30 if switched else 0)
		for _i in wu:
			await get_tree().process_frame

		if sid == "20_hub_rwy09_low_tier" or sid == "05_hub_rwy09_approach_west":
			var sun_chk := main.get_node_or_null("SunLight") as DirectionalLight3D
			var env_chk := vp.find_world_3d().environment if vp.find_world_3d() != null else null
			print("[verify20:gov] %s tier=%s scale=%.2f msaa=%d fxaa=%d ssao=%s ssr=%s glow=%s shadow_dist=%.0f splits=%d fog_ap=%.2f" % [
				sid,
				str(gov.get("tier")) if gov != null else "?",
				vp.scaling_3d_scale, vp.msaa_3d, vp.screen_space_aa,
				str(env_chk.ssao_enabled) if env_chk != null else "?",
				str(env_chk.ssr_enabled) if env_chk != null else "?",
				str(env_chk.glow_enabled) if env_chk != null else "?",
				sun_chk.directional_shadow_max_distance if sun_chk != null else -1.0,
				sun_chk.directional_shadow_mode if sun_chk != null else -1,
				env_chk.fog_aerial_perspective if env_chk != null else -1.0,
			])

		var ms: Array[float] = []
		var start := Time.get_ticks_usec()
		var last := start
		while ms.size() < timed_frames or (last - start) < MIN_SECONDS * 1e6:
			await get_tree().process_frame
			var now := Time.get_ticks_usec()
			ms.append((now - last) / 1000.0)
			last = now
		ms.sort()

		var med := ms[ms.size() / 2]
		med_list.append(med)
		var worst := ms[-1]
		var slow1 := _slowest(ms)
		var tris := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)
		var draws := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)
		var vram_mb := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED) / (1024.0 * 1024.0)

		await RenderingServer.frame_post_draw
		var img := vp.get_texture().get_image()
		img.save_png(out_dir.path_join(sid + ".png"))
		rows.append("%s,%.3f,%.3f,%d,%d,%.3f,%.1f,%d,%d" % [sid, med, worst, tris, draws, slow1, vram_mb, img.get_width(), img.get_height()])
		print("[verify20] %s  med=%.3fms  slow1=%.3fms  draws=%d  tris=%d  vram=%.1fMB  %dx%d" % [sid, med, slow1, draws, tris, vram_mb, img.get_width(), img.get_height()])

	var csv := FileAccess.open(out_dir.path_join("timings.csv"), FileAccess.WRITE)
	if csv != null:
		csv.store_string("\n".join(rows) + "\n")
		csv.close()
	else:
		push_error("verify_20_shots: failed writing timings.csv in " + out_dir)
		get_tree().quit(1)
		return

	med_list.sort()
	var sum := 0.0
	for v in med_list:
		sum += v
	print("[verify20] DONE %d shots | avg_median=%.3fms | max_median=%.3fms | out=%s" % [
		med_list.size(), sum / maxf(1.0, float(med_list.size())), med_list[-1] if not med_list.is_empty() else 0.0, out_dir
	])
	get_tree().quit(0)


func _place_camera(pos_a: Array, look_a: Array, fov: float) -> void:
	if is_instance_valid(_camera):
		_camera.queue_free()
	var cam := Camera3D.new()
	add_child(cam)
	if is_instance_valid(_game_3d):
		cam.environment = _game_3d.environment
		cam.attributes = _game_3d.attributes
		cam.near = _game_3d.near
		cam.far = _game_3d.far
	else:
		cam.near = 0.1
		cam.far = 20000.0
	cam.fov = fov
	var pos := Vector3(float(pos_a[0]), float(pos_a[1]), float(pos_a[2]))
	var target := Vector3(float(look_a[0]), float(look_a[1]), float(look_a[2]))
	var up := Vector3.UP
	var dir := (target - pos).normalized()
	if absf(dir.dot(up)) > 0.998:
		up = Vector3.FORWARD
	cam.look_at_from_position(pos, target, up)
	cam.make_current()
	_camera = cam


func _slowest(sorted_ms: Array[float]) -> float:
	var left := 0.0
	for t in sorted_ms:
		left += t / 100.0
	for i in range(sorted_ms.size() - 1, 0, -1):
		left -= sorted_ms[i]
		if left <= 0.0:
			return sorted_ms[i]
	return sorted_ms[0]
