shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Close-range CC0 PBR terrain shader for the 61.44 x 61.44 km Frostspine terrain.
// Preserves volcanic lava, glaciers & tundra while adding Poly Haven grass_ground,
// farm_soil & triplanar cliff_side rock detail up close!
uniform sampler2D albedo_map : source_color, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D masks_map : repeat_disable, filter_linear_mipmap;
uniform float detail_strength : hint_range(0.0, 0.4) = 0.16;
uniform float bump_strength : hint_range(0.0, 1.0) = 0.38;
uniform float lava_emission : hint_range(0.0, 10.0) = 3.1;
uniform vec2 volcano_crater_xz = vec2(18800.0, 17720.0);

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

	// Noise-switched stochastic cliff rock + geological macro variation (kills barcode stripes & brick grid!)
	float wx = smoothstep(0.28, 0.72, abs(wn.x) / max(abs(wn.x) + abs(wn.z), 0.001));
	float n_patch = fbm2(wp * 0.0017 + vec2(3.7, -5.2));
	float n_geo = fbm2(wp * 0.00068 - vec2(1.9, 4.3));
	float gully = fbm2(vec2((wp.x * 0.73 + wp.y * 0.68) * 0.0052, h * 0.0014));
	float cw_x = (fbm2(wp * 0.0024 + vec2(4.1, 1.3)) - 0.5) * 2.4;
	float cw_y = (fbm2(wp * 0.0019 - vec2(2.7, 6.1)) - 0.5) * 2.0;
	mat2 rot_c2 = mat2(vec2(0.36, -0.93), vec2(0.93, 0.36));
	vec2 p_x = vec2(wp.y, h) * 0.0068 + vec2(cw_x * 0.55, cw_y * 0.48);
	vec2 p_z = vec2(wp.x, h) * 0.0068 + vec2(-cw_x * 0.55, cw_y * 0.48);
	vec2 p_x2 = rot_c2 * (vec2(wp.y, h) * 0.0031) + vec2(0.41 + cw_y * 0.35, 0.23);
	vec2 p_z2 = rot_c2 * (vec2(wp.x, h) * 0.0031) + vec2(0.41 - cw_x * 0.35, 0.23);
	float p_sel = smoothstep(0.32, 0.68, n_patch);
	vec3 c_a = mix(texture(cliff_alb, p_z).rgb, texture(cliff_alb, p_x).rgb, wx);
	vec3 c_b = mix(texture(cliff_alb, p_z2).rgb, texture(cliff_alb, p_x2).rgb, wx);
	vec3 c_alb = mix(c_a, c_b, p_sel);
	float geo_mod = mix(0.65, 1.25, n_geo * 0.52 + gully * 0.48);
	float c_mod = clamp((0.92 + (dot(c_alb, vec3(0.2126, 0.7152, 0.0722)) - 0.145) * 5.2) * geo_mod, 0.28, 1.55);

	float rock_w = smoothstep(0.08, 0.28, slope + (d_fine - 0.5) * 0.05) * organic_m;
	alb = mix(alb, mix(alb * g_mod, g_det * 0.85, 0.30), det_fade * organic_m * (1.0 - rock_w * 0.68) * 0.94);
	vec3 cliff_col = mix(alb * c_mod * 0.84, vec3(0.12, 0.13, 0.15) * c_mod, 0.36);
	alb = mix(alb, cliff_col, rock_w * (0.50 + 0.42 * det_fade));

	// Sastrugi wind-drift micro-contrast on bright glacier/snow caps (Skyhold / Peaks)
	float snow_m = smoothstep(0.55, 0.80, alb_lum) * (1.0 - smoothstep(0.05, 0.35, lava));
	float sastrugi = fbm2(vec2(wp.x * 0.0082 + wp.y * 0.0030, wp.y * 0.0020 - wp.x * 0.0008));
	float sastrugi2 = fbm2(vec2(wp.x * 0.032 + wp.y * 0.011, wp.y * 0.009));
	alb = mix(alb, mix(vec3(0.60, 0.70, 0.84), vec3(0.86, 0.89, 0.93), smoothstep(0.22, 0.78, sastrugi * 0.64 + sastrugi2 * 0.36)), snow_m * 0.78);

	vec2 gn = mix(unpack_xy(texture(grass_nrm, uv_b).rgb), unpack_xy(texture(grass_nrm, uv_a).rgb), 0.65);
	vec2 sn = mix(unpack_xy(texture(soil_nrm, uv_b * 1.1).rgb), unpack_xy(texture(soil_nrm, uv_s).rgb), 0.65);
	vec2 fn = mix(gn, sn, soil_w * 0.52);
	vec2 cn_a = mix(unpack_xy(texture(cliff_nrm, p_z).rgb), unpack_xy(texture(cliff_nrm, p_x).rgb), wx);
	vec2 cn_b = mix(unpack_xy(texture(cliff_nrm, p_z2).rgb), unpack_xy(texture(cliff_nrm, p_x2).rgb), wx);
	vec2 cn = mix(cn_a, cn_b, p_sel);
	float sg_x = (sastrugi - 0.5) * 0.52 + (sastrugi2 - 0.5) * 0.36;
	float sg_z = (sastrugi - 0.5) * 0.25 - (sastrugi2 - 0.5) * 0.28;
	vec3 det_n = mix(vec3(fn.x, 0.0, fn.y) * 1.25, vec3(cn.x * (1.0 - wx), cn.y * 0.85, cn.x * wx) * 1.45, rock_w);
	det_n = mix(det_n, vec3(sg_x, 0.0, sg_z) * 1.4, snow_m);
	// Rough volcanic basalt rock relief around the dark cone slopes (kills smooth plastic cone!)
	float near_cone = (1.0 - smoothstep(1400.0, 4800.0, length(wp - volcano_crater_xz))) * (1.0 - smoothstep(0.05, 0.45, lava));
	det_n = mix(det_n, vec3(cn.x * (1.0 - wx), cn.y * 0.85, cn.x * wx) * 1.85, near_cone * 0.72);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(det_n * (det_fade * (1.0 - smoothstep(0.05, 0.35, lava))), 0.0)).xyz);

	// Alive flowing molten lava: organic edge breakup (kills coarse pixel borders!) + radial downhill flow + fiery saturation
	vec2 to_out = wp - volcano_crater_xz;
	float r_volc = length(to_out);
	vec2 rad_dir = to_out / max(r_volc, 1.0);
	float is_crater = 1.0 - smoothstep(180.0, 560.0, r_volc);
	float edge_warp = (fbm2(wp * 0.0082 + vec2(1.9, -3.4)) - 0.5) * 0.44;
	float lava_org = smoothstep(0.18, 0.76, lava + edge_warp * smoothstep(0.02, 0.14, lava));
	vec2 flow_uv1 = wp * 0.0095 - rad_dir * (TIME * 0.34);
	vec2 flow_uv2 = wp * 0.024 - rad_dir * (TIME * 0.62) + vec2(3.7, -5.1);
	vec2 boil_uv = wp * 0.013 + vec2(TIME * 0.09, -TIME * 0.07);
	float crust_n = mix(fbm2(flow_uv1) * 0.58 + fbm2(flow_uv2) * 0.42, fbm2(boil_uv) * 0.65 + fbm2(boil_uv * 2.1 + 4.3) * 0.35, is_crater);
	float crust = smoothstep(0.36, 0.68, crust_n) * (1.0 - is_crater * 0.10);
	float pulse = 0.86 + 0.14 * sin(TIME * 1.15) + 0.07 * sin(TIME * 2.75 + 1.4);
	float heat = clamp((1.0 - crust * 0.88) * pulse, 0.05, 0.94);
	vec3 lava_hot = mix(vec3(0.84, 0.07, 0.005), vec3(1.0, 0.38, 0.025), smoothstep(0.28, 0.82, heat));
	lava_hot = mix(lava_hot, vec3(1.0, 0.72, 0.16), smoothstep(0.76, 0.95, heat) * 0.55);
	vec3 lava_col = mix(vec3(0.06, 0.025, 0.018), lava_hot, smoothstep(0.14, 0.58, heat));

	ALBEDO = mix(alb, lava_col * 0.35, lava_org);
	ROUGHNESS = mix(mix(rgh, 0.93, rock_w * 0.5), 0.66, snow_m);
	SPECULAR = mix(0.22, 0.30, snow_m);
	EMISSION = lava_col * lava_org * lava_emission * (0.20 + heat * 0.38);
}
