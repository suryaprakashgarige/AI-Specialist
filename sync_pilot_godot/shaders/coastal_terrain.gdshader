shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space slope-blended coastal meadow & cliff strata shader for Challenge_Strip_v1.
// Eliminates stretched corduroy striping across hills while adding wet tide marks at Y=-48 m.

#include "res://shaders/cloud_shadow.gdshaderinc"

uniform float cloud_shadow_strength = 0.34;
uniform float cloud_coverage = 0.42;
uniform vec2 cloud_sun_xz = vec2(-0.65, -0.50);

varying vec3 v_world_pos;
varying vec3 v_world_nrm;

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
	mat2 r = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	for (int i = 0; i < 3; i++) {
		v += a * vnoise(p);
		p = r * p * 2.07 + vec2(9.1, 4.3);
		a *= 0.5;
	}
	return v;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float up = clamp(v_world_nrm.y, 0.0, 1.0);
	float n_macro = fbm3(wp * 0.0022);
	float n_mid = fbm3(wp * 0.011 + vec2(5.7, -3.2));
	float n_fine = vnoise(wp * 0.16);

	// Meadow grass + dry coastal heather + ridge rock tint
	vec3 grass_a = vec3(0.14, 0.23, 0.10);
	vec3 grass_b = vec3(0.24, 0.27, 0.13);
	vec3 heather = vec3(0.30, 0.29, 0.19);
	vec3 meadow = mix(grass_a, grass_b, smoothstep(0.25, 0.78, n_macro));
	meadow = mix(meadow, heather, smoothstep(0.48, 0.85, n_mid) * 0.55);
	meadow *= (0.85 + n_fine * 0.25);
	float ridge = smoothstep(85.0, 210.0, v_world_pos.y);
	meadow = mix(meadow, vec3(0.30, 0.31, 0.28), ridge * 0.65);

	// Steep cliff & sea stack layered sedimentary rock
	float strata = sin(v_world_pos.y * 0.95 + fbm3(wp * 0.025) * 4.5) * 0.5 + 0.5;
	vec3 rock_dark = vec3(0.16, 0.17, 0.18);
	vec3 rock_light = vec3(0.34, 0.32, 0.28);
	vec3 rock = mix(rock_dark, rock_light, strata * 0.75 + (n_mid - 0.5) * 0.35);

	// Wet dark splash line near sea level (-48 m)
	float wet = 1.0 - smoothstep(-48.0, -39.5, v_world_pos.y);
	rock = mix(rock, rock * 0.42, wet * 0.85);
	meadow = mix(meadow, rock, wet * 0.65);

	// Crisp slope transition (smoothstep around ~45 deg)
	float rock_mask = 1.0 - smoothstep(0.62, 0.86, up);
	vec3 col = mix(meadow, rock, rock_mask);

	ALBEDO = col * cloud_shadow_factor(wp, cloud_sun_xz, v_world_pos.y, cloud_shadow_strength, cloud_coverage);
	ROUGHNESS = clamp(mix(0.90, 0.80, rock_mask) - wet * 0.42, 0.32, 0.96);
	SPECULAR = mix(0.20, 0.48, wet);
	METALLIC = 0.0;
}
