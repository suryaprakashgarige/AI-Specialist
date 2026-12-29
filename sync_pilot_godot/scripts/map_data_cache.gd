extends RefCounted
class_name MapDataCache

# Cached topographic relief, satellite base layer, buildings, river & landmark overlays
# shared by the corner Minimap (ApproachMap), full expandable Tactical Map (WorldMapModal),
# and 3D cockpit MFD so visuals and world coordinates stay 100% single-source-of-truth.

static var _cache: Dictionary = {}

const TEX_SIZE := 512
const SAT_HUB_PATH := "res://assets/terrain_data/hub_ortho_8x4km.png"
const SAT_HUB_RECT := Rect2(-4096.0, -2048.0, 8192.0, 5120.0)
const FS_ALB_PATH := "res://assets/frostspine/frostspine_albedo.png"
const FS_META_PATH := "res://assets/frostspine/frostspine_meta.json"
const FS_HEIGHT_PATH := "res://assets/frostspine/frostspine_height_513.f32"
const FS_RECT := Rect2(12800.0, -30720.0, 61440.0, 61440.0)
const IH_ALB_PATH := "res://assets/ironhorn/ironhorn_albedo.png"
const IH_META_PATH := "res://assets/ironhorn/ironhorn_meta.json"
const IH_HEIGHT_PATH := "res://assets/ironhorn/ironhorn_height_1025.f32"
const IH_RECT := Rect2(-112800.0, -50000.0, 100000.0, 100000.0)
const VA_ALB_PATH := "res://assets/valencroft/valencroft_albedo.png"
const VA_META_PATH := "res://assets/valencroft/valencroft_meta.json"
const VA_HEIGHT_PATH := "res://assets/valencroft/valencroft_height_1025.f32"
const VA_RECT := Rect2(-94280.0, -200000.0, 150000.0, 150000.0)
const AE_ALB_PATH := "res://assets/aegis/aegis_albedo.png"
const AE_META_PATH := "res://assets/aegis/aegis_meta.json"
const AE_HEIGHT_PATH := "res://assets/aegis/aegis_height_1025.f32"
const AE_RECT := Rect2(-12800.0, 50000.0, 120000.0, 120000.0)

static var _fs_loaded := false
static var _fs_heights := PackedFloat32Array()
static var _fs_n := 0
static var _ih_loaded := false
static var _ih_heights := PackedFloat32Array()
static var _ih_n := 0
static var _va_loaded := false
static var _va_heights := PackedFloat32Array()
static var _va_n := 0
static var _ae_loaded := false
static var _ae_heights := PackedFloat32Array()
static var _ae_n := 0

const MTN_LAYERS := {
	true: [
		{"r_in": 4400.0, "r_out": 6400.0, "h": 265.0, "freq": 0.00085, "seed": 1.3},
		{"r_in": 6200.0, "r_out": 9400.0, "h": 465.0, "freq": 0.00058, "seed": 5.7},
		{"r_in": 9200.0, "r_out": 13500.0, "h": 680.0, "freq": 0.00044, "seed": 11.2},
	],
	false: [
		{"r_in": 2000.0, "r_out": 3100.0, "h": 155.0, "freq": 0.0011, "seed": 2.1},
		{"r_in": 2900.0, "r_out": 4600.0, "h": 295.0, "freq": 0.00075, "seed": 7.4},
		{"r_in": 4400.0, "r_out": 6800.0, "h": 440.0, "freq": 0.00055, "seed": 13.8},
	],
}


static func get_airport_map(airport_id: String) -> Dictionary:
	if _cache.has(airport_id):
		return _cache[airport_id] as Dictionary
	var built: Dictionary = _build_airport_map(airport_id)
	_cache[airport_id] = built
	return built


static func _smoothstep(e0: float, e1: float, x: float) -> float:
	var t := clampf((x - e0) / maxf(e1 - e0, 1e-6), 0.0, 1.0)
	return t * t * (3.0 - 2.0 * t)


static func _h2(x: float, z: float) -> float:
	var s := sin(x * 127.1 + z * 311.7) * 43758.5453123
	return s - floorf(s)


static func _vnoise(x: float, z: float) -> float:
	var ix := floorf(x)
	var iz := floorf(z)
	var fx := x - ix
	var fz := z - iz
	fx = fx * fx * (3.0 - 2.0 * fx)
	fz = fz * fz * (3.0 - 2.0 * fz)
	var a := _h2(ix, iz)
	var b := _h2(ix + 1.0, iz)
	var c := _h2(ix, iz + 1.0)
	var d := _h2(ix + 1.0, iz + 1.0)
	return lerpf(lerpf(a, b, fx), lerpf(c, d, fx), fz)


static func _ridged_fbm(x: float, z: float, octaves := 4) -> float:
	var total := 0.0
	var amp := 0.55
	var freq := 1.0
	for _i in octaves:
		var n := _vnoise(x * freq, z * freq)
		var ridge := 1.0 - absf(n * 2.0 - 1.0)
		total += ridge * ridge * amp
		freq *= 2.12
		amp *= 0.48
	return total


# Exact mirror of Challenge_Strip_v1/build_challenge_strip.py terrain_elevation(x, y_blender = -z_godot)
static func sample_coast_elev(wx: float, wz: float) -> float:
	var yb := -wz
	var n_val := (
		0.50 * sin(wx * 0.0018 + 0.4) * cos(yb * 0.0021 - 0.3)
		+ 0.28 * sin(wx * 0.0043 - yb * 0.0031 + 1.1)
		+ 0.14 * cos(wx * 0.0091 + yb * 0.0077 - 0.7)
		+ 0.08 * sin(wx * 0.0190 - yb * 0.0165 + 2.3)
	)
	var coast_x := -860.0 + 36.0 * sin(yb * 0.0045) + 18.0 * cos(yb * 0.011)
	if yb >= -180.0 and yb <= 240.0:
		coast_x = minf(coast_x, -860.0)
	var cliff_t := _smoothstep(coast_x - 95.0, coast_x, wx)
	var base_z := -56.0 + 56.0 * cliff_t
	if cliff_t > 0.05 and cliff_t < 0.96:
		base_z += (2.6 * sin(cliff_t * 5.0 * PI) + 2.2 * n_val) * sin(cliff_t * PI)

	var dx_lh := wx + 1020.0
	var dy_lh := yb + 290.0
	var d_lh := sqrt(dx_lh * dx_lh + dy_lh * dy_lh)
	if d_lh < 155.0:
		var ang_lh := atan2(dy_lh, dx_lh)
		var asym := 1.0 + 0.19 * sin(ang_lh * 3.0 + 0.8) + 0.12 * cos(ang_lh * 5.0 - 0.5) + 0.10 * cos(ang_lh)
		var eff_d := d_lh / maxf(0.68, asym)
		var prom_t := 1.0 - _smoothstep(24.0, 128.0, eff_d)
		var rib := 4.2 * sin(ang_lh * 7.0 + n_val * 2.4) * prom_t * (1.0 - prom_t) * 4.0
		var shelf := 2.4 * sin(prom_t * 3.0 * PI) * (1.0 - _smoothstep(0.82, 0.99, prom_t))
		var h_lh := -56.0 + 44.0 * prom_t + rib + shelf + 3.2 * n_val * (1.0 - prom_t) * prom_t * 4.0
		if h_lh > base_z:
			base_z = h_lh

	var d_harb := sqrt(pow(wx + 1135.0, 2.0) + pow((yb - 380.0) / 1.25, 2.0))
	if d_harb < 130.0:
		var h_hb := -56.0 + 10.2 * (1.0 - _smoothstep(48.0, 125.0, d_harb))
		if h_hb > base_z:
			base_z = h_hb

	if wx > -720.0:
		var east_w := _smoothstep(-720.0, 1100.0, wx)
		var valley_half := 380.0 + 0.14 * maxf(0.0, wx - 860.0)
		var flank_d := absf(yb) - valley_half
		if flank_d > 0.0:
			var rt := _smoothstep(0.0, 1650.0, flank_d)
			var raw_h := (225.0 * rt + 55.0 * maxf(0.0, n_val + 0.35) * rt) * east_w
			var terrace := 4.5 * sin((raw_h / 35.0) * TAU) * _smoothstep(12.0, 45.0, raw_h)
			base_z = maxf(base_z, minf(278.0, raw_h + terrace))
		if wx > 900.0 and absf(yb) <= valley_half:
			var vf := _smoothstep(900.0, 1500.0, wx) * (1.0 - _smoothstep(0.0, valley_half, absf(yb)) * 0.3)
			var max_vz := maxf(0.0, 0.018 * (wx - 860.0) - 2.0)
			base_z = maxf(base_z, minf((5.0 + 9.0 * (n_val * 0.5 + 0.5)) * vf, max_vz))

	var d_pad := Vector2(maxf(0.0, absf(wx) - 855.0), maxf(0.0, maxf(-145.0 - yb, yb - 225.0))).length()
	if d_pad < 45.0:
		base_z = base_z * _smoothstep(0.0, 45.0, d_pad) if wx >= -855.0 else minf(0.0, base_z)
	return base_z


static func sample_mountain_elev(wx: float, wz: float, is_hub: bool) -> float:
	var r := sqrt(wx * wx + wz * wz)
	var layers: Array = MTN_LAYERS[is_hub]
	if r < float(layers[0]["r_in"]) or r > float(layers[-1]["r_out"]):
		return 0.0
	var ang := atan2(wz, wx)
	var valley := 0.38 + 0.62 * pow(absf(sin(ang)), 0.75)
	var river_cut := 1.0
	if is_hub and absf(wx) > 1500.0:
		var dz_r := absf(wz - 1900.0)
		if dz_r < 1250.0:
			var tr := clampf((dz_r - 420.0) / 830.0, 0.0, 1.0)
			river_cut = tr * tr * (3.0 - 2.0 * tr)
	var east_cut := 1.0
	if is_hub and wx > 2600.0:
		var dir_e := wx / maxf(r, 1.0)
		if dir_e > 0.25:
			var te := clampf((dir_e - 0.25) / 0.45, 0.0, 1.0)
			east_cut = 1.0 - te * te * (3.0 - 2.0 * te)
	if is_hub and wx < -2600.0:
		var dir_w := -wx / maxf(r, 1.0)
		if dir_w > 0.25:
			var tw := clampf((dir_w - 0.25) / 0.45, 0.0, 1.0)
			east_cut *= 1.0 - tw * tw * (3.0 - 2.0 * tw)
	var best := 0.0
	for L_raw in layers:
		var L: Dictionary = L_raw
		var r_in := float(L["r_in"])
		var r_out := float(L["r_out"])
		if r >= r_in and r <= r_out:
			var u := (r - r_in) / (r_out - r_in)
			var bell := sin(u * PI)
			var freq := float(L["freq"])
			var seed_off := float(L["seed"])
			var n_macro := _ridged_fbm(wx * freq + seed_off, wz * freq - seed_off, 4)
			var n_spur := _ridged_fbm(wx * freq * 2.4 - seed_off * 1.7, wz * freq * 2.4 + seed_off * 1.1, 2)
			var n := clampf(n_macro * 0.78 + n_spur * 0.30, 0.0, 1.15)
			var h := (float(L["h"]) * (0.20 + 0.96 * n) * pow(bell, 0.78) * valley * river_cut * east_cut) - 6.0
			if h > best:
				best = h
	return best


static func _ensure_fs_heights() -> void:
	if _fs_loaded:
		return
	_fs_loaded = true
	if not FileAccess.file_exists(FS_HEIGHT_PATH):
		return
	_fs_n = 513
	var hf := FileAccess.open(FS_HEIGHT_PATH, FileAccess.READ)
	if hf != null:
		_fs_heights = hf.get_buffer(_fs_n * _fs_n * 4).to_float32_array()
		hf.close()


static func _ensure_ih_heights() -> void:
	if _ih_loaded:
		return
	_ih_loaded = true
	if not FileAccess.file_exists(IH_HEIGHT_PATH):
		return
	_ih_n = 1025
	var hf := FileAccess.open(IH_HEIGHT_PATH, FileAccess.READ)
	if hf != null:
		_ih_heights = hf.get_buffer(_ih_n * _ih_n * 4).to_float32_array()
		hf.close()


static func _ensure_va_heights() -> void:
	if _va_loaded:
		return
	_va_loaded = true
	if not FileAccess.file_exists(VA_HEIGHT_PATH):
		return
	_va_n = 1025
	var hf := FileAccess.open(VA_HEIGHT_PATH, FileAccess.READ)
	if hf != null:
		_va_heights = hf.get_buffer(_va_n * _va_n * 4).to_float32_array()
		hf.close()


static func _ensure_ae_heights() -> void:
	if _ae_loaded:
		return
	_ae_loaded = true
	if not FileAccess.file_exists(AE_HEIGHT_PATH):
		return
	_ae_n = 1025
	var hf := FileAccess.open(AE_HEIGHT_PATH, FileAccess.READ)
	if hf != null:
		_ae_heights = hf.get_buffer(_ae_n * _ae_n * 4).to_float32_array()
		hf.close()


static func sample_elevation_m(airport_id: String, wx: float, wz: float) -> float:
	if airport_id == "challenge_strip_v1":
		return sample_coast_elev(wx, wz)
	if airport_id == "intl_hub_v1" and FS_RECT.has_point(Vector2(wx, wz)):
		_ensure_fs_heights()
		if not _fs_heights.is_empty() and _fs_n >= 2:
			var u := (wx - FS_RECT.position.x) / FS_RECT.size.x * float(_fs_n - 1)
			var v := (wz - FS_RECT.position.y) / FS_RECT.size.y * float(_fs_n - 1)
			var ix := mini(_fs_n - 2, maxi(0, int(u)))
			var iz := mini(_fs_n - 2, maxi(0, int(v)))
			var fu := u - float(ix)
			var fv := v - float(iz)
			var h0 := lerpf(_fs_heights[iz * _fs_n + ix], _fs_heights[iz * _fs_n + ix + 1], fu)
			var h1 := lerpf(_fs_heights[(iz + 1) * _fs_n + ix], _fs_heights[(iz + 1) * _fs_n + ix + 1], fu)
			return lerpf(h0, h1, fv)
	if airport_id == "intl_hub_v1" and IH_RECT.has_point(Vector2(wx, wz)):
		_ensure_ih_heights()
		if not _ih_heights.is_empty() and _ih_n >= 2:
			var u := (wx - IH_RECT.position.x) / IH_RECT.size.x * float(_ih_n - 1)
			var v := (wz - IH_RECT.position.y) / IH_RECT.size.y * float(_ih_n - 1)
			var ix := mini(_ih_n - 2, maxi(0, int(u)))
			var iz := mini(_ih_n - 2, maxi(0, int(v)))
			var fu := u - float(ix)
			var fv := v - float(iz)
			var h0 := lerpf(_ih_heights[iz * _ih_n + ix], _ih_heights[iz * _ih_n + ix + 1], fu)
			var h1 := lerpf(_ih_heights[(iz + 1) * _ih_n + ix], _ih_heights[(iz + 1) * _ih_n + ix + 1], fu)
			return lerpf(h0, h1, fv)
	if airport_id == "intl_hub_v1" and VA_RECT.has_point(Vector2(wx, wz)):
		_ensure_va_heights()
		if not _va_heights.is_empty() and _va_n >= 2:
			var u := (wx - VA_RECT.position.x) / VA_RECT.size.x * float(_va_n - 1)
			var v := (wz - VA_RECT.position.y) / VA_RECT.size.y * float(_va_n - 1)
			var ix := mini(_va_n - 2, maxi(0, int(u)))
			var iz := mini(_va_n - 2, maxi(0, int(v)))
			var fu := u - float(ix)
			var fv := v - float(iz)
			var h0 := lerpf(_va_heights[iz * _va_n + ix], _va_heights[iz * _va_n + ix + 1], fu)
			var h1 := lerpf(_va_heights[(iz + 1) * _va_n + ix], _va_heights[(iz + 1) * _va_n + ix + 1], fu)
			return lerpf(h0, h1, fv)
	if airport_id == "intl_hub_v1" and AE_RECT.has_point(Vector2(wx, wz)):
		_ensure_ae_heights()
		if not _ae_heights.is_empty() and _ae_n >= 2:
			var u := (wx - AE_RECT.position.x) / AE_RECT.size.x * float(_ae_n - 1)
			var v := (wz - AE_RECT.position.y) / AE_RECT.size.y * float(_ae_n - 1)
			var ix := mini(_ae_n - 2, maxi(0, int(u)))
			var iz := mini(_ae_n - 2, maxi(0, int(v)))
			var fu := u - float(ix)
			var fv := v - float(iz)
			var h0 := lerpf(_ae_heights[iz * _ae_n + ix], _ae_heights[iz * _ae_n + ix + 1], fu)
			var h1 := lerpf(_ae_heights[(iz + 1) * _ae_n + ix], _ae_heights[(iz + 1) * _ae_n + ix + 1], fu)
			return lerpf(h0, h1, fv)
	return sample_mountain_elev(wx, wz, airport_id == "intl_hub_v1")


static func _build_airport_map(airport_id: String) -> Dictionary:
	var is_coast := airport_id == "challenge_strip_v1"
	var is_hub := airport_id == "intl_hub_v1"
	var bounds := Rect2(-6400.0, -5400.0, 12800.0, 10800.0) if is_coast else (Rect2(-12800.0, -12800.0, 25600.0, 25600.0) if is_hub else Rect2(-6800.0, -6800.0, 13600.0, 13600.0))

	# Bake fast shaded relief + contour texture once per airport (separate topo & contour baked cleanly)
	var topo_tex := _bake_topo_texture(airport_id, bounds, is_coast, is_hub)
	var sat_tex: Texture2D = null
	var sat_rect := Rect2()
	var fs_tex: Texture2D = null
	var fs_airfields: Array = []
	var ih_tex: Texture2D = null
	var ih_airfields: Array = []
	var ih_hazards: Array = []
	var va_tex: Texture2D = null
	var va_airfields: Array = []
	var va_hazards: Array = []
	var ae_tex: Texture2D = null
	var ae_airfields: Array = []
	var ae_hazards: Array = []
	if is_hub and ResourceLoader.exists(SAT_HUB_PATH):
		sat_tex = load(SAT_HUB_PATH) as Texture2D
		sat_rect = SAT_HUB_RECT
	if is_hub and ResourceLoader.exists(FS_ALB_PATH):
		fs_tex = _build_fs_map_texture()
	if is_hub and ResourceLoader.exists(IH_ALB_PATH):
		ih_tex = _build_ih_map_texture()
	if is_hub and ResourceLoader.exists(VA_ALB_PATH):
		va_tex = _build_va_map_texture()
	if is_hub and ResourceLoader.exists(AE_ALB_PATH):
		ae_tex = _build_ae_map_texture()

	var buildings: Array = []
	var river_pts := PackedVector2Array()
	var river_w := PackedFloat32Array()
	var apron_rects: Array[Rect2] = []
	var taxi_rects: Array[Rect2] = []
	var landmarks: Array = []

	if is_coast:
		apron_rects.append(Rect2(-240.0, -175.0, 480.0, 130.0))
		taxi_rects.append(Rect2(-188.0, -45.0, 16.0, 32.0))
		taxi_rects.append(Rect2(172.0, -45.0, 16.0, 32.0))
		landmarks.append({"pos": Vector2(-1020.0, 290.0), "label": "LH", "name": "Lighthouse", "color": Color(1.0, 0.85, 0.35)})
		landmarks.append({"pos": Vector2(-1207.0, -376.0), "label": "HBR", "name": "Fishing Harbor", "color": Color(0.42, 0.86, 1.0)})
		landmarks.append({"pos": Vector2(-65.0, -150.0), "label": "TWR", "name": "Tower", "color": Color(0.95, 0.56, 0.24)})
		landmarks.append({"pos": Vector2(-2400.0, 0.0), "label": "SEA", "name": "Coastal Ocean", "color": Color(0.32, 0.72, 0.96)})
		var cpath := "res://assets/world_colliders/challenge_strip_colliders.json"
		if FileAccess.file_exists(cpath):
			var arr: Variant = JSON.parse_string(FileAccess.get_file_as_string(cpath))
			if arr is Array:
				for row: Variant in arr:
					if row is Dictionary:
						var cat := String(row.get("category", "building")).to_lower()
						if cat in ["cliff_wall", "mountain_ridge"]:
							continue
						var x0 := float(row.get("x_min", 0.0))
						var z0 := float(row.get("z_min", 0.0))
						var x1 := float(row.get("x_max", 0.0))
						var z1 := float(row.get("z_max", 0.0))
						buildings.append({
							"rect": Rect2(x0, z0, x1 - x0, z1 - z0),
							"cat": cat,
							"h": float(row.get("height", 10.0)),
						})
	else:
		# Exact GLB apron / taxiway footprints from sim_core/env_physics.py
		apron_rects.append(Rect2(-390.0, -20.0, 600.0, 100.0))
		var twy_z0 := 106.0 if is_hub else 95.0
		var twy_z1 := 146.0 if is_hub else 132.0
		var half_l := (3000.0 if is_hub else 960.0) * 0.5 + 60.0
		var rwy_z := 240.0 if is_hub else 210.0
		taxi_rects.append(Rect2(-half_l, twy_z0, half_l * 2.0, twy_z1 - twy_z0))
		for cx_f in [-340.0, -185.0, 0.0, 185.0]:
			taxi_rects.append(Rect2(float(cx_f) - 20.0, 80.0, 40.0, twy_z0 - 80.0))
		var turnoffs: Array = [[-1500.0, -1455.0], [-545.0, -495.0], [495.0, 545.0], [1455.0, 1500.0]] if is_hub else [[-480.0, -435.0], [-185.0, -135.0], [135.0, 185.0], [435.0, 480.0]]
		for tr_raw in turnoffs:
			var tr: Array = tr_raw
			taxi_rects.append(Rect2(float(tr[0]), twy_z1, float(tr[1]) - float(tr[0]), (rwy_z - 22.5) - twy_z1))

		landmarks.append({"pos": Vector2(255.0, -35.0), "label": "TWR", "name": "ATC Tower", "color": Color(0.95, 0.56, 0.24)})
		if is_hub:
			landmarks.append({"pos": Vector2(-210.0, -3290.0), "label": "CITY", "name": "Downtown", "color": Color(0.66, 0.80, 1.0)})
			landmarks.append({"pos": Vector2(0.0, -1520.0), "label": "TECH", "name": "Tech Park", "color": Color(0.55, 0.84, 0.78)})
			landmarks.append({"pos": Vector2(-3800.0, 1150.0), "label": "STAD", "name": "Stadium", "color": Color(0.95, 0.74, 0.34)})
			landmarks.append({"pos": Vector2(-2475.0, 750.0), "label": "SOLAR", "name": "Solar Farm", "color": Color(0.45, 0.68, 0.98)})
			landmarks.append({"pos": Vector2(2700.0, 820.0), "label": "IND", "name": "Cargo Park", "color": Color(0.76, 0.76, 0.80)})
			if FileAccess.file_exists(FS_META_PATH):
				var fsm: Variant = JSON.parse_string(FileAccess.get_file_as_string(FS_META_PATH))
				if fsm is Dictionary:
					fs_airfields = fsm.get("airfields", [])
					for lmr in fsm.get("landmarks", []):
						if lmr is Dictionary:
							var p_arr: Array = lmr.get("pos", [0, 0, 0])
							var c_arr: Array = lmr.get("color", [0.9, 0.9, 0.9])
							landmarks.append({
								"pos": Vector2(float(p_arr[0]), float(p_arr[2])),
								"label": String(lmr.get("label", "LM")),
								"name": String(lmr.get("name", "Landmark")),
								"color": Color(float(c_arr[0]), float(c_arr[1]), float(c_arr[2])),
							})
			if FileAccess.file_exists(IH_META_PATH):
				var ihm: Variant = JSON.parse_string(FileAccess.get_file_as_string(IH_META_PATH))
				if ihm is Dictionary:
					ih_airfields = ihm.get("airfields", [])
					ih_hazards = ihm.get("hazards", [])
					for lmr in ihm.get("landmarks", []):
						if lmr is Dictionary:
							var p_arr: Array = lmr.get("pos", [0, 0, 0])
							var c_arr: Array = lmr.get("color", [0.9, 0.9, 0.9])
							landmarks.append({
								"pos": Vector2(float(p_arr[0]), float(p_arr[2])),
								"label": String(lmr.get("label", "LM")),
								"name": String(lmr.get("name", "Landmark")),
								"color": Color(float(c_arr[0]), float(c_arr[1]), float(c_arr[2])),
							})
			if FileAccess.file_exists(VA_META_PATH):
				var vam: Variant = JSON.parse_string(FileAccess.get_file_as_string(VA_META_PATH))
				if vam is Dictionary:
					va_airfields = vam.get("airfields", [])
					va_hazards = vam.get("hazards", [])
			if FileAccess.file_exists(AE_META_PATH):
				var aem: Variant = JSON.parse_string(FileAccess.get_file_as_string(AE_META_PATH))
				if aem is Dictionary:
					ae_airfields = aem.get("airfields", [])
					ae_hazards = aem.get("hazards", [])
			# Load river spline
			var wpath := "res://assets/world_colliders/water_metadata.json"
			if FileAccess.file_exists(wpath):
				var wdata: Variant = JSON.parse_string(FileAccess.get_file_as_string(wpath))
				if wdata is Dictionary:
					var rpts: Variant = wdata.get("river_spline_godot", [])
					if rpts is Array:
						for ri in range(0, rpts.size(), 2):
							var row: Variant = rpts[ri]
							if row is Dictionary:
								river_pts.append(Vector2(float(row.get("x", 0.0)), float(row.get("z", 0.0))))
								river_w.append(float(row.get("width_m", 140.0)))
			for extra_p in ["res://assets/world_colliders/city_north_colliders.json", "res://assets/world_colliders/approaches_colliders.json"]:
				if FileAccess.file_exists(extra_p):
					var edata: Variant = JSON.parse_string(FileAccess.get_file_as_string(extra_p))
					if edata is Array:
						for row: Variant in edata:
							if row is Array and row.size() >= 6:
								var x0 := float(row[1]); var z0 := float(row[2])
								var x1 := float(row[3]); var z1 := float(row[4])
								buildings.append({
									"rect": Rect2(x0, z0, x1 - x0, z1 - z0),
									"cat": "city",
									"h": float(row[5]),
								})
		# Airport GLB boxes (buildings, hangars, tower, terminal)
		var bpath := "res://assets/world_colliders/%s.json" % airport_id
		if FileAccess.file_exists(bpath):
			var bdata: Variant = JSON.parse_string(FileAccess.get_file_as_string(bpath))
			if bdata is Dictionary:
				var pal: Array = bdata.get("palette", [])
				var bs: Array = bdata.get("boxes", [])
				for b_raw in bs:
					if b_raw is Array and b_raw.size() >= 7:
						var pid := int(b_raw[6])
						if pid >= 0 and pid < pal.size():
							var pe: Array = pal[pid]
							var cat := String(pe[0]).to_lower()
							if cat in ["fence", "pole", "light", "sign", "nav", "vehicle"]:
								continue
							var x0 := float(b_raw[0]); var z0 := float(b_raw[2])
							var x1 := float(b_raw[3]); var z1 := float(b_raw[5])
							var h := float(b_raw[4]) - float(b_raw[1])
							if (x1 - x0) >= 6.0 and (z1 - z0) >= 6.0 and h >= 3.0 and (x1 - x0) <= 600.0 and (z1 - z0) <= 600.0:
								buildings.append({
									"rect": Rect2(x0, z0, x1 - x0, z1 - z0),
									"cat": cat,
									"h": h,
								})

	return {
		"airport_id": airport_id,
		"is_coast": is_coast,
		"is_hub": is_hub,
		"bounds": bounds,
		"topo_tex": topo_tex,
		"sat_tex": sat_tex,
		"sat_rect": sat_rect,
		"fs_tex": fs_tex,
		"fs_rect": FS_RECT,
		"fs_airfields": fs_airfields,
		"ih_tex": ih_tex,
		"ih_rect": IH_RECT,
		"ih_airfields": ih_airfields,
		"ih_hazards": ih_hazards,
		"va_tex": va_tex,
		"va_rect": VA_RECT,
		"va_airfields": va_airfields,
		"va_hazards": va_hazards,
		"ae_tex": ae_tex,
		"ae_rect": AE_RECT,
		"ae_airfields": ae_airfields,
		"ae_hazards": ae_hazards,
		"buildings": buildings,
		"river_pts": river_pts,
		"river_w": river_w,
		"apron_rects": apron_rects,
		"taxi_rects": taxi_rects,
		"landmarks": landmarks,
	}


static func _build_fs_map_texture() -> Texture2D:
	var src_tex := load(FS_ALB_PATH) as Texture2D
	if src_tex == null:
		return null
	_ensure_fs_heights()
	if _fs_heights.is_empty() or _fs_n < 2:
		return src_tex
	var img := src_tex.get_image()
	if img == null or img.is_empty():
		return src_tex
	img = img.duplicate() as Image
	img.decompress()
	img.resize(512, 512, Image.INTERPOLATE_BILINEAR)
	for iy in 512:
		var wz := FS_RECT.position.y + FS_RECT.size.y * (float(iy) / 511.0)
		for ix in 512:
			var wx := FS_RECT.position.x + FS_RECT.size.x * (float(ix) / 511.0)
			var h := sample_elevation_m("intl_hub_v1", wx, wz)
			if h <= 2.0:
				var dt := clampf(-h / 260.0, 0.0, 1.0)
				var sea_col := Color(0.09, 0.42, 0.48).lerp(Color(0.025, 0.09, 0.19), smoothstep(0.0, 0.45, dt))
				img.set_pixel(ix, iy, sea_col)
	return ImageTexture.create_from_image(img)


static func _build_ih_map_texture() -> Texture2D:
	var src_tex := load(IH_ALB_PATH) as Texture2D
	if src_tex == null:
		return null
	_ensure_ih_heights()
	if _ih_heights.is_empty() or _ih_n < 2:
		return src_tex
	var img := src_tex.get_image()
	if img == null or img.is_empty():
		return src_tex
	img = img.duplicate() as Image
	img.decompress()
	img.resize(512, 512, Image.INTERPOLATE_BILINEAR)
	for iy in 512:
		var wz := IH_RECT.position.y + IH_RECT.size.y * (float(iy) / 511.0)
		for ix in 512:
			var wx := IH_RECT.position.x + IH_RECT.size.x * (float(ix) / 511.0)
			var h := sample_elevation_m("intl_hub_v1", wx, wz)
			if h <= 2.0:
				var dt := clampf(-h / 230.0, 0.0, 1.0)
				var sea_col := Color(0.09, 0.36, 0.42).lerp(Color(0.025, 0.09, 0.19), smoothstep(0.0, 0.45, dt))
				img.set_pixel(ix, iy, sea_col)
	return ImageTexture.create_from_image(img)


static func _build_va_map_texture() -> Texture2D:
	var src_tex := load(VA_ALB_PATH) as Texture2D
	if src_tex == null:
		return null
	_ensure_va_heights()
	if _va_heights.is_empty() or _va_n < 2:
		return src_tex
	var img := src_tex.get_image()
	if img == null or img.is_empty():
		return src_tex
	img = img.duplicate() as Image
	img.decompress()
	img.resize(512, 512, Image.INTERPOLATE_BILINEAR)
	for iy in 512:
		var wz := VA_RECT.position.y + VA_RECT.size.y * (float(iy) / 511.0)
		for ix in 512:
			var wx := VA_RECT.position.x + VA_RECT.size.x * (float(ix) / 511.0)
			var h := sample_elevation_m("intl_hub_v1", wx, wz)
			if h <= 2.0:
				var dt := clampf(-h / 180.0, 0.0, 1.0)
				var sea_col := Color(0.09, 0.42, 0.44).lerp(Color(0.025, 0.09, 0.19), smoothstep(0.0, 0.45, dt))
				img.set_pixel(ix, iy, sea_col)
	return ImageTexture.create_from_image(img)


static func _build_ae_map_texture() -> Texture2D:
	var src_tex := load(AE_ALB_PATH) as Texture2D
	if src_tex == null:
		return null
	_ensure_ae_heights()
	if _ae_heights.is_empty() or _ae_n < 2:
		return src_tex
	var img := src_tex.get_image()
	if img == null or img.is_empty():
		return src_tex
	img = img.duplicate() as Image
	img.decompress()
	img.resize(512, 512, Image.INTERPOLATE_BILINEAR)
	for iy in 512:
		var wz := AE_RECT.position.y + AE_RECT.size.y * (float(iy) / 511.0)
		for ix in 512:
			var wx := AE_RECT.position.x + AE_RECT.size.x * (float(ix) / 511.0)
			var h := sample_elevation_m("intl_hub_v1", wx, wz)
			if h <= 2.0:
				var dt := clampf(-h / 180.0, 0.0, 1.0)
				var sea_col := Color(0.08, 0.42, 0.45).lerp(Color(0.025, 0.09, 0.19), smoothstep(0.0, 0.45, dt))
				img.set_pixel(ix, iy, sea_col)
	return ImageTexture.create_from_image(img)


static func _bake_topo_texture(airport_id: String, bounds: Rect2, is_coast: bool, is_hub: bool) -> ImageTexture:
	var img := Image.create(TEX_SIZE, TEX_SIZE, false, Image.FORMAT_RGBA8)
	var heights := PackedFloat32Array()
	heights.resize(TEX_SIZE * TEX_SIZE)
	var inv_sz := 1.0 / float(TEX_SIZE - 1)

	for iy in TEX_SIZE:
		var wz := bounds.position.y + bounds.size.y * (float(iy) * inv_sz)
		for ix in TEX_SIZE:
			var wx := bounds.position.x + bounds.size.x * (float(ix) * inv_sz)
			heights[iy * TEX_SIZE + ix] = sample_elevation_m(airport_id, wx, wz)

	for iy in TEX_SIZE:
		var wz := bounds.position.y + bounds.size.y * (float(iy) * inv_sz)
		var ym := maxi(0, iy - 1)
		var yp := mini(TEX_SIZE - 1, iy + 1)
		for ix in TEX_SIZE:
			var wx := bounds.position.x + bounds.size.x * (float(ix) * inv_sz)
			var xm := maxi(0, ix - 1)
			var xp := mini(TEX_SIZE - 1, ix + 1)
			var h := heights[iy * TEX_SIZE + ix]
			var gx := heights[iy * TEX_SIZE + xp] - heights[iy * TEX_SIZE + xm]
			var gy := heights[yp * TEX_SIZE + ix] - heights[ym * TEX_SIZE + ix]
			var cell_m := bounds.size.x * inv_sz
			var shade := clampf(0.92 + (-gx - gy) / maxf(cell_m * 0.85, 8.0), 0.62, 1.32)

			var col := Color(0.08, 0.12, 0.11, 1.0)
			if is_coast:
				if h < -47.0:
					# Deep coastal ocean with subtle depth bands
					var depth_t := clampf((h + 56.0) / 9.0, 0.0, 1.0)
					col = Color(0.035, 0.095, 0.175).lerp(Color(0.055, 0.175, 0.285), depth_t)
				elif h < -44.2:
					# Surf/foam shoreline rim
					col = Color(0.24, 0.56, 0.72)
				elif h < 8.0:
					# Elevated coastal plateau (dark muted sage-olive)
					col = Color(0.11, 0.17, 0.14).lerp(Color(0.15, 0.22, 0.16), clampf((h + 44.0) / 52.0, 0.0, 1.0)) * shade
				elif h < 140.0:
					col = Color(0.14, 0.21, 0.15).lerp(Color(0.20, 0.25, 0.19), (h - 8.0) / 132.0) * shade
				else:
					col = Color(0.20, 0.25, 0.19).lerp(Color(0.32, 0.34, 0.33), clampf((h - 140.0) / 140.0, 0.0, 1.0)) * shade
				# Smooth anti-aliased topographic contour lines every 40 m on land
				if h > 10.0:
					var c_dist := absf(fmod(h + 20.0, 40.0) - 20.0)
					var c_a := _smoothstep(18.0, 19.8, c_dist)
					if c_a > 0.01:
						col = col.lerp(Color(0.46, 0.65, 0.58), 0.36 * c_a)
				# Smooth anti-aliased coastline highlight (uses gradient distance instead of jagged binary threshold)
				var h_min_n := minf(minf(heights[iy * TEX_SIZE + xm], heights[iy * TEX_SIZE + xp]), minf(heights[ym * TEX_SIZE + ix], heights[yp * TEX_SIZE + ix]))
				if h >= -47.0 and h_min_n < -46.2:
					var coast_a := clampf((h + 47.0) / 1.5, 0.35, 1.0)
					col = col.lerp(Color(0.46, 0.84, 0.96), coast_a * 0.85)
			else:
				var max_h := 680.0 if is_hub else 440.0
				if h <= 2.5:
					# Lowlands / valley floor with subtle survey tint
					var n_t := _vnoise(wx * 0.0012, wz * 0.0012)
					col = Color(0.085, 0.125, 0.115).lerp(Color(0.115, 0.160, 0.135), n_t)
				else:
					var t := clampf(h / max_h, 0.0, 1.0)
					col = Color(0.12, 0.18, 0.14).lerp(Color(0.28, 0.30, 0.28), t * 0.85) * shade
					if h > max_h * 0.55:
						col = col.lerp(Color(0.40, 0.44, 0.46), clampf((h / max_h - 0.55) / 0.40, 0.0, 0.65))
					var c_int := 75.0 if is_hub else 55.0
					var c_dist := absf(fmod(h + c_int * 0.5, c_int) - c_int * 0.5)
					var c_a := _smoothstep(c_int * 0.44, c_int * 0.495, c_dist)
					if c_a > 0.01:
						col = col.lerp(Color(0.52, 0.66, 0.72), 0.32 * c_a)
			img.set_pixel(ix, iy, col)

	return ImageTexture.create_from_image(img)


static func nice_range_nm(span_m: float) -> float:
	var nm := span_m / 1852.0
	for cand in [0.25, 0.5, 1.0, 2.0, 3.0, 5.0, 10.0, 15.0, 20.0, 30.0]:
		if float(cand) >= nm * 0.24:
			return float(cand)
	return 30.0


static func draw_tactical_map(
	ci: CanvasItem,
	rect: Rect2,
	data: Dictionary,
	cam_center_xz: Vector2,
	span_x_m: float,
	opts: Dictionary
) -> void:
	var font := ThemeDB.fallback_font
	var aid := str(data.get("airport_id", "modern_airport_v2"))
	var cache := get_airport_map(aid)
	var is_coast := bool(cache.get("is_coast", false))
	var track_up := bool(opts.get("track_up", false))
	var show_sat := bool(opts.get("show_sat", true))
	var show_bldg := bool(opts.get("show_buildings", true))
	var show_ils := bool(opts.get("show_ils", true))
	var show_trail := bool(opts.get("show_trail", true))
	var show_landmarks := bool(opts.get("show_landmarks", true))
	var is_full := bool(opts.get("is_full", false))

	var px_per_m := rect.size.x / maxf(span_x_m, 100.0)
	var center_px := rect.get_center()
	var ac_x := float(data.get("x", 0.0))
	var ac_z := float(data.get("z", 0.0))
	var hdg_deg := fposmod(float(data.get("hdg_deg", 90.0)), 360.0)
	var hdg_rad := deg_to_rad(hdg_deg)
	var map_rot_rad := (-hdg_rad) if track_up else 0.0
	var cos_r := cos(map_rot_rad)
	var sin_r := sin(map_rot_rad)

	var w2p := func(wx: float, wz: float) -> Vector2:
		var dx := (wx - cam_center_xz.x) * px_per_m
		var dz := (wz - cam_center_xz.y) * px_per_m
		if track_up:
			return Vector2(
				center_px.x + (dx * cos_r - dz * sin_r),
				center_px.y + (dx * sin_r + dz * cos_r)
			)
		return Vector2(center_px.x + dx, center_px.y + dz)

	var is_hub := bool(cache.get("is_hub", false))
	# Background base (matching deep ocean blue for coastal & combined 4-map world)
	var bg_col := Color(0.020, 0.077, 0.168, 1.0) if (is_coast or is_hub) else Color(0.065, 0.095, 0.105, 1.0)
	ci.draw_rect(rect, bg_col, true)

	# Apply rotation transform for raster textures cleanly via CanvasItem draw_set_transform
	ci.draw_set_transform(center_px, map_rot_rad, Vector2.ONE)

	var topo_tex: Texture2D = cache.get("topo_tex", null)
	if topo_tex != null:
		var tb: Rect2 = cache["bounds"]
		var dest := Rect2(
			(tb.position.x - cam_center_xz.x) * px_per_m,
			(tb.position.y - cam_center_xz.y) * px_per_m,
			tb.size.x * px_per_m,
			tb.size.y * px_per_m
		)
		ci.draw_texture_rect(topo_tex, dest, false)

	var fs_tex: Texture2D = cache.get("fs_tex", null)
	if fs_tex != null:
		var fb: Rect2 = cache["fs_rect"]
		var fdest := Rect2(
			(fb.position.x - cam_center_xz.x) * px_per_m,
			(fb.position.y - cam_center_xz.y) * px_per_m,
			fb.size.x * px_per_m,
			fb.size.y * px_per_m
		)
		ci.draw_texture_rect(fs_tex, fdest, false, Color(0.80, 0.86, 0.89, 0.96 if is_full else 0.88))

	var ih_tex: Texture2D = cache.get("ih_tex", null)
	if ih_tex != null:
		var ib: Rect2 = cache["ih_rect"]
		var idest := Rect2(
			(ib.position.x - cam_center_xz.x) * px_per_m,
			(ib.position.y - cam_center_xz.y) * px_per_m,
			ib.size.x * px_per_m,
			ib.size.y * px_per_m
		)
		ci.draw_texture_rect(ih_tex, idest, false, Color(0.80, 0.86, 0.89, 0.96 if is_full else 0.88))

	var va_tex: Texture2D = cache.get("va_tex", null)
	if va_tex != null:
		var vb: Rect2 = cache["va_rect"]
		var vdest := Rect2(
			(vb.position.x - cam_center_xz.x) * px_per_m,
			(vb.position.y - cam_center_xz.y) * px_per_m,
			vb.size.x * px_per_m,
			vb.size.y * px_per_m
		)
		ci.draw_texture_rect(va_tex, vdest, false, Color(0.80, 0.86, 0.89, 0.96 if is_full else 0.88))

	var ae_tex: Texture2D = cache.get("ae_tex", null)
	if ae_tex != null:
		var ab: Rect2 = cache["ae_rect"]
		var adest := Rect2(
			(ab.position.x - cam_center_xz.x) * px_per_m,
			(ab.position.y - cam_center_xz.y) * px_per_m,
			ab.size.x * px_per_m,
			ab.size.y * px_per_m
		)
		ci.draw_texture_rect(ae_tex, adest, false, Color(0.80, 0.86, 0.89, 0.96 if is_full else 0.88))

	var sat_tex: Texture2D = cache.get("sat_tex", null)
	if show_sat and sat_tex != null:
		var sb: Rect2 = cache["sat_rect"]
		var sdest := Rect2(
			(sb.position.x - cam_center_xz.x) * px_per_m,
			(sb.position.y - cam_center_xz.y) * px_per_m,
			sb.size.x * px_per_m,
			sb.size.y * px_per_m
		)
		# Darkened cool aviation tint so bright HUD symbols always pop with >4.5:1 contrast
		ci.draw_texture_rect(sat_tex, sdest, false, Color(0.62, 0.70, 0.76, 0.88 if is_full else 0.78))

	ci.draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)

	# Subtle tactical lat/lon / km grid (world-aligned or centered rings)
	var ring_nm := nice_range_nm(span_x_m)
	var ring_m := ring_nm * 1852.0
	var grid_col := Color(0.42, 0.66, 0.82, 0.14 if is_full else 0.11)
	if is_full:
		var half_w_m := (rect.size.x * 0.5) / px_per_m
		var half_h_m := (rect.size.y * 0.5) / px_per_m
		var rad_m := sqrt(half_w_m * half_w_m + half_h_m * half_h_m)
		var g_step := 1000.0 if span_x_m < 9000.0 else (2000.0 if span_x_m < 28000.0 else 10000.0)
		var gx0 := floorf((cam_center_xz.x - rad_m) / g_step) * g_step
		var gx1 := ceilf((cam_center_xz.x + rad_m) / g_step) * g_step
		var gz0 := floorf((cam_center_xz.y - rad_m) / g_step) * g_step
		var gz1 := ceilf((cam_center_xz.y + rad_m) / g_step) * g_step
		var gx := gx0
		while gx <= gx1:
			var a: Vector2 = w2p.call(gx, gz0)
			var b: Vector2 = w2p.call(gx, gz1)
			ci.draw_line(a, b, grid_col, 1.0)
			gx += g_step
		var gz := gz0
		while gz <= gz1:
			var a2: Vector2 = w2p.call(gx0, gz)
			var b2: Vector2 = w2p.call(gx1, gz)
			ci.draw_line(a2, b2, grid_col, 1.0)
			gz += g_step

	# Smooth continuous river ribbon polygon (zero miter wedges at curves!)
	var river_pts: PackedVector2Array = cache.get("river_pts", PackedVector2Array())
	var river_w: PackedFloat32Array = cache.get("river_w", PackedFloat32Array())
	if river_pts.size() >= 2:
		var bank_l := PackedVector2Array()
		var bank_r := PackedVector2Array()
		var water_l := PackedVector2Array()
		var water_r := PackedVector2Array()
		var n_rv := river_pts.size()
		for ri in n_rv:
			var p_cur: Vector2 = w2p.call(river_pts[ri].x, river_pts[ri].y)
			var p_prev: Vector2 = w2p.call(river_pts[maxi(0, ri - 1)].x, river_pts[maxi(0, ri - 1)].y)
			var p_next: Vector2 = w2p.call(river_pts[mini(n_rv - 1, ri + 1)].x, river_pts[mini(n_rv - 1, ri + 1)].y)
			var tang := (p_next - p_prev)
			tang = tang.normalized() if tang.length_squared() > 1e-4 else Vector2.RIGHT
			var nrm := Vector2(-tang.y, tang.x)
			var hw_px := maxf(1.8, river_w[ri] * 0.5 * px_per_m)
			bank_l.append(p_cur + nrm * (hw_px + 1.4))
			bank_r.append(p_cur - nrm * (hw_px + 1.4))
			water_l.append(p_cur + nrm * hw_px)
			water_r.append(p_cur - nrm * hw_px)
		var bank_poly := PackedVector2Array()
		var water_poly := PackedVector2Array()
		for ri in n_rv:
			bank_poly.append(bank_l[ri])
			water_poly.append(water_l[ri])
		for ri in range(n_rv - 1, -1, -1):
			bank_poly.append(bank_r[ri])
			water_poly.append(water_r[ri])
		ci.draw_colored_polygon(bank_poly, Color(0.08, 0.24, 0.38, 0.72))
		ci.draw_colored_polygon(water_poly, Color(0.16, 0.50, 0.76, 0.90))

	# Apron & Taxiways
	var draw_world_rect := func(wr: Rect2, fill: Color, stroke: Color = Color(0, 0, 0, 0)) -> void:
		if wr.size.x * px_per_m < 1.5 and wr.size.y * px_per_m < 1.5:
			return
		var p0: Vector2 = w2p.call(wr.position.x, wr.position.y)
		var p1: Vector2 = w2p.call(wr.end.x, wr.position.y)
		var p2: Vector2 = w2p.call(wr.end.x, wr.end.y)
		var p3: Vector2 = w2p.call(wr.position.x, wr.end.y)
		ci.draw_colored_polygon(PackedVector2Array([p0, p1, p2, p3]), fill)
		if stroke.a > 0.01:
			ci.draw_polyline(PackedVector2Array([p0, p1, p2, p3, p0]), stroke, 1.0, true)

	var apron_rects: Array = cache.get("apron_rects", [])
	for ar_raw in apron_rects:
		var ar: Rect2 = ar_raw
		draw_world_rect.call(ar, Color(0.32, 0.36, 0.42, 0.90), Color(0.54, 0.62, 0.70, 0.55))

	var taxi_rects: Array = cache.get("taxi_rects", [])
	for tr_raw in taxi_rects:
		var tr: Rect2 = tr_raw
		draw_world_rect.call(tr, Color(0.28, 0.32, 0.38, 0.92))

	# Buildings / hangars / towers / city footprint
	if show_bldg:
		var bldgs: Array = cache.get("buildings", [])
		for b_raw in bldgs:
			var b: Dictionary = b_raw
			var br: Rect2 = b["rect"]
			if br.size.x * px_per_m < 1.5 and br.size.y * px_per_m < 1.5:
				continue
			var cat := String(b["cat"])
			var bh := float(b["h"])
			var bcol := Color(0.56, 0.63, 0.72, 0.80)
			if cat == "tower" or cat == "lighthouse":
				bcol = Color(0.98, 0.66, 0.24, 0.95)
			elif cat == "hangar":
				bcol = Color(0.42, 0.56, 0.72, 0.88)
			elif cat == "sea_stack":
				bcol = Color(0.42, 0.46, 0.48, 0.92)
			elif cat == "harbor":
				bcol = Color(0.56, 0.46, 0.34, 0.92)
			elif cat == "city":
				var ht := clampf(bh / 160.0, 0.0, 1.0)
				bcol = Color(0.36, 0.44, 0.54, 0.78).lerp(Color(0.68, 0.78, 0.90, 0.90), ht)
			draw_world_rect.call(br, bcol, Color(0.08, 0.12, 0.18, 0.45) if is_full else Color(0, 0, 0, 0))

	# Runway strip + threshold numerals + ILS localizer feather
	var rwy_cx := float(data.get("rwy_cx", 0.0))
	var rwy_len := float(data.get("rwy_len_m", 960.0))
	var rwy_w := float(data.get("rwy_width_m", 45.0))
	var rwy_hdg := float(data.get("rwy_hdg_deg", 90.0))
	var rwy_hdg_rad := deg_to_rad(rwy_hdg)
	var rwy_z := float(data.get("rwy_z", 210.0))
	var tdz_x := float(data.get("tdz_x", -380.0))

	var rwy_dir_w := Vector2(sin(rwy_hdg_rad), -cos(rwy_hdg_rad))
	var rwy_perp_w := Vector2(-rwy_dir_w.y, rwy_dir_w.x)
	var rwy_c_w := Vector2(rwy_cx, rwy_z)
	var thr_lo_w := rwy_c_w - rwy_dir_w * (rwy_len * 0.5)
	var thr_hi_w := rwy_c_w + rwy_dir_w * (rwy_len * 0.5)

	if show_ils:
		var ils_len_m := 6500.0 if is_full else 4200.0
		var cone_half_ang := deg_to_rad(2.8)
		var dir_in_lo := -rwy_dir_w
		var dir_in_hi := rwy_dir_w
		var cone_a: Vector2 = w2p.call(thr_lo_w.x, thr_lo_w.y)
		var cone_b: Vector2 = w2p.call(
			thr_lo_w.x + (dir_in_lo.x * cos(cone_half_ang) - dir_in_lo.y * sin(cone_half_ang)) * ils_len_m,
			thr_lo_w.y + (dir_in_lo.x * sin(cone_half_ang) + dir_in_lo.y * cos(cone_half_ang)) * ils_len_m
		)
		var cone_c: Vector2 = w2p.call(
			thr_lo_w.x + (dir_in_lo.x * cos(-cone_half_ang) - dir_in_lo.y * sin(-cone_half_ang)) * ils_len_m,
			thr_lo_w.y + (dir_in_lo.x * sin(-cone_half_ang) + dir_in_lo.y * cos(-cone_half_ang)) * ils_len_m
		)
		ci.draw_colored_polygon(PackedVector2Array([cone_a, cone_b, cone_c]), Color(0.96, 0.35, 0.88, 0.14))
		var ext_lo: Vector2 = w2p.call(thr_lo_w.x + dir_in_lo.x * ils_len_m, thr_lo_w.y + dir_in_lo.y * ils_len_m)
		var ext_hi: Vector2 = w2p.call(thr_hi_w.x + dir_in_hi.x * (ils_len_m * 0.65), thr_hi_w.y + dir_in_hi.y * (ils_len_m * 0.65))
		var px_hi: Vector2 = w2p.call(thr_hi_w.x, thr_hi_w.y)
		ci.draw_dashed_line(ext_lo, cone_a, Color(0.96, 0.38, 0.88, 0.80), 1.5, 6.0)
		ci.draw_dashed_line(px_hi, ext_hi, Color(0.38, 0.78, 0.98, 0.50), 1.2, 6.0)
		# Approach DME tick marks on Runway 09 extended centerline
		if is_full and span_x_m < 35000.0:
			for nm_mark in [1.0, 2.0, 3.0]:
				var dm := float(nm_mark) * 1852.0
				var mp := thr_lo_w + dir_in_lo * dm
				var mp_p: Vector2 = w2p.call(mp.x, mp.y)
				var perp_p: Vector2 = (Vector2(w2p.call(mp.x + rwy_perp_w.x * 100.0, mp.y + rwy_perp_w.y * 100.0)) - mp_p).normalized() * 6.0
				ci.draw_line(mp_p - perp_p, mp_p + perp_p, Color(0.96, 0.45, 0.90, 0.75), 1.4)
				ci.draw_string(font, mp_p + Vector2(-10, -8), "%dnm" % int(nm_mark), HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.98, 0.62, 0.94))

	# Runway polygon with crisp dark edge halo + centerline + TDZ
	var hw_m := maxf(rwy_w * 0.5, 16.0 if px_per_m < 0.04 else rwy_w * 0.5)
	var rp0: Vector2 = w2p.call(thr_lo_w.x - rwy_perp_w.x * hw_m, thr_lo_w.y - rwy_perp_w.y * hw_m)
	var rp1: Vector2 = w2p.call(thr_hi_w.x - rwy_perp_w.x * hw_m, thr_hi_w.y - rwy_perp_w.y * hw_m)
	var rp2: Vector2 = w2p.call(thr_hi_w.x + rwy_perp_w.x * hw_m, thr_hi_w.y + rwy_perp_w.y * hw_m)
	var rp3: Vector2 = w2p.call(thr_lo_w.x + rwy_perp_w.x * hw_m, thr_lo_w.y + rwy_perp_w.y * hw_m)
	# Ensure minimum pixel thickness when zoomed out
	var min_hw_px := 2.6 if is_full else 2.2
	var rdir_p := (rp1 - rp0).normalized()
	var rperp_p := Vector2(-rdir_p.y, rdir_p.x)
	if rp0.distance_to(rp3) < min_hw_px * 2.0:
		var rmid_l := (rp0 + rp3) * 0.5
		var rmid_r := (rp1 + rp2) * 0.5
		rp0 = rmid_l - rperp_p * min_hw_px
		rp3 = rmid_l + rperp_p * min_hw_px
		rp1 = rmid_r - rperp_p * min_hw_px
		rp2 = rmid_r + rperp_p * min_hw_px
	ci.draw_colored_polygon(PackedVector2Array([rp0, rp1, rp2, rp3]), Color(0.90, 0.94, 0.98, 0.98))
	ci.draw_polyline(PackedVector2Array([rp0, rp1, rp2, rp3, rp0]), Color(0.05, 0.08, 0.12, 0.95), 1.1, true)
	ci.draw_dashed_line((rp0 + rp3) * 0.5, (rp1 + rp2) * 0.5, Color(0.18, 0.24, 0.30, 0.85), 1.0, 4.0)

	# TDZ active green bar
	var tdz_p: Vector2 = w2p.call(tdz_x, rwy_z)
	ci.draw_line(tdz_p - rperp_p * 6.5, tdz_p + rperp_p * 6.5, Color(0.22, 0.95, 0.56, 1.0), 2.2)

	var rwy_num_lo := ((roundi(rwy_hdg / 10.0) - 1) % 36 + 36) % 36 + 1
	var rwy_num_hi := (rwy_num_lo + 17) % 36 + 1
	var lbl_lo: Vector2 = (rp0 + rp3) * 0.5 - rdir_p * 18.0 + Vector2(-7, 4)
	var lbl_hi: Vector2 = (rp1 + rp2) * 0.5 + rdir_p * 8.0 + Vector2(-6, 4)
	var fs_rwy := 10 if is_full else 9
	if rect.grow(-10.0).has_point(lbl_lo):
		_draw_halo_text(ci, font, lbl_lo, "%02d" % rwy_num_lo, fs_rwy, Color(0.95, 0.98, 1.0))
	if rect.grow(-10.0).has_point(lbl_hi):
		_draw_halo_text(ci, font, lbl_hi, "%02d" % rwy_num_hi, fs_rwy, Color(0.95, 0.98, 1.0))

	var fs_afs: Array = cache.get("fs_airfields", [])
	for afr in fs_afs:
		if afr is Dictionary:
			var ax := float(afr.get("x", 0.0))
			var az := float(afr.get("z", 0.0))
			var al := float(afr.get("len_m", 1200.0))
			var a0: Vector2 = w2p.call(ax, az - al * 0.5)
			var a1: Vector2 = w2p.call(ax, az + al * 0.5)
			if rect.grow(24.0).has_point((a0 + a1) * 0.5):
				ci.draw_line(a0, a1, Color(0.95, 0.98, 1.0, 0.96), maxf(2.6, 60.0 * px_per_m))
				_draw_halo_text(ci, font, a0 + Vector2(6.0, 4.0), String(afr.get("name", "")), 10 if is_full else 8, Color(0.66, 0.96, 1.0))

	var ih_hzs: Array = cache.get("ih_hazards", [])
	if is_full and span_x_m >= 30000.0:
		for hzr in ih_hzs:
			if hzr is Dictionary:
				var hp: Vector2 = w2p.call(float(hzr.get("x", 0.0)), float(hzr.get("z", 0.0)))
				var hr_px := float(hzr.get("radius_m", 8000.0)) * px_per_m
				if rect.grow(hr_px).has_point(hp) and hr_px >= 8.0:
					ci.draw_arc(hp, hr_px, 0.0, TAU, 36, Color(1.0, 0.52, 0.24, 0.28), 1.3, true)

	var ih_afs: Array = cache.get("ih_airfields", [])
	for air in ih_afs:
		if air is Dictionary:
			var ax := float(air.get("x", 0.0))
			var az := float(air.get("z", 0.0))
			var al := maxf(float(air.get("len_m", 1000.0)), 600.0)
			var hdg := deg_to_rad(float(air.get("hdg_deg", 0.0)))
			var dir_v := Vector2(sin(hdg), -cos(hdg)) * (al * 0.5)
			var a0: Vector2 = w2p.call(ax - dir_v.x, az - dir_v.y)
			var a1: Vector2 = w2p.call(ax + dir_v.x, az + dir_v.y)
			if rect.grow(24.0).has_point((a0 + a1) * 0.5):
				var is_cvn := String(air.get("surface", "")) == "CARRIER"
				var acol := Color(1.0, 0.82, 0.32, 0.98) if is_cvn else Color(0.95, 0.98, 1.0, 0.96)
				ci.draw_line(a0, a1, acol, maxf(2.6, 55.0 * px_per_m))
				_draw_halo_text(ci, font, a0 + Vector2(6.0, 4.0), String(air.get("name", "")), 9 if is_full else 8, Color(1.0, 0.84, 0.56))

	var va_afs: Array = cache.get("va_airfields", [])
	for vaf in va_afs:
		if vaf is Dictionary:
			var ax := float(vaf.get("x", 0.0))
			var az := float(vaf.get("z", 0.0))
			var al := maxf(float(vaf.get("len_m", 1000.0)), 600.0)
			var hdg := deg_to_rad(float(vaf.get("hdg_deg", 0.0)))
			var dir_v := Vector2(sin(hdg), -cos(hdg)) * (al * 0.5)
			var a0: Vector2 = w2p.call(ax - dir_v.x, az - dir_v.y)
			var a1: Vector2 = w2p.call(ax + dir_v.x, az + dir_v.y)
			if rect.grow(24.0).has_point((a0 + a1) * 0.5):
				var is_w := String(vaf.get("surface", "")) == "WATER"
				var acol := Color(0.32, 0.92, 0.98, 0.98) if is_w else Color(0.95, 0.98, 1.0, 0.96)
				ci.draw_line(a0, a1, acol, maxf(2.6, 55.0 * px_per_m))
				_draw_halo_text(ci, font, a0 + Vector2(6.0, 4.0), String(vaf.get("name", "")), 9 if is_full else 8, Color(0.72, 0.98, 0.78))

	var ae_afs: Array = cache.get("ae_airfields", [])
	for aaf in ae_afs:
		if aaf is Dictionary:
			var ax := float(aaf.get("x", 0.0))
			var az := float(aaf.get("z", 0.0))
			var al := maxf(float(aaf.get("len_m", 900.0)), 600.0)
			var hdg := deg_to_rad(float(aaf.get("hdg_deg", 0.0)))
			var dir_v := Vector2(sin(hdg), -cos(hdg)) * (al * 0.5)
			var a0: Vector2 = w2p.call(ax - dir_v.x, az - dir_v.y)
			var a1: Vector2 = w2p.call(ax + dir_v.x, az + dir_v.y)
			if rect.grow(24.0).has_point((a0 + a1) * 0.5):
				var gr := float(aaf.get("grade_pct", 0.0))
				var is_ice := String(aaf.get("surface", "")) == "ICE"
				var is_bh := bool(aaf.get("black_hole", false))
				var acol := Color(1.0, 0.44, 0.34, 0.98) if gr >= 6.0 else (Color(0.45, 0.92, 1.0, 0.98) if is_ice else (Color(0.74, 0.52, 1.0, 0.98) if is_bh else Color(0.95, 0.98, 1.0, 0.96)))
				ci.draw_line(a0, a1, acol, maxf(2.6, 55.0 * px_per_m))
				_draw_halo_text(ci, font, a0 + Vector2(6.0, 4.0), String(aaf.get("name", "")), 9 if is_full else 8, acol)

	# Landmarks (with dark halo pill for crisp readability over ortho/cliff lines)
	if show_landmarks:
		var lms: Array = cache.get("landmarks", [])
		for lm_raw in lms:
			var lm: Dictionary = lm_raw
			var lpos: Vector2 = lm["pos"]
			# Keep zoomed-out combined world map clean (skip dense Hub sub-labels)
			if is_full and span_x_m >= 35000.0 and lpos.x > -12800.0 and lpos.x < 12800.0 and String(lm["label"]) != "TWR":
				continue
			var lp: Vector2 = w2p.call(lpos.x, lpos.y)
			if not rect.grow(-14.0).has_point(lp):
				continue
			var lcol: Color = lm["color"]
			ci.draw_circle(lp, 3.2 if is_full else 2.2, lcol)
			var loff := Vector2(6.0, -5.0) if str(lm["label"]) == "TWR" else Vector2(6.0, 4.0)
			var ltxt := "INTL HUB" if (is_full and span_x_m >= 35000.0 and String(lm["label"]) == "TWR") else str(lm["name"] if is_full else lm["label"])
			_draw_halo_text(ci, font, lp + loff, ltxt, 10 if is_full else 8, lcol)

	# Flight path breadcrumb trail
	if show_trail and data.has("trail"):
		var trail_raw: Variant = data.get("trail", PackedVector3Array())
		if trail_raw is PackedVector3Array and (trail_raw as PackedVector3Array).size() >= 2:
			var trail := trail_raw as PackedVector3Array
			var n_t := trail.size()
			for i in range(n_t - 1):
				var t0 := trail[i]
				var t1 := trail[i + 1]
				var p0: Vector2 = w2p.call(t0.x, t0.y)
				var p1: Vector2 = w2p.call(t1.x, t1.y)
				var frac := float(i + 1) / float(n_t)
				var alt_t := clampf(t1.z / 3000.0, 0.0, 1.0)
				var tcol := Color(0.24, 0.88, 1.0).lerp(Color(1.0, 0.66, 0.20), alt_t)
				tcol.a = 0.22 + 0.68 * frac
				ci.draw_line(p0, p1, tcol, 2.2 if is_full else 1.7, true)

	# Aircraft range rings & compass rose ticks
	var ac_p: Vector2 = w2p.call(ac_x, ac_z)
	if not is_full:
		var ring_r_px := ring_m * px_per_m
		if ring_r_px >= 18.0 and ring_r_px <= rect.size.x * 0.9:
			ci.draw_arc(ac_p, ring_r_px, 0.0, TAU, 48, Color(0.45, 0.72, 0.92, 0.30), 1.0, true)
			_draw_halo_text(ci, font, ac_p + Vector2(ring_r_px * 0.72 + 2.0, -ring_r_px * 0.68), "%.1f" % ring_nm if ring_nm < 1.0 else "%d" % roundi(ring_nm), 8, Color(0.76, 0.90, 1.0, 0.95))
		# Compass card N/E/S/W pinned around inner minimap perimeter
		var rose_r := minf(rect.size.x, rect.size.y) * 0.41
		for card in [["N", 0.0], ["E", 90.0], ["S", 180.0], ["W", 270.0]]:
			var ca := deg_to_rad(float(card[1])) + map_rot_rad
			var cp := center_px + Vector2(sin(ca), -cos(ca)) * rose_r
			var c_lbl := String(card[0])
			var c_col := Color(1.0, 0.46, 0.38, 1.0) if c_lbl == "N" else Color(0.80, 0.90, 1.0, 0.80)
			_draw_halo_text(ci, font, cp + Vector2(-4, 4), c_lbl, 9, c_col)

	# Custom Waypoint pin + bearing line from aircraft
	var wp_valid := bool(data.get("waypoint_active", false))
	if wp_valid:
		var wp_xz: Vector2 = data.get("waypoint_xz", Vector2.ZERO)
		var wp_p: Vector2 = w2p.call(wp_xz.x, wp_xz.y)
		ci.draw_dashed_line(ac_p, wp_p, Color(0.26, 0.94, 0.98, 0.72), 1.4, 5.0)
		var inner_wp := rect.grow(-14.0)
		if inner_wp.has_point(wp_p):
			ci.draw_arc(wp_p, 6.0 if is_full else 4.5, 0.0, TAU, 16, Color(0.18, 0.92, 1.0, 0.98), 1.8, true)
			ci.draw_circle(wp_p, 2.2, Color(1.0, 1.0, 1.0, 1.0))
			if is_full:
				var w_dist_nm := ac_p.distance_to(wp_p) / maxf(px_per_m, 1e-6) / 1852.0
				_draw_pill_label(ci, font, wp_p + Vector2(-24.0, -14.0), "WP %.2f nm" % w_dist_nm, 10, Color(0.32, 0.96, 1.0))
		else:
			_draw_edge_marker(ci, inner_wp, wp_p, Color(0.18, 0.92, 1.0, 0.95), "WP", font)

	# Off-screen Runway edge-bearing chevron (fixes stuck-in-corner UX!)
	var rwy_check_p: Vector2 = w2p.call(tdz_x, rwy_z)
	var inner_r := rect.grow(-15.0)
	if not inner_r.has_point(rwy_check_p):
		_draw_edge_marker(ci, inner_r, rwy_check_p, Color(0.96, 0.42, 0.90, 0.95), "RWY", font)

	# Aircraft heading vector + crisp silhouette icon
	var fwd_ang := hdg_rad + map_rot_rad
	var fwd := Vector2(sin(fwd_ang), -cos(fwd_ang))
	var rgt := Vector2(-fwd.y, fwd.x)
	var draw_ap := Vector2(
		clampf(ac_p.x, rect.position.x + 12.0, rect.end.x - 12.0),
		clampf(ac_p.y, rect.position.y + 22.0, rect.end.y - 20.0)
	)
	ci.draw_dashed_line(draw_ap, draw_ap + fwd * (68.0 if is_full else 42.0), Color(1.0, 0.72, 0.24, 0.78), 1.4, 5.0)
	var s_ico := 1.25 if is_full else 1.0
	var amber := Color(1.0, 0.58, 0.16, 1.0)
	var ac_id := str(data.get("aircraft_id", "da40"))
	var poly := PackedVector2Array()
	if ac_id == "f16":
		poly = PackedVector2Array([
			draw_ap + fwd * (11.0 * s_ico),
			draw_ap + fwd * (2.0 * s_ico) + rgt * (2.2 * s_ico),
			draw_ap - fwd * (4.0 * s_ico) + rgt * (8.5 * s_ico),
			draw_ap - fwd * (6.0 * s_ico) + rgt * (8.0 * s_ico),
			draw_ap - fwd * (5.2 * s_ico) + rgt * (2.8 * s_ico),
			draw_ap - fwd * (8.8 * s_ico) + rgt * (4.4 * s_ico),
			draw_ap - fwd * (10.0 * s_ico) + rgt * (1.5 * s_ico),
			draw_ap - fwd * (10.0 * s_ico) - rgt * (1.5 * s_ico),
			draw_ap - fwd * (8.8 * s_ico) - rgt * (4.4 * s_ico),
			draw_ap - fwd * (5.2 * s_ico) - rgt * (2.8 * s_ico),
			draw_ap - fwd * (6.0 * s_ico) - rgt * (8.0 * s_ico),
			draw_ap - fwd * (4.0 * s_ico) - rgt * (8.5 * s_ico),
			draw_ap + fwd * (2.0 * s_ico) - rgt * (2.2 * s_ico),
		])
	elif ac_id == "a320" or ac_id == "a320neo":
		poly = PackedVector2Array([
			draw_ap + fwd * (10.5 * s_ico),
			draw_ap + fwd * (3.0 * s_ico) + rgt * (2.0 * s_ico),
			draw_ap - fwd * (1.8 * s_ico) + rgt * (9.5 * s_ico),
			draw_ap - fwd * (3.8 * s_ico) + rgt * (9.2 * s_ico),
			draw_ap - fwd * (2.2 * s_ico) + rgt * (1.8 * s_ico),
			draw_ap - fwd * (8.0 * s_ico) + rgt * (4.2 * s_ico),
			draw_ap - fwd * (9.6 * s_ico),
			draw_ap - fwd * (8.0 * s_ico) - rgt * (4.2 * s_ico),
			draw_ap - fwd * (2.2 * s_ico) - rgt * (1.8 * s_ico),
			draw_ap - fwd * (3.8 * s_ico) - rgt * (9.2 * s_ico),
			draw_ap - fwd * (1.8 * s_ico) - rgt * (9.5 * s_ico),
			draw_ap + fwd * (3.0 * s_ico) - rgt * (2.0 * s_ico),
		])
	else:
		poly = PackedVector2Array([
			draw_ap + fwd * (9.5 * s_ico),
			draw_ap + fwd * (1.5 * s_ico) + rgt * (9.2 * s_ico),
			draw_ap - fwd * (1.0 * s_ico) + rgt * (9.2 * s_ico),
			draw_ap - fwd * (1.5 * s_ico) + rgt * (1.6 * s_ico),
			draw_ap - fwd * (7.2 * s_ico) + rgt * (3.8 * s_ico),
			draw_ap - fwd * (8.5 * s_ico),
			draw_ap - fwd * (7.2 * s_ico) - rgt * (3.8 * s_ico),
			draw_ap - fwd * (1.5 * s_ico) - rgt * (1.6 * s_ico),
			draw_ap - fwd * (1.0 * s_ico) - rgt * (9.2 * s_ico),
			draw_ap + fwd * (1.5 * s_ico) - rgt * (9.2 * s_ico),
		])
	ci.draw_colored_polygon(poly, amber)
	var outline := PackedVector2Array(poly)
	outline.append(poly[0])
	ci.draw_polyline(outline, Color(0.06, 0.04, 0.02, 0.95), 1.1, true)


static func _draw_halo_text(ci: CanvasItem, font: Font, pos: Vector2, text: String, font_size: int, col: Color) -> void:
	var bg := Color(0.02, 0.04, 0.08, 0.82 * col.a)
	ci.draw_string(font, pos + Vector2(1.0, 1.0), text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, bg)
	ci.draw_string(font, pos + Vector2(-1.0, 0.0), text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, bg)
	ci.draw_string(font, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, col)


static func _draw_pill_label(ci: CanvasItem, font: Font, pos: Vector2, text: String, font_size: int, col: Color) -> void:
	var tsz := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size)
	var bg_rect := Rect2(pos.x - 4.0, pos.y - tsz.y + 1.0, tsz.x + 8.0, tsz.y + 4.0)
	ci.draw_rect(bg_rect, Color(0.03, 0.06, 0.11, 0.88), true)
	ci.draw_rect(bg_rect, col * Color(1, 1, 1, 0.65), false, 1.0)
	ci.draw_string(font, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, col)


static func _draw_edge_marker(ci: CanvasItem, inner_rect: Rect2, target_px: Vector2, col: Color, tag: String, font: Font) -> void:
	var c := inner_rect.get_center()
	var dir := target_px - c
	if dir.length_squared() < 1.0:
		return
	dir = dir.normalized()
	var t_max := 1e9
	if absf(dir.x) > 1e-4:
		var tx := ((inner_rect.end.x if dir.x > 0.0 else inner_rect.position.x) - c.x) / dir.x
		if tx > 0.0:
			t_max = minf(t_max, tx)
	if absf(dir.y) > 1e-4:
		var ty := ((inner_rect.end.y if dir.y > 0.0 else inner_rect.position.y) - c.y) / dir.y
		if ty > 0.0:
			t_max = minf(t_max, ty)
	var tip := c + dir * t_max
	var perp := Vector2(-dir.y, dir.x)
	ci.draw_colored_polygon(PackedVector2Array([
		tip + dir * 3.0,
		tip - dir * 7.5 + perp * 5.0,
		tip - dir * 7.5 - perp * 5.0,
	]), col)
	ci.draw_string(font, tip - dir * 20.0 + Vector2(-10, 4), tag, HORIZONTAL_ALIGNMENT_LEFT, -1, 8, col)
