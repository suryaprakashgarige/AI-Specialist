extends Node
## Add as an autoload. Steps HIGH -> MEDIUM -> LOW when the frame budget is missed.
## Connect tier_changed to scatter and particle code.

signal tier_changed(tier: int)

enum Tier { LOW, MEDIUM, HIGH }

@export var budget_ms := 1000.0 / 60.0
@export var warmup_s := 5.0
@export var window_s := 3.0
const SAVE_PATH := "user://quality.cfg"

var tier: int = Tier.HIGH
var locked := false
var _waited := 0.0
var _time := 0.0
var _frames := 0
var _authored := {}

func _ready() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(SAVE_PATH) == OK:
		tier = clampi(int(cfg.get_value("video", "tier", Tier.HIGH)), Tier.LOW, Tier.HIGH)
		locked = true
	apply.call_deferred() # the main scene is not in the tree yet

func _process(delta: float) -> void:
	# Engine.time_scale scales delta; undo it so slow motion does not look like lag.
	if Engine.time_scale > 0.0:
		feed(delta / Engine.time_scale)

func feed(seconds: float) -> void:
	if locked or tier == Tier.LOW or seconds <= 0.0 or seconds > 1.0:
		return
	var step := minf(seconds, 0.25)
	if _waited < warmup_s:
		_waited += step
		return
	_time += step
	_frames += 1
	if _time < window_s:
		return
	var slow := _time * 1000.0 / _frames > budget_ms * 1.15
	_time = 0.0
	_frames = 0
	if slow:
		tier -= 1
		_waited = 0.0
		apply()

func select(new_tier: int) -> void:
	tier = clampi(new_tier, Tier.LOW, Tier.HIGH)
	locked = true
	var cfg := ConfigFile.new()
	cfg.set_value("video", "tier", tier)
	cfg.save(SAVE_PATH)
	apply()

## Call after loading a new level so the new environment gets the current tier.
func apply() -> void:
	var vp := get_viewport()
	vp.scaling_3d_scale = 0.75 if tier == Tier.LOW else 1.0
	vp.msaa_3d = Viewport.MSAA_4X if tier == Tier.HIGH else (Viewport.MSAA_2X if tier == Tier.MEDIUM else Viewport.MSAA_DISABLED)
	vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA if tier == Tier.LOW else Viewport.SCREEN_SPACE_AA_DISABLED
	RenderingServer.directional_shadow_atlas_set_size(1024 if tier == Tier.LOW else (2048 if tier == Tier.MEDIUM else 4096), true)

	var world := vp.find_world_3d()
	var env: Environment = null
	if world:
		env = world.environment
	if env:
		# Only switch off what the scene turned on; never enable new effects.
		var id := env.get_instance_id()
		if not _authored.has(id):
			_authored[id] = [env.ssao_enabled, env.ssr_enabled, env.volumetric_fog_enabled, env.glow_enabled]
		var a: Array = _authored[id]
		env.ssao_enabled = a[0] and tier != Tier.LOW
		env.ssr_enabled = a[1] and tier == Tier.HIGH
		env.volumetric_fog_enabled = a[2] and tier == Tier.HIGH
		env.glow_enabled = a[3] and tier != Tier.LOW
	# Scale directional shadow distance & split mode per tier so LOW does not render far cascades.
	var sun := get_tree().current_scene.get_node_or_null("SunLight") as DirectionalLight3D if get_tree().current_scene != null else null
	if sun != null:
		sun.directional_shadow_max_distance = 250.0 if tier == Tier.LOW else (450.0 if tier == Tier.MEDIUM else 650.0)
		sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS if tier == Tier.LOW else DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	tier_changed.emit(tier)
