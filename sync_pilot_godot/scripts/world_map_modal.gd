extends Control
class_name WorldMapModal

# Full-screen expandable game-style Tactical Map (MSFS VFR / GTA / War Thunder style).
# Open/close by clicking the corner minimap or pressing M / Tab / Esc.
# Supports drag-pan, cursor-centered zoom, Track-Up / North-Up, Sat / Topo / BLDG / ILS / Trail
# layers, left-click waypoint pin (right-click clears), live telemetry, cursor elevation,
# and quick-spawn teleport buttons.

signal close_requested
signal spawn_requested(spawn_id: String)
signal waypoint_changed(active: bool, xz: Vector2)
signal mode_changed(track_up: bool, show_sat: bool)

const MIN_SPAN_M := 420.0
const MAX_SPAN_M := 700000.0

var data: Dictionary = {}
var airport_name := "Modern Airport v2"
var cam_center_xz := Vector2.ZERO
var span_x_m := 6800.0
var follow_aircraft := true
var track_up := false
var show_sat := true
var show_buildings := true
var show_ils := true
var show_trail := true
var show_landmarks := true

var wp_active := false
var wp_xz := Vector2.ZERO

var _panning := false
var _press_pos := Vector2.ZERO
var _press_center := Vector2.ZERO
var _drag_moved := false
var _cursor_px := Vector2.ZERO
var _cursor_inside := false
var _tween: Tween = null
var _is_open := false

# UI refs
var _backdrop: ColorRect
var _card: PanelContainer
var _title_lbl: Label
var _orient_btn: Button
var _sat_btn: Button
var _bldg_btn: Button
var _ils_btn: Button
var _trail_btn: Button
var _follow_btn: Button
var _close_btn: Button
var _map_canvas: Control
var _ac_info_lbl: Label
var _rwy_info_lbl: Label
var _wp_info_lbl: Label
var _clear_wp_btn: Button
var _fs_card: PanelContainer
var _ih_card: PanelContainer
var _va_card: PanelContainer
var _ae_card: PanelContainer
var _cursor_lbl: Label


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP
	_build_ui()


func _make_style(bg: Color, border: Color, radius := 8, pad_h := 10, pad_v := 6, bw := 1) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.border_color = border
	sb.set_border_width_all(bw)
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = pad_h
	sb.content_margin_right = pad_h
	sb.content_margin_top = pad_v
	sb.content_margin_bottom = pad_v
	return sb


func _style_btn(b: Button, active := false) -> void:
	var amber := Color(1.0, 0.58, 0.18, 0.96)
	var border_n := amber if active else Color(0.32, 0.50, 0.68, 0.68)
	var bg_n := Color(0.20, 0.15, 0.08, 0.95) if active else Color(0.08, 0.12, 0.19, 0.90)
	b.add_theme_stylebox_override("normal", _make_style(bg_n, border_n, 5, 8, 4))
	b.add_theme_stylebox_override("hover", _make_style(Color(0.16, 0.24, 0.36, 0.96), amber, 5, 8, 4))
	b.add_theme_stylebox_override("pressed", _make_style(Color(0.26, 0.18, 0.09, 0.98), amber, 5, 8, 4))
	b.add_theme_stylebox_override("focus", _make_style(bg_n, Color(0.45, 0.85, 1.0, 0.95), 5, 8, 4, 2))
	b.add_theme_color_override("font_color", Color(1.0, 0.86, 0.56) if active else Color(0.90, 0.95, 1.0))
	b.add_theme_font_size_override("font_size", 11)


func _build_ui() -> void:
	_backdrop = ColorRect.new()
	_backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_backdrop.color = Color(0.01, 0.02, 0.05, 0.60)
	_backdrop.mouse_filter = Control.MOUSE_FILTER_STOP
	_backdrop.gui_input.connect(func(ev: InputEvent):
		if ev is InputEventMouseButton and ev.pressed and ev.button_index == MOUSE_BUTTON_LEFT:
			close_requested.emit()
	)
	add_child(_backdrop)

	_card = PanelContainer.new()
	_card.anchor_left = 0.05
	_card.anchor_top = 0.07
	_card.anchor_right = 0.95
	_card.anchor_bottom = 0.94
	_card.offset_left = 0.0
	_card.offset_top = 0.0
	_card.offset_right = 0.0
	_card.offset_bottom = 0.0
	_card.add_theme_stylebox_override("panel", _make_style(Color(0.035, 0.055, 0.095, 0.95), Color(0.38, 0.60, 0.82, 0.85), 12, 12, 10, 2))
	_card.mouse_filter = Control.MOUSE_FILTER_STOP
	_card.resized.connect(func(): _card.pivot_offset = _card.size * 0.5)
	add_child(_card)

	var root_vbox := VBoxContainer.new()
	root_vbox.add_theme_constant_override("separation", 8)
	_card.add_child(root_vbox)

	# --- Top Toolbar ---
	var bar := HBoxContainer.new()
	bar.add_theme_constant_override("separation", 6)
	root_vbox.add_child(bar)

	_title_lbl = Label.new()
	_title_lbl.text = "TACTICAL MAP"
	_title_lbl.add_theme_color_override("font_color", Color(0.94, 0.97, 1.0))
	_title_lbl.add_theme_font_size_override("font_size", 14)
	_title_lbl.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_title_lbl.clip_text = true
	bar.add_child(_title_lbl)

	_orient_btn = Button.new()
	_orient_btn.text = "NORTH-UP"
	_orient_btn.pressed.connect(func():
		track_up = not track_up
		_sync_toggle_styles()
		mode_changed.emit(track_up, show_sat)
		_refresh_draw()
	)
	bar.add_child(_orient_btn)

	_sat_btn = Button.new()
	_sat_btn.text = "SAT"
	_sat_btn.pressed.connect(func():
		show_sat = not show_sat
		_sync_toggle_styles()
		mode_changed.emit(track_up, show_sat)
		_refresh_draw()
	)
	bar.add_child(_sat_btn)

	_bldg_btn = Button.new()
	_bldg_btn.text = "BLDG"
	_bldg_btn.pressed.connect(func():
		show_buildings = not show_buildings
		_sync_toggle_styles()
		_refresh_draw()
	)
	bar.add_child(_bldg_btn)

	_ils_btn = Button.new()
	_ils_btn.text = "ILS"
	_ils_btn.pressed.connect(func():
		show_ils = not show_ils
		_sync_toggle_styles()
		_refresh_draw()
	)
	bar.add_child(_ils_btn)

	_trail_btn = Button.new()
	_trail_btn.text = "TRAIL"
	_trail_btn.pressed.connect(func():
		show_trail = not show_trail
		_sync_toggle_styles()
		_refresh_draw()
	)
	bar.add_child(_trail_btn)

	var zoom_out_btn := Button.new()
	zoom_out_btn.text = " - "
	_style_btn(zoom_out_btn)
	zoom_out_btn.pressed.connect(func(): _zoom_by(1.35))
	bar.add_child(zoom_out_btn)

	var zoom_in_btn := Button.new()
	zoom_in_btn.text = " + "
	_style_btn(zoom_in_btn)
	zoom_in_btn.pressed.connect(func(): _zoom_by(0.74))
	bar.add_child(zoom_in_btn)

	var fit_btn := Button.new()
	fit_btn.text = "FIT RWY"
	_style_btn(fit_btn)
	fit_btn.pressed.connect(fit_runway_and_aircraft)
	bar.add_child(fit_btn)

	_follow_btn = Button.new()
	_follow_btn.text = "FOLLOW"
	_follow_btn.pressed.connect(func():
		follow_aircraft = true
		cam_center_xz = Vector2(float(data.get("x", 0.0)), float(data.get("z", 0.0)))
		_sync_toggle_styles()
		_refresh_draw()
	)
	bar.add_child(_follow_btn)

	_close_btn = Button.new()
	_close_btn.text = "✕ CLOSE [M]"
	_style_btn(_close_btn, true)
	_close_btn.pressed.connect(func(): close_requested.emit())
	bar.add_child(_close_btn)

	# --- Middle Area: Interactive Map Canvas + Right Info Sidebar ---
	var mid := HBoxContainer.new()
	mid.size_flags_vertical = Control.SIZE_EXPAND_FILL
	mid.add_theme_constant_override("separation", 10)
	root_vbox.add_child(mid)

	var canvas_frame := PanelContainer.new()
	canvas_frame.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	canvas_frame.size_flags_vertical = Control.SIZE_EXPAND_FILL
	canvas_frame.add_theme_stylebox_override("panel", _make_style(Color(0.02, 0.03, 0.05, 1.0), Color(0.28, 0.46, 0.64, 0.80), 6, 0, 0))
	mid.add_child(canvas_frame)

	_map_canvas = Control.new()
	_map_canvas.clip_contents = true
	_map_canvas.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_map_canvas.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_map_canvas.mouse_filter = Control.MOUSE_FILTER_STOP
	_map_canvas.mouse_default_cursor_shape = Control.CURSOR_CROSS
	_map_canvas.draw.connect(_on_canvas_draw)
	_map_canvas.gui_input.connect(_on_canvas_input)
	_map_canvas.mouse_exited.connect(func():
		_cursor_inside = false
		_panning = false
		_update_cursor_readout()
		_map_canvas.queue_redraw()
	)
	canvas_frame.add_child(_map_canvas)

	# Sidebar (scrollable so all 3-map quick-jump cards remain reachable at 720p)
	var side_scroll := ScrollContainer.new()
	side_scroll.custom_minimum_size = Vector2(246.0, 0.0)
	side_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	mid.add_child(side_scroll)
	var side := VBoxContainer.new()
	side.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	side.add_theme_constant_override("separation", 6)
	side_scroll.add_child(side)

	_ac_info_lbl = _make_side_card(side, "AIRCRAFT TELEMETRY")
	_rwy_info_lbl = _make_side_card(side, "RUNWAY & ILS")
	_wp_info_lbl = _make_side_card(side, "WAYPOINT PIN")

	_clear_wp_btn = Button.new()
	_clear_wp_btn.text = "CLEAR WAYPOINT"
	_style_btn(_clear_wp_btn)
	_clear_wp_btn.visible = false
	_clear_wp_btn.pressed.connect(func():
		wp_active = false
		waypoint_changed.emit(false, Vector2.ZERO)
		_refresh_draw()
	)
	side.add_child(_clear_wp_btn)

	# Quick Spawn / Teleport Card
	var tp_card := PanelContainer.new()
	tp_card.add_theme_stylebox_override("panel", _make_style(Color(0.06, 0.09, 0.15, 0.90), Color(0.26, 0.42, 0.60, 0.65), 7, 10, 8))
	side.add_child(tp_card)
	var tp_vb := VBoxContainer.new()
	tp_vb.add_theme_constant_override("separation", 5)
	tp_card.add_child(tp_vb)
	var tp_hdr := Label.new()
	tp_hdr.text = "QUICK REPOSITION"
	tp_hdr.add_theme_color_override("font_color", Color(0.45, 0.82, 1.0))
	tp_hdr.add_theme_font_size_override("font_size", 11)
	tp_vb.add_child(tp_hdr)

	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation", 5)
	grid.add_theme_constant_override("v_separation", 5)
	tp_vb.add_child(grid)
	for entry in [["runway09", "RWY 09"], ["runway27", "RWY 27"], ["gate3", "Apron / Gate"], ["approach", "Final 09"]]:
		var sp_id: String = entry[0]
		var sp_btn := Button.new()
		sp_btn.text = String(entry[1])
		sp_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_style_btn(sp_btn)
		sp_btn.pressed.connect(func():
			spawn_requested.emit(sp_id)
			close_requested.emit()
		)
		grid.add_child(sp_btn)

	# Frostspine World Expansion Quick-Jump Card (Intl Hub v1 only)
	_fs_card = PanelContainer.new()
	_fs_card.add_theme_stylebox_override("panel", _make_style(Color(0.05, 0.08, 0.14, 0.90), Color(0.28, 0.56, 0.72, 0.72), 7, 10, 8))
	side.add_child(_fs_card)
	var fs_vb := VBoxContainer.new()
	fs_vb.add_theme_constant_override("separation", 5)
	_fs_card.add_child(fs_vb)
	var fs_hdr := Label.new()
	fs_hdr.text = "FROSTSPINE EAST (61 km)"
	fs_hdr.add_theme_color_override("font_color", Color(0.42, 0.92, 0.96))
	fs_hdr.add_theme_font_size_override("font_size", 11)
	fs_vb.add_child(fs_hdr)
	var fit_all_btn := Button.new()
	fit_all_btn.text = "FIT COMBINED WORLD"
	_style_btn(fit_all_btn)
	fit_all_btn.pressed.connect(func():
		follow_aircraft = false
		cam_center_xz = Vector2(31000.0, 0.0)
		span_x_m = 98000.0
		_sync_toggle_styles()
		_refresh_draw()
	)
	fs_vb.add_child(fit_all_btn)
	var fs_grid := GridContainer.new()
	fs_grid.columns = 2
	fs_grid.add_theme_constant_override("h_separation", 5)
	fs_grid.add_theme_constant_override("v_separation", 5)
	fs_vb.add_child(fs_grid)
	for entry in [
		["fs:port_aurora", "Port Aurora"], ["fs:bridge", "Great Bridge"],
		["fs:isles", "Floating Isles"], ["fs:volcano", "Volcano"],
		["fs:peaks", "Frostspine"], ["fs:skyhold", "Skyhold"],
	]:
		var fsp_id: String = entry[0]
		var fsp_btn := Button.new()
		fsp_btn.text = String(entry[1])
		fsp_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_style_btn(fsp_btn)
		fsp_btn.pressed.connect(func():
			spawn_requested.emit(fsp_id)
			close_requested.emit()
		)
		fs_grid.add_child(fsp_btn)

	# Ironhorn Reach West Quick-Jump Card (Intl Hub v1 only)
	_ih_card = PanelContainer.new()
	_ih_card.add_theme_stylebox_override("panel", _make_style(Color(0.06, 0.07, 0.12, 0.90), Color(0.76, 0.50, 0.28, 0.72), 7, 10, 8))
	side.add_child(_ih_card)
	var ih_vb := VBoxContainer.new()
	ih_vb.add_theme_constant_override("separation", 5)
	_ih_card.add_child(ih_vb)
	var ih_hdr := Label.new()
	ih_hdr.text = "IRONHORN WEST (100 km)"
	ih_hdr.add_theme_color_override("font_color", Color(1.0, 0.78, 0.44))
	ih_hdr.add_theme_font_size_override("font_size", 11)
	ih_vb.add_child(ih_hdr)
	var fit_3_btn := Button.new()
	fit_3_btn.text = "FIT ALL 3 MAPS (187 km)"
	_style_btn(fit_3_btn)
	fit_3_btn.pressed.connect(func():
		follow_aircraft = false
		cam_center_xz = Vector2(-19280.0, 0.0)
		span_x_m = 212000.0
		_sync_toggle_styles()
		_refresh_draw()
	)
	ih_vb.add_child(fit_3_btn)
	var ih_grid := GridContainer.new()
	ih_grid.columns = 2
	ih_grid.add_theme_constant_override("h_separation", 5)
	ih_grid.add_theme_constant_override("v_separation", 5)
	ih_vb.add_child(ih_grid)
	for entry in [
		["ih:korshaven", "Korshaven"], ["ih:fjords", "3 Fjords"],
		["ih:canyon", "Canyon Run"], ["ih:dam", "Arch Dam"],
		["ih:dry_lake", "Dry Lake"], ["ih:cvn09", "CVN-09"],
		["ih:karst", "Karst Spires"], ["ih:glacier", "Glacier STOL"],
	]:
		var ihp_id: String = entry[0]
		var ihp_btn := Button.new()
		ihp_btn.text = String(entry[1])
		ihp_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_style_btn(ihp_btn)
		ihp_btn.pressed.connect(func():
			spawn_requested.emit(ihp_id)
			close_requested.emit()
		)
		ih_grid.add_child(ihp_btn)

	# Valencroft Alps North Quick-Jump Card (Intl Hub v1 only)
	_va_card = PanelContainer.new()
	_va_card.add_theme_stylebox_override("panel", _make_style(Color(0.05, 0.09, 0.11, 0.90), Color(0.36, 0.78, 0.58, 0.72), 7, 10, 8))
	side.add_child(_va_card)
	var va_vb := VBoxContainer.new()
	va_vb.add_theme_constant_override("separation", 5)
	_va_card.add_child(va_vb)
	var va_hdr := Label.new()
	va_hdr.text = "VALENCROFT NORTH (150 km)"
	va_hdr.add_theme_color_override("font_color", Color(0.56, 0.98, 0.74))
	va_hdr.add_theme_font_size_override("font_size", 11)
	va_vb.add_child(va_hdr)
	var fit_4_btn := Button.new()
	fit_4_btn.text = "FIT ALL 4 MAPS (187x250 km)"
	_style_btn(fit_4_btn)
	fit_4_btn.pressed.connect(fit_all_four_maps)
	va_vb.add_child(fit_4_btn)
	var va_grid := GridContainer.new()
	va_grid.columns = 2
	va_grid.add_theme_constant_override("h_separation", 5)
	va_grid.add_theme_constant_override("v_separation", 5)
	va_vb.add_child(va_grid)
	for entry in [
		["va:lake_verena", "Lake Verena"], ["va:valley_afb", "Valley AFB"],
		["va:gorge", "Dagger Gorge"], ["va:dams", "Twin Dams"],
		["va:fjords", "NW Fjords"], ["va:castle", "Castle"],
		["va:city", "Valencroft"], ["va:ski", "Ski / Glacier"],
	]:
		var vap_id: String = entry[0]
		var vap_btn := Button.new()
		vap_btn.text = String(entry[1])
		vap_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_style_btn(vap_btn)
		vap_btn.pressed.connect(func():
			spawn_requested.emit(vap_id)
			close_requested.emit()
		)
		va_grid.add_child(vap_btn)

	# Aegis Bay & Proving Plains South Quick-Jump Card (Intl Hub v1 only)
	_ae_card = PanelContainer.new()
	_ae_card.add_theme_stylebox_override("panel", _make_style(Color(0.06, 0.07, 0.14, 0.90), Color(0.56, 0.62, 0.98, 0.75), 7, 10, 8))
	side.add_child(_ae_card)
	var ae_vb := VBoxContainer.new()
	ae_vb.add_theme_constant_override("separation", 5)
	_ae_card.add_child(ae_vb)
	var ae_hdr := Label.new()
	ae_hdr.text = "AEGIS BAY SOUTH (120 km)"
	ae_hdr.add_theme_color_override("font_color", Color(0.70, 0.78, 1.0))
	ae_hdr.add_theme_font_size_override("font_size", 11)
	ae_vb.add_child(ae_hdr)
	var fit_5_btn := Button.new()
	fit_5_btn.text = "FIT ALL 5 MAPS (220x370 km)"
	_style_btn(fit_5_btn)
	fit_5_btn.pressed.connect(fit_all_five_maps)
	ae_vb.add_child(fit_5_btn)
	var ae_grid := GridContainer.new()
	ae_grid.columns = 2
	ae_grid.add_theme_constant_override("h_separation", 5)
	ae_grid.add_theme_constant_override("v_separation", 5)
	ae_vb.add_child(ae_grid)
	for entry in [
		["ae:bay_intl", "Bay Intl"], ["ae:megacity", "Megacity"],
		["ae:port", "Port / Bridge"], ["ae:farmland", "Farmland"],
		["ae:atoll", "Dark Atoll"], ["ae:ridge6", "Ridge 6%"],
		["ae:lukla16", "Lukla 16%"], ["ae:whiteout", "Whiteout Ice"],
	]:
		var aep_id: String = entry[0]
		var aep_btn := Button.new()
		aep_btn.text = String(entry[1])
		aep_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		_style_btn(aep_btn)
		aep_btn.pressed.connect(func():
			spawn_requested.emit(aep_id)
			close_requested.emit()
		)
		ae_grid.add_child(aep_btn)

	# --- Bottom Cursor Telemetry Bar ---
	_cursor_lbl = Label.new()
	_cursor_lbl.text = "Drag: Pan  •  Scroll: Zoom  •  Click: Drop Waypoint  •  Right-Click: Clear  •  M / Tab / Esc: Close"
	_cursor_lbl.add_theme_color_override("font_color", Color(0.76, 0.86, 0.96))
	_cursor_lbl.add_theme_font_size_override("font_size", 11)
	_cursor_lbl.clip_text = true
	root_vbox.add_child(_cursor_lbl)

	_sync_toggle_styles()


func _make_side_card(parent: Control, heading: String) -> Label:
	var pc := PanelContainer.new()
	pc.add_theme_stylebox_override("panel", _make_style(Color(0.06, 0.09, 0.15, 0.90), Color(0.26, 0.42, 0.60, 0.65), 7, 10, 8))
	parent.add_child(pc)
	var vb := VBoxContainer.new()
	vb.add_theme_constant_override("separation", 3)
	pc.add_child(vb)
	var hdr := Label.new()
	hdr.text = heading
	hdr.add_theme_color_override("font_color", Color(0.45, 0.82, 1.0))
	hdr.add_theme_font_size_override("font_size", 11)
	vb.add_child(hdr)
	var body := Label.new()
	body.add_theme_color_override("font_color", Color(0.88, 0.93, 0.99))
	body.add_theme_font_size_override("font_size", 11)
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	vb.add_child(body)
	return body


func _sync_toggle_styles() -> void:
	var has_sat := str(data.get("airport_id", "")) == "intl_hub_v1"
	_orient_btn.text = "TRACK-UP" if track_up else "NORTH-UP"
	_style_btn(_orient_btn, track_up)
	_sat_btn.disabled = not has_sat
	_sat_btn.text = "SAT" if has_sat else "TOPO"
	_style_btn(_sat_btn, has_sat and show_sat)
	_style_btn(_bldg_btn, show_buildings)
	_style_btn(_ils_btn, show_ils)
	_style_btn(_trail_btn, show_trail)
	_style_btn(_follow_btn, follow_aircraft)
	if is_instance_valid(_fs_card):
		_fs_card.visible = has_sat
	if is_instance_valid(_ih_card):
		_ih_card.visible = has_sat
	if is_instance_valid(_va_card):
		_va_card.visible = has_sat
	if is_instance_valid(_ae_card):
		_ae_card.visible = has_sat


func _input(event: InputEvent) -> void:
	if not _is_open:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		var kc: int = (event as InputEventKey).keycode
		if kc == KEY_ESCAPE or kc == KEY_TAB or (kc == KEY_M and not (event as InputEventKey).shift_pressed):
			close_requested.emit()
			get_viewport().set_input_as_handled()


func open_map(d: Dictionary, ap_full_name: String) -> void:
	data = d
	airport_name = ap_full_name
	_title_lbl.text = "TACTICAL MAP  •  %s" % airport_name
	_is_open = true
	visible = true
	follow_aircraft = false
	fit_runway_and_aircraft()
	_sync_toggle_styles()
	if _tween != null and _tween.is_valid():
		_tween.kill()
	modulate = Color(1, 1, 1, 0)
	_card.pivot_offset = _card.size * 0.5
	_card.scale = Vector2(0.95, 0.95)
	_tween = create_tween().set_parallel(true).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_tween.tween_property(self, "modulate:a", 1.0, 0.16)
	_tween.tween_property(_card, "scale", Vector2.ONE, 0.16)
	_close_btn.grab_focus()
	_refresh_draw()


func close_map() -> void:
	if not _is_open:
		return
	_is_open = false
	_panning = false
	if _tween != null and _tween.is_valid():
		_tween.kill()
	_tween = create_tween().set_parallel(true).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
	_tween.tween_property(self, "modulate:a", 0.0, 0.12)
	_tween.tween_property(_card, "scale", Vector2(0.96, 0.96), 0.12)
	_tween.chain().tween_callback(func():
		if not _is_open:
			visible = false
	)


func is_open() -> bool:
	return _is_open


func update_map(d: Dictionary, ap_full_name: String = "") -> void:
	data = d
	if not ap_full_name.is_empty():
		airport_name = ap_full_name
	if not _is_open:
		return
	_title_lbl.text = "TACTICAL MAP  •  %s" % airport_name
	if follow_aircraft:
		cam_center_xz = Vector2(float(data.get("x", 0.0)), float(data.get("z", 0.0)))
	_sync_toggle_styles()
	_refresh_draw()


func fit_runway_and_aircraft() -> void:
	follow_aircraft = false
	var rwy_cx := float(data.get("rwy_cx", 0.0))
	var rwy_z := float(data.get("rwy_z", 0.0))
	var rwy_len := float(data.get("rwy_len_m", 1600.0))
	var ac_x := float(data.get("x", rwy_cx))
	var ac_z := float(data.get("z", rwy_z))
	var min_x := minf(ac_x, rwy_cx - rwy_len * 0.55) - 600.0
	var max_x := maxf(ac_x, rwy_cx + rwy_len * 0.55) + 600.0
	var min_z := minf(ac_z, rwy_z - 550.0) - 600.0
	var max_z := maxf(ac_z, rwy_z + 550.0) + 600.0
	cam_center_xz = Vector2((min_x + max_x) * 0.5, (min_z + max_z) * 0.5)
	var aspect := maxf(0.6, _map_canvas.size.x / maxf(_map_canvas.size.y, 1.0)) if _map_canvas.size.y > 10.0 else 1.45
	var need_x := maxf(max_x - min_x, (max_z - min_z) * aspect)
	span_x_m = clampf(maxf(need_x * 1.18, rwy_len * 2.2), MIN_SPAN_M, MAX_SPAN_M)
	_sync_toggle_styles()
	_refresh_draw()


func fit_all_four_maps() -> void:
	follow_aircraft = false
	cam_center_xz = Vector2(-19280.0, -75000.0)
	var aspect := maxf(0.6, _map_canvas.size.x / maxf(_map_canvas.size.y, 1.0)) if _map_canvas.size.y > 10.0 else 1.55
	var need_x := maxf(187040.0, 250000.0 * aspect) * 1.08
	span_x_m = clampf(need_x, MIN_SPAN_M, MAX_SPAN_M)
	_sync_toggle_styles()
	_refresh_draw()


func fit_all_five_maps() -> void:
	follow_aircraft = false
	cam_center_xz = Vector2(-2800.0, -15000.0)
	var aspect := maxf(0.6, _map_canvas.size.x / maxf(_map_canvas.size.y, 1.0)) if _map_canvas.size.y > 10.0 else 1.55
	var need_x := maxf(220000.0, 370000.0 * aspect) * 1.08
	span_x_m = clampf(need_x, MIN_SPAN_M, MAX_SPAN_M)
	_sync_toggle_styles()
	_refresh_draw()


func _zoom_by(factor: float, anchor_px: Vector2 = Vector2(-1.0, -1.0)) -> void:
	var c := _map_canvas.size * 0.5
	var has_anchor := anchor_px.x >= 0.0 and _map_canvas.size.x > 10.0
	var before_w := _px_to_world(anchor_px) if has_anchor else cam_center_xz
	span_x_m = clampf(span_x_m * factor, MIN_SPAN_M, MAX_SPAN_M)
	if has_anchor and not follow_aircraft:
		var after_w := _px_to_world(anchor_px)
		cam_center_xz += (before_w - after_w)
	_update_cursor_readout()
	_map_canvas.queue_redraw()


func _px_to_world(px: Vector2) -> Vector2:
	var ppm := _map_canvas.size.x / maxf(span_x_m, 100.0)
	var rel := px - _map_canvas.size * 0.5
	if track_up:
		var rot := deg_to_rad(float(data.get("hdg_deg", 90.0)))
		var cr := cos(rot)
		var sr := sin(rot)
		rel = Vector2(rel.x * cr - rel.y * sr, rel.x * sr + rel.y * cr)
	return cam_center_xz + rel / maxf(ppm, 1e-6)


func _on_canvas_input(ev: InputEvent) -> void:
	if ev is InputEventMouseButton:
		var mb := ev as InputEventMouseButton
		if mb.button_index == MOUSE_BUTTON_WHEEL_UP and mb.pressed:
			_zoom_by(0.82, mb.position)
			accept_event()
		elif mb.button_index == MOUSE_BUTTON_WHEEL_DOWN and mb.pressed:
			_zoom_by(1.22, mb.position)
			accept_event()
		elif mb.button_index == MOUSE_BUTTON_LEFT:
			if mb.pressed:
				_panning = true
				_drag_moved = false
				_press_pos = mb.position
				_press_center = cam_center_xz
			else:
				if _panning and not _drag_moved:
					wp_xz = _px_to_world(mb.position)
					wp_active = true
					waypoint_changed.emit(true, wp_xz)
					_refresh_draw()
				_panning = false
			accept_event()
		elif mb.button_index == MOUSE_BUTTON_RIGHT and mb.pressed:
			wp_active = false
			waypoint_changed.emit(false, Vector2.ZERO)
			_refresh_draw()
			accept_event()
	elif ev is InputEventMouseMotion:
		var mm := ev as InputEventMouseMotion
		_cursor_px = mm.position
		_cursor_inside = true
		if _panning:
			var delta_px := mm.position - _press_pos
			if delta_px.length() > 4.0:
				_drag_moved = true
				follow_aircraft = false
				var ppm := _map_canvas.size.x / maxf(span_x_m, 100.0)
				var move_px := -delta_px
				if track_up:
					var rot := deg_to_rad(float(data.get("hdg_deg", 90.0)))
					var cr := cos(rot)
					var sr := sin(rot)
					move_px = Vector2(move_px.x * cr - move_px.y * sr, move_px.x * sr + move_px.y * cr)
				cam_center_xz = _press_center + move_px / maxf(ppm, 1e-6)
				_sync_toggle_styles()
		_update_cursor_readout()
		_map_canvas.queue_redraw()


func _refresh_draw() -> void:
	_update_side_cards()
	_update_cursor_readout()
	_map_canvas.queue_redraw()


func _update_side_cards() -> void:
	var ias := float(data.get("ias_kt", 0.0))
	var alt := float(data.get("alt_ft", 0.0))
	var agl := float(data.get("agl_ft", 0.0))
	var vs := float(data.get("vs_fpm", 0.0))
	var hdg := fposmod(float(data.get("hdg_deg", 90.0)), 360.0)
	var thr := float(data.get("thr_pct", 0.0))
	var flp := float(data.get("flap_deg", 0.0))
	var gear := str(data.get("gear_txt", "DN"))
	var on_g := bool(data.get("on_ground", true))
	var surf := str(data.get("surface", "PAVED")) if on_g else "AIR"

	_ac_info_lbl.text = "IAS  %3d kt    HDG %03d°\nALT %4d ft   AGL %4d ft\nVS  %+5d fpm\nTHR  %3d%%    FLP  %2d°\nGEAR %s      %s" % [
		roundi(ias), roundi(hdg), roundi(alt), roundi(agl), roundi(vs), roundi(thr), roundi(flp), gear, surf
	]

	var ac_x := float(data.get("x", 0.0))
	var ac_z := float(data.get("z", 0.0))
	var tdz_x := float(data.get("tdz_x", 0.0))
	var rwy_z := float(data.get("rwy_z", 0.0))
	var rwy_len := float(data.get("rwy_len_m", 960.0))
	var rwy_w := float(data.get("rwy_width_m", 45.0))
	var dx := tdz_x - ac_x
	var dz := rwy_z - ac_z
	var dist_nm := sqrt(dx * dx + dz * dz) / 1852.0
	var brg := fposmod(rad_to_deg(atan2(dx, -dz)), 360.0)
	var wn := float(data.get("wind_n_mps", 0.0))
	var we := float(data.get("wind_e_mps", 0.0))
	var wspd_kt := sqrt(wn * wn + we * we) * 1.94384
	var w_txt := "CALM"
	if wspd_kt > 0.5:
		var wfrom := fposmod(rad_to_deg(atan2(-we, wn)), 360.0)
		w_txt = "%03d° / %d kt" % [roundi(wfrom), roundi(wspd_kt)]

	_rwy_info_lbl.text = "RWY  %.0f × %.0f m\nTDZ  %.2f nm  (%03d°)\nLOC  %+.1f°   GS %+.1f°\nWIND %s" % [
		rwy_len, rwy_w, dist_nm, roundi(brg),
		float(data.get("ils_loc_deg", 0.0)), float(data.get("ils_gs_deg", 0.0)), w_txt
	]

	if wp_active:
		var wdx := wp_xz.x - ac_x
		var wdz := wp_xz.y - ac_z
		var w_dist_nm := sqrt(wdx * wdx + wdz * wdz) / 1852.0
		var w_brg := fposmod(rad_to_deg(atan2(wdx, -wdz)), 360.0)
		var eta_txt := "—"
		if ias > 15.0:
			var sec := (w_dist_nm / ias) * 3600.0
			eta_txt = "%d:%02d" % [int(sec / 60.0), int(fmod(sec, 60.0))]
		_wp_info_lbl.text = "X %+.0f m  Z %+.0f m\nDIST %.2f nm  BRG %03d°\nETA  %s (est.)" % [wp_xz.x, wp_xz.y, w_dist_nm, roundi(w_brg), eta_txt]
		_clear_wp_btn.visible = true
	else:
		_wp_info_lbl.text = "No active waypoint.\nLeft-click map to drop pin.\nRight-click to clear."
		_clear_wp_btn.visible = false


func _update_cursor_readout() -> void:
	var span_nm := span_x_m / 1852.0
	if not _cursor_inside or _map_canvas.size.x < 10.0:
		_cursor_lbl.text = "View: %.1f nm wide  •  Drag: Pan  •  Scroll: Zoom  •  Click: Drop WP  •  Right-Click: Clear  •  M / Tab / Esc: Close" % span_nm
		return
	var aid := str(data.get("airport_id", "modern_airport_v2"))
	var wp := _px_to_world(_cursor_px)
	var elev := MapDataCache.sample_elevation_m(aid, wp.x, wp.y)
	var elev_txt := ("OCEAN" if (aid == "challenge_strip_v1" and elev < -47.0) else ("ELEV %d m" % roundi(elev)))
	var ac_x := float(data.get("x", 0.0))
	var ac_z := float(data.get("z", 0.0))
	var dx := wp.x - ac_x
	var dz := wp.y - ac_z
	var dist_nm := sqrt(dx * dx + dz * dz) / 1852.0
	var brg := fposmod(rad_to_deg(atan2(dx, -dz)), 360.0)
	_cursor_lbl.text = "X %+.0f m  Z %+.0f m  •  %s  •  From AC: %03d° / %.2f nm  •  View: %.1f nm" % [wp.x, wp.y, elev_txt, roundi(brg), dist_nm, span_nm]


func _on_canvas_draw() -> void:
	var rect := Rect2(Vector2.ZERO, _map_canvas.size)
	if rect.size.x < 50.0 or rect.size.y < 50.0:
		return
	var draw_data := data.duplicate()
	draw_data["waypoint_active"] = wp_active
	draw_data["waypoint_xz"] = wp_xz
	var opts := {
		"track_up": track_up,
		"show_sat": show_sat,
		"show_buildings": show_buildings,
		"show_ils": show_ils,
		"show_trail": show_trail,
		"show_landmarks": show_landmarks,
		"is_full": true,
	}
	MapDataCache.draw_tactical_map(_map_canvas, rect, draw_data, cam_center_xz, span_x_m, opts)

	var font := ThemeDB.fallback_font
	# Compass badge (top-left)
	var comp_c := Vector2(36.0, 36.0)
	_map_canvas.draw_circle(comp_c, 24.0, Color(0.03, 0.05, 0.09, 0.84))
	_map_canvas.draw_arc(comp_c, 24.0, 0.0, TAU, 32, Color(0.38, 0.60, 0.80, 0.78), 1.4, true)
	var n_ang := -deg_to_rad(float(data.get("hdg_deg", 90.0))) if track_up else 0.0
	var n_dir := Vector2(sin(n_ang), -cos(n_ang))
	var n_perp := Vector2(-n_dir.y, n_dir.x)
	_map_canvas.draw_colored_polygon(PackedVector2Array([comp_c + n_dir * 10.5, comp_c + n_perp * 4.2, comp_c - n_perp * 4.2]), Color(1.0, 0.38, 0.32, 0.96))
	_map_canvas.draw_colored_polygon(PackedVector2Array([comp_c - n_dir * 10.0, comp_c + n_perp * 3.8, comp_c - n_perp * 3.8]), Color(0.75, 0.84, 0.94, 0.85))
	_map_canvas.draw_string(font, comp_c + n_dir * 17.5 + Vector2(-4.0, 3.5), "N", HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(1.0, 0.56, 0.46))

	# Scale bar (bottom-left)
	var bar_nm := MapDataCache.nice_range_nm(span_x_m)
	var px_per_m := rect.size.x / maxf(span_x_m, 100.0)
	var bar_px := clampf(bar_nm * 1852.0 * px_per_m, 40.0, 220.0)
	var bx := 18.0
	var by := rect.size.y - 18.0
	_map_canvas.draw_rect(Rect2(bx - 6.0, by - 20.0, bar_px + 12.0, 26.0), Color(0.03, 0.05, 0.09, 0.72), true)
	_map_canvas.draw_line(Vector2(bx, by), Vector2(bx + bar_px, by), Color(0.88, 0.95, 1.0, 0.95), 2.0)
	_map_canvas.draw_line(Vector2(bx, by - 5.0), Vector2(bx, by), Color(0.88, 0.95, 1.0, 0.95), 2.0)
	_map_canvas.draw_line(Vector2(bx + bar_px, by - 5.0), Vector2(bx + bar_px, by), Color(0.88, 0.95, 1.0, 0.95), 2.0)
	var s_lbl := ("%.2f nm" % bar_nm) if bar_nm < 1.0 else ("%d nm" % roundi(bar_nm))
	_map_canvas.draw_string(font, Vector2(bx + 2.0, by - 6.0), s_lbl, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.90, 0.96, 1.0))

	# Hover crosshair reticle
	if _cursor_inside and not _panning:
		_map_canvas.draw_line(Vector2(_cursor_px.x - 10.0, _cursor_px.y), Vector2(_cursor_px.x + 10.0, _cursor_px.y), Color(0.85, 0.94, 1.0, 0.45), 1.0)
		_map_canvas.draw_line(Vector2(_cursor_px.x, _cursor_px.y - 10.0), Vector2(_cursor_px.x, _cursor_px.y + 10.0), Color(0.85, 0.94, 1.0, 0.45), 1.0)
