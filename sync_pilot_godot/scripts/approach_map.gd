extends Control
class_name ApproachMap

# Upgraded 2D dark-glass Tactical Minimap & Cockpit MFD.
# Renders cached terrain relief / coastline / USGS orthoimagery, buildings, river,
# runway + ILS localizer fan, compass rose, range ring, flight trail, custom waypoint,
# and off-screen edge chevrons. Click or press M / Tab to expand full tactical map.

signal map_clicked
signal zoom_changed(new_span_m: float)

const MIN_SPAN_M := 900.0
const MAX_SPAN_M := 16000.0

var is_mfd := false
var track_up := false
var mini_span_m := 3200.0
var show_sat := true
var hovered := false

var data: Dictionary = {
	"airport_id": "modern_airport_v2",
	"short_label": "GA 960m",
	"aircraft_id": "da40",
	"rwy_cx": 0.0,
	"rwy_len_m": 960.0,
	"rwy_width_m": 45.0,
	"rwy_hdg_deg": 90.0,
	"rwy_z": 210.0,
	"tdz_x": -380.0,
	"x": -410.0,
	"z": 210.0,
	"hdg_deg": 90.0,
	"wind_n_mps": 0.0,
	"wind_e_mps": 0.0,
	"ils_loc_deg": 0.0,
	"ils_gs_deg": 0.0,
	"agl_ft": 0.0,
}


func _ready() -> void:
	if not is_mfd:
		mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		mouse_entered.connect(func():
			hovered = true
			queue_redraw()
		)
		mouse_exited.connect(func():
			hovered = false
			queue_redraw()
		)


func update_map(d: Dictionary) -> void:
	data = d
	if d.has("track_up"):
		track_up = bool(d["track_up"])
	if d.has("show_sat"):
		show_sat = bool(d["show_sat"])
	queue_redraw()


func _gui_input(event: InputEvent) -> void:
	if is_mfd:
		return
	if event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_LEFT:
			map_clicked.emit()
			accept_event()
		elif event.button_index == MOUSE_BUTTON_WHEEL_UP:
			mini_span_m = clampf(mini_span_m * 0.80, MIN_SPAN_M, MAX_SPAN_M)
			zoom_changed.emit(mini_span_m)
			queue_redraw()
			accept_event()
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			mini_span_m = clampf(mini_span_m * 1.25, MIN_SPAN_M, MAX_SPAN_M)
			zoom_changed.emit(mini_span_m)
			queue_redraw()
			accept_event()


func _draw() -> void:
	var font := ThemeDB.fallback_font
	var rect := Rect2(Vector2.ZERO, size)
	if rect.size.x < 110.0 or rect.size.y < 80.0:
		return

	var rwy_cx := float(data.get("rwy_cx", 0.0))
	var rwy_len := float(data.get("rwy_len_m", 960.0))
	var rwy_z := float(data.get("rwy_z", 210.0))
	var tdz_x := float(data.get("tdz_x", -380.0))
	var ac_x := float(data.get("x", -410.0))
	var ac_z := float(data.get("z", rwy_z))

	# Keep aircraft cleanly inside view — blend gently toward runway center when close,
	# lock smoothly on aircraft when flying away (never clamp aircraft to corner edge!)
	var dist_rwy := Vector2(ac_x - rwy_cx, ac_z - rwy_z).length()
	var span_x := maxf(mini_span_m, rwy_len * 1.35)
	var cam_center := Vector2(ac_x, ac_z)
	if dist_rwy < span_x * 0.42:
		var blend := clampf(1.0 - dist_rwy / maxf(span_x * 0.42, 1.0), 0.0, 0.55)
		cam_center = cam_center.lerp(Vector2(rwy_cx, rwy_z), blend)

	var opts := {
		"track_up": track_up,
		"show_sat": show_sat,
		"show_buildings": true,
		"show_ils": true,
		"show_trail": true,
		"show_landmarks": true,
		"is_full": false,
	}
	MapDataCache.draw_tactical_map(self, rect, data, cam_center, span_x, opts)

	# Top & bottom translucent HUD scrim bars for >=4.5:1 contrast over ortho/terrain
	draw_rect(Rect2(0.0, 0.0, size.x, 20.0), Color(0.03, 0.05, 0.09, 0.78), true)
	draw_rect(Rect2(0.0, size.y - 20.0, size.x, 20.0), Color(0.03, 0.05, 0.09, 0.80), true)

	# Header + Distance to TDZ
	var dist_m := sqrt(pow(tdz_x - ac_x, 2.0) + pow(rwy_z - ac_z, 2.0))
	var dist_nm := dist_m / 1852.0
	var ap_tag := str(data.get("short_label", ""))
	if ap_tag.is_empty():
		ap_tag = ("RWY %.1fkm" % (rwy_len / 1000.0)) if rwy_len >= 1000.0 else ("RWY %dm" % roundi(rwy_len))
	draw_string(font, Vector2(8.0, 14.0), "%s • %.2f nm" % [ap_tag, dist_nm], HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.88, 0.94, 1.0))

	# Expand cue badge (top-right, hidden on 3D cockpit MFD)
	if not is_mfd:
		var badge_col := Color(1.0, 0.72, 0.28, 1.0) if hovered else Color(0.62, 0.82, 0.98, 0.88)
		var b_rect := Rect2(size.x - 42.0, 2.0, 38.0, 16.0)
		draw_rect(b_rect, Color(0.16, 0.24, 0.34, 0.82) if hovered else Color(0.08, 0.13, 0.20, 0.72), true)
		draw_rect(b_rect, badge_col, false, 1.0)
		draw_string(font, Vector2(b_rect.position.x + 5.0, 13.5), "M ↗", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, badge_col)

	# Wind arrow (bottom-left)
	var wn := float(data.get("wind_n_mps", 0.0))
	var we := float(data.get("wind_e_mps", 0.0))
	var wspd_kt := sqrt(wn * wn + we * we) * 1.94384
	if wspd_kt > 0.5:
		var wc := Vector2(18.0, size.y - 10.0)
		var wdir := Vector2(we, -wn).normalized()
		if track_up:
			var rot := -deg_to_rad(float(data.get("hdg_deg", 90.0)))
			wdir = Vector2(wdir.x * cos(rot) - wdir.y * sin(rot), wdir.x * sin(rot) + wdir.y * cos(rot))
		draw_line(wc - wdir * 6.0, wc + wdir * 6.0, Color(0.35, 0.85, 1.0, 0.95), 1.8)
		draw_circle(wc + wdir * 6.0, 2.0, Color(0.35, 0.85, 1.0, 1.0))
		draw_string(font, Vector2(30.0, size.y - 6.0), "%dkt" % roundi(wspd_kt), HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.65, 0.92, 1.0))
	else:
		draw_string(font, Vector2(8.0, size.y - 6.0), "CALM", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.66, 0.78, 0.88))

	# Orientation + LOC readout (bottom-right)
	var loc_txt := "LOC %+.1f°" % float(data.get("ils_loc_deg", 0.0))
	draw_string(font, Vector2(8.0, size.y - 6.0), loc_txt, HORIZONTAL_ALIGNMENT_RIGHT, size.x - 16.0, 9, Color(0.98, 0.48, 0.90))

	# Crisp outer border (warm amber glow on hover so player knows minimap opens!)
	var border_col := Color(1.0, 0.64, 0.22, 0.96) if (hovered and not is_mfd) else Color(0.36, 0.56, 0.76, 0.84)
	draw_rect(rect.grow(-0.75), border_col, false, 2.0 if (hovered and not is_mfd) else 1.5)
