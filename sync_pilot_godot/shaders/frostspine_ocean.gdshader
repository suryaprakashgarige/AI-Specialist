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

vec3 unpack_nrm(vec3 rgb) {
	vec2 xy = rgb.xy * 2.0 - 1.0;
	return vec3(xy, sqrt(max(1.0 - dot(xy, xy), 0.001)));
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
	float near_fade = 1.0 - smoothstep(2200.0, 14000.0, dist);
	float mid_fade = 1.0 - smoothstep(8000.0, 38000.0, dist);
	float t = TIME * 0.014;
	mat2 r1 = mat2(vec2(0.60, -0.80), vec2(0.80, 0.60));
	vec2 n0 = unpack_nrm(texture(wave_normal_map, wp * 0.0011 + vec2(t * 0.6, -t * 0.35)).rgb).xy;
	vec2 n1 = unpack_nrm(texture(wave_normal_map, (r1 * wp) * 0.0038 + vec2(-t * 0.9, t * 0.55)).rgb).xy;
	vec2 slope = n0 * (0.14 * (0.15 + 0.85 * mid_fade)) + n1 * (0.11 * near_fade);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(slope.x, 0.0, slope.y, 0.0)).xyz);

	vec3 water_col = mix(shallow_color, mid_color, smoothstep(0.0, 0.16, depth_n));
	water_col = mix(water_col, deep_color, smoothstep(0.14, 0.65, depth_n));

	// Animated white surf foam strictly along ocean-connected coasts
	float fn = texture(wave_normal_map, wp * 0.011 + vec2(t * 0.5, t * 0.35)).r;
	float foam = clamp(pow(shore, 6.0) * clamp((fn - 0.36) * 4.5, 0.0, 1.0), 0.0, 1.0);

	float ndotv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fresnel = 0.02 + 0.98 * pow(1.0 - ndotv, 4.0);
	vec3 col = mix(water_col, sky_reflect_tint, clamp(fresnel * 0.72, 0.0, 0.78));
	float foam_luma = clamp(dot(sky_reflect_tint, vec3(0.35, 0.45, 0.20)) * 1.35, 0.16, 0.88);
	col = mix(col, vec3(foam_luma), foam * 0.65);

	ALBEDO = col;
	ROUGHNESS = clamp(0.08 + foam * 0.42 + night_rough_boost, 0.05, 0.70);
	SPECULAR = 0.55;
}
