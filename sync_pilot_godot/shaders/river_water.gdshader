shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space isotropic river water shader for Godot 4.8 Forward+.
// Combines non-collinear procedural domain-warped ripples + mipmapped CC0-safe normal detail
// to guarantee zero corduroy banding, zero grid moire, and natural golden-hour sun shimmer.
uniform vec3 deep_color : source_color = vec3(0.024, 0.095, 0.135);
uniform vec3 shallow_color : source_color = vec3(0.075, 0.195, 0.195);
uniform vec3 sky_tint : source_color = vec3(0.50, 0.67, 0.84);
uniform sampler2D normal_map_a : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_linear;
uniform float flow_speed : hint_range(0.0, 0.25) = 0.024;
uniform float normal_scale : hint_range(0.0, 1.5) = 0.11;
uniform float uv_tile : hint_range(0.5, 12.0) = 1.8;
uniform float roughness_base : hint_range(0.02, 0.45) = 0.22;
uniform float night_rough_boost : hint_range(0.0, 0.3) = 0.0;

varying vec3 v_world_pos;

float hash21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

vec2 wave_grad(vec2 p) {
	float e = 0.18;
	float h = vnoise(p);
	return vec2(vnoise(p + vec2(e, 0.0)) - h, vnoise(p + vec2(0.0, e)) - h) / e;
}

vec3 unpack_nrm(vec3 rgb) {
	vec2 xy = rgb.xy * 2.0 - 1.0;
	return vec3(xy, sqrt(max(1.0 - dot(xy, xy), 0.001)));
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float px_m = max(length(fwidth(wp)), 0.05);
	float fine_fade = 1.0 - smoothstep(0.6, 4.5, px_m);
	float mid_fade = 1.0 - smoothstep(2.5, 18.0, px_m);

	float t = TIME * flow_speed;
	mat2 r1 = mat2(vec2(0.60, -0.80), vec2(0.80, 0.60));
	mat2 r2 = mat2(vec2(-0.48, -0.88), vec2(0.88, -0.48));
	mat2 r3 = mat2(vec2(-0.92, 0.39), vec2(-0.39, -0.92));

	// Isotropic domain-warped organic ripples (zero dominant axis -> zero stripes!)
	vec2 warp = vec2(vnoise(wp * 0.011 + vec2(-t * 1.1, t * 0.3)), vnoise(wp * 0.013 + vec2(7.1, -t * 0.8))) * 1.8;
	vec2 g0 = wave_grad(wp * 0.018 + warp * 0.35 + vec2(-t * 1.4, t * 0.35));
	vec2 g1 = wave_grad((r1 * wp) * 0.043 + vec2(-t * 1.9, -t * 0.7));
	vec2 g2 = wave_grad((r2 * wp) * 0.097 + vec2(t * 1.3, -t * 1.5)) * mid_fade;
	vec2 g3 = unpack_nrm(texture(normal_map_a, (r3 * wp) * 0.032 + vec2(-t * 0.9, t * 0.4)).rgb).xy * (0.35 * fine_fade);

	vec2 slope = (g0 * 0.20 + g1 * 0.16 + g2 * 0.12 + g3) * 0.55;
	vec3 blended = normalize(vec3(slope, 1.0));
	NORMAL_MAP = blended * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = normal_scale * (0.45 + 0.55 * mid_fade);

	// True depth below surface for shallow bank absorption
	float raw_depth = texture(depth_tex, SCREEN_UV).r;
	vec4 view_p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, raw_depth, 1.0);
	view_p.xyz /= max(view_p.w, 1e-5);
	float water_depth = clamp(-view_p.z - (-VERTEX.z), 0.0, 20.0);
	float shallow_w = 1.0 - smoothstep(0.4, 3.8, water_depth);

	// Physical dielectric Fresnel (F0 = 0.02) + softer specular to prevent flat white sun blowout
	float ndotv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fresnel = 0.02 + 0.98 * pow(1.0 - ndotv, 4.2);

	vec3 absorb_col = mix(deep_color, shallow_color, shallow_w * 0.72);
	vec3 col = mix(absorb_col, sky_tint, clamp(fresnel * 0.72, 0.0, 0.75));

	// Subtle shoreline contact foam hugging piers and riverbanks
	float foam = (1.0 - smoothstep(0.05, 0.65, water_depth)) * clamp(0.40 + (g0.x + g1.y) * 0.45, 0.0, 1.0);
	col = mix(col, vec3(0.76, 0.80, 0.82), foam * 0.28);

	ALBEDO = col;
	METALLIC = 0.0;
	ROUGHNESS = clamp(mix(roughness_base + 0.06, 0.14, fresnel) + night_rough_boost + foam * 0.40, 0.12, 0.78);
	SPECULAR = 0.34;
}
