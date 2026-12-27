extends Control
class_name InputVisualizer

# Live Input Visualizer / Calibration readout (Video #12):
# Visualizes pitch/roll stick dot, deadzone ring, yaw bar, throttle bar,
# L/R differential toe-brake bars, and active source/clutch badge.
# Works seamlessly for Keyboard now, and Gamepad / HOTAS / ESP32 Smart Glove next.

var data: Dictionary = {
	"source": "KEYBOARD",
	"clutch": true,
	"raw_pitch": 0.0,
	"raw_roll": 0.0,
	"pitch": 0.0,
	"roll": 0.0,
	"yaw": 0.0,
	"throttle": 0.0,
	"left_brake": 0.0,
	"right_brake": 0.0,
	"deadzone": 0.04,
	"sensitivity": 1.0,
}


func update_inputs(d: Dictionary) -> void:
	data = d
	queue_redraw()


func _draw() -> void:
	var font := ThemeDB.fallback_font
	var w := size.x
	var h := size.y
	if w < 180.0 or h < 110.0:
		return

	draw_rect(Rect2(Vector2.ZERO, size), Color(0.04, 0.06, 0.10, 0.88), true)
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.32, 0.48, 0.66, 0.72), false, 1.5)

	# Header + source/clutch pill
	var src := str(data.get("source", "KEYBOARD"))
	var clutch := bool(data.get("clutch", true))
	draw_string(font, Vector2(8, 14), "INPUT  •  %s" % src, HORIZONTAL_ALIGNMENT_LEFT, -1, 10, Color(0.84, 0.92, 1.0))
	var badge_col := Color(0.22, 0.82, 0.48, 0.90) if clutch else Color(0.85, 0.52, 0.12, 0.90)
	draw_rect(Rect2(w - 58, 4, 50, 14), badge_col, true)
	draw_string(font, Vector2(w - 52, 14), "LIVE" if clutch else "HOLD", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.02, 0.04, 0.06))

	# Pitch/Roll crosshair box (left)
	var box := Rect2(10, 24, 96, 96)
	var c := box.get_center()
	draw_rect(box, Color(0.06, 0.09, 0.14, 0.92), true)
	draw_rect(box, Color(0.38, 0.54, 0.72, 0.72), false, 1.0)
	draw_line(Vector2(box.position.x, c.y), Vector2(box.end.x, c.y), Color(0.35, 0.48, 0.62, 0.45), 1.0)
	draw_line(Vector2(c.x, box.position.y), Vector2(c.x, box.end.y), Color(0.35, 0.48, 0.62, 0.45), 1.0)

	var dz := clampf(float(data.get("deadzone", 0.04)), 0.0, 0.25)
	draw_arc(c, dz * 44.0, 0.0, TAU, 24, Color(0.99, 0.72, 0.22, 0.65), 1.2)

	var raw_pt := c + Vector2(float(data.get("raw_roll", 0.0)), float(data.get("raw_pitch", 0.0))) * 44.0
	var out_pt := c + Vector2(float(data.get("roll", 0.0)), float(data.get("pitch", 0.0))) * 44.0
	draw_circle(raw_pt, 3.0, Color(0.55, 0.68, 0.85, 0.60))
	draw_circle(out_pt, 4.5, Color(1.0, 0.55, 0.16, 1.0))

	# Yaw bar below box
	var yb := Rect2(10, 126, 96, 10)
	draw_rect(yb, Color(0.06, 0.09, 0.14, 0.92), true)
	draw_rect(yb, Color(0.38, 0.54, 0.72, 0.65), false, 1.0)
	var yaw := clampf(float(data.get("yaw", 0.0)), -1.0, 1.0)
	var yc := yb.position.x + yb.size.x * 0.5
	draw_rect(Rect2(minf(yc, yc + yaw * 46.0), yb.position.y + 1, absf(yaw * 46.0), 8), Color(0.35, 0.85, 1.0, 0.92), true)
	draw_string(font, Vector2(10, 148), "YAW %+.2f   DZ %.2f" % [yaw, dz], HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.75, 0.85, 0.96))

	# Throttle vertical bar (right-mid)
	var tb := Rect2(118, 24, 18, 96)
	draw_rect(tb, Color(0.06, 0.09, 0.14, 0.92), true)
	draw_rect(tb, Color(0.38, 0.54, 0.72, 0.72), false, 1.0)
	var thr := clampf(float(data.get("throttle", 0.0)), 0.0, 1.0)
	var th := thr * 92.0
	draw_rect(Rect2(tb.position.x + 2, tb.end.y - 2 - th, 14, th), Color(0.32, 0.90, 0.56, 0.92), true)
	draw_string(font, Vector2(116, 134), "THR", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.75, 0.85, 0.96))

	# Differential Left / Right Toe Brakes
	var lb := clampf(float(data.get("left_brake", 0.0)), 0.0, 1.0)
	var rb := clampf(float(data.get("right_brake", 0.0)), 0.0, 1.0)
	var lbb := Rect2(148, 24, 14, 96)
	var rbb := Rect2(168, 24, 14, 96)
	for pair in [[lbb, lb], [rbb, rb]]:
		var r: Rect2 = pair[0]
		var v: float = pair[1]
		draw_rect(r, Color(0.06, 0.09, 0.14, 0.92), true)
		draw_rect(r, Color(0.38, 0.54, 0.72, 0.72), false, 1.0)
		var bh := v * 92.0
		draw_rect(Rect2(r.position.x + 2, r.end.y - 2 - bh, 10, bh), Color(0.96, 0.30, 0.24, 0.94), true)
	draw_string(font, Vector2(149, 134), "L", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.85, 0.65, 0.65))
	draw_string(font, Vector2(169, 134), "R", HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.85, 0.65, 0.65))
	draw_string(font, Vector2(118, 148), "S %.2fx" % float(data.get("sensitivity", 1.0)), HORIZONTAL_ALIGNMENT_LEFT, -1, 9, Color(0.75, 0.85, 0.96))
