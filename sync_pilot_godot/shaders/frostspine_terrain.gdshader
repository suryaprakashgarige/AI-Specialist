shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Close-range CC0 PBR terrain shader for the 61.44 x 61.44 km Frostspine terrain.
// Preserves volcanic lava, glaciers & tundra while adding Poly Haven grass_ground,
// farm_soil & triplanar cliff_side rock detail up close!
uniform sampler2D albedo_map : source_color, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D masks_map : repeat_disable, filter_linear_mipmap;
uniform float detail_strength : hint_range(0.0, 0.4) = 0.16;
uniform float bump_strength : hint_range(0.0, 1.0) = 0.38;
uniform float lava_emission : hint_range(0.0, 10.0) = 3.8;

uniform sampler2D grass_alb : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D grass_nrm : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D cliff_alb : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D cliff_nrm : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D soil_alb : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D soil_nrm : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;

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
	f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(
		mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

float fbm2(vec2 p) {
	return vnoise(p) * 0.58 + vnoise(p * 2.37 + 13.7) * 0.28 + vnoise(p * 5.71 - 4.1) * 0.14;
}

vec2 unpack_xy(vec3 rgb) {
	return rgb.xy * 2.0 - 1.0;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float h = v_world_pos.y;
	vec3 wn = normalize(v_world_nrm);
	float slope = 1.0 - clamp(wn.y, 0.0, 1.0);
	vec3 alb = texture(albedo_map, UV).rgb;
	vec4 msk = texture(masks_map, UV);
	float lava = msk.r;
	float rgh = clamp(msk.a, 0.12, 0.96);

	float dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float near_w = 1.0 - smoothstep(1500.0, 22000.0, dist);
	float det_fade = 1.0 - smoothstep(1600.0, 14000.0, dist);
	float d_macro = fbm2(wp * 0.0022);
	float d_fine = fbm2(wp * 0.018);
	alb *= 1.0 + (mix(d_macro, mix(d_macro, d_fine, 0.55), near_w) - 0.5) * 2.0 * detail_strength;

	// Avoid tinting molten lava or very bright glacier snow
	float alb_lum = dot(alb, vec3(0.2126, 0.7152, 0.0722));
	float organic_m = (1.0 - smoothstep(0.05, 0.35, lava)) * (1.0 - smoothstep(0.55, 0.80, alb_lum));

	mat2 rot = mat2(vec2(0.79, -0.61), vec2(0.61, 0.79));
	vec2 uv_a = wp * 0.052;
	vec2 uv_b = (rot * wp) * 0.013 + vec2(0.37, 0.71);
	vec2 uv_s = wp * 0.064 + vec2(0.19, 0.43);

	vec3 g_alb = mix(texture(grass_alb, uv_b).rgb, texture(grass_alb, uv_a).rgb, 0.58);
	vec3 s_alb = mix(texture(soil_alb, uv_b * 1.1).rgb, texture(soil_alb, uv_s).rgb, 0.58);
	float soil_w = smoothstep(0.42, 0.74, d_macro * 0.55 + d_fine * 0.45);
	vec3 g_det = mix(g_alb, s_alb, soil_w * 0.55);
	float g_mod = clamp(1.0 + (dot(g_det, vec3(0.2126, 0.7152, 0.0722)) - 0.14) * 7.0, 0.36, 1.75);

	float wx = abs(wn.x) / max(abs(wn.x) + abs(wn.z), 0.001);
	float cw = (fbm2(wp * 0.0028) - 0.5) * 1.6;
	vec2 c_uv_x = vec2(wp.y, h) * 0.026 + vec2(cw * 0.3, cw * 0.45);
	vec2 c_uv_z = vec2(wp.x, h) * 0.026 + vec2(-cw * 0.3, cw * 0.45);
	vec2 c_uv_x2 = rot * (vec2(wp.y, h) * 0.008) + vec2(0.41, 0.23);
	vec2 c_uv_z2 = rot * (vec2(wp.x, h) * 0.008) + vec2(0.41, 0.23);
	vec3 c_alb = mix(
		mix(texture(cliff_alb, c_uv_z2).rgb, texture(cliff_alb, c_uv_x2).rgb, wx),
		mix(texture(cliff_alb, c_uv_z).rgb, texture(cliff_alb, c_uv_x).rgb, wx),
		0.55
	);
	float c_mod = clamp(0.95 + (dot(c_alb, vec3(0.2126, 0.7152, 0.0722)) - 0.145) * 6.5, 0.28, 1.68);

	float rock_w = smoothstep(0.08, 0.26, slope + (d_fine - 0.5) * 0.04) * organic_m;
	alb = mix(alb, mix(alb * g_mod, g_det * 0.85, 0.32), det_fade * organic_m * (1.0 - rock_w * 0.65) * 0.94);
	vec3 cliff_col = mix(alb * c_mod * 0.80, vec3(0.11, 0.12, 0.14) * c_mod, 0.42);
	alb = mix(alb, cliff_col, rock_w * (0.50 + 0.42 * det_fade));

	vec2 gn = mix(unpack_xy(texture(grass_nrm, uv_b).rgb), unpack_xy(texture(grass_nrm, uv_a).rgb), 0.65);
	vec2 sn = mix(unpack_xy(texture(soil_nrm, uv_b * 1.1).rgb), unpack_xy(texture(soil_nrm, uv_s).rgb), 0.65);
	vec2 fn = mix(gn, sn, soil_w * 0.52);
	vec2 cn = mix(
		mix(unpack_xy(texture(cliff_nrm, c_uv_z2).rgb), unpack_xy(texture(cliff_nrm, c_uv_x2).rgb), wx),
		mix(unpack_xy(texture(cliff_nrm, c_uv_z).rgb), unpack_xy(texture(cliff_nrm, c_uv_x).rgb), wx),
		0.65
	);
	vec3 det_n = mix(vec3(fn.x, 0.0, fn.y) * 1.25, vec3(cn.x * (1.0 - wx), cn.y * 0.95, cn.x * wx) * 1.75, rock_w);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(det_n * (det_fade * organic_m), 0.0)).xyz);

	ALBEDO = alb;
	ROUGHNESS = mix(rgh, 0.93, rock_w * 0.5);
	SPECULAR = 0.22;
	EMISSION = alb * lava * lava_emission;
}
