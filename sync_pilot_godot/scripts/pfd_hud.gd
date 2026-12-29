extends Control
class_name PfdHud

# Crisp 2D vector Primary Flight Display (PFD) rendered natively at 60 FPS:
# - Artificial horizon with pitch ladder, bank arc & aircraft reticle
# - Airspeed tape (kt) with stall warning strip
# - Altitude tape (ft) + vertical speed readout (fpm)
# - Live ILS Localizer & Glideslope deviation diamonds
# - Wind vector, AoA/stall banner, surface/fault annunciators, landing scorecard

var data: Dictionary = {
	"aircraft_id": "da40",
	"ias_kt": 0.0,
	"alt_ft": 0.0,
	"agl_ft": 0.0,
	"vs_fpm": 0.0,
	"hdg_deg": 90.0,
	"pitch_deg": 0.0,
	"roll_deg": 0.0,
	"aoa_deg": 0.0,
	"beta_deg": 0.0,
	"stall_mps": 30.4,
	"stall_warning": false,
	"on_ground": true,
	"ils_loc_deg": 0.0,
	"ils_gs_deg": 0.0,
	"wind_n_mps": 0.0,
	"wind_e_mps": 0.0,
	"surface": "PAVED",
	"active_fault": "none",
	"eng_status": [650.0],
	"thr_pct": 0.0,
	"flap_deg": 0.0,
	"gear_txt": "DN",
	"rec_active": false,
	"last_landing": null,
	"jsbsim_online": false,
	"autonomy_mode": "MANUAL",
	"autonomy_alpha": 0.0,
	"workload_score": 0.0,
}

var blink_t := 0.0
var show_scorecard := false


func update_telemetry(t: Dictionary, dt: float) -> void:
	data = t
	blink_t += dt
	queue_redraw()


func _draw() -> void:
	var font := ThemeDB.fallback_font
	var rect := Rect2(Vector2.ZERO, size)
	if rect.size.x < 180.0 or rect.size.y < 140.0:
		return

	# Panel backdrop
	draw_rect(rect, Color(0.04, 0.06, 0.10, 0.84), true)
	draw_rect(rect, Color(0.32, 0.56, 0.78, 0.85), false, 2.0)

	var center := Vector2(size.x * 0.5, size.y * 0.43)
	var adi_r := clampf(minf((size.x - 156.0) * 0.5, size.y * 0.275), 44.0, 96.0)

	# --- Attitude Indicator (ADI) ---
	var pitch_deg := float(data.get("pitch_deg", 0.0))
	var roll_deg := float(data.get("roll_deg", 0.0))
	var roll_rad := deg_to_rad(roll_deg)

	var adi_rect := Rect2(center.x - adi_r, center.y - adi_r, adi_r * 2.0, adi_r * 2.0)
	draw_rect(adi_rect, Color(0.11, 0.37, 0.68, 0.96), true)

	# Ground polygon rotated by bank & shifted by pitch
	var ppd := adi_r / 22.0 # pixels per degree
	var up_n := Vector2(-sin(roll_rad), -cos(roll_rad))
	var right_n := Vector2(cos(roll_rad), -sin(roll_rad))
	var horizon_pt := center + up_n * (-pitch_deg * ppd)
	var span := adi_r * 2.2
	var poly := PackedVector2Array([
		horizon_pt - right_n * span,
		horizon_pt + right_n * span,
		horizon_pt + right_n * span - up_n * span,
		horizon_pt - right_n * span - up_n * span,
	])
	var clipped := Geometry2D.intersect_polygons(poly, PackedVector2Array([
		adi_rect.position,
		Vector2(adi_rect.end.x, adi_rect.position.y),
		adi_rect.end,
		Vector2(adi_rect.position.x, adi_rect.end.y),
	]))
	for p in clipped:
		draw_colored_polygon(p, Color(0.46, 0.28, 0.13, 0.96))

	# Pitch ladder (-20..+20 step 5) clipped cleanly to ADI box edges (Liang-Barsky)
	for deg in range(-20, 25, 5):
		var lp := center + up_n * ((deg - pitch_deg) * ppd)
		var half_w := (adi_r * 0.85) if deg == 0 else ((adi_r * 0.36) if (deg % 10 == 0) else (adi_r * 0.18))
		var a := lp - right_n * half_w
		var b := lp + right_n * half_w
		var seg := _clip_segment(a, b, adi_rect)
		if seg.size() == 2:
			var col := Color(1, 1, 1, 0.92) if deg == 0 else Color(0.95, 0.97, 1.0, 0.78)
			draw_line(seg[0], seg[1], col, 2.0 if deg == 0 else 1.2)
			if deg != 0 and (deg % 10 == 0) and adi_rect.grow_individual(-6.0, -6.0, -22.0, -6.0).has_point(seg[1]):
				draw_string(font, seg[1] + Vector2(3, 4), "%d" % abs(deg), HORIZONTAL_ALIGNMENT_LEFT, -1, 10, col)

	# Outer ADI border & fixed aircraft wings reticle
	draw_rect(adi_rect, Color(0.75, 0.86, 0.96, 0.9), false, 1.6)
	var yel := Color(0.99, 0.84, 0.15, 1.0)
	draw_line(center + Vector2(-28, 0), center + Vector2(-8, 0), yel, 3.0)
	draw_line(center + Vector2(8, 0), center + Vector2(28, 0), yel, 3.0)
	draw_line(center + Vector2(-8, 0), center + Vector2(-8, 7), yel, 3.0)
	draw_line(center + Vector2(8, 0), center + Vector2(8, 7), yel, 3.0)
	draw_circle(center, 2.5, yel)

	# Bank pointer triangle at top
	var bank_y := adi_rect.position.y + 8.0
	draw_colored_polygon(PackedVector2Array([
		Vector2(center.x, bank_y),
		Vector2(center.x - 5, bank_y + 8),
		Vector2(center.x + 5, bank_y + 8),
	]), Color.WHITE)
	var bank_dot := center + Vector2(sin(-roll_rad), -cos(-roll_rad)) * (adi_r - 12.0)
	draw_circle(bank_dot, 3.2, yel)

	# --- ILS Localizer & Glideslope Diamonds ---
	var loc_deg := clampf(float(data.get("ils_loc_deg", 0.0)), -4.0, 4.0)
	var gs_deg := clampf(float(data.get("ils_gs_deg", 0.0)), -2.0, 2.0)
	var mag := Color(0.96, 0.35, 0.88, 1.0)

	# Localizer bar below ADI
	var loc_y := adi_rect.end.y + 8.0
	draw_line(Vector2(center.x - adi_r * 0.72, loc_y), Vector2(center.x + adi_r * 0.72, loc_y), Color(0.55, 0.65, 0.75, 0.7), 1.5)
	for i in [-2, -1, 0, 1, 2]:
		var dx := float(i) * (adi_r * 0.34)
		draw_circle(Vector2(center.x + dx, loc_y), 2.0, Color.WHITE)
	var loc_px := Vector2(center.x - (loc_deg / 4.0) * (adi_r * 0.68), loc_y)
	_draw_diamond(loc_px, 5.0, mag)

	# Glideslope bar right of ADI
	var gs_x := adi_rect.end.x + 10.0
	draw_line(Vector2(gs_x, center.y - adi_r * 0.72), Vector2(gs_x, center.y + adi_r * 0.72), Color(0.55, 0.65, 0.75, 0.7), 1.5)
	for i in [-2, -1, 0, 1, 2]:
		var dy := float(i) * (adi_r * 0.34)
		draw_circle(Vector2(gs_x, center.y + dy), 2.0, Color.WHITE)
	var gs_px := Vector2(gs_x, center.y + (gs_deg / 2.0) * (adi_r * 0.68))
	_draw_diamond(gs_px, 5.0, mag)

	# --- Airspeed Tape (left) ---
	var ias := float(data.get("ias_kt", 0.0))
	var stall_kt := float(data.get("stall_mps", 30.4)) * 1.94384
	var spd_box := Rect2(6.0, adi_rect.position.y, 40.0, adi_r * 2.0)
	draw_rect(spd_box, Color(0.06, 0.09, 0.14, 0.92), true)
	draw_rect(spd_box, Color(0.5, 0.65, 0.8, 0.75), false, 1.0)
	var spd_ppk := spd_box.size.y / 80.0
	# Stall speed red strip
	var stall_y := center.y + (ias - stall_kt) * spd_ppk
	if stall_y < spd_box.end.y:
		var top_y := clampf(stall_y, spd_box.position.y, spd_box.end.y)
		draw_rect(Rect2(spd_box.end.x - 5.0, top_y, 5.0, spd_box.end.y - top_y), Color(0.95, 0.22, 0.22, 0.9), true)
	var base_k := floori((ias - 40.0) / 10.0) * 10
	for k in range(base_k, base_k + 95, 10):
		if k < 0:
			continue
		var ty := center.y + (ias - float(k)) * spd_ppk
		if ty >= spd_box.position.y + 4.0 and ty <= spd_box.end.y - 4.0:
			draw_line(Vector2(spd_box.end.x - 6, ty), Vector2(spd_box.end.x, ty), Color.WHITE, 1.0)
			draw_string(font, Vector2(spd_box.position.x + 4, ty + 4), "%d" % k, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.85, 0.92, 1.0))
	draw_rect(Rect2(spd_box.position.x - 2, center.y - 10, spd_box.size.x + 4, 20), Color(0.02, 0.04, 0.07, 1.0), true)
	draw_rect(Rect2(spd_box.position.x - 2, center.y - 10, spd_box.size.x + 4, 20), Color(0.35, 0.85, 0.55, 1.0), false, 1.5)
	draw_string(font, Vector2(spd_box.position.x + 4, center.y + 4), "%3d" % roundi(ias), HORIZONTAL_ALIGNMENT_LEFT, -1, 12, Color(0.55, 1.0, 0.72))

	# --- Altitude Tape (right) ---
	var alt := float(data.get("alt_ft", 0.0))
	var vs_fpm := float(data.get("vs_fpm", 0.0))
	var alt_box := Rect2(size.x - 54.0, adi_rect.position.y, 48.0, adi_r * 2.0)
	draw_rect(alt_box, Color(0.06, 0.09, 0.14, 0.92), true)
	draw_rect(alt_box, Color(0.5, 0.65, 0.8, 0.75), false, 1.0)
	var alt_ppf := alt_box.size.y / 800.0
	var base_a := floori((alt - 400.0) / 100.0) * 100
	for a_ft in range(base_a, base_a + 950, 100):
		if a_ft < 0:
			continue
		var ty := center.y + (alt - float(a_ft)) * alt_ppf
		if ty >= alt_box.position.y + 4.0 and ty <= alt_box.end.y - 4.0:
			draw_line(Vector2(alt_box.position.x, ty), Vector2(alt_box.position.x + 5, ty), Color.WHITE, 1.0)
			draw_string(font, Vector2(alt_box.position.x + 8, ty + 4), "%d" % a_ft, HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.85, 0.92, 1.0))
	draw_rect(Rect2(alt_box.position.x - 2, center.y - 10, alt_box.size.x + 4, 20), Color(0.02, 0.04, 0.07, 1.0), true)
	draw_rect(Rect2(alt_box.position.x - 2, center.y - 10, alt_box.size.x + 4, 20), Color(0.35, 0.75, 1.0, 1.0), false, 1.5)
	draw_string(font, Vector2(alt_box.position.x + 5, center.y + 4), "%4d" % roundi(alt), HORIZONTAL_ALIGNMENT_LEFT, -1, 11, Color(0.65, 0.9, 1.0))
	draw_string(font, Vector2(alt_box.position.x + 2, alt_box.position.y - 8), "VS %+d" % roundi(vs_fpm), HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.9, 0.95, 1.0))

	# --- Heading & Top Status Row ---
	var hdg := fposmod(float(data.get("hdg_deg", 90.0)), 360.0)
	draw_string(font, Vector2(8, 15), "HDG %03d°  AoA %.1f°" % [roundi(hdg), float(data.get("aoa_deg", 0.0))], HORIZONTAL_ALIGNMENT_LEFT, -1, 11, Color(0.82, 0.92, 1.0))

	# Wind indicator top right
	var wn := float(data.get("wind_n_mps", 0.0))
	var we := float(data.get("wind_e_mps", 0.0))
	var wspd_kt := sqrt(wn * wn + we * we) * 1.94384
	draw_string(font, Vector2(size.x - 78, 15), "WND %d kt" % roundi(wspd_kt), HORIZONTAL_ALIGNMENT_LEFT, -1, 11, Color(0.75, 0.95, 1.0))

	# Recording dot
	if bool(data.get("rec_active", false)):
		draw_circle(Vector2(center.x, 11), 4.5, Color(1.0, 0.2, 0.2, 0.95 if int(blink_t * 2.0) % 2 == 0 else 0.4))
		draw_string(font, Vector2(center.x + 8, 15), "REC", HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(1.0, 0.35, 0.35))

	# --- Bottom Annunciators ---
	var by := size.y - 10.0
	var eng_raw = data.get("eng_status", [])
	var eng_arr: Array = eng_raw if eng_raw is Array else []
	var eng_txt := ""
	if str(data.get("aircraft_id", "da40")) in ["a320", "a320neo"] and eng_arr.size() >= 2:
		eng_txt = "N1 %.0f/%.0f%%" % [float(eng_arr[0]), float(eng_arr[1])]
	elif str(data.get("aircraft_id", "da40")) == "f16" and eng_arr.size() >= 1:
		eng_txt = "N1 %.0f%%" % float(eng_arr[0])
	elif eng_arr.size() >= 1:
		eng_txt = "RPM %d" % roundi(float(eng_arr[0]))
	draw_string(font, Vector2(8, by), "%s  THR %d%%  FLP %d°  %s" % [
		eng_txt, roundi(float(data.get("thr_pct", 0.0))), roundi(float(data.get("flap_deg", 0.0))), str(data.get("gear_txt", "DN"))
	], HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.72, 0.95, 0.78))

	var surf := str(data.get("surface", "PAVED"))
	if surf != "PAVED" and surf != "AIR":
		draw_string(font, Vector2(size.x - 52, by), surf, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(1.0, 0.76, 0.24))

	# --- Warnings: Stall / Active Fault ---
	if bool(data.get("stall_warning", false)):
		var flash := (int(blink_t * 6.0) % 2) == 0
		draw_rect(Rect2(center.x - 42, adi_rect.position.y + 24, 84, 20), Color(0.92, 0.12, 0.12, 0.92 if flash else 0.45), true)
		draw_string(font, Vector2(center.x - 24, adi_rect.position.y + 39), "STALL", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color.WHITE)

	# --- Shared Autonomy Authority (alpha) & Cognitive Workload (W) bars ---
	var am := str(data.get("autonomy_mode", "MANUAL"))
	var a_val := clampf(float(data.get("autonomy_alpha", 0.0)), 0.0, 1.0)
	var w_val := clampf(float(data.get("workload_score", 0.0)), 0.0, 1.0)
	var show_ai_w := am != "MANUAL" or w_val > 0.20
	if show_ai_w:
		var bw := adi_r * 0.96
		var ay := size.y - 26.0
		var acol := Color(0.08, 0.72, 0.92) if am == "AUTO_RECOVER" else (Color(0.10, 0.85, 0.76) if am == "SHARED" else Color(0.28, 0.88, 0.48))
		draw_rect(Rect2(8, ay, bw, 5), Color(0.12, 0.18, 0.26, 0.88), true)
		draw_rect(Rect2(8, ay, bw * a_val, 5), acol, true)
		draw_string(font, Vector2(8, ay - 2), "AI %d%%" % roundi(a_val * 100.0), HORIZONTAL_ALIGNMENT_LEFT, -1, 9, acol)
		var wcol := Color(0.32, 0.92, 0.56) if w_val < 0.40 else (Color(1.0, 0.78, 0.25) if w_val < 0.72 else Color(1.0, 0.28, 0.24))
		var wx := size.x - 8.0 - bw
		draw_rect(Rect2(wx, ay, bw, 5), Color(0.12, 0.18, 0.26, 0.88), true)
		draw_rect(Rect2(wx, ay, bw * w_val, 5), wcol, true)
		draw_string(font, Vector2(wx, ay - 2), "W %d%%" % roundi(w_val * 100.0), HORIZONTAL_ALIGNMENT_LEFT, -1, 9, wcol)

	var fault := str(data.get("active_fault", "none"))
	var ecam := str(data.get("ecam_alert", ""))
	var fbw_law := str(data.get("fbw_law", ""))
	if fbw_law != "":
		var lcol := Color(0.32, 0.92, 0.56) if fbw_law in ["NORMAL", "FLARE"] else Color(1.0, 0.72, 0.18)
		draw_string(font, Vector2(8, 28), "FBW: %s" % fbw_law, HORIZONTAL_ALIGNMENT_LEFT, -1, 9, lcol)
	var banner_y := size.y - (53.0 if show_ai_w else 36.0)
	if fault != "" and fault != "none":
		draw_rect(Rect2(6, banner_y, minf(size.x - 12, 165), 14), Color(0.85, 0.35, 0.05, 0.92), true)
		draw_string(font, Vector2(10, banner_y + 11), "FAULT: %s" % fault.to_upper(), HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color.WHITE)
		banner_y -= 16.0
	if ecam != "":
		draw_rect(Rect2(6, banner_y, minf(size.x - 12, 220), 14), Color(0.75, 0.18, 0.08, 0.92), true)
		draw_string(font, Vector2(10, banner_y + 11), ecam, HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color.WHITE)

	# --- Landing Quality Scorecard (optional; disabled on 2D overlay when ScorecardModal is shown) ---
	var lnd = data.get("last_landing", null)
	if show_scorecard and lnd is Dictionary and not lnd.is_empty():
		var rating := str(lnd.get("rating", ""))
		var rcol := Color(0.32, 0.92, 0.56) if rating in ["BUTTER", "SMOOTH"] else (Color(1.0, 0.78, 0.25) if rating == "FIRM" else Color(1.0, 0.32, 0.28))
		var sc_rect := Rect2(center.x - 95, size.y - 62, 190, 32)
		draw_rect(sc_rect, Color(0.05, 0.07, 0.12, 0.94), true)
		draw_rect(sc_rect, rcol, false, 1.5)
		draw_string(font, Vector2(sc_rect.position.x + 8, sc_rect.position.y + 13), "LDG: %s  (%d fpm)" % [rating, roundi(float(lnd.get("touchdownFpm", 0.0)))], HORIZONTAL_ALIGNMENT_LEFT, -1, 10, rcol)
		draw_string(font, Vector2(sc_rect.position.x + 8, sc_rect.position.y + 26), "CL %+.1fm  TDZ %+.0fm" % [float(lnd.get("centerlineErrM", 0.0)), float(lnd.get("tdzDistM", 0.0))], HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.88, 0.94, 1.0))


func _clip_segment(a: Vector2, b: Vector2, r: Rect2) -> PackedVector2Array:
	var d := b - a
	var t0 := 0.0
	var t1 := 1.0
	var checks := [
		[-d.x, a.x - r.position.x],
		[d.x, r.end.x - a.x],
		[-d.y, a.y - r.position.y],
		[d.y, r.end.y - a.y],
	]
	for ch in checks:
		var p: float = ch[0]
		var q: float = ch[1]
		if absf(p) < 1e-6:
			if q < 0.0:
				return PackedVector2Array()
		else:
			var t := q / p
			if p < 0.0:
				t0 = maxf(t0, t)
			else:
				t1 = minf(t1, t)
			if t0 > t1:
				return PackedVector2Array()
	return PackedVector2Array([a + d * t0, a + d * t1])


func _draw_diamond(c: Vector2, r: float, col: Color) -> void:
	draw_colored_polygon(PackedVector2Array([
		c + Vector2(0, -r),
		c + Vector2(r, 0),
		c + Vector2(0, r),
		c + Vector2(-r, 0),
	]), col)
