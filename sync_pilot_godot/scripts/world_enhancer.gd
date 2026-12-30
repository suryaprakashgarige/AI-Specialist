extends Node3D
class_name WorldEnhancer

# Upgrades Modern_Airport_v2 and Intl_Hub_v1 at runtime (zero Blender rebuild needed):
# 1. Hides low-poly single-cone placeholder trees
# 2. Applies procedural world-space airfield grass (dry patches, bare dirt, zero golf stripes)
# 3. Applies micro-aggregate weathered runway/taxiway asphalt & weathered paint markings
# 4. Plants ~11,000 clustered broadleaf trees, pine conifers & bushes (MultiMesh, 4x4 culled)
#    strictly outside perimeter fences and runway approach/departure obstacle-free funnels
# 5. Builds a 360-degree 3-layer distant mountain range (ridged fBm + aerial perspective)
# 6. Adds ~4,500 near-runway grass tufts along runway shoulders (culled past 130 m)

const CONE_TREE_PREFIXES := [
	"Surroundings_Trees_",
	"Landside_Trees_",
]

var sh_grass: Shader
var sh_asphalt: Shader
var sh_paint: Shader
var sh_foliage: Shader
var sh_water: Shader
var sh_ocean: Shader
var sh_coast_terrain: Shader
var sh_t3d_hub: Shader

var tex_broadleaf: Texture2D
var tex_pine: Texture2D
var tex_tuft: Texture2D
var tex_water_nrm: Texture2D
var tex_ocean_nrm: Texture2D
var tex_grass_lush_alb: Texture2D
var tex_grass_lush_nrm: Texture2D
var tex_grass_lush_rgh: Texture2D
var tex_grass_dry_alb: Texture2D
var tex_grass_dry_nrm: Texture2D
var tex_soil_alb: Texture2D
var tex_soil_nrm: Texture2D
var tex_asph_alb: Texture2D
var tex_asph_nrm: Texture2D
var tex_asph_rgh: Texture2D
var tex_cliff_alb: Texture2D
var tex_cliff_nrm: Texture2D
var tex_cliff_rgh: Texture2D
var tex_dirty_conc_alb: Texture2D
var tex_dirty_conc_nrm: Texture2D
var tex_dirty_conc_rgh: Texture2D
var tex_asph02_alb: Texture2D
var tex_asph02_nrm: Texture2D
var tex_asph02_rgh: Texture2D
var tex_hub_ortho: Texture2D

const GLB_LIGHT_PREFIXES := [
	"Lights_Runway_",
	"Lights_Taxiway_",
	"Lights_Threshold_",
	"Lights_ALSF_",
	"Lights_ILS_",
	"Terminal_Interior_Lighting",
	"Landside_Streetlight_LEDs",
	"Hangar_Bay_Lights",
	"ATC_Cab_Interior_Light",
]

const WorldPropsScatterScript := preload("res://scripts/world_props_scatter.gd")
const WorldGSEFleetScript := preload("res://scripts/world_gse_fleet.gd")
const FrostspineRegionScript := preload("res://scripts/frostspine_region.gd")
const IronhornRegionScript := preload("res://scripts/ironhorn_region.gd")
const OuterDetailRingScript := preload("res://scripts/outer_detail_ring.gd")
const ValencroftRegionScript := preload("res://scripts/valencroft_region.gd")
const AegisRegionScript := preload("res://scripts/aegis_region.gd")

var enhancer_root: Node3D = null
var props_scatter = null
var gse_fleet = null
var frostspine_region = null
var ironhorn_region = null
var valencroft_region = null
var aegis_region = null
var tree_colliders: Array = []
var light_mats: Array[StandardMaterial3D] = []
var city_window_mats: Array[StandardMaterial3D] = []
var city_window_nodes: Array[MeshInstance3D] = []
var city_led_mats: Array[StandardMaterial3D] = []
var city_beacon_mats: Array[StandardMaterial3D] = []
var water_mats: Array[ShaderMaterial] = []
var _river_samples: Array[Vector3] = [] # (x, z_godot, half_width + bank)
var papi_mats: Array[StandardMaterial3D] = []
var _lh_beam_pivot: Node3D = null
var _lh_beam_mat: ShaderMaterial = null
var _is_coast := false
var active_tdz_x := -380.0
var active_papi_x := -335.64
var active_rwy_cx := 0.0
var active_rwy_z := 210.0
var current_lighting_idx := 0


func _ready() -> void:
	sh_grass = load("res://shaders/airfield_grass.gdshader")
	sh_asphalt = load("res://shaders/runway_asphalt.gdshader")
	sh_paint = load("res://shaders/weathered_paint.gdshader")
	sh_foliage = load("res://shaders/foliage_card.gdshader")
	sh_water = load("res://shaders/river_water.gdshader")
	sh_ocean = load("res://shaders/ocean_coastal.gdshader")
	sh_coast_terrain = load("res://shaders/coastal_terrain.gdshader")
	sh_t3d_hub = load("res://shaders/terrain3d_hub.gdshader")

	tex_broadleaf = load("res://assets/foliage/broadleaf_cluster.png")
	tex_pine = load("res://assets/foliage/pine_bough.png")
	tex_tuft = load("res://assets/foliage/grass_tuft.png")
	tex_water_nrm = load("res://assets/foliage/tex_water_ripple_normal.png")
	var sea_noise := FastNoiseLite.new()
	sea_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	sea_noise.fractal_type = FastNoiseLite.FRACTAL_FBM
	sea_noise.fractal_octaves = 4
	sea_noise.frequency = 0.036
	var sea_nrm_tex := NoiseTexture2D.new()
	sea_nrm_tex.width = 256
	sea_nrm_tex.height = 256
	sea_nrm_tex.seamless = true
	sea_nrm_tex.seamless_blend_skirt = 0.20
	sea_nrm_tex.generate_mipmaps = true
	sea_nrm_tex.as_normal_map = true
	sea_nrm_tex.bump_strength = 4.2
	sea_nrm_tex.noise = sea_noise
	tex_ocean_nrm = sea_nrm_tex
	tex_grass_lush_alb = load("res://assets/pbr_cc0/Grass004/Grass004_1K-PNG_Color.png")
	tex_grass_lush_nrm = load("res://assets/pbr_cc0/Grass004/Grass004_1K-PNG_NormalGL.png")
	tex_grass_lush_rgh = load("res://assets/pbr_cc0/Grass004/Grass004_1K-PNG_Roughness.png")
	tex_grass_dry_alb = load("res://assets/pbr_cc0/grass_ground/grass_ground_diffuse_1k.png")
	tex_grass_dry_nrm = load("res://assets/pbr_cc0/grass_ground/grass_ground_nor_gl_1k.png")
	tex_soil_alb = load("res://assets/pbr_cc0/farm_soil/farm_soil_diffuse_1k.png")
	tex_soil_nrm = load("res://assets/pbr_cc0/farm_soil/farm_soil_nor_gl_1k.png")
	tex_asph_alb = load("res://assets/pbr_cc0/aerial_asphalt_01/aerial_asphalt_01_diffuse_1k.png")
	tex_asph_nrm = load("res://assets/pbr_cc0/aerial_asphalt_01/aerial_asphalt_01_nor_gl_1k.png")
	tex_asph_rgh = load("res://assets/pbr_cc0/aerial_asphalt_01/aerial_asphalt_01_rough_1k.png")
	tex_cliff_alb = load("res://assets/pbr_cc0/cliff_side/cliff_side_diffuse_1k.png")
	tex_cliff_nrm = load("res://assets/pbr_cc0/cliff_side/cliff_side_nor_gl_1k.png")
	tex_cliff_rgh = load("res://assets/pbr_cc0/cliff_side/cliff_side_rough_1k.png")
	tex_dirty_conc_alb = load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_diffuse_1k.png")
	tex_dirty_conc_nrm = load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_nor_gl_1k.png")
	tex_dirty_conc_rgh = load("res://assets/pbr_cc0/dirty_concrete/dirty_concrete_rough_1k.png")
	tex_asph02_alb = load("res://assets/pbr_cc0/asphalt_02/asphalt_02_diffuse_1k.png")
	tex_asph02_nrm = load("res://assets/pbr_cc0/asphalt_02/asphalt_02_nor_gl_1k.png")
	tex_asph02_rgh = load("res://assets/pbr_cc0/asphalt_02/asphalt_02_rough_1k.png")
	tex_hub_ortho = load("res://assets/terrain_data/hub_ortho_8x4km.png")
	var gov := get_node_or_null("/root/QualityGovernor")
	if gov != null and gov.has_signal("tier_changed"):
		gov.connect("tier_changed", _on_quality_tier_changed)


func _on_quality_tier_changed(tier: int) -> void:
	if enhancer_root == null:
		return
	var t3d := enhancer_root.get_node_or_null("HubTerrain3D")
	if t3d != null:
		t3d.set("mesh_size", 32 if tier == 0 else 48)
	var show_tufts := tier != 0
	var vis_mult := 0.55 if tier == 0 else (0.82 if tier == 1 else 1.0)
	_apply_scatter_tier(enhancer_root, show_tufts, vis_mult)


func _apply_scatter_tier(node: Node, show_tufts: bool, vis_mult: float) -> void:
	if node is MultiMeshInstance3D:
		var mmi := node as MultiMeshInstance3D
		if String(mmi.name).begins_with("GrassTufts_"):
			mmi.visible = show_tufts
		if mmi.visibility_range_end > 0.0:
			if not mmi.has_meta("base_vis_end"):
				mmi.set_meta("base_vis_end", mmi.visibility_range_end)
			mmi.visibility_range_end = float(mmi.get_meta("base_vis_end")) * vis_mult
	for ch in node.get_children():
		_apply_scatter_tier(ch, show_tufts, vis_mult)


func enhance_airport(airport_node: Node3D, airport_id: String, ap_cfg := {}) -> void:
	if enhancer_root != null:
		enhancer_root.queue_free()
		enhancer_root = null
	props_scatter = null
	gse_fleet = null
	frostspine_region = null
	ironhorn_region = null
	valencroft_region = null
	aegis_region = null
	light_mats.clear()
	city_window_mats.clear()
	city_window_nodes.clear()
	city_led_mats.clear()
	city_beacon_mats.clear()
	water_mats.clear()
	_river_samples.clear()
	papi_mats.clear()
	if airport_node == null:
		return

	enhancer_root = Node3D.new()
	enhancer_root.name = "WorldEnhancerRoot"
	add_child(enhancer_root)

	if airport_id == "challenge_strip_v1":
		_is_coast = true
		active_rwy_cx = float(ap_cfg.get("rwy_cx", 0.0))
		active_tdz_x = float(ap_cfg.get("tdz_x", -650.0))
		active_papi_x = float(ap_cfg.get("papi_x", -650.0))
		active_rwy_z = float(ap_cfg.get("rwy_z", 0.0))
		_apply_challenge_strip_fixups(airport_node)
		_build_lighthouse_beam()
		_build_coastal_flora_and_apron()
		set_lighting_mode(current_lighting_idx)
		return
	_is_coast = false
	_lh_beam_pivot = null

	_hide_cone_trees_and_upgrade_materials(airport_node)

	var is_hub := airport_id == "intl_hub_v1"
	if is_hub:
		_load_river_samples()
		_flatten_hub_skirt_basin(airport_node)
		_attach_hub_terrain3d(airport_node)
	active_rwy_cx = float(ap_cfg.get("rwy_cx", 0.0))
	active_tdz_x = float(ap_cfg.get("tdz_x", -1220.0 if is_hub else -380.0))
	active_papi_x = float(ap_cfg.get("papi_x", -1355.66 if is_hub else -335.64))
	active_rwy_z = float(ap_cfg.get("rwy_z", 240.0 if is_hub else 210.0))
	_build_mountains(is_hub)
	_build_forest(is_hub)
	_build_edge_grass_tufts(is_hub)
	_build_runway_lights_and_papi(is_hub)
	if is_hub:
		_load_city_north()
		_load_approaches_ew()
		_load_river_farmland()
		frostspine_region = FrostspineRegionScript.new()
		frostspine_region.name = "FrostspineRegion"
		enhancer_root.add_child(frostspine_region)
		frostspine_region.build(tex_pine, tex_broadleaf, tex_ocean_nrm, sh_foliage)
		ironhorn_region = IronhornRegionScript.new()
		ironhorn_region.name = "IronhornRegion"
		enhancer_root.add_child(ironhorn_region)
		ironhorn_region.build(tex_pine, tex_broadleaf, tex_ocean_nrm, sh_foliage)
		valencroft_region = ValencroftRegionScript.new()
		valencroft_region.name = "ValencroftRegion"
		enhancer_root.add_child(valencroft_region)
		valencroft_region.build(tex_pine, tex_broadleaf, tex_ocean_nrm, sh_foliage)
		aegis_region = AegisRegionScript.new()
		aegis_region.name = "AegisRegion"
		enhancer_root.add_child(aegis_region)
		aegis_region.build(tex_pine, tex_broadleaf, tex_ocean_nrm, sh_foliage)
		var detail_ring: Node3D = OuterDetailRingScript.new()
		detail_ring.name = "OuterDetailRing"
		enhancer_root.add_child(detail_ring)
		detail_ring.setup(
			tex_pine,
			tex_broadleaf,
			sh_foliage,
			tex_cliff_alb,
			tex_cliff_nrm,
			[frostspine_region.meta, ironhorn_region.meta, valencroft_region.meta, aegis_region.meta]
		)
	props_scatter = WorldPropsScatterScript.new()
	props_scatter.name = "WorldPropsScatter"
	enhancer_root.add_child(props_scatter)
	props_scatter.build(is_hub)
	gse_fleet = WorldGSEFleetScript.new()
	gse_fleet.name = "WorldGSEFleet"
	enhancer_root.add_child(gse_fleet)
	gse_fleet.build()
	_add_apron_reflection_probe()
	set_lighting_mode(current_lighting_idx)
	var gov := get_node_or_null("/root/QualityGovernor")
	if gov != null:
		_on_quality_tier_changed(int(gov.get("tier")))


func _add_apron_reflection_probe() -> void:
	var rp := ReflectionProbe.new()
	rp.name = "ApronReflectionProbe"
	rp.position = Vector3(0.0, 14.0, 32.0)
	rp.size = Vector3(460.0, 64.0, 180.0)
	rp.update_mode = ReflectionProbe.UPDATE_ONCE
	rp.ambient_mode = ReflectionProbe.AMBIENT_ENVIRONMENT
	rp.intensity = 0.85
	rp.max_distance = 450.0
	enhancer_root.add_child(rp)


func _load_city_north() -> void:
	const CITY_PATH := "res://assets/World_City_North_v1.glb"
	if not ResourceLoader.exists(CITY_PATH):
		return
	var packed := load(CITY_PATH) as PackedScene
	if packed == null:
		return
	var inst := packed.instantiate()
	inst.name = "World_City_North_v1"
	enhancer_root.add_child(inst)
	_apply_city_north_fixups(inst)


func _load_approaches_ew() -> void:
	const APP_PATH := "res://assets/World_Approaches_EW_v1.glb"
	if not ResourceLoader.exists(APP_PATH):
		return
	var packed := load(APP_PATH) as PackedScene
	if packed == null:
		return
	var inst := packed.instantiate()
	inst.name = "World_Approaches_EW_v1"
	enhancer_root.add_child(inst)
	_apply_city_north_fixups(inst)


func _apply_challenge_strip_fixups(node: Node) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		var n := String(mi.name)
		if n == "Water_Ocean_Coastal" and sh_ocean != null:
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			var om := ShaderMaterial.new()
			om.shader = sh_ocean
			om.set_shader_parameter("wave_normal_map", tex_ocean_nrm)
			mi.material_override = om
			water_mats.append(om)
		elif n == "Terrain_Cliff_Valley" and sh_coast_terrain != null:
			var ctm := ShaderMaterial.new()
			ctm.shader = sh_coast_terrain
			ctm.set_shader_parameter("grass_lush_alb", tex_grass_lush_alb)
			ctm.set_shader_parameter("grass_dry_alb", tex_grass_dry_alb)
			ctm.set_shader_parameter("grass_dry_nrm", tex_grass_dry_nrm)
			ctm.set_shader_parameter("rock_alb", tex_cliff_alb)
			ctm.set_shader_parameter("rock_nrm", tex_cliff_nrm)
			ctm.set_shader_parameter("rock_rgh", tex_cliff_rgh)
			mi.material_override = ctm
		elif n == "Runway_09_27_Surface":
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		elif n == "Airfield_Glass_Curtain" and mi.mesh != null:
			for s in mi.mesh.get_surface_count():
				var gm := mi.mesh.surface_get_material(s)
				if gm is BaseMaterial3D:
					var gdup := gm.duplicate() as BaseMaterial3D
					gdup.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
					mi.set_surface_override_material(s, gdup)
		elif n.begins_with("Lights_") and mi.mesh != null:
			mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			# Replace oversized glowing cube threshold blocks on Challenge Strip with real-scale stanchions
			if n == "Lights_Runway_Threshold":
				mi.visible = false
				_build_challenge_threshold_lights()
				return
			for s in mi.mesh.get_surface_count():
				var lm := mi.mesh.surface_get_material(s)
				if lm is BaseMaterial3D:
					var ldup := lm.duplicate() as StandardMaterial3D
					ldup.emission_enabled = true
					mi.set_surface_override_material(s, ldup)
					if n == "Lights_Beacon_White":
						city_beacon_mats.append(ldup)
					else:
						light_mats.append(ldup)
	for child in node.get_children():
		_apply_challenge_strip_fixups(child)


func _build_challenge_threshold_lights() -> void:
	var post_mat := StandardMaterial3D.new()
	post_mat.albedo_color = Color(0.24, 0.26, 0.28)
	post_mat.metallic = 0.65
	post_mat.roughness = 0.45
	var green_mat := StandardMaterial3D.new()
	green_mat.albedo_color = Color(0.18, 0.96, 0.42)
	green_mat.emission_enabled = true
	green_mat.emission = Color(0.12, 0.96, 0.36)
	green_mat.emission_energy_multiplier = 2.6
	light_mats.append(green_mat)
	var red_mat := StandardMaterial3D.new()
	red_mat.albedo_color = Color(0.96, 0.16, 0.12)
	red_mat.emission_enabled = true
	red_mat.emission = Color(1.0, 0.14, 0.10)
	red_mat.emission_energy_multiplier = 2.6
	light_mats.append(red_mat)

	var post_m := CylinderMesh.new()
	post_m.top_radius = 0.045; post_m.bottom_radius = 0.065; post_m.height = 0.24; post_m.radial_segments = 6
	var bulb_m := SphereMesh.new()
	bulb_m.radius = 0.095; bulb_m.height = 0.16; bulb_m.radial_segments = 8; bulb_m.rings = 4

	var p_mm := MultiMesh.new(); p_mm.transform_format = MultiMesh.TRANSFORM_3D; p_mm.mesh = post_m; p_mm.instance_count = 20
	var g_mm := MultiMesh.new(); g_mm.transform_format = MultiMesh.TRANSFORM_3D; g_mm.mesh = bulb_m; g_mm.instance_count = 10
	var r_mm := MultiMesh.new(); r_mm.transform_format = MultiMesh.TRANSFORM_3D; r_mm.mesh = bulb_m; r_mm.instance_count = 10
	for i in 10:
		var z := lerpf(-13.5, 13.5, float(i) / 9.0)
		p_mm.set_instance_transform(i, Transform3D(Basis.IDENTITY, Vector3(-720.0, 0.22, z)))
		g_mm.set_instance_transform(i, Transform3D(Basis.IDENTITY, Vector3(-720.0, 0.36, z)))
		p_mm.set_instance_transform(10 + i, Transform3D(Basis.IDENTITY, Vector3(720.0, 0.22, z)))
		r_mm.set_instance_transform(i, Transform3D(Basis.IDENTITY, Vector3(720.0, 0.36, z)))
	for pair in [["ChallThrPosts", p_mm, post_mat], ["ChallThrGreen", g_mm, green_mat], ["ChallEndRed", r_mm, red_mat]]:
		var mmi := MultiMeshInstance3D.new()
		mmi.name = String(pair[0])
		mmi.multimesh = pair[1]
		mmi.material_override = pair[2]
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		enhancer_root.add_child(mmi)


func _attach_hub_terrain3d(airport_node: Node) -> void:
	const T3D_DIR := "res://assets/terrain_data/hub_t3d"
	if not ClassDB.class_exists("Terrain3D") or not DirAccess.dir_exists_absolute(ProjectSettings.globalize_path(T3D_DIR)):
		return
	var t3d = ClassDB.instantiate("Terrain3D")
	t3d.name = "HubTerrain3D"
	t3d.set("region_size", 256)
	t3d.set("vertex_spacing", 4.0)
	t3d.set("collision_mode", 0) # Frozen WorldCollider owns all ground/obstacle collision
	t3d.set("cast_shadows", 0) # Flat terrain does not need to render into directional shadow atlas
	t3d.set("free_editor_textures", false)
	t3d.set("mesh_size", 48)
	t3d.set("mesh_lods", 7)
	t3d.set("data_directory", T3D_DIR)

	var assets = ClassDB.instantiate("Terrain3DAssets")
	var ta = ClassDB.instantiate("Terrain3DTextureAsset")
	ta.set("name", "Grass004")
	ta.set("albedo_texture", tex_grass_lush_alb)
	ta.set("normal_texture", tex_grass_lush_nrm)
	ta.set("uv_scale", 0.08)
	assets.call("set_texture_asset", 0, ta)
	t3d.set("assets", assets)

	var tmat = ClassDB.instantiate("Terrain3DMaterial")
	tmat.set("world_background", 0) # NONE — outer Surroundings_Terrain_Skirt continues beyond 8x5 km
	tmat.set("show_checkered", false)
	tmat.set("shader_override_enabled", true)
	tmat.set("shader_override", sh_t3d_hub)
	t3d.set("material", tmat)
	enhancer_root.add_child(t3d)

	tmat.call("set_shader_param", "ortho_map", tex_hub_ortho)
	tmat.call("set_shader_param", "grass_lush_alb", tex_grass_lush_alb)
	tmat.call("set_shader_param", "grass_lush_nrm", tex_grass_lush_nrm)
	tmat.call("set_shader_param", "grass_lush_rgh", tex_grass_lush_rgh)
	tmat.call("set_shader_param", "grass_dry_alb", tex_grass_dry_alb)
	tmat.call("set_shader_param", "grass_dry_nrm", tex_grass_dry_nrm)
	tmat.call("set_shader_param", "soil_alb", tex_soil_alb)
	tmat.call("set_shader_param", "soil_nrm", tex_soil_nrm)
	tmat.call("set_shader_param", "tile_min_xz", Vector2(-4096.0, -2048.0))
	tmat.call("set_shader_param", "tile_size_xz", Vector2(8192.0, 5120.0))
	tmat.call("update")
	_hide_node_matching(airport_node, "Site_Terrain_Pad")


func _hide_node_matching(node: Node, substr: String) -> void:
	if node is MeshInstance3D and String(node.name).contains(substr):
		(node as MeshInstance3D).visible = false
		return
	for ch in node.get_children():
		_hide_node_matching(ch, substr)


func _flatten_hub_skirt_basin(node: Node) -> void:
	if node is MeshInstance3D and String(node.name).contains("Surroundings_Terrain_Skirt"):
		var mi := node as MeshInstance3D
		if mi.mesh is ArrayMesh:
			var src := mi.mesh.duplicate() as ArrayMesh
			var mdt := MeshDataTool.new()
			if mdt.create_from_surface(src, 0) == OK:
				var xform := mi.global_transform
				var inv := xform.affine_inverse()
				var has_t3d := ClassDB.class_exists("Terrain3D") and DirAccess.dir_exists_absolute(ProjectSettings.globalize_path("res://assets/terrain_data/hub_t3d"))
				for i in mdt.get_vertex_count():
					var wp := xform * mdt.get_vertex(i)
					# Smooth basin covering City North, E/W Approaches, Farmland & full 23 km River Valley
					var dx_b := maxf(0.0, absf(wp.x) - 6300.0)
					var dz_b := 0.0
					if wp.z < -4750.0:
						dz_b = -4750.0 - wp.z
					elif wp.z > 4350.0:
						dz_b = wp.z - 4350.0
					var d_basin := maxf(dx_b, dz_b)
					var d_river := maxf(0.0, maxf(absf(wp.x) - 11700.0, absf(wp.z - 1800.0) - 700.0))
					var d := minf(d_basin, d_river)
					if d < 1400.0:
						var t := clampf(d / 1400.0, 0.0, 1.0)
						var blend := t * t * (3.0 - 2.0 * t)
						wp.y = lerpf(-0.04, wp.y, blend)
					# Organic coastal shoreline taper around Hub outer rim (no square edge in ocean)
					var coast_w := 1.0
					var x_coast := 11750.0 + 480.0 * sin(wp.z * 0.00048) + 260.0 * cos(wp.z * 0.0011)
					var w_coast := -11950.0 + 420.0 * sin(wp.z * 0.00053 + 1.2) + 220.0 * cos(wp.z * 0.0010)
					var n_coast := -11850.0 + 440.0 * sin(wp.x * 0.00050 + 2.3) + 240.0 * cos(wp.x * 0.00095)
					var s_coast := 11850.0 + 440.0 * sin(wp.x * 0.00046 - 0.8) + 240.0 * cos(wp.x * 0.00105)
					if absf(wp.z - 1800.0) < 1200.0:
						x_coast = maxf(x_coast, 11750.0)
					var edge_d := minf(
						minf(x_coast - wp.x, wp.x - w_coast),
						minf(s_coast - wp.z, wp.z - n_coast)
					)
					if edge_d < 2200.0:
						var te_s := clampf(edge_d / 2200.0, 0.0, 1.0)
						coast_w = te_s * te_s * (3.0 - 2.0 * te_s)
						wp.y = lerpf(-3.8, wp.y, coast_w)
					# Recess old flat skirt safely beneath Terrain3D inside the 8x5 km tile
					if has_t3d and absf(wp.x) < 3860.0 and wp.z > -1820.0 and wp.z < 2840.0:
						wp.y = -2.8
					mdt.set_vertex(i, inv * wp)
				var out_mesh := ArrayMesh.new()
				mdt.commit_to_surface(out_mesh)
				var st := SurfaceTool.new()
				st.create_from(out_mesh, 0)
				st.generate_normals()
				mi.mesh = st.commit()
		return
	for child in node.get_children():
		_flatten_hub_skirt_basin(child)


func _load_river_farmland() -> void:
	const RIVER_PATH := "res://assets/World_River_Farmland_v1.glb"
	if not ResourceLoader.exists(RIVER_PATH):
		return
	var packed := load(RIVER_PATH) as PackedScene
	if packed == null:
		return
	var inst := packed.instantiate()
	inst.name = "World_River_Farmland_v1"
	enhancer_root.add_child(inst)
	_apply_river_fixups(inst)


func _apply_river_fixups(node: Node) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		var n := String(mi.name)
		if n.begins_with("Water_") or n == "River_Banks" or n == "Farmland_Parcels":
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if n == "Farmland_Parcels":
			# Real USGS orthoimagery on HubTerrain3D replaces flat pastel quads
			mi.visible = false
			return
		if n == "Farmland_Parcels" and mi.mesh != null:
			for s in mi.mesh.get_surface_count():
				var fmat := mi.mesh.surface_get_material(s)
				if fmat is BaseMaterial3D:
					var fdup := fmat.duplicate() as StandardMaterial3D
					fdup.vertex_color_use_as_albedo = true
					fdup.vertex_color_is_srgb = true
					fdup.roughness = 0.90
					mi.set_surface_override_material(s, fdup)
		if n.begins_with("Water_") and sh_water != null:
			var wm := ShaderMaterial.new()
			wm.shader = sh_water
			wm.set_shader_parameter("normal_map_a", tex_water_nrm)
			if n.begins_with("Water_Pond_"):
				wm.set_shader_parameter("uv_tile", 1.5)
				wm.set_shader_parameter("flow_speed", 0.008)
			mi.material_override = wm
			water_mats.append(wm)
		elif n == "Lights_Bridge_LEDs":
			mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			if mi.mesh != null:
				for s in mi.mesh.get_surface_count():
					var mat := mi.mesh.surface_get_material(s)
					if mat is BaseMaterial3D:
						var dup := mat.duplicate() as StandardMaterial3D
						dup.emission_enabled = true
						mi.set_surface_override_material(s, dup)
						city_led_mats.append(dup)
	for child in node.get_children():
		_apply_river_fixups(child)


func _load_river_samples() -> void:
	const META_PATH := "res://assets/world_colliders/water_metadata.json"
	if not FileAccess.file_exists(META_PATH):
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(META_PATH))
	if not (parsed is Dictionary):
		return
	var pts: Variant = parsed.get("river_spline_godot", [])
	if pts is Array:
		for i in pts.size():
			var row: Variant = pts[i]
			if row is Dictionary:
				var px: float = float(row.get("x", 0.0))
				var pz: float = float(row.get("z", 0.0))
				var hw: float = float(row.get("width_m", 160.0)) * 0.5
				if absf(px) < 4800.0:
					_river_samples.append(Vector3(px, pz, hw + 45.0))


func _apply_city_north_fixups(node: Node) -> void:
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		var n := String(mi.name)
		if n.ends_with("_asphalt") or n.ends_with("_plaza"):
			mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if mi.mesh != null:
			for s in mi.mesh.get_surface_count():
				var mat := mi.mesh.surface_get_material(s)
				if mat is BaseMaterial3D:
					var mname := String(mat.resource_name)
					if mname == "Mat_Tower_Facade_Glass" or mname == "Mat_Water_Glass":
						var gdup := mat.duplicate() as BaseMaterial3D
						gdup.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_DEPTH_PRE_PASS
						mi.set_surface_override_material(s, gdup)
					elif mname == "Mat_Concrete_Industrial" or mname == "Mat_Concrete_Infra":
						var cdup := StandardMaterial3D.new()
						cdup.albedo_color = Color(0.74, 0.73, 0.71)
						cdup.albedo_texture = tex_dirty_conc_alb
						cdup.normal_enabled = tex_dirty_conc_nrm != null
						cdup.normal_texture = tex_dirty_conc_nrm
						cdup.normal_scale = 0.60
						cdup.roughness = 0.88
						cdup.roughness_texture = tex_dirty_conc_rgh
						cdup.uv1_triplanar = true
						cdup.uv1_world_triplanar = true
						cdup.uv1_scale = Vector3(0.055, 0.055, 0.055)
						cdup.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
						mi.set_surface_override_material(s, cdup)
					elif mname == "Mat_Asphalt_Road":
						var adup := StandardMaterial3D.new()
						adup.albedo_color = Color(0.78, 0.79, 0.82)
						adup.albedo_texture = tex_asph02_alb
						adup.normal_enabled = tex_asph02_nrm != null
						adup.normal_texture = tex_asph02_nrm
						adup.normal_scale = 0.50
						adup.roughness = 0.86
						adup.roughness_texture = tex_asph02_rgh
						adup.uv1_triplanar = true
						adup.uv1_world_triplanar = true
						adup.uv1_scale = Vector3(0.075, 0.075, 0.075)
						adup.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
						mi.set_surface_override_material(s, adup)
					elif mname == "Mat_Solar_PV":
						var sdup := mat.duplicate() as StandardMaterial3D
						sdup.albedo_color = Color(0.14, 0.21, 0.36)
						sdup.metallic = 0.28
						sdup.roughness = 0.28
						mi.set_surface_override_material(s, sdup)
					elif mname == "Lights_Tower_Windows" or mname == "Lights_Approach_Windows":
						var wdup := mat.duplicate() as StandardMaterial3D
						wdup.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
						wdup.depth_draw_mode = BaseMaterial3D.DEPTH_DRAW_DISABLED
						wdup.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
						wdup.emission_enabled = true
						mi.set_surface_override_material(s, wdup)
						city_window_mats.append(wdup)
						if not city_window_nodes.has(mi):
							city_window_nodes.append(mi)
					elif mname == "Lights_Aviation_Red":
						mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
						var rdup := mat.duplicate() as StandardMaterial3D
						rdup.emission_enabled = true
						mi.set_surface_override_material(s, rdup)
						city_beacon_mats.append(rdup)
					elif mname == "Lights_Interchange_LEDs" or mname == "Lights_Road_LEDs" or mname == "Lights_Stadium_Ring":
						mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
						var ldup := mat.duplicate() as StandardMaterial3D
						ldup.emission_enabled = true
						mi.set_surface_override_material(s, ldup)
						city_led_mats.append(ldup)
					elif mname.begins_with("Lights_"):
						var odup := mat.duplicate() as StandardMaterial3D
						odup.emission_enabled = true
						mi.set_surface_override_material(s, odup)
						light_mats.append(odup)
	for child in node.get_children():
		_apply_city_north_fixups(child)


func _hide_cone_trees_and_upgrade_materials(node: Node) -> void:
	var nname := String(node.name)
	for pref in CONE_TREE_PREFIXES:
		if nname.begins_with(pref):
			if node is Node3D:
				(node as Node3D).visible = false
			return

	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if nname.contains("Site_Terrain_Pad") or nname.contains("Surroundings_Terrain_Skirt"):
			var gm := ShaderMaterial.new()
			gm.shader = sh_grass
			gm.set_shader_parameter("grass_lush_alb", tex_grass_lush_alb)
			gm.set_shader_parameter("grass_lush_nrm", tex_grass_lush_nrm)
			gm.set_shader_parameter("grass_lush_rgh", tex_grass_lush_rgh)
			gm.set_shader_parameter("grass_dry_alb", tex_grass_dry_alb)
			gm.set_shader_parameter("grass_dry_nrm", tex_grass_dry_nrm)
			gm.set_shader_parameter("soil_alb", tex_soil_alb)
			if nname.contains("Skirt"):
				gm.set_shader_parameter("macro_scale", 0.0022)
				gm.set_shader_parameter("detail_scale", 0.032)
				gm.set_shader_parameter("macro_tint_lush", Color(0.80, 0.88, 0.72))
				gm.set_shader_parameter("macro_tint_dry", Color(0.92, 0.86, 0.72))
			mi.material_override = gm
		elif nname.contains("Runway_09_27_Surface"):
			var am := ShaderMaterial.new()
			am.shader = sh_asphalt
			am.set_shader_parameter("asphalt_alb", tex_asph_alb)
			am.set_shader_parameter("asphalt_nrm", tex_asph_nrm)
			am.set_shader_parameter("asphalt_rgh", tex_asph_rgh)
			am.set_shader_parameter("base_color", Color(0.145, 0.152, 0.164))
			am.set_shader_parameter("wear_strength", 0.78)
			am.set_shader_parameter("is_runway", true)
			am.set_shader_parameter("rwy_z", active_rwy_z)
			am.set_shader_parameter("rwy_half_len", 1500.0 if active_rwy_z > 225.0 else 480.0)
			mi.material_override = am
		elif nname.contains("Taxiway_Network_Asphalt") or nname.contains("Runway_Shoulders_BlastPads"):
			var tm := ShaderMaterial.new()
			tm.shader = sh_asphalt
			tm.set_shader_parameter("asphalt_alb", tex_asph_alb)
			tm.set_shader_parameter("asphalt_nrm", tex_asph_nrm)
			tm.set_shader_parameter("asphalt_rgh", tex_asph_rgh)
			tm.set_shader_parameter("base_color", Color(0.175, 0.182, 0.194))
			tm.set_shader_parameter("wear_strength", 0.32)
			tm.set_shader_parameter("is_runway", false)
			tm.set_shader_parameter("rwy_z", active_rwy_z)
			mi.material_override = tm
		elif nname.contains("Runway_ICAO_Markings_White"):
			var pm := ShaderMaterial.new()
			pm.shader = sh_paint
			pm.set_shader_parameter("use_tex", false)
			pm.set_shader_parameter("paint_color", Color(0.75, 0.74, 0.70))
			pm.set_shader_parameter("wear_amount", 0.42)
			pm.set_shader_parameter("rwy_z", active_rwy_z)
			pm.set_shader_parameter("rwy_half_len", 1500.0 if active_rwy_z > 225.0 else 480.0)
			mi.material_override = pm
		elif nname.contains("Runway_Numeral_09") or nname.contains("Runway_Numeral_27"):
			var old_mat := mi.get_active_material(0)
			if old_mat is StandardMaterial3D and (old_mat as StandardMaterial3D).albedo_texture != null:
				var nm := ShaderMaterial.new()
				nm.shader = sh_paint
				nm.set_shader_parameter("use_tex", true)
				nm.set_shader_parameter("base_tex", (old_mat as StandardMaterial3D).albedo_texture)
				nm.set_shader_parameter("wear_amount", 0.38)
				nm.set_shader_parameter("rwy_z", active_rwy_z)
				nm.set_shader_parameter("rwy_half_len", 1500.0 if active_rwy_z > 225.0 else 480.0)
				mi.material_override = nm
		else:
			for pref in GLB_LIGHT_PREFIXES:
				if nname.begins_with(pref):
					var scnt := mi.mesh.get_surface_count() if mi.mesh != null else 0
					for si in scnt:
						var lmat := mi.get_active_material(si)
						if lmat is StandardMaterial3D:
							var dup := (lmat as StandardMaterial3D).duplicate() as StandardMaterial3D
							dup.emission_enabled = true
							if dup.emission.get_luminance() < 0.05:
								dup.emission = dup.albedo_color
							mi.set_surface_override_material(si, dup)
							light_mats.append(dup)
					break

	for child in node.get_children():
		_hide_cone_trees_and_upgrade_materials(child)


# --- Deterministic hash/noise helpers ---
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


func _ridged_fbm(x: float, z: float, octs: int) -> float:
	var sum := 0.0
	var amp := 0.55
	var freq := 1.0
	for _i in octs:
		var n := _vnoise(x * freq, z * freq)
		var ridge := 1.0 - absf(n * 2.0 - 1.0)
		sum += ridge * ridge * amp
		freq *= 2.12
		amp *= 0.48
	return sum


# --- 360-degree 3-layer distant mountain range ---
func _build_mountains(is_hub: bool) -> void:
	var layers := [
		{"r_in": 4400.0, "r_out": 6400.0, "h": 265.0, "freq": 0.00085, "c_low": Color(0.16, 0.27, 0.14), "c_high": Color(0.30, 0.36, 0.32), "seed": 1.3},
		{"r_in": 6200.0, "r_out": 9400.0, "h": 465.0, "freq": 0.00058, "c_low": Color(0.24, 0.33, 0.30), "c_high": Color(0.42, 0.49, 0.54), "seed": 5.7},
		{"r_in": 9200.0, "r_out": 13500.0, "h": 680.0, "freq": 0.00044, "c_low": Color(0.34, 0.44, 0.52), "c_high": Color(0.54, 0.62, 0.70), "seed": 11.2},
	] if is_hub else [
		{"r_in": 2000.0, "r_out": 3100.0, "h": 155.0, "freq": 0.0011, "c_low": Color(0.16, 0.27, 0.14), "c_high": Color(0.29, 0.35, 0.31), "seed": 2.1},
		{"r_in": 2900.0, "r_out": 4600.0, "h": 295.0, "freq": 0.00075, "c_low": Color(0.24, 0.33, 0.30), "c_high": Color(0.42, 0.49, 0.54), "seed": 7.4},
		{"r_in": 4400.0, "r_out": 6800.0, "h": 440.0, "freq": 0.00055, "c_low": Color(0.34, 0.44, 0.52), "c_high": Color(0.54, 0.62, 0.70), "seed": 13.8},
	]

	var seg_a := 192
	var seg_r := 10
	for li in layers.size():
		var L: Dictionary = layers[li]
		var st := SurfaceTool.new()
		st.begin(Mesh.PRIMITIVE_TRIANGLES)
		var r_in := float(L["r_in"])
		var r_out := float(L["r_out"])
		var max_h := float(L["h"])
		var freq := float(L["freq"])
		var seed_off := float(L["seed"])
		var c_low: Color = L["c_low"]
		var c_high: Color = L["c_high"]

		var grid: Array = []
		var cols: Array = []
		for ri in (seg_r + 1):
			var u := float(ri) / float(seg_r)
			var r := lerpf(r_in, r_out, u)
			var bell := sin(u * PI)
			var row_v: Array = []
			var row_c: Array = []
			for ai in (seg_a + 1):
				var ang := (float(ai) / float(seg_a)) * TAU
				var wx := cos(ang) * r
				var wz := sin(ang) * r
				# Lower ridges along E/W runway corridor AND carve scenic river-valley gap (z~1900) so no wall slices across the river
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
				var n_macro := _ridged_fbm(wx * freq + seed_off, wz * freq - seed_off, 5)
				var n_spur := _ridged_fbm(wx * freq * 2.4 - seed_off * 1.7, wz * freq * 2.4 + seed_off * 1.1, 3)
				var n := clampf(n_macro * 0.78 + n_spur * 0.30, 0.0, 1.15)
				var ridge_env := pow(bell, 0.78)
				var h := (max_h * (0.20 + 0.96 * n) * ridge_env * valley * river_cut * east_cut) - 6.0
				row_v.append(Vector3(wx, h, wz))
				var ct := clampf(h / (max_h * 0.72), 0.0, 1.0)
				row_c.append(c_low.lerp(c_high, ct))
			grid.append(row_v)
			cols.append(row_c)

		for ri in seg_r:
			for ai in seg_a:
				var p00: Vector3 = grid[ri][ai]
				var p10: Vector3 = grid[ri + 1][ai]
				var p11: Vector3 = grid[ri + 1][ai + 1]
				var p01: Vector3 = grid[ri][ai + 1]
				var c00: Color = cols[ri][ai]
				var c10: Color = cols[ri + 1][ai]
				var c11: Color = cols[ri + 1][ai + 1]
				var c01: Color = cols[ri][ai + 1]
				st.set_color(c00); st.add_vertex(p00)
				st.set_color(c01); st.add_vertex(p01)
				st.set_color(c11); st.add_vertex(p11)
				st.set_color(c00); st.add_vertex(p00)
				st.set_color(c11); st.add_vertex(p11)
				st.set_color(c10); st.add_vertex(p10)

		st.generate_normals()
		var mi := MeshInstance3D.new()
		mi.name = "Mountains_Layer_%d" % li
		mi.mesh = st.commit()
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if tex_cliff_alb != null:
			var sh_mtn := Shader.new()
			sh_mtn.code = """
shader_type spatial;
render_mode cull_disabled;
uniform sampler2D rock_alb : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
varying vec3 v_wp;
varying vec3 v_wn;
void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}
vec2 upack(vec3 n) { return n.xy * 2.0 - 1.0; }
void fragment() {
	vec3 wn = abs(normalize(v_wn));
	vec3 w = pow(wn, vec3(3.0));
	w /= max(w.x + w.y + w.z, 0.0001);
	mat2 r1 = mat2(vec2(0.57, -0.82), vec2(0.82, 0.57));
	mat2 r2 = mat2(vec2(0.36, -0.93), vec2(0.93, 0.36));
	vec2 ux1 = r1 * (v_wp.zy * 0.00055);
	vec2 uy1 = r1 * (v_wp.xz * 0.00055);
	vec2 uz1 = r1 * (v_wp.xy * 0.00055);
	vec2 ux2 = r2 * (v_wp.zy * 0.00135) + vec2(0.37, 0.61);
	vec2 uy2 = r2 * (v_wp.xz * 0.00135) + vec2(0.37, 0.61);
	vec2 uz2 = r2 * (v_wp.xy * 0.00135) + vec2(0.37, 0.61);
	vec3 c1 = texture(rock_alb, ux1).rgb * w.x + texture(rock_alb, uy1).rgb * w.y + texture(rock_alb, uz1).rgb * w.z;
	vec3 c2 = texture(rock_alb, ux2).rgb * w.x + texture(rock_alb, uy2).rgb * w.y + texture(rock_alb, uz2).rgb * w.z;
	// Desaturate terracotta cliff albedo to neutral rock grain so vertex green/slate stays true
	float lum = dot(mix(c1, c2, 0.45), vec3(0.2126, 0.7152, 0.0722));
	float rock_mod = clamp(0.76 + (lum - 0.145) * 2.8, 0.42, 1.38);
	vec3 vlin = pow(max(COLOR.rgb, vec3(0.0)), vec3(2.2));
	ALBEDO = vlin * rock_mod;
	vec2 n1 = upack(texture(rock_nrm, ux1).rgb) * w.x + upack(texture(rock_nrm, uy1).rgb) * w.y + upack(texture(rock_nrm, uz1).rgb) * w.z;
	vec2 n2 = upack(texture(rock_nrm, ux2).rgb) * w.x + upack(texture(rock_nrm, uy2).rgb) * w.y + upack(texture(rock_nrm, uz2).rgb) * w.z;
	vec2 np = mix(n1, n2, 0.45) * 0.42;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(np.x, 0.0, np.y, 0.0)).xyz);
	ROUGHNESS = 0.94;
	SPECULAR = 0.08;
}
"""
			var smat := ShaderMaterial.new()
			smat.shader = sh_mtn
			smat.set_shader_parameter("rock_alb", tex_cliff_alb)
			if tex_cliff_nrm != null:
				smat.set_shader_parameter("rock_nrm", tex_cliff_nrm)
			mi.material_override = smat
		else:
			var mat := StandardMaterial3D.new()
			mat.vertex_color_use_as_albedo = true
			mat.vertex_color_is_srgb = true
			mat.roughness = 0.94
			mat.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
			mat.cull_mode = BaseMaterial3D.CULL_DISABLED
			mi.material_override = mat
		enhancer_root.add_child(mi)


# --- Geometry builders for instanced trunks & botanical leaf cards ---
func _build_trunk_mesh(height: float, r_base: float, r_top: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var sides := 6
	for i in sides:
		var a0 := (float(i) / sides) * TAU
		var a1 := (float(i + 1) / sides) * TAU
		var p0 := Vector3(cos(a0) * r_base, -0.25, sin(a0) * r_base)
		var p1 := Vector3(cos(a1) * r_base, -0.25, sin(a1) * r_base)
		var t0 := Vector3(cos(a0) * r_top, height, sin(a0) * r_top)
		var t1 := Vector3(cos(a1) * r_top, height, sin(a1) * r_top)
		st.set_normal(Vector3(cos(a0), 0.12, sin(a0)).normalized()); st.add_vertex(p0)
		st.set_normal(Vector3(cos(a1), 0.12, sin(a1)).normalized()); st.add_vertex(p1)
		st.set_normal(Vector3(cos(a1), 0.12, sin(a1)).normalized()); st.add_vertex(t1)
		st.set_normal(Vector3(cos(a0), 0.12, sin(a0)).normalized()); st.add_vertex(p0)
		st.set_normal(Vector3(cos(a1), 0.12, sin(a1)).normalized()); st.add_vertex(t1)
		st.set_normal(Vector3(cos(a0), 0.12, sin(a0)).normalized()); st.add_vertex(t0)
	return st.commit()


func _add_card(st: SurfaceTool, xf: Transform3D, w: float, h: float) -> void:
	var hw := w * 0.5
	var p0 := xf * Vector3(-hw, 0.0, 0.0)
	var p1 := xf * Vector3(hw, 0.0, 0.0)
	var p2 := xf * Vector3(hw, h, 0.0)
	var p3 := xf * Vector3(-hw, h, 0.0)
	var n := (xf.basis * Vector3(0.0, 0.2, 1.0)).normalized()
	st.set_normal(n); st.set_uv(Vector2(0, 1)); st.add_vertex(p0)
	st.set_normal(n); st.set_uv(Vector2(1, 1)); st.add_vertex(p1)
	st.set_normal(n); st.set_uv(Vector2(1, 0)); st.add_vertex(p2)
	st.set_normal(n); st.set_uv(Vector2(0, 1)); st.add_vertex(p0)
	st.set_normal(n); st.set_uv(Vector2(1, 0)); st.add_vertex(p2)
	st.set_normal(n); st.set_uv(Vector2(0, 0)); st.add_vertex(p3)


func _build_broadleaf_crown_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rng := RandomNumberGenerator.new()
	rng.seed = 420
	# 9 full overlapping cluster cards starting low for lush rounded canopy silhouette
	for i in 6:
		var yaw := (float(i) / 6.0) * TAU + rng.randf_range(-0.20, 0.20)
		var tilt := rng.randf_range(-0.30, 0.30)
		var off := Vector3(cos(yaw) * 0.72, 1.5 + rng.randf_range(-0.2, 0.8), sin(yaw) * 0.72)
		var b := Basis.from_euler(Vector3(tilt, yaw, rng.randf_range(-0.18, 0.18)))
		_add_card(st, Transform3D(b, off), rng.randf_range(6.8, 8.6), rng.randf_range(6.4, 8.2))
	# Upper dome cross cards
	for i in 3:
		var b := Basis.from_euler(Vector3(0.68, float(i) * TAU / 3.0 + 0.35, 0.0))
		_add_card(st, Transform3D(b, Vector3(0.0, 4.6, 0.0)), 7.6, 6.8)
	return st.commit()


func _build_pine_crown_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	# Full tiered evergreen boughs starting low (lush forest wall, NEVER sticks or cones!)
	var tiers := [
		{"y": 1.4, "w": 6.8, "h": 4.2, "count": 4, "tilt": 0.60},
		{"y": 3.5, "w": 5.8, "h": 3.8, "count": 4, "tilt": 0.54},
		{"y": 5.6, "w": 4.6, "h": 3.3, "count": 4, "tilt": 0.46},
		{"y": 7.6, "w": 3.4, "h": 2.9, "count": 3, "tilt": 0.36},
		{"y": 9.4, "w": 2.2, "h": 2.4, "count": 2, "tilt": 0.22},
	]
	for ti in tiers.size():
		var t: Dictionary = tiers[ti]
		var cnt := int(t["count"])
		for i in cnt:
			var yaw := (float(i) / cnt) * TAU + float(ti) * 0.65
			var b := Basis.from_euler(Vector3(float(t["tilt"]), yaw, 0.0))
			_add_card(st, Transform3D(b, Vector3(0.0, float(t["y"]), 0.0)), float(t["w"]), float(t["h"]))
	return st.commit()


func _build_bush_mesh() -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for i in 4:
		var yaw := (float(i) / 4.0) * TAU + 0.2
		var b := Basis.from_euler(Vector3(0.24, yaw, 0.0))
		_add_card(st, Transform3D(b, Vector3(0.0, -0.25, 0.0)), 3.2, 2.4)
	return st.commit()


func _is_clear_zone(x: float, z: float, is_hub: bool) -> bool:
	if is_hub:
		# Airport perimeter + full 3000 m runway + terminal + parking
		if absf(x) < 1820.0 and z > -320.0 and z < 480.0:
			return true
		# Wide obstacle-free ILS approach / departure corridor past Runway 09 & 27
		if absf(x) < 4200.0 and z > 70.0 and z < 420.0:
			return true
		# Highway corridor straight north of terminal (Blender +Y -> Godot -Z)
		if absf(x) < 45.0 and z < -280.0 and z > -5400.0:
			return true
		# World_City_North_v1 zones (interchange + metro, logistics/hotels, tech park, downtown skyline)
		if absf(x) < 220.0 and z < -430.0 and z > -1080.0:
			return true
		if absf(x) < 1300.0 and z < -450.0 and z > -940.0:
			return true
		if absf(x) < 1500.0 and z < -1050.0 and z > -2120.0:
			return true
		if absf(x) < 1360.0 and z < -2400.0 and z > -4250.0:
			return true
		# World_Approaches_EW_v1 footprints (solar farm, stadium, dist hub, industrial, clarifiers, apartments, sports)
		if x > -2850.0 and x < -2100.0 and z > 520.0 and z < 980.0:
			return true
		if Vector2(x + 3800.0, z - 1150.0).length() < 160.0:
			return true
		if x > -4250.0 and x < -3350.0 and z > -690.0 and z < -120.0:
			return true
		if x > 2100.0 and x < 3350.0 and z > 500.0 and z < 1080.0:
			return true
		if x > 2400.0 and x < 2700.0 and z > -460.0 and z < -180.0:
			return true
		if x > 2850.0 and x < 4850.0 and z > -1180.0 and z < -150.0:
			return true
		if x > 4420.0 and x < 4780.0 and z > 820.0 and z < 1160.0:
			return true
		for rs in _river_samples:
			if absf(x - rs.x) < 110.0 and absf(z - rs.y) < rs.z:
				return true
		return false
	else:
		# Modern_Airport_v2 perimeter + 960 m runway + terminal + parking
		if absf(x) < 620.0 and z > -265.0 and z < 405.0:
			return true
		# Wide obstacle-free approach / departure corridor
		if absf(x) < 2200.0 and z > 55.0 and z < 365.0:
			return true
		# Landside highway corridor
		if absf(x) < 35.0 and z < -240.0 and z > -3200.0:
			return true
		return false


func _make_foliage_mat(tex: Texture2D, wind: float, cutoff: float, normal_lift := 0.62) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = sh_foliage
	m.set_shader_parameter("foliage_tex", tex)
	m.set_shader_parameter("wind_strength", wind)
	m.set_shader_parameter("alpha_cutoff", cutoff)
	m.set_shader_parameter("normal_lift", normal_lift)
	return m


func _emit_chunked_mm(prefix: String, mesh: Mesh, mat: Material, xforms: Array[Transform3D], colors: Array[Color], cell_sz: float, vis_end: float) -> void:
	if xforms.is_empty():
		return
	var buckets := {}
	for i in xforms.size():
		var p := xforms[i].origin
		var key := Vector2i(floori(p.x / cell_sz), floori(p.z / cell_sz))
		if not buckets.has(key):
			buckets[key] = [[], []]
		buckets[key][0].append(xforms[i])
		buckets[key][1].append(colors[i])

	for key in buckets.keys():
		var b_xf: Array = buckets[key][0]
		var b_col: Array = buckets[key][1]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.mesh = mesh
		mm.instance_count = b_xf.size()
		for j in b_xf.size():
			mm.set_instance_transform(j, b_xf[j])
			mm.set_instance_color(j, b_col[j])
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "%s_%d_%d" % [prefix, key.x, key.y]
		mmi.multimesh = mm
		mmi.material_override = mat
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if vis_end > 0.0:
			mmi.visibility_range_end = vis_end
			mmi.visibility_range_end_margin = vis_end * 0.15
		enhancer_root.add_child(mmi)


func _sample_ortho_wood_score(img: Image, x: float, z: float) -> float:
	if img == null:
		return 0.0
	var u := clampf((x + 4096.0) / 8192.0, 0.002, 0.998)
	var v := clampf((z + 2048.0) / 5120.0, 0.002, 0.998)
	var iw := img.get_width()
	var ih := img.get_height()
	var px := clampi(int(u * float(iw)), 2, iw - 3)
	var py := clampi(int(v * float(ih)), 2, ih - 3)
	var c := img.get_pixel(px, py)
	var lum := 0.299 * c.r + 0.587 * c.g + 0.114 * c.b
	# Dark green woodlots & natural vegetation pockets
	var exg := c.g - 0.5 * (c.r + c.b)
	var wood := clampf((exg - 0.012) * 8.0, 0.0, 1.0) * (1.0 - smoothstep(0.28, 0.44, lum))
	# Field-boundary hedgerow / windbreak edges from real ortho gradient
	var cx := img.get_pixel(px + 2, py)
	var cy := img.get_pixel(px, py + 2)
	var lx := 0.299 * cx.r + 0.587 * cx.g + 0.114 * cx.b
	var ly := 0.299 * cy.r + 0.587 * cy.g + 0.114 * cy.b
	var edge := smoothstep(0.032, 0.095, Vector2(lx - lum, ly - lum).length())
	return clampf(maxf(wood * 0.92, edge * 0.85), 0.0, 1.0)


func _build_forest(is_hub: bool) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 202612

	var max_r := 4200.0 if is_hub else 2200.0
	var cluster_seeds := 6800 if is_hub else 4400
	var cell_sz := 1100.0 if is_hub else 650.0

	var ortho_img: Image = null
	if is_hub and tex_hub_ortho != null:
		var raw_img := tex_hub_ortho.get_image()
		if raw_img != null:
			ortho_img = raw_img.duplicate() as Image
			if ortho_img.is_compressed():
				ortho_img.decompress()

	var b_xfs: Array[Transform3D] = []
	var b_cols: Array[Color] = []
	var b_trunks: Array[Transform3D] = []
	var b_tcols: Array[Color] = []

	var p_xfs: Array[Transform3D] = []
	var p_cols: Array[Color] = []
	var p_trunks: Array[Transform3D] = []
	var p_tcols: Array[Color] = []

	var s_xfs: Array[Transform3D] = []
	var s_cols: Array[Color] = []
	tree_colliders.clear()

	var bark_col := Color(0.24, 0.19, 0.14)
	# Seed imagery-driven woodlot clumps, hedgerows & riparian strips (zero lone dotty farmland trees)
	for _s in cluster_seeds:
		var u := pow(rng.randf(), 0.72)
		var r := lerpf(320.0 if not is_hub else 430.0, max_r, u)
		var ang := rng.randf_range(0.0, TAU)
		var cx := cos(ang) * r
		var cz := sin(ang) * r
		if _is_clear_zone(cx, cz, is_hub):
			continue

		var density := 0.0
		if is_hub:
			var near_river := false
			for rs in _river_samples:
				if absf(cx - rs.x) < 160.0 and absf(cz - rs.y) < rs.z + 115.0:
					near_river = true
					break
			var in_tile := absf(cx) < 4050.0 and cz > -2000.0 and cz < 3000.0
			var ortho_w := _sample_ortho_wood_score(ortho_img, cx, cz) if in_tile else 0.0
			var grove_n := _vnoise(cx * 0.0038 + 3.1, cz * 0.0038 - 1.9)
			var hedge_band := 1.0 if (absf(cz - 52.0) < 58.0 or absf(cz - 440.0) < 58.0) and absf(cx) < 4050.0 else 0.0
			var park_belt := 0.82 if (cz < -2120.0 and cz > -2410.0 and absf(cx) < 1450.0 and grove_n > 0.34) else 0.0
			density = maxf(maxf(ortho_w, park_belt), 0.92 if near_river else (0.78 * hedge_band))
			if not in_tile:
				density = maxf(density, smoothstep(0.36, 0.68, grove_n))
			if density < 0.24:
				continue
		else:
			var grove_g := _vnoise(cx * 0.0055 + 2.3, cz * 0.0055 - 1.4)
			if grove_g < 0.34:
				continue
			density = clampf((grove_g - 0.25) * 1.5, 0.38, 1.0)

		var trees_in_clump := rng.randi_range(4, 7 if density > 0.60 else 5)
		var spread := rng.randf_range(12.0, 26.0)
		var clump_pine := rng.randf() < 0.34
		for k in trees_in_clump:
			var a := rng.randf_range(0.0, TAU)
			var d := sqrt(rng.randf()) * spread
			var x := cx + cos(a) * d
			var z := cz + sin(a) * d
			if _is_clear_zone(x, z, is_hub):
				continue
			var pos := Vector3(x, -0.05, z)
			var yaw := rng.randf_range(0.0, TAU)
			var pick := rng.randf()
			var is_edge := k >= trees_in_clump - 2
			if is_edge and pick < 0.58:
				var sc_b := rng.randf_range(0.85, 1.75)
				s_xfs.append(Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3(sc_b, sc_b * rng.randf_range(0.68, 1.1), sc_b)), pos))
				s_cols.append(Color.from_hsv(rng.randf_range(0.20, 0.29), rng.randf_range(0.22, 0.32), rng.randf_range(0.46, 0.66)))
			elif not clump_pine and pick < 0.78:
				var sc := rng.randf_range(1.05, 2.20)
				var sy := sc * rng.randf_range(0.88, 1.24)
				var xf := Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3(sc, sy, sc)), pos)
				b_xfs.append(xf)
				b_trunks.append(xf)
				b_cols.append(Color.from_hsv(rng.randf_range(0.19, 0.30), rng.randf_range(0.20, 0.32), rng.randf_range(0.48, 0.70)))
				b_tcols.append(bark_col)
				tree_colliders.append([snappedf(x, 0.1), snappedf(z, 0.1), snappedf(0.35 * sc, 0.05), snappedf(3.6 * sc, 0.1), snappedf(9.2 * sy, 0.1), 0])
			else:
				var sc := rng.randf_range(1.05, 2.35)
				var sy := sc * rng.randf_range(0.95, 1.38)
				var xf := Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3(sc, sy, sc)), pos)
				p_xfs.append(xf)
				p_trunks.append(xf)
				p_cols.append(Color.from_hsv(rng.randf_range(0.28, 0.36), rng.randf_range(0.18, 0.29), rng.randf_range(0.42, 0.62)))
				p_tcols.append(bark_col)
				tree_colliders.append([snappedf(x, 0.1), snappedf(z, 0.1), snappedf(0.32 * sc, 0.05), snappedf(2.9 * sc, 0.1), snappedf(11.4 * sy, 0.1), 1])

	var bark_mat := StandardMaterial3D.new()
	bark_mat.albedo_color = Color(1, 1, 1)
	bark_mat.vertex_color_use_as_albedo = true
	bark_mat.roughness = 0.92

	var mat_b := _make_foliage_mat(tex_broadleaf, 0.16, 0.42)
	var mat_p := _make_foliage_mat(tex_pine, 0.12, 0.40)
	var mat_s := _make_foliage_mat(tex_broadleaf, 0.08, 0.42)

	_emit_chunked_mm("Trunks_Broad", _build_trunk_mesh(3.9, 0.32, 0.16), bark_mat, b_trunks, b_tcols, cell_sz, 2600.0)
	_emit_chunked_mm("Crown_Broad", _build_broadleaf_crown_mesh(), mat_b, b_xfs, b_cols, cell_sz, 4800.0 if is_hub else 3200.0)
	_emit_chunked_mm("Trunks_Pine", _build_trunk_mesh(9.2, 0.30, 0.08), bark_mat, p_trunks, p_tcols, cell_sz, 2600.0)
	_emit_chunked_mm("Crown_Pine", _build_pine_crown_mesh(), mat_p, p_xfs, p_cols, cell_sz, 5200.0 if is_hub else 3400.0)
	_emit_chunked_mm("Bushes", _build_bush_mesh(), mat_s, s_xfs, s_cols, cell_sz, 2200.0)


func _build_edge_grass_tufts(is_hub: bool) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 8842
	var half_x := 1540.0 if is_hub else 520.0
	var rwy_z := 240.0 if is_hub else 210.0
	var count := 4200 if is_hub else 2800

	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	_add_card(st, Transform3D(Basis.IDENTITY, Vector3.ZERO), 0.72, 0.46)
	_add_card(st, Transform3D(Basis(Vector3.UP, PI * 0.5), Vector3.ZERO), 0.72, 0.46)
	var mesh := st.commit()
	var mat := _make_foliage_mat(tex_tuft, 0.06, 0.38, 0.15)

	var xfs: Array[Transform3D] = []
	var cols: Array[Color] = []
	var turnoffs := [[-1505.0, -1450.0], [-550.0, -490.0], [490.0, 550.0], [1450.0, 1505.0]] if is_hub else [[-485.0, -430.0], [-190.0, -130.0], [130.0, 190.0], [430.0, 485.0]]
	for _i in count:
		var x := rng.randf_range(-half_x, half_x)
		var side := -1.0 if rng.randf() < 0.5 else 1.0
		var z := rwy_z + side * rng.randf_range(31.5, 62.0)
		if side < 0.0:
			var on_turnoff := false
			for tr in turnoffs:
				if x >= float(tr[0]) and x <= float(tr[1]):
					on_turnoff = true
					break
			if on_turnoff:
				side = 1.0
				z = rwy_z + rng.randf_range(31.5, 62.0)
		var sc := rng.randf_range(0.65, 1.45)
		xfs.append(Transform3D(Basis(Vector3.UP, rng.randf_range(0.0, TAU)).scaled(Vector3(sc, sc * rng.randf_range(0.6, 1.25), sc)), Vector3(x, -0.02, z)))
		cols.append(Color.from_hsv(rng.randf_range(0.16, 0.25), rng.randf_range(0.28, 0.48), rng.randf_range(0.75, 1.06)))

	_emit_chunked_mm("GrassTufts", mesh, mat, xfs, cols, 320.0, 95.0)


# --- Live 3.0-deg PAPI lens overlays mounted flush on the GLB's 4 built-in PAPI boxes ---
func _build_runway_lights_and_papi(is_hub: bool) -> void:
	papi_mats.clear()
	var rwy_z := 240.0 if is_hub else 210.0
	var lens_mesh := BoxMesh.new()
	lens_mesh.size = Vector3(0.08, 0.36, 0.78)
	var z_offsets: Array[float] = [37.5, 42.0, 46.5, 51.0]
	for i in 4:
		var pm := _make_emissive_mat(Color(1.0, 0.96, 0.88) if i < 2 else Color(1.0, 0.16, 0.14), 2.8)
		papi_mats.append(pm)
		var mi := MeshInstance3D.new()
		mi.name = "PAPI_Unit_%d" % i
		mi.mesh = lens_mesh
		mi.material_override = pm
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.position = Vector3(active_papi_x, 0.64, rwy_z + z_offsets[i])
		enhancer_root.add_child(mi)


func _make_emissive_mat(col: Color, energy: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = col
	m.emission_enabled = true
	m.emission = col
	m.emission_energy_multiplier = energy
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	return m


func _build_coastal_flora_and_apron() -> void:
	# Decorative coastal windswept pines, shrubs & apron markings/tie-down lines on Challenge Strip plateau.
	# Zero collider changes; every instance stays outside runway, apron, and approach/departure funnels.
	var rng := RandomNumberGenerator.new()
	rng.seed = 6109
	var mat_p := _make_foliage_mat(tex_pine, 0.14, 0.40)
	var mat_s := _make_foliage_mat(tex_broadleaf, 0.08, 0.42)
	var bark_mat := StandardMaterial3D.new()
	bark_mat.albedo_color = Color(1, 1, 1)
	bark_mat.vertex_color_use_as_albedo = true
	bark_mat.roughness = 0.92
	var bark_col := Color(0.24, 0.19, 0.15)

	var p_trunks: Array[Transform3D] = []
	var p_tcols: Array[Color] = []
	var p_xfs: Array[Transform3D] = []
	var p_cols: Array[Color] = []
	var s_xfs: Array[Transform3D] = []
	var s_cols: Array[Color] = []

	var clusters: Array[Vector2] = [
		Vector2(-540, -255), Vector2(-340, -245), Vector2(-120, -265), Vector2(120, -260),
		Vector2(340, -245), Vector2(540, -265), Vector2(-560, 185), Vector2(-330, 155),
		Vector2(-90, 215), Vector2(165, 165), Vector2(410, 205), Vector2(610, 195),
		Vector2(-695, -245), Vector2(-690, 220),
	]
	for c: Vector2 in clusters:
		for _i in 12:
			var x: float = c.x + rng.randf_range(-58.0, 58.0)
			var z: float = c.y + rng.randf_range(-42.0, 42.0)
			if x < -785.0 or x > 785.0 or (absf(z) < 85.0):
				continue
			if x > -275.0 and x < 275.0 and z > -195.0 and z < -25.0:
				continue
			var sc := rng.randf_range(0.85, 1.55)
			var yaw := rng.randf_range(0.0, TAU)
			var pos := Vector3(x, -0.05, z)
			p_trunks.append(Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3(sc, sc, sc)), pos))
			p_tcols.append(bark_col)
			p_xfs.append(Transform3D(Basis(Vector3.UP, yaw).scaled(Vector3(sc * 1.08, sc, sc * 1.08)), pos))
			p_cols.append(Color.from_hsv(rng.randf_range(0.28, 0.36), rng.randf_range(0.18, 0.29), rng.randf_range(0.42, 0.62)))
		for _j in 14:
			var bx: float = c.x + rng.randf_range(-68.0, 68.0)
			var bz: float = c.y + rng.randf_range(-48.0, 48.0)
			if bx < -795.0 or bx > 795.0 or absf(bz) < 75.0:
				continue
			if bx > -265.0 and bx < 265.0 and bz > -188.0 and bz < -32.0:
				continue
			var bsc := rng.randf_range(0.75, 1.45)
			s_xfs.append(Transform3D(Basis(Vector3.UP, rng.randf_range(0.0, TAU)).scaled(Vector3(bsc, bsc * 0.85, bsc)), Vector3(bx, -0.02, bz)))
			s_cols.append(Color.from_hsv(rng.randf_range(0.20, 0.29), rng.randf_range(0.22, 0.32), rng.randf_range(0.46, 0.66)))

	_emit_chunked_mm("Coast_Trunks_Pine", _build_trunk_mesh(8.8, 0.28, 0.08), bark_mat, p_trunks, p_tcols, 500.0, 3200.0)
	_emit_chunked_mm("Coast_Crown_Pine", _build_pine_crown_mesh(), mat_p, p_xfs, p_cols, 500.0, 3400.0)
	_emit_chunked_mm("Coast_Bushes", _build_bush_mesh(), mat_s, s_xfs, s_cols, 500.0, 2200.0)

	# Subtle yellow apron lead-in & tie-down markings on the flat coastal concrete pad (Shot 18)
	var line_mat := StandardMaterial3D.new()
	line_mat.albedo_color = Color(0.84, 0.68, 0.16)
	line_mat.roughness = 0.78
	var lines := [
		[Vector3(0.0, 0.095, -72.0), Vector3(440.0, 0.015, 0.65)], # main east-west apron taxi lane
		[Vector3(-180.0, 0.095, -58.5), Vector3(0.65, 0.015, 27.0)], # west stub turnoff
		[Vector3(180.0, 0.095, -58.5), Vector3(0.65, 0.015, 27.0)], # east stub turnoff
		[Vector3(-145.0, 0.095, -104.0), Vector3(0.55, 0.015, 62.0)], # hangar 1 lead-in
		[Vector3(145.0, 0.095, -104.0), Vector3(0.55, 0.015, 62.0)], # hangar 2 lead-in
		[Vector3(0.0, 0.095, -100.0), Vector3(0.55, 0.015, 56.0)], # lodge ramp centerline
	]
	for li in lines.size():
		var bm := BoxMesh.new()
		bm.size = lines[li][1]
		var mi := MeshInstance3D.new()
		mi.name = "Coast_ApronLine_%d" % li
		mi.mesh = bm
		mi.position = lines[li][0]
		mi.material_override = line_mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		enhancer_root.add_child(mi)


func _build_lighthouse_beam() -> void:
	_lh_beam_pivot = Node3D.new()
	_lh_beam_pivot.name = "LighthouseBeamPivot"
	_lh_beam_pivot.position = Vector3(-1020.0, 12.4, 290.0)
	var bm := CylinderMesh.new()
	bm.top_radius = 14.0
	bm.bottom_radius = 0.85
	bm.height = 165.0
	bm.radial_segments = 24
	bm.rings = 8
	bm.cap_top = false
	bm.cap_bottom = false
	var sh_beam := load("res://shaders/lighthouse_beam.gdshader") as Shader
	var mat := ShaderMaterial.new()
	mat.shader = sh_beam
	mat.set_shader_parameter("half_height", 82.5)
	mat.set_shader_parameter("beam_strength", 0.0 if current_lighting_idx == 0 else (0.24 if current_lighting_idx == 1 else 1.15))
	_lh_beam_mat = mat
	for s in [-1.0, 1.0]:
		var mi := MeshInstance3D.new()
		mi.mesh = bm
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.rotation = Vector3(0.0, 0.0, s * (PI * 0.5 + 0.04))
		mi.position = Vector3(-s * 83.0, -3.2, 0.0)
		_lh_beam_pivot.add_child(mi)
	_lh_beam_pivot.visible = (current_lighting_idx != 0)
	enhancer_root.add_child(_lh_beam_pivot)


func _process(delta: float) -> void:
	if is_instance_valid(_lh_beam_pivot) and _lh_beam_pivot.visible:
		_lh_beam_pivot.rotate_y(delta * 0.42)


func set_lighting_mode(idx: int) -> void:
	current_lighting_idx = idx
	if is_instance_valid(_lh_beam_pivot):
		_lh_beam_pivot.visible = (idx != 0)
	if _lh_beam_mat != null:
		_lh_beam_mat.set_shader_parameter("beam_strength", 0.0 if idx == 0 else (0.24 if idx == 1 else 1.15))
	var mult := 2.0 if idx == 0 else (6.5 if (idx == 1 and _is_coast) else (5.0 if idx == 1 else (16.0 if _is_coast else 10.5)))
	for m in light_mats:
		m.emission_energy_multiplier = mult
	var p_mult := 2.8 if idx == 0 else (5.5 if idx == 1 else 8.5)
	for pm in papi_mats:
		pm.emission_energy_multiplier = p_mult
	var w_mult := 0.0 if idx == 0 else (1.1 if idx == 1 else 2.4)
	for wn in city_window_nodes:
		if is_instance_valid(wn):
			wn.visible = (idx != 0)
	for wm in city_window_mats:
		wm.emission_energy_multiplier = w_mult
	var led_mult := 0.3 if idx == 0 else (1.5 if idx == 1 else 3.2)
	for lm in city_led_mats:
		lm.emission_energy_multiplier = led_mult
	var b_mult := 1.4 if idx == 0 else (3.5 if idx == 1 else 7.5)
	for bm in city_beacon_mats:
		bm.emission_energy_multiplier = b_mult
	# Crisp slate-blue coastal water during Golden Hour (prevents matte salmon-brown look on Shot 17)
	var w_sky := Color(0.50, 0.69, 0.88) if idx == 0 else (Color(0.56, 0.56, 0.64) if idx == 1 else Color(0.06, 0.10, 0.18))
	var w_deep := Color(0.022, 0.095, 0.145) if idx == 0 else (Color(0.020, 0.062, 0.118) if idx == 1 else Color(0.008, 0.024, 0.048))
	var w_nboost := 0.0 if idx == 0 else (0.055 if idx == 1 else 0.06)
	var r_nboost := 0.0 if idx == 0 else (0.11 if idx == 1 else 0.06)
	for wm in water_mats:
		if wm.shader == sh_ocean:
			wm.set_shader_parameter("sky_reflect_tint", w_sky)
			wm.set_shader_parameter("deep_ocean_color", w_deep * 0.72)
			wm.set_shader_parameter("night_rough_boost", w_nboost)
		else:
			wm.set_shader_parameter("sky_tint", w_sky)
			wm.set_shader_parameter("deep_color", w_deep)
			wm.set_shader_parameter("night_rough_boost", r_nboost)
	if props_scatter != null:
		props_scatter.set_lighting_mode(idx)
	if gse_fleet != null:
		gse_fleet.set_lighting_mode(idx)
	if frostspine_region != null:
		frostspine_region.set_lighting_mode(idx)
	if ironhorn_region != null:
		ironhorn_region.set_lighting_mode(idx)
	if valencroft_region != null:
		valencroft_region.set_lighting_mode(idx)
	if aegis_region != null:
		aegis_region.set_lighting_mode(idx)


func update_papi(ac_x: float, ac_agl_m: float, heading_deg: float = 90.0) -> void:
	if papi_mats.size() < 4:
		return
	var rwy27 := absf(fposmod(heading_deg - 270.0 + 180.0, 360.0) - 180.0) < 90.0
	var active_papi := (2.0 * active_rwy_cx - active_papi_x) if rwy27 else active_papi_x
	var dx := maxf(30.0, (ac_x - active_papi) if rwy27 else (active_papi - ac_x))
	var gs_deg := rad_to_deg(atan2(maxf(0.0, ac_agl_m), dx))
	# Standard ICAO PAPI transition angles (3.0 deg nominal -> 2 white / 2 red)
	var thresholds: Array[float] = [2.5, 2.83, 3.17, 3.5]
	for i in 4:
		var is_white: bool = gs_deg > thresholds[i]
		var col := Color(1.0, 0.96, 0.88) if is_white else Color(1.0, 0.14, 0.12)
		papi_mats[i].albedo_color = col
		papi_mats[i].emission = col
