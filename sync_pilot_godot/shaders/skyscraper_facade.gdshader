shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space architectural curtain-wall skyscraper facade (zero UV dependency, fwidth anti-aliased).
// Replaces glowing Tron-stripe boxes across Korshaven, Valencroft, and Aegis Bay megacities.

uniform vec3 facade_tint : source_color = vec3(0.46, 0.49, 0.54);
uniform vec3 glass_tint : source_color = vec3(0.14, 0.22, 0.31);
uniform vec3 roof_tint : source_color = vec3(0.24, 0.25, 0.27);
uniform float glass_ratio : hint_range(0.20, 0.92) = 0.72;
uniform float bay_w_m : hint_range(1.5, 8.0) = 2.8;
uniform float floor_h_m : hint_range(2.6, 6.0) = 3.8;
uniform float night_factor : hint_range(0.0, 1.0) = 0.0;

varying vec3 v_wp;
varying vec3 v_wn;

float hash21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	// True flat geometric face normal via derivatives (kills diagonal smooth-normal creases on Valencroft towers!)
	vec3 wn = normalize(cross(dFdx(v_wp), dFdy(v_wp)));
	if (dot(wn, v_wn) < 0.0) wn = -wn;
	vec3 vn = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
	if (dot(vn, NORMAL) < 0.0) vn = -vn;
	NORMAL = vn;
	float is_roof = smoothstep(0.55, 0.80, abs(wn.y));

	// Rooftop weathered gravel/concrete with subtle panel seams (zero glowing roof windows)
	vec2 rcell = floor(v_wp.xz * 0.25);
	float r_var = mix(0.82, 1.16, hash21(rcell));
	float r_seam = step(0.06, fract(v_wp.x * 0.25)) * step(0.06, fract(v_wp.z * 0.25));
	vec3 roof_col = roof_tint * r_var * mix(0.76, 1.0, r_seam);

	// Side-wall world-space architectural bay & floor grid
	float u = (abs(wn.x) > abs(wn.z)) ? v_wp.z : v_wp.x;
	float v = v_wp.y;
	vec2 bid = floor(v_wp.xz / 48.0);
	vec2 g = vec2(u / bay_w_m, v / floor_h_m);
	vec2 fw = fwidth(g);
	float aa = smoothstep(0.16, 0.62, max(fw.x, fw.y));

	vec2 cell = floor(g);
	vec2 f = fract(g);
	float mx = (1.0 - glass_ratio) * 0.44;
	float my = (1.0 - glass_ratio) * 0.50;
	float px = smoothstep(mx, mx + 0.045, f.x) * (1.0 - smoothstep(1.0 - mx - 0.045, 1.0 - mx, f.x));
	float py = smoothstep(my, my + 0.045, f.y) * (1.0 - smoothstep(1.0 - my - 0.045, 1.0 - my, f.y));
	float pane_mask = px * py;
	float avg_glass = clamp(glass_ratio * 0.82, 0.22, 0.78);
	float is_glass = mix(pane_mask, avg_glass, aa);

	// Subtle per-room blinds/depth & vertical sky-reflection sheen + panel weathering (zero mid-wall seams!)
	float rm_rand = hash21(cell + bid * 7.3);
	float tw_rand = hash21(bid * 3.7 + vec2(2.1, 8.9));
	vec3 g_col = glass_tint * mix(0.72, 1.38, rm_rand) * mix(0.92, 1.08, tw_rand);
	float band_var = mix(0.88, 1.10, hash21(floor(vec2(u * 0.04, v * 0.05))));
	vec3 f_col = facade_tint * band_var * mix(0.93, 1.07, tw_rand);

	// Subtle horizontal spandrel shadow line below every floor slab
	float slab_ao = mix(0.76, 1.0, smoothstep(0.0, 0.14, f.y));
	f_col *= mix(slab_ao, 1.0, aa);

	// Clustered warm/cool office lighting at dusk & night (tight distant frequency fixes G03 amber blocks!)
	float fl_on = step(0.50, hash21(vec2(cell.y, bid.x * 3.1 + bid.y * 5.7)));
	float rm_on = step(0.50, hash21(cell + vec2(17.1, 4.9) + bid * 2.3));
	float fl_band = 0.36 + 0.64 * smoothstep(0.22, 0.72, sin(v * 1.65) * 0.5 + 0.5);
	float far_patch = smoothstep(0.58, 0.90, hash21(floor(vec2(u * 0.32, v * 0.28)) + bid * 1.9)) * 0.38 * fl_band;
	float temp = hash21(cell * 1.7 + vec2(9.3, 1.1));
	vec3 lit_col = mix(vec3(1.0, 0.62, 0.24), vec3(0.58, 0.76, 1.0), step(0.72, temp));
	vec3 far_col = mix(vec3(1.0, 0.64, 0.28), vec3(0.60, 0.78, 1.0), step(0.74, hash21(floor(vec2(u * 0.22, v * 0.22)) + vec2(3.1, 7.7))));
	float lit_val = mix(fl_on * rm_on, far_patch, aa);
	vec3 emis = mix(lit_col, far_col, aa) * lit_val * is_glass * (1.0 - is_roof) * night_factor * mix(1.85, 1.18, aa);

	vec3 wall_alb = mix(f_col, g_col, is_glass);
	// Soft nocturnal sky reflection tint so unlit glass towers keep silhouette depth at night
	wall_alb = mix(wall_alb, vec3(0.08, 0.12, 0.19), night_factor * 0.36 * is_glass * (1.0 - is_roof));
	ALBEDO = mix(wall_alb, roof_col, is_roof);
	METALLIC = mix(mix(0.05, 0.56, is_glass), 0.0, is_roof);
	ROUGHNESS = mix(mix(0.82, 0.12, is_glass), 0.90, is_roof);
	SPECULAR = mix(mix(0.30, 0.88, is_glass), 0.22, is_roof);
	EMISSION = emis;
}
