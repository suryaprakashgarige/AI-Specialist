shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Anti-tiled CC0 scanned PBR airfield grass & outer countryside shader
// (Grass004 ambientCG + grass_ground + farm_soil Poly Haven — zero noise-only ground).

uniform sampler2D grass_lush_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_lush_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_lush_rgh : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_dry_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_dry_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D soil_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;

uniform vec3 macro_tint_lush : source_color = vec3(0.84, 0.92, 0.78);
uniform vec3 macro_tint_dry : source_color = vec3(0.96, 0.91, 0.80);
uniform float macro_scale = 0.0085;
uniform float detail_scale = 0.095;

varying vec3 v_world_pos;
varying vec3 v_cam_pos;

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
	v_cam_pos = INV_VIEW_MATRIX[3].xyz;
}

vec3 unpack_nrm(vec3 rgb) {
	vec2 xy = rgb.xy * 2.0 - 1.0;
	return vec3(xy, sqrt(max(1.0 - dot(xy, xy), 0.001)));
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float dist = length(v_cam_pos - v_world_pos);
	float near_w = 1.0 - smoothstep(140.0, 620.0, dist);

	float n_broad = vnoise(wp * macro_scale) * 0.65 + vnoise(wp * macro_scale * 2.3 + vec2(7.3, -3.1)) * 0.35;
	float n_patch = vnoise(wp * macro_scale * 4.4 + vec2(-11.2, 5.7));
	float n_dirt = smoothstep(0.68, 0.88, vnoise(wp * macro_scale * 6.5 + vec2(-15.2, 9.4)));

	// Rotated dual-scale CC0 sampling prevents visible repeating grid at all altitudes
	mat2 rot_b = mat2(vec2(0.80, -0.60), vec2(0.60, 0.80));
	mat2 rot_c = mat2(vec2(0.54, 0.84), vec2(-0.84, 0.54));
	vec2 uv_a = wp * detail_scale;
	vec2 uv_b = (rot_b * wp) * (detail_scale * 0.37) + vec2(0.31, 0.17);
	vec2 uv_c = (rot_c * wp) * (detail_scale * 0.085) + vec2(0.53, 0.71);

	vec3 lush = mix(texture(grass_lush_alb, uv_a).rgb, texture(grass_lush_alb, uv_b).rgb, 0.50);
	vec3 lush_far = texture(grass_lush_alb, uv_c).rgb;
	vec3 dry = mix(texture(grass_dry_alb, uv_b).rgb, texture(grass_dry_alb, uv_c).rgb, 0.50);
	vec3 soil = texture(soil_alb, uv_b * 1.4).rgb;

	vec3 grass = mix(lush_far, lush, near_w * 0.75 + 0.25) * macro_tint_lush;
	vec3 col = mix(grass, dry * macro_tint_dry, smoothstep(0.42, 0.88, n_broad) * 0.38 + smoothstep(0.55, 0.88, n_patch) * 0.18);
	col = mix(col, soil * 0.88, n_dirt * 0.34);

	// Gentle damp darkening in low patches
	float damp = (1.0 - smoothstep(0.14, 0.34, n_broad)) * (1.0 - n_dirt);
	col *= (1.0 - damp * 0.16);

	vec3 n_lush = unpack_nrm(texture(grass_lush_nrm, uv_a).rgb);
	vec3 n_dry = unpack_nrm(texture(grass_dry_nrm, uv_b).rgb);
	float r_lush = texture(grass_lush_rgh, uv_a).r;
	vec3 blended_n = normalize(mix(vec3(0.0, 0.0, 1.0), normalize(mix(n_lush, n_dry, 0.45)), 0.16 + near_w * 0.52));

	ALBEDO = col;
	NORMAL_MAP = blended_n * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = mix(0.22, 0.72, near_w);
	ROUGHNESS = clamp(mix(0.88, r_lush, near_w * 0.65) + n_dirt * 0.05 - damp * 0.08, 0.70, 0.98);
	SPECULAR = 0.18;
	METALLIC = 0.0;
}
