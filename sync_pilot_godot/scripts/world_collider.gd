extends RefCounted
class_name WorldCollider

# Authoritative offline 3D obstacle, forest, terrain & mountain collision engine
# mirroring sim_core/world_collision.py and consuming the exact GLB + Godot forest
# collider packs in res://assets/world_colliders/.

const CELL_SIZE := 40.0

const HIT_SPHERES := {
	"da40": [
		[0.0, 0.05, -2.50, 0.48, "NOSE", false],
		[0.0, 0.25, -0.45, 0.65, "FUSELAGE", false],
		[0.0, 0.12, 2.30, 0.42, "TAILBOOM", false],
		[0.0, 0.85, 5.05, 0.32, "TAIL", false],
		[-2.8, 0.05, 0.10, 0.38, "WING_L", false],
		[-5.75, 0.18, 0.25, 0.28, "WING_L", false],
		[2.8, 0.05, 0.10, 0.38, "WING_R", false],
		[5.75, 0.18, 0.25, 0.28, "WING_R", false],
		[0.0, -0.835, -1.66, 0.185, "GEAR", true],
		[-1.485, -0.815, 0.38, 0.205, "GEAR", true],
		[1.485, -0.815, 0.38, 0.205, "GEAR", true],
	],
	"a320": [
		[0.0, -0.45, -17.3, 1.55, "NOSE", false],
		[0.0, -0.35, -11.5, 1.95, "FUSELAGE", false],
		[0.0, -0.35, -3.5, 2.00, "FUSELAGE", false],
		[0.0, -0.25, 5.5, 1.95, "FUSELAGE", false],
		[0.0, 0.40, 14.5, 1.35, "FUSELAGE", false],
		[0.0, 7.20, 17.6, 0.70, "TAIL", false],
		[0.0, 3.80, 17.2, 0.65, "TAIL", false],
		[-5.80, -1.65, -4.6, 1.05, "ENGINE_L", false],
		[5.80, -1.65, -4.6, 1.05, "ENGINE_R", false],
		[-6.2, -0.60, -2.0, 0.75, "WING_L", false],
		[-11.8, -0.10, 1.5, 0.60, "WING_L", false],
		[-17.4, 0.55, 4.9, 0.45, "WING_L", false],
		[6.2, -0.60, -2.0, 0.75, "WING_R", false],
		[11.8, -0.10, 1.5, 0.60, "WING_R", false],
		[17.4, 0.55, 4.9, 0.45, "WING_R", false],
		[0.0, -3.65, -12.6, 0.40, "GEAR", true],
		[-3.8, -3.65, -0.9, 0.45, "GEAR", true],
		[3.8, -3.65, -0.9, 0.45, "GEAR", true],
	],
	"f16": [
		[0.0, 1.56, -7.20, 0.34, "NOSE", false],
		[0.0, 1.50, -4.70, 0.55, "FUSELAGE", false],
		[0.0, 2.38, -3.20, 0.42, "CANOPY", false],
		[0.0, 1.55, 0.00, 0.78, "FUSELAGE", false],
		[0.0, 1.58, 4.20, 0.68, "FUSELAGE", false],
		[0.0, 1.58, 7.15, 0.48, "TAIL", false],
		[0.0, 4.80, 5.70, 0.32, "TAIL", false],
		[-2.55, 1.58, 0.90, 0.36, "WING_L", false],
		[-4.68, 1.60, 2.65, 0.28, "WING_L", false],
		[2.55, 1.58, 0.90, 0.36, "WING_R", false],
		[4.68, 1.60, 2.65, 0.28, "WING_R", false],
		[0.0, 0.28, -1.72, 0.22, "GEAR", true],
		[-1.18, 0.36, 2.28, 0.30, "GEAR", true],
		[1.18, 0.36, 2.28, 0.30, "GEAR", true],
	],
}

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

var airport_id := ""
var is_hub := false
var pad_half_x := 585.0
var pad_z_min := -295.0
var pad_z_max := 295.0
var palette: Array = []
var boxes: Array = []
var box_grid: Dictionary = {}
var trees: Array = []
var tree_grid: Dictionary = {}
var terrain: Dictionary = {}
var dynamic_boxes: Dictionary = {}
var loaded := false
var fs_heights := PackedFloat32Array()
var fs_n := 0
var fs_x_min := 12800.0
var fs_x_max := 74240.0
var fs_z_min := -30720.0
var fs_z_max := 30720.0
var fs_airfields: Array = []
var ih_heights := PackedFloat32Array()
var ih_n := 0
var ih_x_min := -112800.0
var ih_x_max := -12800.0
var ih_z_min := -50000.0
var ih_z_max := 50000.0
var ih_airfields: Array = []
var va_heights := PackedFloat32Array()
var va_n := 0
var va_x_min := -94280.0
var va_x_max := 55720.0
var va_z_min := -200000.0
var va_z_max := -50000.0
var va_airfields: Array = []
var ae_heights := PackedFloat32Array()
var ae_n := 0
var ae_x_min := -12800.0
var ae_x_max := 107200.0
var ae_z_min := 50000.0
var ae_z_max := 170000.0
var ae_airfields: Array = []


func load_airport(aid: String) -> void:
	airport_id = aid
	is_hub = (aid == "intl_hub_v1")
	palette.clear()
	boxes.clear()
	box_grid.clear()
	trees.clear()
	tree_grid.clear()
	terrain.clear()
	dynamic_boxes.clear()
	fs_heights = PackedFloat32Array()
	fs_n = 0
	fs_airfields.clear()
	ih_heights = PackedFloat32Array()
	ih_n = 0
	ih_airfields.clear()
	va_heights = PackedFloat32Array()
	va_n = 0
	va_airfields.clear()
	ae_heights = PackedFloat32Array()
	ae_n = 0
	ae_airfields.clear()
	loaded = false

	var base_path := "res://assets/world_colliders/%s.json" % aid
	if aid == "challenge_strip_v1" and not FileAccess.file_exists(base_path):
		_load_challenge_strip_colliders()
		return
	if not FileAccess.file_exists(base_path):
		push_warning("WorldCollider missing %s" % base_path)
		return
	var f := FileAccess.open(base_path, FileAccess.READ)
	var data = JSON.parse_string(f.get_as_text())
	f.close()
	if not (data is Dictionary):
		return

	var pad: Dictionary = data.get("pad", {})
	pad_half_x = float(pad.get("halfX", 1685.0 if is_hub else 585.0))
	pad_z_min = float(pad.get("zMin", -395.0 if is_hub else -295.0))
	pad_z_max = float(pad.get("zMax", 395.0 if is_hub else 295.0))
	palette = data.get("palette", [])
	boxes = data.get("boxes", [])
	terrain = data.get("terrain", {})

	if is_hub:
		for extra_path in ["res://assets/world_colliders/city_north_colliders.json", "res://assets/world_colliders/approaches_colliders.json"]:
			if FileAccess.file_exists(extra_path):
				var ef := FileAccess.open(extra_path, FileAccess.READ)
				var edata = JSON.parse_string(ef.get_as_text())
				ef.close()
				if edata is Array:
					for row: Variant in edata:
						if row is Array and row.size() >= 6:
							var pid := palette.size()
							palette.append(["BUILDING", String(row[0])])
							boxes.append([float(row[1]), 0.0, float(row[2]), float(row[3]), float(row[5]), float(row[4]), pid])
		_load_frostspine_collider()
		_load_ironhorn_collider()
		_load_valencroft_collider()
		_load_aegis_collider()

	if aid == "modern_airport_v2" or aid == "intl_hub_v1":
		_add_static_gse_boxes()
	_index_boxes()
	var tpath := "res://assets/world_colliders/%s_trees.json" % aid
	if FileAccess.file_exists(tpath):
		var tf := FileAccess.open(tpath, FileAccess.READ)
		var tdata = JSON.parse_string(tf.get_as_text())
		tf.close()
		if tdata is Dictionary:
			trees = tdata.get("trees", [])
			for i in trees.size():
				var tr: Array = trees[i]
				var tx := float(tr[0])
				var tz := float(tr[1])
				var rc := float(tr[3])
				var cx0 := floori((tx - rc) / CELL_SIZE)
				var cx1 := floori((tx + rc) / CELL_SIZE)
				var cz0 := floori((tz - rc) / CELL_SIZE)
				var cz1 := floori((tz + rc) / CELL_SIZE)
				for cx in range(cx0, cx1 + 1):
					for cz in range(cz0, cz1 + 1):
						var key := Vector2i(cx, cz)
						if not tree_grid.has(key):
							tree_grid[key] = []
						tree_grid[key].append(i)
	loaded = true


func _index_boxes() -> void:
	for i in boxes.size():
		var b: Array = boxes[i]
		var cx0 := floori(float(b[0]) / CELL_SIZE)
		var cx1 := floori(float(b[3]) / CELL_SIZE)
		var cz0 := floori(float(b[2]) / CELL_SIZE)
		var cz1 := floori(float(b[5]) / CELL_SIZE)
		for cx in range(cx0, cx1 + 1):
			for cz in range(cz0, cz1 + 1):
				var key := Vector2i(cx, cz)
				if not box_grid.has(key):
					box_grid[key] = []
				box_grid[key].append(i)


func _add_static_gse_boxes() -> void:
	# Exact world-space footprints derived from World_GSE_Kit_v1.glb & WorldGSEFleet.placements (Gate 3 X=0 clear)
	var gse_specs: Array = [
		["Fuel Tanker", -110.0, 28.0, -0.35, 1.43, 5.78, 3.87],
		["Pushback Tug", -128.0, 56.0, PI, 1.50, 2.65, 2.12],
		["Catering Truck", -48.0, 42.0, -0.18, 1.41, 4.64, 4.15],
		["Belt Loader", -78.0, 34.0, 0.25, 1.04, 3.91, 3.24],
		["Baggage Tractor Train", 88.0, 30.0, -PI * 0.48, 0.84, 5.70, 2.40],
		["Passenger Bus", 48.0, 16.0, PI * 0.5, 1.74, 6.95, 3.65],
		["Catering Truck", 114.0, 24.0, 0.15, 1.41, 4.64, 4.15],
		["Fuel Tanker", 146.0, 28.0, 0.30, 1.43, 5.78, 3.87],
		["ARFF Fire Truck", 186.0, 52.0, 0.0, 1.69, 5.61, 4.46],
	]
	for g in gse_specs:
		var lbl := String(g[0])
		var cx := float(g[1])
		var cz := float(g[2])
		var yaw := float(g[3])
		var hw := float(g[4])
		var hl := float(g[5])
		var hh := float(g[6])
		var c := absf(cos(yaw))
		var s := absf(sin(yaw))
		var ex := hw * c + hl * s
		var ez := hw * s + hl * c
		var pid := palette.size()
		palette.append(["VEHICLE", lbl])
		boxes.append([cx - ex, 0.052, cz - ez, cx + ex, 0.052 + hh, cz + ez, pid])


func set_dynamic_box(key: String, x0: float, y0: float, z0: float, x1: float, y1: float, z1: float, category: String, label: String) -> void:
	dynamic_boxes[key] = [x0, y0, z0, x1, y1, z1, category, label]


func check_dynamic_boxes(ac_id: String, p_prev: Vector3, p_curr: Vector3, pitch_rad: float, heading_rad: float, roll_rad: float, gear01: float) -> Dictionary:
	if dynamic_boxes.is_empty():
		return {}
	var key_ac := "a320" if ac_id == "a320neo" else ac_id
	var raw_spheres: Array = HIT_SPHERES.get(key_ac, HIT_SPHERES["da40"])
	var gear_down := gear01 > 0.35
	var basis := Basis.from_euler(Vector3(pitch_rad, heading_rad, roll_rad))
	var dist := p_prev.distance_to(p_curr)
	var n_steps := maxi(1, mini(20, ceili(dist / 0.65)))
	var prev_safe := p_prev
	for si in range(1, n_steps + 1):
		var p := p_prev.lerp(p_curr, float(si) / float(n_steps))
		for k_dyn in dynamic_boxes.keys():
			var db: Array = dynamic_boxes[k_dyn]
			var bx0 := float(db[0]); var by0 := float(db[1]); var bz0 := float(db[2])
			var bx1 := float(db[3]); var by1 := float(db[4]); var bz1 := float(db[5])
			for sp in raw_spheres:
				if bool(sp[5]) and not gear_down:
					continue
				var s := p + basis * Vector3(float(sp[0]), float(sp[1]), float(sp[2]))
				var sr := float(sp[3])
				if s.y + sr < by0 or s.y - sr > by1:
					continue
				var dx := s.x - clampf(s.x, bx0, bx1)
				var dy := s.y - clampf(s.y, by0, by1)
				var dz := s.z - clampf(s.z, bz0, bz1)
				if dx * dx + dy * dy + dz * dz <= sr * sr:
					return {
						"category": str(db[6]).to_upper(),
						"obstacle_name": str(db[7]),
						"part": str(sp[4]),
						"impact_point": [s.x, s.y, s.z],
						"safe_pos": prev_safe,
					}
		prev_safe = p
	return {}


func _load_challenge_strip_colliders() -> void:
	var cpath := "res://assets/world_colliders/challenge_strip_colliders.json"
	if not FileAccess.file_exists(cpath):
		return
	var cf := FileAccess.open(cpath, FileAccess.READ)
	var arr = JSON.parse_string(cf.get_as_text())
	cf.close()
	if not (arr is Array):
		return
	pad_half_x = 800.0
	pad_z_min = -180.0
	pad_z_max = 60.0
	for item: Variant in arr:
		if item is Dictionary:
			var pid := palette.size()
			palette.append([String(item.get("category", "BUILDING")).to_upper(), String(item.get("name", "Obstacle"))])
			boxes.append([
				float(item.get("x_min", 0.0)),
				float(item.get("y_min", 0.0)),
				float(item.get("z_min", 0.0)),
				float(item.get("x_max", 0.0)),
				float(item.get("y_max", item.get("height", 10.0))),
				float(item.get("z_max", 0.0)),
				pid,
			])
	_index_boxes()
	loaded = true


func _h2(x: float, z: float) -> float:
	var s := sin(x * 127.1 + z * 311.7) * 43758.5453123
	return s - floorf(s)


func _vnoise(x: float, z: float) -> float:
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


func _ridged_fbm(x: float, z: float, octaves := 4) -> float:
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


func _is_on_flat_pad(x: float, z: float) -> bool:
	return absf(x) <= pad_half_x and z >= pad_z_min and z <= pad_z_max


func _load_frostspine_collider() -> void:
	var mpath := "res://assets/frostspine/frostspine_meta.json"
	var hpath := "res://assets/frostspine/frostspine_height_513.f32"
	if not FileAccess.file_exists(mpath) or not FileAccess.file_exists(hpath):
		return
	var meta: Variant = JSON.parse_string(FileAccess.get_file_as_string(mpath))
	if not (meta is Dictionary):
		return
	fs_x_min = float(meta.get("x_min_m", 12800.0))
	fs_x_max = float(meta.get("x_max_m", 74240.0))
	fs_z_min = float(meta.get("z_min_m", -30720.0))
	fs_z_max = float(meta.get("z_max_m", 30720.0))
	fs_n = int(meta.get("height_grid_n", 513))
	fs_airfields = meta.get("airfields", [])
	var hf := FileAccess.open(hpath, FileAccess.READ)
	if hf != null:
		fs_heights = hf.get_buffer(fs_n * fs_n * 4).to_float32_array()
		hf.close()


func sample_frostspine_y(x: float, z: float) -> float:
	if fs_heights.is_empty() or fs_n < 2:
		return 0.0
	if x < fs_x_min or x > fs_x_max or z < fs_z_min or z > fs_z_max:
		return 0.0
	var u := (x - fs_x_min) / maxf(fs_x_max - fs_x_min, 1.0) * float(fs_n - 1)
	var v := (z - fs_z_min) / maxf(fs_z_max - fs_z_min, 1.0) * float(fs_n - 1)
	var ix := mini(fs_n - 2, maxi(0, int(u)))
	var iz := mini(fs_n - 2, maxi(0, int(v)))
	var fu := u - float(ix)
	var fv := v - float(iz)
	var h0 := lerpf(fs_heights[iz * fs_n + ix], fs_heights[iz * fs_n + ix + 1], fu)
	var h1 := lerpf(fs_heights[(iz + 1) * fs_n + ix], fs_heights[(iz + 1) * fs_n + ix + 1], fu)
	return lerpf(h0, h1, fv)


func get_frostspine_runway_elev(x: float, z: float) -> float:
	for af in fs_airfields:
		if af is Dictionary:
			var ax := float(af.get("x", 0.0))
			var az := float(af.get("z", 0.0))
			var hl := float(af.get("len_m", 1000.0)) * 0.5 + 35.0
			if absf(x - ax) <= 120.0 and absf(z - az) <= hl:
				return float(af.get("elev_m", 0.0)) + 3.5
	return -9999.0


func _load_ironhorn_collider() -> void:
	var mpath := "res://assets/ironhorn/ironhorn_meta.json"
	var hpath := "res://assets/ironhorn/ironhorn_height_1025.f32"
	if not FileAccess.file_exists(mpath) or not FileAccess.file_exists(hpath):
		return
	var meta: Variant = JSON.parse_string(FileAccess.get_file_as_string(mpath))
	if not (meta is Dictionary):
		return
	ih_x_min = float(meta.get("x_min_m", -112800.0))
	ih_x_max = float(meta.get("x_max_m", -12800.0))
	ih_z_min = float(meta.get("z_min_m", -50000.0))
	ih_z_max = float(meta.get("z_max_m", 50000.0))
	ih_n = int(meta.get("height_grid_n", 1025))
	ih_airfields = meta.get("airfields", [])
	var hf := FileAccess.open(hpath, FileAccess.READ)
	if hf != null:
		ih_heights = hf.get_buffer(ih_n * ih_n * 4).to_float32_array()
		hf.close()


func sample_ironhorn_y(x: float, z: float) -> float:
	if ih_heights.is_empty() or ih_n < 2:
		return 0.0
	if x < ih_x_min or x > ih_x_max or z < ih_z_min or z > ih_z_max:
		return 0.0
	var u := (x - ih_x_min) / maxf(ih_x_max - ih_x_min, 1.0) * float(ih_n - 1)
	var v := (z - ih_z_min) / maxf(ih_z_max - ih_z_min, 1.0) * float(ih_n - 1)
	var ix := mini(ih_n - 2, maxi(0, int(u)))
	var iz := mini(ih_n - 2, maxi(0, int(v)))
	var fu := u - float(ix)
	var fv := v - float(iz)
	var h0 := lerpf(ih_heights[iz * ih_n + ix], ih_heights[iz * ih_n + ix + 1], fu)
	var h1 := lerpf(ih_heights[(iz + 1) * ih_n + ix], ih_heights[(iz + 1) * ih_n + ix + 1], fu)
	return lerpf(h0, h1, fv)


func get_ironhorn_runway_elev(x: float, z: float) -> float:
	for af in ih_airfields:
		if af is Dictionary:
			var ax := float(af.get("x", 0.0))
			var az := float(af.get("z", 0.0))
			var hdg := deg_to_rad(float(af.get("hdg_deg", 0.0)))
			var dx := x - ax
			var dz := z - az
			# Godot heading: 0=-Z (North), +90=+X (East)
			var along := dx * sin(hdg) - dz * cos(hdg)
			var across := dx * cos(hdg) + dz * sin(hdg)
			var hl := float(af.get("len_m", 1000.0)) * 0.5 + 45.0
			var hw := maxf(float(af.get("width_m", 45.0)) * 0.5 + 45.0, 90.0)
			if absf(along) <= hl and absf(across) <= hw:
				return float(af.get("elev_m", 0.0)) + (3.0 if String(af.get("surface", "")) == "CARRIER" else 1.8)
	return -9999.0


func _load_valencroft_collider() -> void:
	var mpath := "res://assets/valencroft/valencroft_meta.json"
	var hpath := "res://assets/valencroft/valencroft_height_1025.f32"
	if not FileAccess.file_exists(mpath) or not FileAccess.file_exists(hpath):
		return
	var meta: Variant = JSON.parse_string(FileAccess.get_file_as_string(mpath))
	if not (meta is Dictionary):
		return
	va_x_min = float(meta.get("x_min_m", -94280.0))
	va_x_max = float(meta.get("x_max_m", 55720.0))
	va_z_min = float(meta.get("z_min_m", -200000.0))
	va_z_max = float(meta.get("z_max_m", -50000.0))
	va_n = int(meta.get("height_grid_n", 1025))
	va_airfields = meta.get("airfields", [])
	var hf := FileAccess.open(hpath, FileAccess.READ)
	if hf != null:
		va_heights = hf.get_buffer(va_n * va_n * 4).to_float32_array()
		hf.close()


func sample_valencroft_y(x: float, z: float) -> float:
	if va_heights.is_empty() or va_n < 2:
		return 0.0
	if x < va_x_min or x > va_x_max or z < va_z_min or z > va_z_max:
		return 0.0
	var u := (x - va_x_min) / maxf(va_x_max - va_x_min, 1.0) * float(va_n - 1)
	var v := (z - va_z_min) / maxf(va_z_max - va_z_min, 1.0) * float(va_n - 1)
	var ix := mini(va_n - 2, maxi(0, int(u)))
	var iz := mini(va_n - 2, maxi(0, int(v)))
	var fu := u - float(ix)
	var fv := v - float(iz)
	var h0 := lerpf(va_heights[iz * va_n + ix], va_heights[iz * va_n + ix + 1], fu)
	var h1 := lerpf(va_heights[(iz + 1) * va_n + ix], va_heights[(iz + 1) * va_n + ix + 1], fu)
	return lerpf(h0, h1, fv)


func get_valencroft_runway_elev(x: float, z: float) -> float:
	for af in va_airfields:
		if af is Dictionary:
			if String(af.get("surface", "")) == "WATER":
				continue
			var ax := float(af.get("x", 0.0))
			var az := float(af.get("z", 0.0))
			var hdg := deg_to_rad(float(af.get("hdg_deg", 0.0)))
			var dx := x - ax
			var dz := z - az
			var along := dx * sin(hdg) - dz * cos(hdg)
			var across := dx * cos(hdg) + dz * sin(hdg)
			var hl := float(af.get("len_m", 1000.0)) * 0.5 + 45.0
			var hw := maxf(float(af.get("width_m", 45.0)) * 0.5 + 45.0, 90.0)
			if absf(along) <= hl and absf(across) <= hw:
				return float(af.get("elev_m", 0.0)) + 0.7
	return -9999.0


func _load_aegis_collider() -> void:
	var mpath := "res://assets/aegis/aegis_meta.json"
	var hpath := "res://assets/aegis/aegis_height_1025.f32"
	if not FileAccess.file_exists(mpath) or not FileAccess.file_exists(hpath):
		return
	var meta: Variant = JSON.parse_string(FileAccess.get_file_as_string(mpath))
	if not (meta is Dictionary):
		return
	ae_x_min = float(meta.get("x_min_m", -12800.0))
	ae_x_max = float(meta.get("x_max_m", 107200.0))
	ae_z_min = float(meta.get("z_min_m", 50000.0))
	ae_z_max = float(meta.get("z_max_m", 170000.0))
	ae_n = int(meta.get("height_grid_n", 1025))
	ae_airfields = meta.get("airfields", [])
	var hf := FileAccess.open(hpath, FileAccess.READ)
	if hf != null:
		ae_heights = hf.get_buffer(ae_n * ae_n * 4).to_float32_array()
		hf.close()


func sample_aegis_y(x: float, z: float) -> float:
	if ae_heights.is_empty() or ae_n < 2:
		return 0.0
	if x < ae_x_min or x > ae_x_max or z < ae_z_min or z > ae_z_max:
		return 0.0
	var u := (x - ae_x_min) / maxf(ae_x_max - ae_x_min, 1.0) * float(ae_n - 1)
	var v := (z - ae_z_min) / maxf(ae_z_max - ae_z_min, 1.0) * float(ae_n - 1)
	var ix := mini(ae_n - 2, maxi(0, int(u)))
	var iz := mini(ae_n - 2, maxi(0, int(v)))
	var fu := u - float(ix)
	var fv := v - float(iz)
	var h0 := lerpf(ae_heights[iz * ae_n + ix], ae_heights[iz * ae_n + ix + 1], fu)
	var h1 := lerpf(ae_heights[(iz + 1) * ae_n + ix], ae_heights[(iz + 1) * ae_n + ix + 1], fu)
	return lerpf(h0, h1, fv)


# TRUE SLOPED-RUNWAY ELEVATION (linearly interpolates elev_a_m -> elev_b_m along runway heading!)
func get_aegis_runway_elev(x: float, z: float) -> float:
	for af in ae_airfields:
		if af is Dictionary:
			var ax := float(af.get("x", 0.0))
			var az := float(af.get("z", 0.0))
			var rlen := maxf(float(af.get("len_m", 1000.0)), 1.0)
			var hdg := deg_to_rad(float(af.get("hdg_deg", 0.0)))
			var dx := x - ax
			var dz := z - az
			var along := dx * sin(hdg) - dz * cos(hdg)
			var across := dx * cos(hdg) + dz * sin(hdg)
			var hl := rlen * 0.5 + 45.0
			var hw := maxf(float(af.get("width_m", 45.0)) * 0.5 + 45.0, 90.0)
			if absf(along) <= hl and absf(across) <= hw:
				var ea := float(af.get("elev_a_m", af.get("elev_m", 0.0)))
				var eb := float(af.get("elev_b_m", ea))
				var t := clampf((along + rlen * 0.5) / rlen, 0.0, 1.0)
				return lerpf(ea, eb, t) + 0.72
	return -9999.0


func _sample_skirt_y(x: float, z: float) -> float:
	if terrain.is_empty():
		return 0.0
	var xmin := float(terrain["xMin"])
	var xmax := float(terrain["xMax"])
	var zmin := float(terrain["zMin"])
	var zmax := float(terrain["zMax"])
	if x < xmin or x > xmax or z < zmin or z > zmax:
		return 0.0
	var n := int(terrain["n"])
	var u := (x - xmin) / maxf(xmax - xmin, 1.0) * float(n - 1)
	var v := (z - zmin) / maxf(zmax - zmin, 1.0) * float(n - 1)
	var ix := mini(n - 2, maxi(0, int(u)))
	var iz := mini(n - 2, maxi(0, int(v)))
	var fu := u - float(ix)
	var fv := v - float(iz)
	var hs: Array = terrain["heights"]
	var h0 := lerpf(float(hs[iz * n + ix]), float(hs[iz * n + ix + 1]), fu)
	var h1 := lerpf(float(hs[(iz + 1) * n + ix]), float(hs[(iz + 1) * n + ix + 1]), fu)
	var sy := lerpf(h0, h1, fv)
	if is_hub:
		var x_coast := 11900.0 + 420.0 * sin(z * 0.00048) + 210.0 * cos(z * 0.0011)
		if absf(z - 1800.0) < 1200.0:
			x_coast = maxf(x_coast, 11750.0)
		var edge_d := minf(minf(x_coast - x, x + 12300.0), minf(12300.0 - z, z + 12300.0))
		if edge_d < 1800.0:
			var te_s := clampf(edge_d / 1800.0, 0.0, 1.0)
			sy = lerpf(-2.0, sy, te_s * te_s * (3.0 - 2.0 * te_s))
	return sy


func _sample_mountain_y(x: float, z: float) -> float:
	var r := sqrt(x * x + z * z)
	var layers: Array = MTN_LAYERS[is_hub]
	if r < float(layers[0]["r_in"]) or r > float(layers[-1]["r_out"]):
		return 0.0
	var ang := atan2(z, x)
	var valley := 0.38 + 0.62 * pow(absf(sin(ang)), 0.75)
	var river_cut := 1.0
	if is_hub and absf(x) > 1500.0:
		var dz_r := absf(z - 1900.0)
		if dz_r < 1250.0:
			var tr := clampf((dz_r - 420.0) / 830.0, 0.0, 1.0)
			river_cut = tr * tr * (3.0 - 2.0 * tr)
	var east_cut := 1.0
	if is_hub and x > 2600.0:
		var dir_e := x / maxf(r, 1.0)
		if dir_e > 0.25:
			var te := clampf((dir_e - 0.25) / 0.45, 0.0, 1.0)
			east_cut = 1.0 - te * te * (3.0 - 2.0 * te)
	if is_hub and x < -2600.0:
		var dir_w := -x / maxf(r, 1.0)
		if dir_w > 0.25:
			var tw := clampf((dir_w - 0.25) / 0.45, 0.0, 1.0)
			east_cut *= 1.0 - tw * tw * (3.0 - 2.0 * tw)
	var best := 0.0
	for L in layers:
		var r_in := float(L["r_in"])
		var r_out := float(L["r_out"])
		if r >= r_in and r <= r_out:
			var u := (r - r_in) / (r_out - r_in)
			var bell := sin(u * PI)
			var freq := float(L["freq"])
			var seed_off := float(L["seed"])
			var n_macro := _ridged_fbm(x * freq + seed_off, z * freq - seed_off, 5)
			var n_spur := _ridged_fbm(x * freq * 2.4 - seed_off * 1.7, z * freq * 2.4 + seed_off * 1.1, 3)
			var n := clampf(n_macro * 0.78 + n_spur * 0.30, 0.0, 1.15)
			var h := (float(L["h"]) * (0.20 + 0.96 * n) * pow(bell, 0.78) * valley * river_cut * east_cut) - 6.0
			if h > best:
				best = h
	return best


func check_ground_contact(ac_id: String, pos: Vector3, pitch_rad: float, heading_rad: float, roll_rad: float, ground_y: float, gear01: float) -> Dictionary:
	var key_ac := "a320" if ac_id == "a320neo" else ac_id
	var raw_spheres: Array = HIT_SPHERES.get(key_ac, HIT_SPHERES["da40"])
	var gear_down := gear01 > 0.35
	var basis := Basis.from_euler(Vector3(pitch_rad, heading_rad, roll_rad))
	var min_y_rel := 0.0
	var strike_part := ""
	var strike_pt := Vector3.ZERO
	var strike_pen := -1e9
	for sp in raw_spheres:
		var gear_only := bool(sp[5])
		var woff := basis * Vector3(float(sp[0]), float(sp[1]), float(sp[2]))
		var sr := float(sp[3])
		var bottom_rel := woff.y - sr
		if (not gear_only) or gear_down:
			if bottom_rel < min_y_rel:
				min_y_rel = bottom_rel
		if not gear_only:
			var pen := ground_y - (pos.y + bottom_rel)
			if pen >= -0.02 and pen > strike_pen:
				strike_pen = pen
				strike_part = str(sp[4])
				strike_pt = Vector3(pos.x + woff.x, ground_y, pos.z + woff.z)
	var min_allowed_y := ground_y - min_y_rel
	if (not gear_down) and strike_part == "" and pos.y <= min_allowed_y + 0.08:
		strike_part = "BELLY"
		strike_pt = Vector3(pos.x, ground_y, pos.z)
	if strike_part != "":
		return {
			"min_y": min_allowed_y,
			"hit": {
				"category": "GROUND_IMPACT",
				"obstacle_name": "Runway / Ground",
				"part": strike_part,
				"impact_point": [strike_pt.x, strike_pt.y, strike_pt.z],
				"safe_pos": Vector3(pos.x, maxf(pos.y, min_allowed_y), pos.z),
			},
		}
	return {"min_y": min_allowed_y, "hit": {}}


func check_motion(ac_id: String, p_prev: Vector3, p_curr: Vector3, pitch_rad: float, heading_rad: float, roll_rad: float, gear01: float) -> Dictionary:
	if not loaded:
		return {}
	var key_ac := "a320" if ac_id == "a320neo" else ac_id
	var raw_spheres: Array = HIT_SPHERES.get(key_ac, HIT_SPHERES["da40"])
	var gear_down := gear01 > 0.35
	var basis := Basis.from_euler(Vector3(pitch_rad, heading_rad, roll_rad))
	var offsets: Array[Vector3] = []
	var radii: Array[float] = []
	var parts: Array[String] = []
	var max_reach := 0.0
	for sp in raw_spheres:
		if bool(sp[5]) and not gear_down:
			continue
		var woff := basis * Vector3(float(sp[0]), float(sp[1]), float(sp[2]))
		var sr := float(sp[3])
		offsets.append(woff)
		radii.append(sr)
		parts.append(str(sp[4]))
		max_reach = maxf(max_reach, sqrt(woff.x * woff.x + woff.z * woff.z) + sr)

	var dist := p_prev.distance_to(p_curr)
	var n_steps := maxi(1, mini(40, ceili(dist / 0.65)))
	var min_x := minf(p_prev.x, p_curr.x) - max_reach
	var max_x := maxf(p_prev.x, p_curr.x) + max_reach
	var min_z := minf(p_prev.z, p_curr.z) - max_reach
	var max_z := maxf(p_prev.z, p_curr.z) + max_reach
	var cx0 := floori(min_x / CELL_SIZE)
	var cx1 := floori(max_x / CELL_SIZE)
	var cz0 := floori(min_z / CELL_SIZE)
	var cz1 := floori(max_z / CELL_SIZE)

	var cand_boxes := {}
	var cand_trees := {}
	for cx in range(cx0, cx1 + 1):
		for cz in range(cz0, cz1 + 1):
			var ckey := Vector2i(cx, cz)
			if box_grid.has(ckey):
				for bi in box_grid[ckey]:
					cand_boxes[bi] = true
			if tree_grid.has(ckey):
				for ti in tree_grid[ckey]:
					cand_trees[ti] = true

	var prev_safe := p_prev
	for si in range(1, n_steps + 1):
		var t := float(si) / float(n_steps)
		var p := p_prev.lerp(p_curr, t)

		for bi in cand_boxes.keys():
			var b: Array = boxes[bi]
			var bx0 := float(b[0]); var by0 := float(b[1]); var bz0 := float(b[2])
			var bx1 := float(b[3]); var by1 := float(b[4]); var bz1 := float(b[5])
			for k in offsets.size():
				var s := p + offsets[k]
				var sr := radii[k]
				if s.y + sr < by0 or s.y - sr > by1:
					continue
				var cx := clampf(s.x, bx0, bx1)
				var cy := clampf(s.y, by0, by1)
				var cz := clampf(s.z, bz0, bz1)
				var dx := s.x - cx; var dy := s.y - cy; var dz := s.z - cz
				if dx * dx + dy * dy + dz * dz <= sr * sr:
					var pe: Array = palette[int(b[6])]
					return {
						"category": str(pe[0]).to_upper(),
						"obstacle_name": str(pe[1]),
						"part": parts[k],
						"impact_point": [s.x, s.y, s.z],
						"safe_pos": prev_safe,
					}

		for ti in cand_trees.keys():
			var tr: Array = trees[ti]
			var tx := float(tr[0]); var tz := float(tr[1])
			var rt := float(tr[2]); var rc := float(tr[3])
			var th := float(tr[4]); var kind := int(tr[5])
			for k in offsets.size():
				var s := p + offsets[k]
				var sr := radii[k]
				if s.y - sr > th or s.y + sr < 0.0:
					continue
				var dx := s.x - tx; var dz := s.z - tz
				var dxz := sqrt(dx * dx + dz * dz)
				if dxz > rc + sr:
					continue
				var trunk_h := th * (0.85 if kind == 1 else 0.48)
				var hit_tree := false
				if s.y <= trunk_h + sr and dxz <= rt + sr:
					hit_tree = true
				elif kind == 1 and s.y >= 0.16 * th:
					var frac := clampf((s.y - 0.16 * th) / maxf(0.84 * th, 0.5), 0.0, 1.0)
					if dxz <= rc * (1.0 - 0.88 * frac) + sr:
						hit_tree = true
				elif kind == 0:
					var nx := dxz / maxf(rc + sr, 0.1)
					var ny := (s.y - 0.62 * th) / maxf(0.40 * th + sr, 0.1)
					if nx * nx + ny * ny <= 1.0:
						hit_tree = true
				if hit_tree:
					return {
						"category": "TREE",
						"obstacle_name": "Pine Tree" if kind == 1 else "Broadleaf Tree",
						"part": parts[k],
						"impact_point": [s.x, s.y, s.z],
						"safe_pos": prev_safe,
					}

		for k in offsets.size():
			var s := p + offsets[k]
			if _is_on_flat_pad(s.x, s.z):
				continue
			if is_hub and not fs_heights.is_empty() and s.x >= fs_x_min and s.x <= fs_x_max and s.z >= fs_z_min and s.z <= fs_z_max:
				if get_frostspine_runway_elev(s.x, s.z) > -9000.0:
					continue
				var fy := sample_frostspine_y(s.x, s.z)
				if fy > 1.2 and s.y - radii[k] * 0.5 < fy:
					return {
						"category": "MOUNTAIN" if fy > 300.0 else "TERRAIN",
						"obstacle_name": "Frostspine Terrain",
						"part": parts[k],
						"impact_point": [s.x, fy, s.z],
						"safe_pos": prev_safe,
					}
				continue
			if is_hub and not ih_heights.is_empty() and s.x >= ih_x_min and s.x <= ih_x_max and s.z >= ih_z_min and s.z <= ih_z_max:
				if get_ironhorn_runway_elev(s.x, s.z) > -9000.0:
					continue
				var iy := sample_ironhorn_y(s.x, s.z)
				if iy > 1.2 and s.y - radii[k] * 0.5 < iy:
					return {
						"category": "MOUNTAIN" if iy > 300.0 else "TERRAIN",
						"obstacle_name": "Ironhorn Terrain",
						"part": parts[k],
						"impact_point": [s.x, iy, s.z],
						"safe_pos": prev_safe,
					}
				continue
			if is_hub and not va_heights.is_empty() and s.x >= va_x_min and s.x <= va_x_max and s.z >= va_z_min and s.z <= va_z_max:
				if get_valencroft_runway_elev(s.x, s.z) > -9000.0:
					continue
				var vy := sample_valencroft_y(s.x, s.z)
				if vy > 1.2 and s.y - radii[k] * 0.5 < vy:
					return {
						"category": "MOUNTAIN" if vy > 300.0 else "TERRAIN",
						"obstacle_name": "Valencroft Terrain",
						"part": parts[k],
						"impact_point": [s.x, vy, s.z],
						"safe_pos": prev_safe,
					}
				continue
			if is_hub and not ae_heights.is_empty() and s.x >= ae_x_min and s.x <= ae_x_max and s.z >= ae_z_min and s.z <= ae_z_max:
				if get_aegis_runway_elev(s.x, s.z) > -9000.0:
					continue
				var ay := sample_aegis_y(s.x, s.z)
				if ay > 1.2 and s.y - radii[k] * 0.5 < ay:
					return {
						"category": "MOUNTAIN" if ay > 300.0 else "TERRAIN",
						"obstacle_name": "Aegis Terrain",
						"part": parts[k],
						"impact_point": [s.x, ay, s.z],
						"safe_pos": prev_safe,
					}
				continue
			var sy := _sample_skirt_y(s.x, s.z)
			var my := _sample_mountain_y(s.x, s.z)
			var ty := maxf(sy, my)
			if ty > 1.2 and s.y - radii[k] * 0.5 < ty:
				var is_mtn := my > sy and my > 1.5
				return {
					"category": "MOUNTAIN" if is_mtn else "TERRAIN",
					"obstacle_name": "Mountain Terrain" if is_mtn else "Rising Terrain",
					"part": parts[k],
					"impact_point": [s.x, ty, s.z],
					"safe_pos": prev_safe,
				}
		prev_safe = p
	return check_dynamic_boxes(ac_id, p_prev, p_curr, pitch_rad, heading_rad, roll_rad, gear01)
