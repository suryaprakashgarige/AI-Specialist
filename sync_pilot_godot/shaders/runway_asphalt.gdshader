shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// CC0 scanned PBR weathered asphalt shader (Poly Haven aerial_asphalt_01)
// blended with rotated multi-scale anti-tiling + longitudinal tire rubber wear.

uniform sampler2D asphalt_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_rgh : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 base_color : source_color = vec3(0.16, 0.168, 0.182);
uniform vec3 tire_dark : source_color = vec3(0.055, 0.058, 0.066);
uniform float grain_scale = 0.11;
uniform float wear_strength : hint_range(0.0, 1.0) = 0.55;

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

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec3 unpack_nrm(vec3 rgb) {
	vec2 xy = rgb.xy * 2.0 - 1.0;
	return vec3(xy, sqrt(max(1.0 - dot(xy, xy), 0.001)));
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float px_m = max(length(fwidth(wp)), 0.001);
	float fine_fade = 1.0 - smoothstep(0.04, 0.35, px_m);

	mat2 rot = mat2(vec2(0.76, -0.65), vec2(0.65, 0.76));
	vec2 uv1 = wp * grain_scale;
	vec2 uv2 = (rot * wp) * (grain_scale * 0.39) + vec2(0.41, 0.27);

	vec3 alb1 = texture(asphalt_alb, uv1).rgb;
	vec3 alb2 = texture(asphalt_alb, uv2).rgb;
	vec3 scan_alb = mix(alb2, alb1, 0.55);

	// Normalize scanned albedo brightness relative to base_color so runway stays dark tarmac
	float macro = vnoise(wp * 0.035) * 0.65 + vnoise(wp * 0.11) * 0.35;
	float streaks = vnoise(vec2(wp.x * 0.012, wp.y * 0.32));
	vec3 col = scan_alb * (base_color / vec3(0.32)) * (0.86 + macro * 0.28);
	col = mix(col, tire_dark, smoothstep(0.42, 0.84, streaks) * wear_strength * 0.48);

	vec3 n1 = unpack_nrm(texture(asphalt_nrm, uv1).rgb);
	vec3 n2 = unpack_nrm(texture(asphalt_nrm, uv2).rgb);
	vec3 bn = normalize(mix(vec3(0.0, 0.0, 1.0), normalize(n1 * 0.6 + n2 * 0.4), fine_fade * 0.85));

	float r1 = texture(asphalt_rgh, uv1).r;
	float r2 = texture(asphalt_rgh, uv2).r;
	float rgh = mix(r2, r1, 0.55);

	ALBEDO = col;
	NORMAL_MAP = bn * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = 0.65 * fine_fade + 0.15;
	ROUGHNESS = clamp(rgh * 0.92 + smoothstep(0.5, 0.85, streaks) * 0.08, 0.52, 0.95);
	SPECULAR = 0.38;
	METALLIC = 0.0;
}
