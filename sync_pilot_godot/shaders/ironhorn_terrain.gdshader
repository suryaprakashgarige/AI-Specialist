shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Close-range CC0 PBR terrain shader for the 100 x 100 km Ironhorn Reach.
// Preserves red canyon/volcanic/snow biomes while adding Poly Haven grass_ground,
// farm_soil & triplanar cliff_side rock strata detail up close!
uniform sampler2D albedo_map : source_color, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_map : hint_normal, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D masks_map : repeat_disable, filter_linear_mipmap;
uniform float detail_strength : hint_range(0.0, 0.35) = 0.11;
uniform float normal_map_depth : hint_range(0.0, 2.0) = 0.90;
uniform float lava_emission : hint_range(0.0, 10.0) = 4.2;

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
	float snow = msk.a;

	float dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float near_w = 1.0 - smoothstep(2000.0, 28000.0, dist);
	float det_fade = 1.0 - smoothstep(1800.0, 15000.0, dist);
	float d_macro = fbm2(wp * 0.0018);
	float d_fine = fbm2(wp * 0.015);
	alb *= 1.0 + (mix(d_macro, mix(d_macro, d_fine, 0.5), near_w) - 0.5) * 2.0 * detail_strength;

	// Rotated anti-tiling CC0 photo UVs
	mat2 rot = mat2(vec2(0.79, -0.61), vec2(0.61, 0.79));
	vec2 uv_a = wp * 0.052;
	vec2 uv_b = (rot * wp) * 0.013 + vec2(0.37, 0.71);
	vec2 uv_s = wp * 0.064 + vec2(0.19, 0.43);

	vec3 g_alb = mix(texture(grass_alb, uv_b).rgb, texture(grass_alb, uv_a).rgb, 0.58);
	vec3 s_alb = mix(texture(soil_alb, uv_b * 1.1).rgb, texture(soil_alb, uv_s).rgb, 0.58);
	float dry_w = smoothstep(0.42, 0.74, d_macro * 0.55 + d_fine * 0.45);
	vec3 g_det = mix(g_alb, s_alb, dry_w * 0.55);
	float g_mod = clamp(1.0 + (dot(g_det, vec3(0.2126, 0.7152, 0.0722)) - 0.14) * 7.2, 0.34, 1.75);

	// Noise-switched stochastic cliff rock + geological macro variation (kills diagonal brick checkerboard & horizontal stripes!)
	float wx = smoothstep(0.28, 0.72, abs(wn.x) / max(abs(wn.x) + abs(wn.z), 0.001));
	float n_patch = fbm2(wp * 0.0016 + vec2(3.7, -5.2));
	float n_geo = fbm2(wp * 0.00065 - vec2(1.9, 4.3));
	float gully = fbm2(vec2((wp.x * 0.73 + wp.y * 0.68) * 0.0055, h * 0.0014));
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
	float geo_mod = mix(0.66, 1.24, n_geo * 0.55 + gully * 0.45);
	float c_mod = clamp((0.92 + (dot(c_alb, vec3(0.2126, 0.7152, 0.0722)) - 0.145) * 5.2) * geo_mod, 0.28, 1.55);

	float organic_m = (1.0 - smoothstep(0.05, 0.35, lava)) * (1.0 - smoothstep(0.55, 0.90, snow));
	float rock_w = smoothstep(0.08, 0.28, slope + (d_fine - 0.5) * 0.05) * organic_m;
	alb *= mix(0.76, 1.22, n_geo * 0.5 + d_macro * 0.5);
	alb = mix(alb, mix(alb * g_mod, g_det * 0.86, 0.34), det_fade * organic_m * (1.0 - rock_w * 0.68) * 0.94);
	vec3 cliff_col = mix(alb * c_mod * 0.86, c_alb * 0.66 * geo_mod, 0.26);
	alb = mix(alb, cliff_col, rock_w * (0.50 + 0.42 * det_fade));

	// Sastrugi wind-drift micro-contrast & cool blue shadow tint on snow/glaciers (no pure-white void!)
	float sastrugi = fbm2(vec2(wp.x * 0.0085 + wp.y * 0.0032, wp.y * 0.0021 - wp.x * 0.0009));
	float sastrugi2 = fbm2(vec2(wp.x * 0.032 + wp.y * 0.011, wp.y * 0.009));
	vec3 snow_tinted = mix(vec3(0.58, 0.68, 0.82), vec3(0.84, 0.87, 0.91), smoothstep(0.24, 0.78, sastrugi * 0.65 + sastrugi2 * 0.35));
	alb = mix(alb, snow_tinted, snow * 0.85);

	// Fade baked 49 m/px normal map inside 3..12 km; drive close relief from CC0 normals + sastrugi!
	vec3 nmap = texture(normal_map, UV).rgb * 2.0 - 1.0;
	float nmap_far = smoothstep(3000.0, 12000.0, dist);
	vec3 world_nmap = vec3(nmap.x, 0.0, -nmap.y) * (normal_map_depth * 0.25 * nmap_far);

	vec2 gn = mix(unpack_xy(texture(grass_nrm, uv_b).rgb), unpack_xy(texture(grass_nrm, uv_a).rgb), 0.65);
	vec2 sn = mix(unpack_xy(texture(soil_nrm, uv_b * 1.1).rgb), unpack_xy(texture(soil_nrm, uv_s).rgb), 0.65);
	vec2 fn = mix(gn, sn, dry_w * 0.52);
	vec2 cn_a = mix(unpack_xy(texture(cliff_nrm, p_z).rgb), unpack_xy(texture(cliff_nrm, p_x).rgb), wx);
	vec2 cn_b = mix(unpack_xy(texture(cliff_nrm, p_z2).rgb), unpack_xy(texture(cliff_nrm, p_x2).rgb), wx);
	vec2 cn = mix(cn_a, cn_b, p_sel);
	float sg_x = (sastrugi - 0.5) * 0.45 + (sastrugi2 - 0.5) * 0.35;
	float sg_z = (sastrugi - 0.5) * 0.22 - (sastrugi2 - 0.5) * 0.28;
	vec3 det_n = mix(vec3(fn.x, 0.0, fn.y) * 1.25, vec3(cn.x * (1.0 - wx), cn.y * 0.85, cn.x * wx) * 1.45, rock_w);
	det_n = mix(det_n, vec3(sg_x, 0.0, sg_z) * 1.4, snow);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(world_nmap + det_n * (det_fade * (1.0 - smoothstep(0.05, 0.35, lava))), 0.0)).xyz);

	ALBEDO = alb;
	ROUGHNESS = mix(mix(0.88, 0.94, rock_w), 0.66, snow);
	SPECULAR = mix(0.22, 0.30, snow);
	EMISSION = alb * lava * lava_emission;
}
