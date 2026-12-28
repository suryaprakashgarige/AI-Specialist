extends Node3D
class_name WorldPropsScatter

# Loads World_Props_v1.glb (16 low-draw-call props + hub-pivoted wind turbine rotor)
# and scatters curated, ICAO-safe MultiMeshInstance3D clusters outside airport pads
# and clear of the Prompt 2-4 North skyline / E-W approach / South river zones.

const PROPS_GLB_PATH := "res://assets/World_Props_v1.glb"
const TURBINE_ROTOR_OFFSET := Vector3(0.0, 80.0, 3.55) # Matches GLB translation
const TURBINE_RPM := 14.0

var mesh_library: Dictionary = {}
var light_materials: Dictionary = {}
var _base_energy: Dictionary = {}
var _rotor_mm: MultiMesh = null
var _turbine_bases: Array[Transform3D] = []
var _turbine_phases: Array[float] = []
var _head_mm: MultiMesh = null
var _tail_mm: MultiMesh = null
var _head_mmi: MultiMeshInstance3D = null
var _tail_mmi: MultiMeshInstance3D = null
var _traffic_lanes: Array = [] # [axis(0=Z,1=X), fixed_coord, start, end, dir, offset, speed, y]
var _elapsed := 0.0
var _lighting_idx := 0


func build(is_hub: bool) -> void:
	if mesh_library.is_empty():
		_load_glb()
	if mesh_library.is_empty():
		return

	_turbine_bases.clear()
	_turbine_phases.clear()
	_rotor_mm = null

	var rng := RandomNumberGenerator.new()
	rng.seed = 20261228

	# Godot coords: X = East, Y = Up, Z = -Y_Blender
	# Intl_Hub_v1: runway Z = +240, pad X in [-1750, 1750], Z in [-450, 450]
	# North highway: X = 0, Z in [-5200, -410]; cross-highway Z = -920
	var north_start := -450.0 if is_hub else -340.0
	var north_end := -4200.0 if is_hub else -1800.0
	var cross_z := -920.0 if is_hub else -620.0

	# 1. Dual-arm highway streetlights along X=0 North median & cross-highway
	var lamps: Array[Transform3D] = []
	var z := north_start
	while z >= north_end:
		if absf(z - cross_z) > (150.0 if is_hub else 45.0):
			lamps.append(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.03, z)))
		z -= 65.0
	var cross_span := 2800.0 if is_hub else 1200.0
	var x := -cross_span
	while x <= cross_span:
		if absf(x) > 55.0:
			lamps.append(Transform3D(Basis(Vector3.UP, PI * 0.5), Vector3(x, 0.03, cross_z)))
		x += 80.0
	_emit_mm("Prop_Streetlight_Dual", lamps, 2200.0)

	# 2. Highway billboard gantries spanning North highway (X=0)
	var gantries: Array[Transform3D] = []
	var gzs: Array = [-640.0, -1420.0, -2350.0] if is_hub else [-480.0, -1080.0]
	for gz: float in gzs:
		gantries.append(Transform3D(Basis.IDENTITY, Vector3(0.0, 0.03, gz)))
	_emit_mm("Prop_Billboard_Gantry", gantries, 2600.0)

	# 3. Parked/spaced traffic silhouettes on North highway (two carriageways)
	var cars: Array[Transform3D] = []
	var trucks: Array[Transform3D] = []
	var tz := north_start - 30.0
	while tz >= north_end:
		if absf(tz - cross_z) > (150.0 if is_hub else 55.0):
			for side: float in [-1.0, 1.0]:
				if rng.randf() < 0.62:
					var lane_x: float = side * rng.randf_range(4.2, 8.2)
					# Blender -Y front -> Godot +Z; north (-Z) uses yaw=PI, south (+Z) yaw=0
					var yaw: float = PI if side > 0.0 else 0.0
					var xf := Transform3D(Basis(Vector3.UP, yaw), Vector3(lane_x, 0.03, tz + rng.randf_range(-16.0, 16.0)))
					if rng.randf() < 0.24:
						trucks.append(xf)
					else:
						cars.append(xf)
		tz -= 110.0
	_emit_mm("Prop_Highway_Car", cars, 1600.0)
	_emit_mm("Prop_Freight_Truck", trucks, 2200.0)

	# 4. High-voltage power pylon corridor on South ridge (clears runway, solar farm, East industrial, stadium & river)
	var pylons: Array[Transform3D] = []
	var py_z := 1110.0 if is_hub else 580.0
	var py_span := 3600.0 if is_hub else 1600.0
	var px := -py_span
	while px <= py_span:
		if absf(px) > 1900.0 or not is_hub:
			var jitter_z := py_z + sin(px * 0.0012) * 28.0
			var near_stadium := is_hub and Vector2(px + 3800.0, jitter_z - 1150.0).length() < 210.0
			if not near_stadium and _is_outside_funnel(px, jitter_z, is_hub, 28.0):
				pylons.append(Transform3D(Basis.IDENTITY, Vector3(px, 0.0, jitter_z)))
		px += 300.0
	_emit_mm("Prop_Power_Pylon", pylons, 5000.0)

	# 5. Wind turbines on outer NW / NE flanks (spinning rotors updated in _process)
	var turb_spots: Array = [
		Vector3(-3400.0, 0.0, -2100.0),
		Vector3(-3150.0, 0.0, -2420.0),
		Vector3(-2880.0, 0.0, -2710.0),
		Vector3(-3650.0, 0.0, -2680.0),
		Vector3(3100.0, 0.0, -2150.0),
		Vector3(3380.0, 0.0, -2460.0),
		Vector3(3660.0, 0.0, -2780.0),
		Vector3(2850.0, 0.0, -2520.0),
	] if is_hub else [
		Vector3(-1450.0, 0.0, -1100.0),
		Vector3(-1220.0, 0.0, -1320.0),
		Vector3(1280.0, 0.0, -1140.0),
		Vector3(1540.0, 0.0, -1360.0),
	]
	for i in turb_spots.size():
		var tp: Vector3 = turb_spots[i]
		if not _is_outside_funnel(tp.x, tp.z, is_hub, 105.0):
			continue
		var yaw := -PI * 0.35 + rng.randf_range(-0.18, 0.18)
		_turbine_bases.append(Transform3D(Basis(Vector3.UP, yaw), tp))
		_turbine_phases.append(rng.randf_range(0.0, TAU))
	if not _turbine_bases.is_empty():
		_emit_mm("Prop_Wind_Turbine_Tower", _turbine_bases, 12000.0)
		var rotor_xfs: Array[Transform3D] = []
		for i in _turbine_bases.size():
			var b := _turbine_bases[i]
			var hub := b * TURBINE_ROTOR_OFFSET
			rotor_xfs.append(Transform3D(b.basis * Basis(Vector3.BACK, _turbine_phases[i]), hub))
		var rotor_mmi := _emit_mm("Prop_Wind_Turbine_Rotor", rotor_xfs, 12000.0)
		if rotor_mmi != null:
			_rotor_mm = rotor_mmi.multimesh

	# 6. Cell & water towers (aviation red beacon landmarks outside funnel)
	var cells: Array[Transform3D] = []
	var waters: Array[Transform3D] = []
	var cell_pts: Array = [
		Vector3(-1880.0, 0.0, -760.0),
		Vector3(1880.0, 0.0, -780.0),
		Vector3(2420.0, 0.0, 1180.0),
	] if is_hub else [
		Vector3(-820.0, 0.0, -480.0),
		Vector3(840.0, 0.0, -510.0),
	]
	for cp: Vector3 in cell_pts:
		if _is_outside_funnel(cp.x, cp.z, is_hub, 32.0):
			cells.append(Transform3D(Basis.IDENTITY, cp))
	var water_pts: Array = [
		Vector3(-1960.0, 0.0, -1080.0),
		Vector3(2150.0, 0.0, -1120.0),
	] if is_hub else [
		Vector3(-920.0, 0.0, -760.0),
	]
	for wp: Vector3 in water_pts:
		if _is_outside_funnel(wp.x, wp.z, is_hub, 22.0):
			waters.append(Transform3D(Basis.IDENTITY, wp))
	_emit_mm("Prop_Cell_Tower", cells, 6000.0)
	_emit_mm("Prop_Water_Tower", waters, 6000.0)

	# 7. Rural silos & solar strip accents (outer SE / SW flanks)
	var silos: Array[Transform3D] = []
	var solars: Array[Transform3D] = []
	var silo_pts: Array = [
		Vector3(-2350.0, 0.0, 1020.0),
		Vector3(2520.0, 0.0, 1040.0),
	] if is_hub else [
		Vector3(-980.0, 0.0, 620.0),
	]
	for sp: Vector3 in silo_pts:
		if _is_outside_funnel(sp.x, sp.z, is_hub, 17.0):
			silos.append(Transform3D(Basis(Vector3.UP, rng.randf_range(0.0, TAU)), sp))
	if not is_hub:
		var solar_origin := Vector3(-860.0, 0.0, 480.0)
		for row in 4:
			for col in 6:
				var p := solar_origin + Vector3(float(col) * 14.5, 0.0, float(row) * 7.5)
				if _is_outside_funnel(p.x, p.z, is_hub, 3.0):
					solars.append(Transform3D(Basis.IDENTITY, p))
		_emit_mm("Prop_Solar_Array_Row", solars, 3500.0)
	_emit_mm("Prop_Grain_Silo_Pair", silos, 5000.0)

	# 8. Hub urban-fabric MultiMesh infill around Tech Park & Downtown (avoids colliders, highway, metro)
	if is_hub:
		_build_city_infill(rng)
		_build_night_traffic(rng)

	set_lighting_mode(_lighting_idx)


func _build_night_traffic(rng: RandomNumberGenerator) -> void:
	_traffic_lanes.clear()
	_head_mm = null
	_tail_mm = null
	if is_instance_valid(_head_mmi): _head_mmi.queue_free()
	if is_instance_valid(_tail_mmi): _tail_mmi.queue_free()
	_head_mmi = null
	_tail_mmi = null

	# North highway (X=0, Z in [-4150..-450]) + Cross highway (Z=-920, X in [-2750..2750])
	for _i in 32:
		var dir_n := -1.0 if rng.randf() < 0.5 else 1.0
		var lane_x := (4.8 if dir_n < 0.0 else -4.8) + (2.4 if rng.randf() < 0.4 else 0.0)
		_traffic_lanes.append([0, lane_x, -4150.0, -450.0, dir_n, rng.randf(), rng.randf_range(24.0, 34.0), 0.72])
	for _i in 28:
		var dir_e := -1.0 if rng.randf() < 0.5 else 1.0
		var lane_z := -920.0 + ((5.0 if dir_e > 0.0 else -5.0) + (2.2 if rng.randf() < 0.35 else 0.0))
		_traffic_lanes.append([1, lane_z, -2750.0, 2750.0, dir_e, rng.randf(), rng.randf_range(22.0, 32.0), 0.72])

	var dot_mesh := BoxMesh.new()
	dot_mesh.size = Vector3(1.5, 0.55, 2.2)

	var hm := StandardMaterial3D.new()
	hm.albedo_color = Color(1.0, 0.94, 0.80)
	hm.emission_enabled = true
	hm.emission = Color(1.0, 0.92, 0.74)
	hm.emission_energy_multiplier = 3.2
	hm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	var tm := StandardMaterial3D.new()
	tm.albedo_color = Color(1.0, 0.14, 0.10)
	tm.emission_enabled = true
	tm.emission = Color(1.0, 0.12, 0.08)
	tm.emission_energy_multiplier = 3.6
	tm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED

	_head_mm = MultiMesh.new()
	_head_mm.transform_format = MultiMesh.TRANSFORM_3D
	_head_mm.mesh = dot_mesh
	_head_mm.instance_count = _traffic_lanes.size()

	_tail_mm = MultiMesh.new()
	_tail_mm.transform_format = MultiMesh.TRANSFORM_3D
	_tail_mm.mesh = dot_mesh
	_tail_mm.instance_count = _traffic_lanes.size()

	_head_mmi = MultiMeshInstance3D.new()
	_head_mmi.name = "MM_NightTraffic_Headlights"
	_head_mmi.multimesh = _head_mm
	_head_mmi.material_override = hm
	_head_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_head_mmi.visibility_range_end = 5200.0
	add_child(_head_mmi)

	_tail_mmi = MultiMeshInstance3D.new()
	_tail_mmi.name = "MM_NightTraffic_Taillights"
	_tail_mmi.multimesh = _tail_mm
	_tail_mmi.material_override = tm
	_tail_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_tail_mmi.visibility_range_end = 5200.0
	add_child(_tail_mmi)
	_update_traffic_transforms()


func _update_traffic_transforms() -> void:
	if _head_mm == null or _tail_mm == null:
		return
	for i in _traffic_lanes.size():
		var row: Array = _traffic_lanes[i]
		var axis := int(row[0])
		var fix := float(row[1])
		var s0 := float(row[2])
		var s1 := float(row[3])
		var dir := float(row[4])
		var span := s1 - s0
		var u := fposmod(float(row[5]) + dir * (_elapsed * float(row[6])) / span, 1.0)
		var pos_a := s0 + u * span
		var y := float(row[7])
		var p_head := Vector3(fix, y, pos_a) if axis == 0 else Vector3(pos_a, y, fix)
		var p_tail := Vector3(fix, y, pos_a - dir * 3.8) if axis == 0 else Vector3(pos_a - dir * 3.8, y, fix)
		var b := Basis.IDENTITY if axis == 0 else Basis(Vector3.UP, PI * 0.5)
		_head_mm.set_instance_transform(i, Transform3D(b, p_head))
		_tail_mm.set_instance_transform(i, Transform3D(b, p_tail))


func _build_city_infill(rng: RandomNumberGenerator) -> void:
	var cols: Array = []
	var cpath := "res://assets/world_colliders/city_north_colliders.json"
	if FileAccess.file_exists(cpath):
		var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(cpath))
		if parsed is Array:
			cols = parsed

	var apts: Array[Transform3D] = []
	var apt_cols: Array[Color] = []
	var wares: Array[Transform3D] = []
	var palette: Array[Color] = [
		Color(0.76, 0.78, 0.82), # cool concrete
		Color(0.62, 0.67, 0.74), # steel-blue
		Color(0.78, 0.76, 0.71), # muted limestone
		Color(0.56, 0.58, 0.61), # charcoal slate
		Color(0.68, 0.66, 0.63), # warm grey stone
	]
	# CC0 weathered asphalt/concrete urban ground pads beneath Tech Park & Downtown
	var pad_mat := StandardMaterial3D.new()
	pad_mat.albedo_color = Color(0.56, 0.57, 0.58)
	var conc_tex := load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png") as Texture2D
	var conc_nrm := load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_nor_gl_1k.png") as Texture2D
	var conc_rgh := load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_rough_1k.png") as Texture2D
	if conc_tex != null:
		pad_mat.albedo_texture = conc_tex
		pad_mat.normal_enabled = conc_nrm != null
		pad_mat.normal_texture = conc_nrm
		pad_mat.normal_scale = 0.55
		pad_mat.roughness_texture = conc_rgh
		pad_mat.uv1_triplanar = true
		pad_mat.uv1_world_triplanar = true
		pad_mat.uv1_scale = Vector3(0.035, 0.035, 0.035)
		pad_mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	pad_mat.roughness = 0.92
	var pads: Array = [
		[Vector3(0.0, 0.012, -1570.0), Vector3(3050.0, 0.04, 1020.0), "TechPark_GroundPad"],
		[Vector3(0.0, 0.012, -3230.0), Vector3(2760.0, 0.04, 1680.0), "Downtown_GroundPad"],
	]
	for pd: Array in pads:
		var bm := BoxMesh.new()
		bm.size = pd[1]
		var pmi := MeshInstance3D.new()
		pmi.name = String(pd[2])
		pmi.mesh = bm
		pmi.material_override = pad_mat
		pmi.position = pd[0]
		pmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(pmi)
	# Grid across Tech Park (Z -1120..-2020) and Downtown (Z -2460..-3960)
	var bands: Array = [[-2020.0, -1120.0, 1400.0, true], [-3960.0, -2460.0, 1320.0, false]]
	for band: Array in bands:
		var z0: float = float(band[0])
		var z1: float = float(band[1])
		var half_x: float = float(band[2])
		var is_tech: bool = bool(band[3])
		var z := z0
		while z <= z1:
			var x := -half_x
			while x <= half_x:
				if absf(x) < 75.0 or absf(x - 160.0) < 55.0:
					x += 95.0
					continue
				if rng.randf() > (0.62 if is_tech else 0.72):
					x += 95.0
					continue
				var gx := x + rng.randf_range(-16.0, 16.0)
				var gz := z + rng.randf_range(-16.0, 16.0)
				if _hits_city_collider(gx, gz, 38.0, cols):
					x += 95.0
					continue
				var yaw: float = 0.0 if rng.randf() < 0.5 else PI * 0.5
				var sx := rng.randf_range(0.9, 1.45)
				var sy := rng.randf_range(0.85, 1.65) if is_tech else rng.randf_range(1.15, 2.75)
				var xf := Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3(sx, sy, sx)), Vector3(gx, 0.0, gz))
				if is_tech and rng.randf() < 0.42:
					wares.append(xf)
				else:
					apts.append(xf)
					apt_cols.append(palette[rng.randi() % palette.size()])
				x += 95.0
			z += 95.0
	_emit_mm_tinted("Prop_Apartment_Midrise", apts, apt_cols, 11000.0)
	_emit_mm("Prop_Warehouse_Unit_A", wares, 9000.0)


func _emit_mm_tinted(prop_name: String, xfs: Array[Transform3D], cols: Array[Color], vis_end: float) -> MultiMeshInstance3D:
	if xfs.is_empty() or not mesh_library.has(prop_name):
		return null
	var tinted_mesh := (mesh_library[prop_name] as ArrayMesh).duplicate() as ArrayMesh
	for si in tinted_mesh.get_surface_count():
		var mat := tinted_mesh.surface_get_material(si)
		if mat is BaseMaterial3D and not String(mat.resource_name).begins_with("Lights_"):
			var dup := mat.duplicate() as BaseMaterial3D
			dup.vertex_color_use_as_albedo = true
			tinted_mesh.surface_set_material(si, dup)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.mesh = tinted_mesh
	mm.instance_count = xfs.size()
	for i in xfs.size():
		mm.set_instance_transform(i, xfs[i])
		mm.set_instance_color(i, cols[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "MM_" + prop_name
	mmi.multimesh = mm
	mmi.visibility_range_end = vis_end
	mmi.visibility_range_end_margin = vis_end * 0.12
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mmi)
	return mmi


func _hits_city_collider(gx: float, gz: float, pad: float, cols: Array) -> bool:
	for row: Variant in cols:
		if row is Array and row.size() >= 5:
			var x0 := float(row[1]) - pad
			var z0 := float(row[2]) - pad
			var x1 := float(row[3]) + pad
			var z1 := float(row[4]) + pad
			if gx >= x0 and gx <= x1 and gz >= z0 and gz <= z1:
				return true
	return false


func _load_glb() -> void:
	if not ResourceLoader.exists(PROPS_GLB_PATH):
		push_warning("WorldPropsScatter: missing %s" % PROPS_GLB_PATH)
		return
	var packed := load(PROPS_GLB_PATH) as PackedScene
	if packed == null:
		return
	var root := packed.instantiate()
	_walk_extract(root)
	root.queue_free()


func _walk_extract(node: Node) -> void:
	if node is MeshInstance3D and node.mesh is ArrayMesh:
		var m := node.mesh.duplicate() as ArrayMesh
		for surf_idx in m.get_surface_count():
			var mat := m.surface_get_material(surf_idx)
			if mat is BaseMaterial3D and mat.resource_name.begins_with("Lights_"):
				var key := String(mat.resource_name)
				if not light_materials.has(key):
					var dup := mat.duplicate() as BaseMaterial3D
					dup.emission_enabled = true
					if dup.albedo_texture != null:
						dup.set_meta("orig_alb_tex", dup.albedo_texture)
					light_materials[key] = dup
					_base_energy[key] = maxf(dup.emission_energy_multiplier, 0.5)
				m.surface_set_material(surf_idx, light_materials[key])
		mesh_library[String(node.name)] = m
	for child in node.get_children():
		_walk_extract(child)


func _emit_mm(prop_name: String, xfs: Array[Transform3D], vis_end: float) -> MultiMeshInstance3D:
	if xfs.is_empty() or not mesh_library.has(prop_name):
		return null
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh_library[prop_name]
	mm.instance_count = xfs.size()
	for i in xfs.size():
		mm.set_instance_transform(i, xfs[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.name = "MM_" + prop_name
	mmi.multimesh = mm
	mmi.visibility_range_end = vis_end
	mmi.visibility_range_end_margin = vis_end * 0.12
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if vis_end <= 3000.0 else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mmi)
	return mmi


func _is_outside_funnel(gx: float, gz: float, is_hub: bool, h_m: float) -> bool:
	var rwy_half_x := 1500.0 if is_hub else 480.0
	var rwy_z := 240.0 if is_hub else 210.0
	var pad_half_x := 1750.0 if is_hub else 650.0
	var pad_half_z := 450.0 if is_hub else 320.0
	if absf(gx) < pad_half_x and absf(gz) < pad_half_z:
		return false
	if absf(gx) > rwy_half_x:
		var dx := absf(gx) - rwy_half_x
		if absf(gz - rwy_z) < 150.0 + 0.15 * dx:
			var max_h := maxf(0.0, 0.02 * (dx - 60.0))
			if h_m > max_h:
				return false
	return true


func set_lighting_mode(idx: int) -> void:
	_lighting_idx = idx
	if is_instance_valid(_head_mmi): _head_mmi.visible = (idx != 0)
	if is_instance_valid(_tail_mmi): _tail_mmi.visible = (idx != 0)
	_apply_emissive()


func _apply_emissive() -> void:
	var night_factor := 0.0 if _lighting_idx == 0 else (0.55 if _lighting_idx == 1 else 1.0)
	var beacon_pulse := 1.0 if fmod(_elapsed, 2.0) < 0.8 else 0.08
	var regimes := {
		"Lights_Highway_LEDs": clampf((night_factor - 0.25) * 2.2, 0.0, 1.8),
		"Lights_Aviation_Red": maxf(0.45, night_factor * 1.4) * beacon_pulse,
		"Lights_House_Win": clampf((night_factor - 0.30) * 1.8, 0.0, 1.2),
		"Lights_Apt_Win": clampf((night_factor - 0.25) * 1.8, 0.0, 1.2),
		"Lights_Vehicle_Head": clampf((night_factor - 0.15) * 1.7, 0.2, 1.4),
	}
	for mat_name in regimes:
		if light_materials.has(mat_name):
			var mat := light_materials[mat_name] as BaseMaterial3D
			var mult := float(regimes[mat_name])
			mat.emission_energy_multiplier = float(_base_energy.get(mat_name, 1.0)) * mult
			if mat_name == "Lights_Apt_Win" or mat_name == "Lights_House_Win":
				if mult < 0.01:
					mat.albedo_color = Color(0.18, 0.22, 0.28, 1.0)
					mat.roughness = 0.16
					mat.metallic = 0.30
					if mat.has_meta("orig_alb_tex"):
						mat.albedo_texture = mat.get_meta("orig_alb_tex") as Texture2D
				else:
					mat.albedo_color = Color(1.0, 0.92, 0.76, 1.0)
					mat.roughness = 0.18
					mat.metallic = 0.0
					if mat.has_meta("orig_alb_tex"):
						mat.albedo_texture = mat.get_meta("orig_alb_tex") as Texture2D


func _process(delta: float) -> void:
	_elapsed += delta
	if _rotor_mm != null:
		var omega := (TURBINE_RPM * TAU) / 60.0
		for i in _turbine_bases.size():
			var b := _turbine_bases[i]
			var hub := b * TURBINE_ROTOR_OFFSET
			var ang := _turbine_phases[i] + _elapsed * omega
			_rotor_mm.set_instance_transform(i, Transform3D(b.basis * Basis(Vector3.BACK, ang), hub))
	if light_materials.has("Lights_Aviation_Red"):
		_apply_emissive()
	if _lighting_idx != 0 and _head_mm != null:
		_update_traffic_transforms()
