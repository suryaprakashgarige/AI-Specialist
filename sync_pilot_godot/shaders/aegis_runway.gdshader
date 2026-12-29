shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Real-world meter PBR sloped runway shader for Aegis Bay (lukla_16, terrace_10, ridge_6).
// UV.x = lateral distance from centerline (meters), UV.y = longitudinal distance from end A (meters).
// Combines CC0 Poly Haven aerial_asphalt_01 + dirty_concrete shoulders with procedural ICAO markings.

uniform sampler2D asphalt_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_rgh : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D conc_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D conc_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D conc_rgh : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;

uniform float rwy_width_m = 26.0;
uniform float rwy_len_m = 560.0;
uniform float sh_width_m = 6.5;
uniform int num_a = 35;
uniform int num_b = 17;
uniform int piano_pairs = 3;
uniform float wetness : hint_range(0.0, 1.0) = 0.0;

float hash21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(
		mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

vec3 unpack_nrm(vec3 rgb) {
	vec2 xy = rgb.xy * 2.0 - 1.0;
	return vec3(xy, sqrt(max(1.0 - dot(xy, xy), 0.001)));
}

float sd_seg(vec2 p, vec2 a, vec2 b) {
	vec2 pa = p - a;
	vec2 ba = b - a;
	float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0.0, 1.0);
	return length(pa - ba * h);
}

float sd_rbox(vec2 p, vec2 b, float rad) {
	vec2 q = abs(p) - b + vec2(rad);
	return length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0) - rad;
}

float sd_digit(int d, vec2 p) {
	// Smooth rounded-stroke vector aviation numerals in normalized [0..1] x [0..1] box.
	float r = 0.095;
	float s = 9.0;
	if (d == 0) {
		s = abs(sd_rbox(p - vec2(0.5, 0.5), vec2(0.32, 0.41), 0.24));
	} else if (d == 1) {
		s = min(sd_seg(p, vec2(0.54, 0.09), vec2(0.54, 0.91)),
			min(sd_seg(p, vec2(0.31, 0.72), vec2(0.54, 0.91)),
				sd_seg(p, vec2(0.32, 0.09), vec2(0.76, 0.09))));
	} else if (d == 2) {
		s = min(sd_seg(p, vec2(0.20, 0.73), vec2(0.34, 0.90)),
			min(sd_seg(p, vec2(0.34, 0.90), vec2(0.66, 0.90)),
			min(sd_seg(p, vec2(0.66, 0.90), vec2(0.80, 0.74)),
			min(sd_seg(p, vec2(0.80, 0.74), vec2(0.73, 0.54)),
			min(sd_seg(p, vec2(0.73, 0.54), vec2(0.20, 0.09)),
				sd_seg(p, vec2(0.20, 0.09), vec2(0.82, 0.09)))))));
	} else if (d == 3) {
		s = min(sd_seg(p, vec2(0.22, 0.80), vec2(0.42, 0.90)),
			min(sd_seg(p, vec2(0.42, 0.90), vec2(0.68, 0.88)),
			min(sd_seg(p, vec2(0.68, 0.88), vec2(0.79, 0.72)),
			min(sd_seg(p, vec2(0.79, 0.72), vec2(0.66, 0.52)),
			min(sd_seg(p, vec2(0.66, 0.52), vec2(0.42, 0.52)),
			min(sd_seg(p, vec2(0.66, 0.52), vec2(0.80, 0.34)),
			min(sd_seg(p, vec2(0.80, 0.34), vec2(0.72, 0.14)),
			min(sd_seg(p, vec2(0.72, 0.14), vec2(0.44, 0.09)),
				sd_seg(p, vec2(0.44, 0.09), vec2(0.20, 0.20))))))))));
	} else if (d == 5) {
		s = min(sd_seg(p, vec2(0.78, 0.90), vec2(0.24, 0.90)),
			min(sd_seg(p, vec2(0.24, 0.90), vec2(0.21, 0.54)),
			min(sd_seg(p, vec2(0.21, 0.54), vec2(0.56, 0.57)),
			min(sd_seg(p, vec2(0.56, 0.57), vec2(0.79, 0.43)),
			min(sd_seg(p, vec2(0.79, 0.43), vec2(0.77, 0.20)),
			min(sd_seg(p, vec2(0.77, 0.20), vec2(0.54, 0.09)),
				sd_seg(p, vec2(0.54, 0.09), vec2(0.20, 0.18))))))));
	} else if (d == 7) {
		s = min(sd_seg(p, vec2(0.18, 0.90), vec2(0.82, 0.90)),
			sd_seg(p, vec2(0.82, 0.90), vec2(0.36, 0.09)));
	} else if (d == 9) {
		s = abs(sd_rbox(p - vec2(0.50, 0.68), vec2(0.29, 0.22), 0.17));
		s = min(s, min(sd_seg(p, vec2(0.79, 0.66), vec2(0.77, 0.28)),
			min(sd_seg(p, vec2(0.77, 0.28), vec2(0.58, 0.10)),
				sd_seg(p, vec2(0.58, 0.10), vec2(0.26, 0.15)))));
	}
	return s - r;
}

float sample_two_digits(int num, vec2 local_m, float char_w, float char_h, float gap_m, float aa_m) {
	int tens = clamp(num / 10, 0, 9);
	int ones = num - tens * 10;
	float half_span = char_w + gap_m * 0.5;
	if (abs(local_m.x) > half_span + aa_m || local_m.y < -aa_m || local_m.y > char_h + aa_m) {
		return 0.0;
	}
	vec2 p_l = vec2((local_m.x + half_span) / char_w, local_m.y / char_h);
	vec2 p_r = vec2((local_m.x - gap_m * 0.5) / char_w, local_m.y / char_h);
	float d = 9.0;
	if (p_l.x > -0.15 && p_l.x < 1.15) d = min(d, sd_digit(tens, p_l));
	if (p_r.x > -0.15 && p_r.x < 1.15) d = min(d, sd_digit(ones, p_r));
	float aa_u = max(aa_m / char_w, 0.025);
	return 1.0 - smoothstep(-aa_u, aa_u, d);
}

float box_mask(vec2 p, vec2 c, vec2 hs, float aa) {
	vec2 d = abs(p - c) - hs;
	float m = max(d.x, d.y);
	return 1.0 - smoothstep(-aa, aa, m);
}

void fragment() {
	vec2 lm = UV; // x = lateral meters [-TW/2..+TW/2], y = along meters [0..L]
	float half_w = rwy_width_m * 0.5;
	float half_tw = half_w + sh_width_m;
	float ax = abs(lm.x);
	float px_m = max(length(fwidth(lm)), 0.002);
	float fine_fade = 1.0 - smoothstep(0.08, 0.95, px_m);
	float mid_fade = 1.0 - smoothstep(0.35, 3.5, px_m);

	// Rotated multi-scale UVs to eliminate tiling on both asphalt & concrete
	mat2 rot = mat2(vec2(0.76, -0.65), vec2(0.65, 0.76));
	vec2 uv1 = lm * 0.14;
	vec2 uv2 = (rot * lm) * 0.052 + vec2(0.41, 0.27);
	vec2 uv3 = lm * 0.015 + vec2(0.17, 0.63);

	// === ASPHALT BASE (CC0 aerial_asphalt_01) ===
	vec3 a1 = texture(asphalt_alb, uv1).rgb;
	vec3 a2 = texture(asphalt_alb, uv2).rgb;
	vec3 a3 = texture(asphalt_alb, uv3).rgb;
	vec3 asph_scan = mix(mix(a3, a2, 0.55), a1, 0.45);
	float macro = vnoise(lm * 0.032) * 0.55 + vnoise(lm * 0.11) * 0.30 + vnoise(lm * 0.38) * 0.15;
	float tar_patch = smoothstep(0.58, 0.82, vnoise(lm * 0.075 + vec2(3.7, -5.2)));
	vec3 asph_col = asph_scan * (vec3(0.155, 0.158, 0.168) / vec3(0.31)) * (0.74 + macro * 0.52);
	asph_col *= mix(1.0, 0.70, tar_patch * 0.48);

	// Paving lane seams (~4.3 m) & transverse joints (~32 m)
	float seam_l = smoothstep(0.075, 0.0, abs(fract(lm.x / 4.3 + 0.5) - 0.5)) * mid_fade;
	float seam_t = smoothstep(0.035, 0.0, abs(fract(lm.y / 32.0 + 0.5) - 0.5)) * mid_fade;
	float seam = clamp(seam_l * 0.24 + seam_t * 0.28, 0.0, 0.40);
	asph_col *= 1.0 - seam * 0.50;

	// Touchdown rubber skid tracks (paired main-gear tracks inside both ends!)
	float d_end = min(lm.y, rwy_len_m - lm.y);
	float tdz_env = smoothstep(30.0, 95.0, d_end) * (1.0 - smoothstep(140.0, 260.0, d_end));
	float roll_env = smoothstep(18.0, 80.0, d_end) * 0.26;
	float track_lat = exp(-pow((ax - 2.35) / 2.2, 2.0)) + exp(-pow((ax - 0.65) / 1.4, 2.0)) * 0.42;
	float wide_lat = exp(-pow(ax / 6.2, 2.0)) * 0.42;
	float streak_n = vnoise(vec2(lm.x * 0.85, lm.y * 0.012)) * 0.62 + vnoise(vec2(lm.x * 2.4, lm.y * 0.032)) * 0.38;
	float skids = smoothstep(0.26, 0.78, streak_n);
	float rubber = clamp((tdz_env * 0.90 + roll_env) * (track_lat * 0.85 + wide_lat * 0.40) * skids * 1.15, 0.0, 0.84);
	// Light oil/centerline grime along mountain STOL track
	float oil = exp(-pow(ax / 1.6, 2.0)) * smoothstep(20.0, 75.0, d_end) * 0.16;
	asph_col = mix(asph_col, vec3(0.048, 0.050, 0.055), clamp(rubber * 0.76 + oil, 0.0, 0.88));

	vec3 an1 = unpack_nrm(texture(asphalt_nrm, uv1).rgb);
	vec3 an2 = unpack_nrm(texture(asphalt_nrm, uv2).rgb);
	vec3 asph_n = normalize(mix(vec3(0.0, 0.0, 1.0), normalize(an1 * 0.65 + an2 * 0.35), fine_fade * 0.95));
	float ar = mix(texture(asphalt_rgh, uv2).r, texture(asphalt_rgh, uv1).r, 0.55);
	float asph_rgh = mix(clamp(ar * 0.92 + (macro - 0.5) * 0.24 + seam * 0.14, 0.62, 0.96), 0.36, rubber * 0.76);

	// === WEATHERED CONCRETE / GRAVEL SHOULDERS (CC0 dirty_concrete) ===
	vec2 cuv1 = lm * 0.11;
	vec2 cuv2 = (rot * lm) * 0.041 + vec2(0.23, 0.71);
	vec3 c1 = texture(conc_alb, cuv1).rgb;
	vec3 c2 = texture(conc_alb, cuv2).rgb;
	vec3 sh_col = mix(c2, c1, 0.52) * (vec3(0.36, 0.335, 0.30) / vec3(0.54)) * (0.82 + macro * 0.36);
	// Subtle weathered concrete expansion seams (~6 m) without bathroom-tile regularity
	float c_seam = max(
		smoothstep(0.032, 0.0, abs(fract(lm.y / 8.0 + 0.5) - 0.5)),
		smoothstep(0.032, 0.0, abs(fract(lm.x / 7.0 + 0.5) - 0.5))
	) * mid_fade;
	sh_col *= 1.0 - c_seam * 0.14;
	// Dark weathered dirt/moss creep along outer shoulder edge (grounds strip into hillside!)
	float outer_t = smoothstep(half_w + sh_width_m * 0.42, half_tw, ax);
	float edge_n = vnoise(lm * 0.28 + vec2(-2.1, 8.3));
	sh_col = mix(sh_col, vec3(0.14, 0.135, 0.10), clamp(outer_t * (0.45 + 0.55 * edge_n), 0.0, 0.85));
	// Narrow dirt stain along asphalt-to-shoulder curb joint
	float joint_ao = exp(-abs(ax - half_w) / 0.45) * 0.36;
	sh_col *= 1.0 - joint_ao;
	asph_col *= 1.0 - exp(-max(half_w - ax, 0.0) / 0.55) * 0.22;
	// Subtle end-lip grime & concrete threshold apron (0..3.5 m)
	float end_apron = 1.0 - smoothstep(2.8, 3.6, d_end);
	asph_col = mix(asph_col, sh_col * 0.78, end_apron * 0.72);

	vec3 cn1 = unpack_nrm(texture(conc_nrm, cuv1).rgb);
	vec3 cn2 = unpack_nrm(texture(conc_nrm, cuv2).rgb);
	vec3 sh_n = normalize(mix(vec3(0.0, 0.0, 1.0), normalize(cn1 * 0.62 + cn2 * 0.38), fine_fade * 0.90));
	float sh_rgh = clamp(mix(texture(conc_rgh, cuv2).r, texture(conc_rgh, cuv1).r, 0.55) * 0.95 + c_seam * 0.10, 0.74, 0.97);

	// Blend asphalt vs shoulder cleanly along ±half_w
	float aa_edge = max(px_m * 0.85, 0.06);
	float is_asph = 1.0 - smoothstep(half_w - aa_edge, half_w + aa_edge, ax);
	vec3 col = mix(sh_col, asph_col, is_asph);
	vec3 nrm = normalize(mix(sh_n, asph_n, is_asph));
	float rgh = mix(sh_rgh, asph_rgh, is_asph);
	float spec = mix(0.24, mix(0.32, 0.60, rubber), is_asph);

	// === PROCEDURAL ICAO RUNWAY MARKINGS (infinite sharpness, zero Z-fighting!) ===
	float aa = max(px_m * 0.7, 0.04);
	float paint = 0.0;

	// 1. Threshold transverse bars (1.8 m deep, inset 3.5 m from ends)
	paint = max(paint, box_mask(lm, vec2(0.0, 4.4), vec2(half_w - 0.8, 0.9), aa));
	paint = max(paint, box_mask(lm, vec2(0.0, rwy_len_m - 4.4), vec2(half_w - 0.8, 0.9), aa));

	// 2. Side edge stripes (0.45 m wide)
	float edge_x = half_w - 0.85;
	if (d_end > 3.5) {
		paint = max(paint, box_mask(vec2(ax, lm.y), vec2(edge_x, rwy_len_m * 0.5), vec2(0.24, rwy_len_m * 0.5 - 3.5), aa));
	}

	// 3. Real ICAO Piano Keys (symmetric pairs left & right of centerline!)
	float pk_len = clamp(rwy_len_m * 0.036, 16.0, 26.0);
	float pk_y0 = 6.8;
	float pk_span = (half_w - 2.3) - 1.3;
	int pairs = clamp(piano_pairs, 2, 4);
	float slot = pk_span / float(pairs);
	float bar_hw = min(slot * 0.30, 0.92);
	for (int k = 0; k < 4; k++) {
		if (k >= pairs) break;
		float bx = 1.4 + slot * (float(k) + 0.5);
		paint = max(paint, box_mask(vec2(ax, lm.y), vec2(bx, pk_y0 + pk_len * 0.5), vec2(bar_hw, pk_len * 0.5), aa));
		paint = max(paint, box_mask(vec2(ax, rwy_len_m - lm.y), vec2(bx, pk_y0 + pk_len * 0.5), vec2(bar_hw, pk_len * 0.5), aa));
	}

	// 4. Smooth Vector SDF Two-Digit Runway Designator Numbers (35/17, 02/20, 09/27)
	float dig_y0 = pk_y0 + pk_len + 6.5;
	float char_h = clamp(rwy_width_m * 0.62, 14.0, 22.0);
	float char_w = char_h * 0.34;
	float char_gap = char_w * 0.30;
	paint = max(paint, sample_two_digits(num_a, vec2(lm.x, lm.y - dig_y0), char_w, char_h, char_gap, aa));
	paint = max(paint, sample_two_digits(num_b, vec2(-lm.x, (rwy_len_m - lm.y) - dig_y0), char_w, char_h, char_gap, aa));

	// 5. Aiming Point Blocks (proportional for short mountain STOL strips!)
	float aim_y = clamp(rwy_len_m * 0.22, 95.0, 200.0);
	float aim_hl = clamp(rwy_len_m * 0.022, 10.0, 20.0);
	float aim_x = half_w * 0.44;
	float aim_hw = clamp(rwy_width_m * 0.068, 1.5, 2.6);
	paint = max(paint, box_mask(vec2(ax, lm.y), vec2(aim_x, aim_y), vec2(aim_hw, aim_hl), aa));
	paint = max(paint, box_mask(vec2(ax, rwy_len_m - lm.y), vec2(aim_x, aim_y), vec2(aim_hw, aim_hl), aa));

	// 6. Clean Centerline Dashes (strictly between the two designators — zero overlap!)
	float cl_start = dig_y0 + char_h + 7.5;
	if (d_end > cl_start && ax < 0.65) {
		float cl_span = rwy_len_m - 2.0 * cl_start;
		float n_seg = max(2.0, floor(cl_span / 32.0 + 0.5));
		float pitch = cl_span / n_seg;
		float local_s = mod(lm.y - cl_start, pitch);
		float dash_len = pitch * 0.54;
		float dash_on = smoothstep(-aa, aa, local_s) * (1.0 - smoothstep(dash_len - aa, dash_len + aa, local_s));
		float cl_w = 1.0 - smoothstep(0.26 - aa * 0.4, 0.26 + aa * 0.4, ax);
		paint = max(paint, dash_on * cl_w);
	}

	// Keep markings strictly inside asphalt & weather/scuff with aggregate + rubber!
	paint *= is_asph;
	float chip = smoothstep(0.18, 0.55, vnoise(lm * 0.62 + vec2(9.1, -3.4)) * 0.65 + vnoise(lm * 2.1) * 0.35);
	float paint_wear = paint * (0.76 + 0.24 * chip) * (1.0 - rubber * 0.52);
	vec3 paint_col = mix(vec3(0.76, 0.74, 0.69), vec3(0.84, 0.82, 0.77), chip);
	col = mix(col, paint_col, clamp(paint_wear, 0.0, 0.94));
	rgh = mix(rgh, 0.68, clamp(paint_wear, 0.0, 0.85));

	// Optional rain wetness (ready for Task 5!)
	float wet_rgh = mix(rgh, 0.14, wetness * 0.82);
	col *= mix(1.0, 0.68, wetness * 0.55);

	ALBEDO = col;
	NORMAL_MAP = nrm * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = (0.95 * fine_fade + 0.25 * mid_fade) * mix(1.0, 0.55, wetness);
	ROUGHNESS = wet_rgh;
	SPECULAR = mix(spec, 0.78, wetness);
	CLEARCOAT = clamp(rubber * 0.22 + wetness * 0.72, 0.0, 0.85);
	CLEARCOAT_ROUGHNESS = mix(0.45, 0.10, wetness);
	METALLIC = 0.0;
}
