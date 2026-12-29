shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Close-range CC0 PBR terrain shader for Aegis Bay & Proving Plains (120 x 120 km).
// Preserves Voronoi farmland, urban asphalt, limestone sloped ridges & Arctic whiteout snow
// while layering rotated multi-scale Poly Haven grass_ground, farm_soil & triplanar cliff_side!
uniform sampler2D albedo_map : source_color, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_map : hint_normal, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D masks_map : repeat_disable, filter_linear_mipmap;

uniform sampler2D grass_alb : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D grass_nrm : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D cliff_alb : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D cliff_nrm : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D soil_alb : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D soil_nrm : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;

varying vec3 v_world_pos;
varying vec3 v_world_nrm;

float h21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vn2(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(
		mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x),
		mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

float fbm(vec2 p) {
	return vn2(p) * 0.56 + vn2(p * 2.31 + 7.1) * 0.29 + vn2(p * 5.47 - 4.3) * 0.15;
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
	vec3 base_alb = texture(albedo_map, UV).rgb;
	vec4 msk = texture(masks_map, UV);
	float city_m = msk.r;
	float depth_n = msk.g;
	float ice_m = msk.a;

	float dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float det_fade = 1.0 - smoothstep(1800.0, 16000.0, dist);
	float mid_fade = 1.0 - smoothstep(3500.0, 26000.0, dist);
	float n_mac = fbm(wp * 0.0024);
	float n_fine = fbm(wp * 0.018);

	// Dual rotated anti-tiling UVs (~18 m close tile + ~77 m mid tile + organic warp)
	mat2 rot = mat2(vec2(0.79, -0.61), vec2(0.61, 0.79));
	vec2 uv_a = wp * 0.056;
	vec2 uv_b = (rot * wp) * 0.014 + vec2(0.37, 0.71);
	vec2 uv_s = wp * 0.068 + vec2(0.19, 0.43);

	// Grass & soil CC0 photo detail (kept subtle on city & featureless Arctic whiteout!)
	vec3 g_alb = mix(texture(grass_alb, uv_b).rgb, texture(grass_alb, uv_a).rgb, 0.58);
	vec3 s_alb = mix(texture(soil_alb, uv_b * 1.1).rgb, texture(soil_alb, uv_s).rgb, 0.58);
	float soil_w = smoothstep(0.46, 0.76, n_mac * 0.55 + n_fine * 0.45) * (1.0 - ice_m) * (1.0 - city_m);
	vec3 ground_det = mix(g_alb, s_alb, soil_w * 0.52);
	float g_lum = dot(ground_det, vec3(0.2126, 0.7152, 0.0722));
	float g_mod = clamp(1.0 + (g_lum - 0.14) * 6.5, 0.38, 1.72);

	// Noise-switched stochastic cliff rock + geological macro variation (kills barcode stripes!)
	float wx = smoothstep(0.28, 0.72, abs(wn.x) / max(abs(wn.x) + abs(wn.z), 0.001));
	float n_patch = fbm(wp * 0.0018 + vec2(3.7, -5.2));
	float n_geo = fbm(wp * 0.00072 - vec2(1.9, 4.3));
	float gully = fbm(vec2((wp.x * 0.73 + wp.y * 0.68) * 0.0052, h * 0.0014));
	float cw_x = (fbm(wp * 0.0028 + vec2(4.1, 1.3)) - 0.5) * 2.4;
	float cw_y = (fbm(wp * 0.0021 - vec2(2.7, 6.1)) - 0.5) * 2.0;
	mat2 rot_c2 = mat2(vec2(0.36, -0.93), vec2(0.93, 0.36));
	vec2 p_x = vec2(wp.y, h) * 0.0072 + vec2(cw_x * 0.55, cw_y * 0.48);
	vec2 p_z = vec2(wp.x, h) * 0.0072 + vec2(-cw_x * 0.55, cw_y * 0.48);
	vec2 p_x2 = rot_c2 * (vec2(wp.y, h) * 0.0033) + vec2(0.41 + cw_y * 0.35, 0.23);
	vec2 p_z2 = rot_c2 * (vec2(wp.x, h) * 0.0033) + vec2(0.41 - cw_x * 0.35, 0.23);
	float p_sel = smoothstep(0.32, 0.68, n_patch);
	vec3 c_a = mix(texture(cliff_alb, p_z).rgb, texture(cliff_alb, p_x).rgb, wx);
	vec3 c_b = mix(texture(cliff_alb, p_z2).rgb, texture(cliff_alb, p_x2).rgb, wx);
	vec3 c_alb = mix(c_a, c_b, p_sel);
	float geo_mod = mix(0.68, 1.24, n_geo * 0.52 + gully * 0.48);
	float c_lum = dot(c_alb, vec3(0.2126, 0.7152, 0.0722));
	float c_mod = clamp((0.92 + (c_lum - 0.145) * 5.0) * geo_mod, 0.28, 1.55);

	float organic_m = (1.0 - ice_m) * (1.0 - city_m);
	vec3 alb = base_alb;
	// Organic macro patchiness breaks flat Voronoi farmland polygons into natural varied fields
	float farm_break = mix(0.84, 1.18, fbm(wp * 0.0014 + vec2(9.1, -3.7)) * 0.6 + n_mac * 0.4);
	alb *= mix(1.0, farm_break, organic_m * (1.0 - smoothstep(0.03, 0.10, slope)));
	alb = mix(alb, mix(alb * g_mod, ground_det * 0.88, 0.34), det_fade * organic_m * 0.94);
	alb *= 1.0 + (n_fine - 0.5) * 2.0 * mix(0.15, 0.04, ice_m) * (0.35 + 0.65 * mid_fade);

	// Crisp cool limestone / slate crag contrast on Zone 4 steep slopes (Dagger Flight contrast!)
	float rock_w = smoothstep(0.06, 0.24, slope + (n_fine - 0.5) * 0.05) * organic_m;
	vec3 lime_col = mix(vec3(0.085, 0.095, 0.108), vec3(0.25, 0.245, 0.235), gully * 0.55 + n_fine * 0.45) * c_mod;
	lime_col = mix(lime_col, c_alb * 0.52 * geo_mod, 0.18);
	alb = mix(alb, lime_col, rock_w * 0.88);

	// Sastrugi wind-drift micro-contrast & cool blue shadow tint on Arctic ice shelf (no pure-white void!)
	float sastrugi = fbm(vec2(wp.x * 0.0072 + wp.y * 0.0028, wp.y * 0.0019 - wp.x * 0.0009));
	float sastrugi2 = fbm(vec2(wp.x * 0.030 + wp.y * 0.010, wp.y * 0.009));
	vec3 arctic_col = mix(vec3(0.60, 0.70, 0.83), vec3(0.84, 0.87, 0.91), smoothstep(0.24, 0.78, sastrugi * 0.64 + sastrugi2 * 0.36));
	alb = mix(alb, arctic_col, ice_m * 0.86);

	// Shallow turquoise-to-navy seabed beneath transparent ocean edges
	if (h <= 0.0) {
		alb = mix(vec3(0.08, 0.44, 0.46), vec3(0.014, 0.056, 0.130), smoothstep(0.0, 0.32, depth_n));
	}

	// Kill blocky 58 m/px normal texels inside 3.5..12 km; drive close relief from stochastic CC0 normals + sastrugi!
	vec3 nmap = texture(normal_map, UV).rgb * 2.0 - 1.0;
	float nmap_far = smoothstep(3500.0, 12000.0, dist);
	vec3 world_nmap = vec3(nmap.x, 0.0, -nmap.y) * (0.16 * nmap_far * (1.0 - ice_m));

	vec2 gn = mix(unpack_xy(texture(grass_nrm, uv_b).rgb), unpack_xy(texture(grass_nrm, uv_a).rgb), 0.65);
	vec2 sn = mix(unpack_xy(texture(soil_nrm, uv_b * 1.1).rgb), unpack_xy(texture(soil_nrm, uv_s).rgb), 0.65);
	vec2 fn = mix(gn, sn, soil_w * 0.5);
	vec2 cn_a = mix(unpack_xy(texture(cliff_nrm, p_z).rgb), unpack_xy(texture(cliff_nrm, p_x).rgb), wx);
	vec2 cn_b = mix(unpack_xy(texture(cliff_nrm, p_z2).rgb), unpack_xy(texture(cliff_nrm, p_x2).rgb), wx);
	vec2 cn = mix(cn_a, cn_b, p_sel);
	float sg_x = (sastrugi - 0.5) * 0.55 + (sastrugi2 - 0.5) * 0.42;
	float sg_z = (sastrugi - 0.5) * 0.28 - (sastrugi2 - 0.5) * 0.30;
	vec3 det_n = mix(vec3(fn.x, 0.0, fn.y) * 1.18, vec3(cn.x * (1.0 - wx), cn.y * 0.85, cn.x * wx) * 1.45, rock_w);
	det_n = mix(det_n, vec3(sg_x, 0.0, sg_z) * 1.5, ice_m);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(world_nmap + det_n * (det_fade * (1.0 - city_m)), 0.0)).xyz);

	ALBEDO = alb;
	ROUGHNESS = mix(mix(0.86, 0.94, rock_w), 0.68, ice_m);
	SPECULAR = mix(0.20, 0.30, ice_m);
}
