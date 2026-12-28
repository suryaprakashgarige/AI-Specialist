shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space slope-blended coastal meadow & triplanar CC0 cliff rock shader for Challenge_Strip_v1
// (Poly Haven cliff_side + grass_ground + ambientCG Grass004 — zero flat zebra stripes).

uniform sampler2D grass_lush_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_dry_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_dry_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_rgh : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;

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

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

vec3 sample_triplanar(sampler2D tex, vec3 wp, vec3 w_abs, float scale) {
	vec3 cx = texture(tex, wp.zy * scale).rgb;
	vec3 cy = texture(tex, wp.xz * scale).rgb;
	vec3 cz = texture(tex, wp.xy * scale).rgb;
	return cx * w_abs.x + cy * w_abs.y + cz * w_abs.z;
}

vec3 unpack_nrm(vec3 rgb) {
	vec2 xy = rgb.xy * 2.0 - 1.0;
	return vec3(xy, sqrt(max(1.0 - dot(xy, xy), 0.001)));
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	vec3 n_abs = pow(abs(v_world_nrm), vec3(4.0));
	n_abs /= max(n_abs.x + n_abs.y + n_abs.z, 1e-4);
	float up = clamp(v_world_nrm.y, 0.0, 1.0);

	float n_macro = vnoise(wp * 0.0028) * 0.65 + vnoise(wp * 0.009 + vec2(5.7, -3.2)) * 0.35;
	mat2 rot = mat2(vec2(0.82, -0.57), vec2(0.57, 0.82));
	mat2 rot2 = mat2(vec2(0.49, 0.87), vec2(-0.87, 0.49));
	vec2 g_uv1 = wp * 0.042;
	vec2 g_uv2 = (rot * wp) * 0.013 + vec2(0.31, 0.61);
	vec2 g_uv3 = (rot2 * wp) * 0.0047 + vec2(0.17, 0.79);

	vec3 meadow_l = mix(mix(texture(grass_lush_alb, g_uv1).rgb, texture(grass_lush_alb, g_uv2).rgb, 0.50), texture(grass_lush_alb, g_uv3).rgb, 0.38);
	vec3 meadow_d = mix(mix(texture(grass_dry_alb, g_uv1).rgb, texture(grass_dry_alb, g_uv2).rgb, 0.50), texture(grass_dry_alb, g_uv3).rgb, 0.42);
	vec3 meadow = mix(meadow_l * vec3(0.82, 0.88, 0.72), meadow_d * vec3(0.95, 0.90, 0.78), smoothstep(0.30, 0.75, n_macro));

	// Triplanar CC0 cliff rock cooled toward slate/coastal basalt with vertical erosion streaks
	float r_scale = 0.028;
	vec3 rock_a = sample_triplanar(rock_alb, v_world_pos, n_abs, r_scale);
	vec3 rock_b = sample_triplanar(rock_alb, v_world_pos + vec3(19.0, 7.0, -13.0), n_abs, r_scale * 0.34);
	vec3 rock_raw = mix(rock_b, rock_a, 0.55);
	float lum = dot(rock_raw, vec3(0.299, 0.587, 0.114));
	vec3 rock = mix(vec3(lum), rock_raw, 0.28) * vec3(0.68, 0.70, 0.73);
	float streak = vnoise(vec2(v_world_pos.z * 0.14 + v_world_pos.x * 0.09, v_world_pos.y * 0.04));
	float strata = 0.88 + 0.20 * sin(v_world_pos.y * 0.42 + streak * 2.2);
	rock *= mix(0.76, 1.08, streak) * strata;
	float rock_r = sample_triplanar(rock_rgh, v_world_pos, n_abs, r_scale).r;
	vec3 rock_n = sample_triplanar(rock_nrm, v_world_pos, n_abs, r_scale);

	// Subtle exposed rock tint on highest ridges + coastal lichen shelves on mid slopes
	float ridge = smoothstep(95.0, 225.0, v_world_pos.y);
	meadow = mix(meadow, rock * 1.15, ridge * 0.50);
	float lichen = smoothstep(0.55, 0.78, up) * (1.0 - smoothstep(0.78, 0.90, up)) * smoothstep(0.35, 0.75, n_macro);
	meadow = mix(meadow, meadow * vec3(0.84, 0.92, 0.74), lichen * 0.45);

	// Wet dark splash line near sea level (-48 m)
	float wet = 1.0 - smoothstep(-48.0, -39.5, v_world_pos.y);
	rock = mix(rock, rock * 0.42, wet * 0.82);
	meadow = mix(meadow, rock, wet * 0.65);

	float rock_mask = 1.0 - smoothstep(0.60, 0.86, up);
	vec3 grass_n = unpack_nrm(texture(grass_dry_nrm, g_uv1).rgb);
	vec3 rock_n_u = unpack_nrm(rock_n);

	ALBEDO = mix(meadow, rock, rock_mask);
	NORMAL_MAP = normalize(mix(grass_n, rock_n_u, rock_mask)) * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = mix(0.45, 0.85, rock_mask);
	ROUGHNESS = clamp(mix(0.90, rock_r, rock_mask) - wet * 0.44, 0.30, 0.96);
	SPECULAR = mix(0.18, 0.48, wet);
	METALLIC = 0.0;
}
