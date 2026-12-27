extends Control
class_name ApproachMap

# Crisp 2D dark-glass Runway & ILS Approach Minimap (doubles as live 3D MFD / ND!).

var data: Dictionary = {
	"airport_id": "modern_airport_v2",
	"rwy_len_m": 960.0,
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


func update_map(d: Dictionary) -> void:
	data = d
	queue_redraw()


func _draw() -> void:
	var font := ThemeDB.fallback_font
	var rect := Rect2(Vector2.ZERO, size)
	if rect.size.x < 110.0 or rect.size.y < 80.0:
		return

	# Sleek dark-glass frame matching Video #10 HUD style
	draw_rect(rect, Color(0.04, 0.06, 0.10, 0.84), true)
	draw_rect(rect, Color(0.32, 0.48, 0.66, 0.72), false, 1.5)

	var rwy_len := float(data.get("rwy_len_m", 960.0))
	var rwy_z := float(data.get("rwy_z", 210.0))
	var tdz_x := float(data.get("tdz_x", -380.0))
	var ac_x := float(data.get("x", -410.0))
	var ac_z := float(data.get("z", rwy_z))
	var hdg_rad := deg_to_rad(float(data.get("hdg_deg", 90.0)))

	# Auto-scale world window centered between aircraft & runway center
	var span_x := maxf(rwy_len * 2.2, absf(ac_x) * 2.3 + 400.0)
	var scale := (size.x - 28.0) / span_x
	var cx := size.x * 0.54
	var cy := size.y * 0.56
	var origin := Vector2(cx, cy)

	# Helper closure via world offset relative to runway midpoint (0, rwy_z)
	var world_to_px := func(wx: float, wz: float) -> Vector2:
		return Vector2(origin.x + wx * scale, origin.y + (wz - rwy_z) * scale * 1.15)

	# Extended ILS centerline west of Runway 09
	var rwy_l: Vector2 = world_to_px.call(-rwy_len * 0.5, rwy_z)
	var rwy_r: Vector2 = world_to_px.call(rwy_len * 0.5, rwy_z)
	var ext_l: Vector2 = world_to_px.call(-rwy_len * 0.5 - 2400.0, rwy_z)
	ext_l.x = maxf(6.0, ext_l.x)
	rwy_l.x = maxf(10.0, rwy_l.x)
	if ext_l.x < rwy_l.x:
		draw_dashed_line(ext_l, rwy_l, Color(0.96, 0.35, 0.88, 0.72), 1.4, 5.0)
	var ext_r: Vector2 = world_to_px.call(rwy_len * 0.5 + 2400.0, rwy_z)
	ext_r.x = minf(size.x - 6.0, ext_r.x)
	if rwy_r.x < ext_r.x:
		draw_dashed_line(rwy_r, ext_r, Color(0.38, 0.76, 0.96, 0.45), 1.2, 5.0)

	# Runway strip
	var rw_h := maxf(5.0, 45.0 * scale * 2.0)
	draw_rect(Rect2(rwy_l.x, rwy_l.y - rw_h * 0.5, maxf(18.0, rwy_r.x - rwy_l.x), rw_h), Color(0.86, 0.90, 0.95, 0.95), true)
	# TDZ tick
	var tdz_pt: Vector2 = world_to_px.call(tdz_x, rwy_z)
	draw_line(tdz_pt + Vector2(0, -rw_h), tdz_pt + Vector2(0, rw_h), Color(0.22, 0.92, 0.56, 0.95), 1.5)
	draw_string(font, rwy_l + Vector2(-14, rw_h + 11), "09", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.75, 0.85, 0.95))
	draw_string(font, rwy_r + Vector2(2, rw_h + 11), "27", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.75, 0.85, 0.95))

	# Aircraft amber arrow (heading 90 = +X East -> pointing right)
	var ap: Vector2 = world_to_px.call(ac_x, ac_z)
	ap.x = clampf(ap.x, 12.0, size.x - 12.0)
	ap.y = clampf(ap.y, 26.0, size.y - 20.0)
	var fwd := Vector2(sin(hdg_rad), -cos(hdg_rad))
	var rgt := Vector2(-fwd.y, fwd.x)
	var amber := Color(1.0, 0.55, 0.16, 1.0)
	draw_colored_polygon(PackedVector2Array([
		ap + fwd * 8.0,
		ap - fwd * 5.0 + rgt * 5.5,
		ap - fwd * 2.5,
		ap - fwd * 5.0 - rgt * 5.5,
	]), amber)

	# Header + Distance to TDZ
	var dist_m := sqrt(pow(tdz_x - ac_x, 2.0) + pow(rwy_z - ac_z, 2.0))
	var dist_nm := dist_m / 1852.0
	var ap_tag := "HUB 3km" if rwy_len > 2000.0 else "GA 960m"
	draw_string(font, Vector2(8, 14), "%s  •  TDZ %.2f nm" % [ap_tag, dist_nm], HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.84, 0.92, 1.0))

	# Wind arrow (bottom-left)
	var wn := float(data.get("wind_n_mps", 0.0))
	var we := float(data.get("wind_e_mps", 0.0))
	var wspd_kt := sqrt(wn * wn + we * we) * 1.94384
	if wspd_kt > 0.5:
		var wc := Vector2(20.0, size.y - 16.0)
		var wdir := Vector2(we, -wn).normalized()
		draw_line(wc - wdir * 8.0, wc + wdir * 8.0, Color(0.35, 0.85, 1.0, 0.9), 2.0)
		draw_circle(wc + wdir * 8.0, 2.2, Color(0.35, 0.85, 1.0, 1.0))
		draw_string(font, Vector2(34, size.y - 12), "%d kt" % roundi(wspd_kt), HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.60, 0.90, 1.0))
	else:
		draw_string(font, Vector2(8, size.y - 10), "CALM", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.58, 0.72, 0.84))

	draw_string(font, Vector2(size.x - 74, size.y - 10), "LOC %+.1f°" % float(data.get("ils_loc_deg", 0.0)), HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.96, 0.45, 0.88))
