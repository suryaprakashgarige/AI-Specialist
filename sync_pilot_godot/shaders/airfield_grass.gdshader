shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space airfield terrain shader — eliminates "golf course" stripe repetition:
// layered meadow grass + dry straw patches + dusty bare dirt + damp hollows + micro grain.

#include "res://shaders/cloud_shadow.gdshaderinc"

uniform vec3 grass_lush : source_color = vec3(0.18, 0.27, 0.10);
uniform vec3 grass_olive : source_color = vec3(0.25, 0.29, 0.13);
uniform vec3 grass_dry : source_color = vec3(0.39, 0.35, 0.19);
uniform vec3 dirt_bare : source_color = vec3(0.31, 0.26, 0.18);
uniform float macro_scale = 0.0085;
uniform float detail_scale = 0.65;
uniform float cloud_shadow_strength = 0.34;
uniform float cloud_coverage = 0.42;
uniform vec2 cloud_sun_xz = vec2(-0.65, -0.50);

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

float fbm3(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	mat2 rot = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	for (int i = 0; i < 3; i++) {
		v += a * vnoise(p);
		p = rot * p * 2.03 + vec2(11.3, 5.7);
		a *= 0.5;
	}
	return v;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float n_broad = fbm3(wp * macro_scale);
	float n_patch = fbm3(wp * macro_scale * 4.1 + vec2(7.3, -3.1));
	float n_dirt = smoothstep(0.66, 0.82, fbm3(wp * macro_scale * 7.8 + vec2(-15.2, 9.4)));
	float n_micro = vnoise(wp * detail_scale) * 0.6 + vnoise(wp * detail_scale * 4.2) * 0.4;
	float n_blade = vnoise(wp * 6.5);

	// Blend lush, olive, dry straw & occasional bare earth spots
	vec3 col = mix(grass_lush, grass_olive, smoothstep(0.28, 0.72, n_broad));
	col = mix(col, grass_dry, smoothstep(0.48, 0.80, n_patch) * 0.82);
	col = mix(col, dirt_bare, n_dirt * 0.78);

	// Subtle worn earth & darker grass near edges, never crisp golf stripes
	float mow = sin(wp.x * 0.095 + n_broad * 3.5) * 0.045;
	col *= (0.86 + n_micro * 0.24 + (n_blade - 0.5) * 0.12 + mow);

	// Gentle damp darkening in low patches + drifting cloud deck shadows
	float damp = (1.0 - smoothstep(0.12, 0.32, n_broad)) * (1.0 - n_dirt);
	col *= (1.0 - damp * 0.22);
	col *= cloud_shadow_factor(wp, cloud_sun_xz, v_world_pos.y, cloud_shadow_strength, cloud_coverage);

	ALBEDO = col;
	ROUGHNESS = clamp(0.84 + n_dirt * 0.10 + (n_micro - 0.5) * 0.14 - damp * 0.12, 0.68, 0.98);
	SPECULAR = 0.22;
	METALLIC = 0.0;
}
