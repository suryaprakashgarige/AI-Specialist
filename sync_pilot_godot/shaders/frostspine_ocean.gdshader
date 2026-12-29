shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space ocean shader for Frostspine bay + Mirror Lake + outer horizon ring.
uniform sampler2D masks_map : repeat_disable, filter_linear_mipmap;
uniform sampler2D wave_normal_map : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec2 origin_xz = vec2(12800.0, -30720.0);
uniform float world_size_m = 61440.0;
uniform vec3 shallow_color : source_color = vec3(0.09, 0.38, 0.42);
uniform vec3 mid_color : source_color = vec3(0.03, 0.19, 0.27);
uniform vec3 deep_color : source_color = vec3(0.014, 0.068, 0.145);
uniform vec3 sky_reflect_tint : source_color = vec3(0.46, 0.66, 0.86);
uniform float night_rough_boost : hint_range(0.0, 0.3) = 0.0;

varying vec3 v_world_pos;

float w_hash(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float w_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(
		mix(w_hash(i), w_hash(i + vec2(1.0, 0.0)), f.x),
		mix(w_hash(i + vec2(0.0, 1.0)), w_hash(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

// 6 non-orthogonal directional wave derivatives (exact analytic slope: ZERO grid, ZERO moire!)
vec2 ocean_slope(vec2 p, float t, float near_f, float mid_f) {
	vec2 s = vec2(0.0);
	// Low-frequency long swells (visible from high altitude & mid distance)
	vec2 d0 = vec2(0.985, 0.169); float p0 = dot(p, d0) * 0.024 + t * 0.85; s += d0 * cos(p0) * (0.045 * mid_f);
	vec2 d1 = vec2(0.462, 0.887); float p1 = dot(p, d1) * 0.039 - t * 1.05; s += d1 * cos(p1) * (0.040 * mid_f);
	vec2 d2 = vec2(-0.673, 0.740); float p2 = dot(p, d2) * 0.068 + t * 1.32; s += d2 * cos(p2) * (0.032 * mid_f);
	// Higher-frequency chop & ripples (attenuated cleanly with distance to eliminate aliasing)
	vec2 d3 = vec2(0.745, -0.667); float p3 = dot(p, d3) * 0.129 - t * 1.75; s += d3 * cos(p3) * (0.030 * near_f);
	vec2 d4 = vec2(-0.296, -0.955); float p4 = dot(p, d4) * 0.231 + t * 2.25; s += d4 * cos(p4) * (0.024 * near_f);
	vec2 d5 = vec2(-0.851, -0.525); float p5 = dot(p, d5) * 0.397 - t * 2.85; s += d5 * cos(p5) * (0.018 * near_f);
	return s;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	vec2 uv_m = (wp - origin_xz) / world_size_m;
	bool inside = uv_m.x >= 0.0 && uv_m.x <= 1.0 && uv_m.y >= 0.0 && uv_m.y <= 1.0;
	vec4 msk = inside ? texture(masks_map, uv_m) : vec4(0.0, 1.0, 0.0, 0.15);
	float depth_n = msk.g;    // 0 at shore, 1 at >= 300 m deep
	float shore = msk.b;      // ocean-connected shore proximity (0 in Mirror Lake)

	float dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float near_fade = 1.0 - smoothstep(1200.0, 9500.0, dist);
	float mid_fade = 1.0 - smoothstep(5500.0, 26000.0, dist);
	float t = TIME * 0.45;
	vec2 slope = ocean_slope(wp, t, near_fade, mid_fade);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(slope.x, 0.0, slope.y, 0.0)).xyz);

	vec3 water_col = mix(shallow_color, mid_color, smoothstep(0.0, 0.16, depth_n));
	water_col = mix(water_col, deep_color, smoothstep(0.14, 0.65, depth_n));

	// Animated white surf foam strictly along ocean-connected coasts (non-periodic noise)
	float fn = w_noise(wp * 0.032 + vec2(t * 0.18, t * 0.12)) * 0.6 + w_noise(wp * 0.095 - vec2(t * 0.24, -t * 0.09)) * 0.4;
	float foam = clamp(pow(shore, 6.0) * clamp((fn - 0.34) * 3.8, 0.0, 1.0), 0.0, 1.0);

	float ndotv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fresnel = 0.02 + 0.98 * pow(1.0 - ndotv, 4.0);
	vec3 col = mix(water_col, sky_reflect_tint, clamp(fresnel * 0.72, 0.0, 0.78));
	float foam_luma = clamp(dot(sky_reflect_tint, vec3(0.35, 0.45, 0.20)) * 1.35, 0.16, 0.88);
	col = mix(col, vec3(foam_luma), foam * 0.65);

	ALBEDO = col;
	ROUGHNESS = clamp(0.075 + (1.0 - near_fade) * 0.055 + foam * 0.42 + night_rough_boost, 0.05, 0.70);
	SPECULAR = 0.58;
}
