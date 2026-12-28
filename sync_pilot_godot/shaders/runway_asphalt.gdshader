shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space micro-aggregate weathered asphalt shader:
// fine mineral stone speckle + longitudinal rubber wear + roughness breakup + subtle cracks.

#include "res://shaders/cloud_shadow.gdshaderinc"

uniform vec3 base_color : source_color = vec3(0.130, 0.137, 0.150);
uniform vec3 stone_light : source_color = vec3(0.31, 0.33, 0.36);
uniform vec3 tire_dark : source_color = vec3(0.055, 0.058, 0.066);
uniform float grain_scale = 18.0;
uniform float wear_strength : hint_range(0.0, 1.0) = 0.55;
uniform float cloud_shadow_strength = 0.34;
uniform float cloud_coverage = 0.42;
uniform vec2 cloud_sun_xz = vec2(-0.65, -0.50);

varying vec3 v_world_pos;

// Precision-safe, non-sin() hash (zero banding/grid at large world coords like x=-1500 m!)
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

void fragment() {
	vec2 wp = v_world_pos.xz;
	// Anti-aliasing fade via screen-space footprint so high-freq stone grain NEVER forms Moire grids
	float px_m = max(length(fwidth(wp)), 0.001);
	float fine_fade = 1.0 - smoothstep(0.015, 0.12, px_m);
	float mid_fade = 1.0 - smoothstep(0.08, 0.45, px_m);

	float n_fine = vnoise(wp * grain_scale) * 0.55 + vnoise(wp * (grain_scale * 2.2) + vec2(7.1, 3.4)) * 0.45;
	float g2 = vnoise(wp * 3.1 + vec2(2.7, -5.3));
	float macro = vnoise(wp * 0.042) * 0.65 + vnoise(wp * 0.13) * 0.35;
	float streaks = vnoise(vec2(wp.x * 0.014, wp.y * 0.34));

	float speck = smoothstep(0.68, 0.90, n_fine) * fine_fade;
	float dark_pit = (1.0 - smoothstep(0.08, 0.28, n_fine)) * fine_fade;

	vec3 col = base_color * (0.80 + macro * 0.38);
	col = mix(col, stone_light, speck * 0.44 + smoothstep(0.55, 0.85, g2) * 0.10 * mid_fade);
	col = mix(col, tire_dark, dark_pit * 0.28 + smoothstep(0.42, 0.84, streaks) * wear_strength * 0.42);

	// Subtle micro-normal variation from aggregate stones (fades cleanly before aliasing)
	float h_x = (vnoise(wp * grain_scale + vec2(0.06, 0.0)) - vnoise(wp * grain_scale - vec2(0.06, 0.0))) * fine_fade;
	float h_z = (vnoise(wp * grain_scale + vec2(0.0, 0.06)) - vnoise(wp * grain_scale - vec2(0.0, 0.06))) * fine_fade;
	vec3 bump_view = (VIEW_MATRIX * vec4(-h_x * 0.28, 0.0, -h_z * 0.28, 0.0)).xyz;
	NORMAL = normalize(NORMAL + bump_view);

	ALBEDO = col * cloud_shadow_factor(wp, cloud_sun_xz, v_world_pos.y, cloud_shadow_strength, cloud_coverage);
	ROUGHNESS = clamp(0.76 + (g2 - 0.5) * 0.16 - speck * 0.18 + smoothstep(0.5, 0.85, streaks) * 0.08, 0.56, 0.94);
	SPECULAR = 0.42;
	METALLIC = 0.0;
}
