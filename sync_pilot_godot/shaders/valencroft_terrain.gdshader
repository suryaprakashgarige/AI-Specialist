shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Close-range CC0 PBR terrain shader for the 150 x 150 km Valencroft Alps.
// Preserves Dagger Flight-style alpine contrast while adding Poly Haven grass_ground,
// farm_soil & triplanar cliff_side rock detail up close!
uniform sampler2D albedo_map : source_color, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_map : hint_normal, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D masks_map : repeat_disable, filter_linear_mipmap;
uniform float detail_strength : hint_range(0.0, 0.35) = 0.14;
uniform float normal_map_depth : hint_range(0.0, 2.0) = 0.85;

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
	return vnoise(p) * 0.56 + vnoise(p * 2.41 + 9.3) * 0.29 + vnoise(p * 5.83 - 3.7) * 0.15;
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
	vec4 msk = texture(masks_map, UV);
	float depth_n = msk.g;
	float snow_msk = msk.a;

	float n_mac = fbm2(wp * 0.00055);
	float n_med = fbm2(wp * 0.0035);
	float n_fine = fbm2(wp * 0.022);
	float dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float near_w = 1.0 - smoothstep(2500.0, 32000.0, dist);
	float det_fade = 1.0 - smoothstep(1800.0, 16000.0, dist);

	// Rotated anti-tiling CC0 photo UVs
	mat2 rot = mat2(vec2(0.79, -0.61), vec2(0.61, 0.79));
	vec2 uv_a = wp * 0.052;
	vec2 uv_b = (rot * wp) * 0.013 + vec2(0.37, 0.71);
	vec2 uv_s = wp * 0.064 + vec2(0.19, 0.43);

	vec3 g_alb = mix(texture(grass_alb, uv_b).rgb, texture(grass_alb, uv_a).rgb, 0.58);
	vec3 s_alb = mix(texture(soil_alb, uv_b * 1.1).rgb, texture(soil_alb, uv_s).rgb, 0.58);
	float soil_w = smoothstep(0.44, 0.76, n_med * 0.6 + n_fine * 0.4);
	vec3 g_det = mix(g_alb, s_alb, soil_w * 0.45);
	float g_mod = clamp(1.0 + (dot(g_det, vec3(0.2126, 0.7152, 0.0722)) - 0.14) * 6.8, 0.36, 1.72);

	// Noise-switched stochastic granite cliff rock rotated diagonally (kills horizontal elevation bands!)
	float wx = smoothstep(0.28, 0.72, abs(wn.x) / max(abs(wn.x) + abs(wn.z), 0.001));
	float n_patch = fbm2(wp * 0.0015 + vec2(3.7, -5.2));
	float n_geo = fbm2(wp * 0.00058 - vec2(1.9, 4.3));
	float gully = fbm2(vec2((wp.x * 0.73 + wp.y * 0.68) * 0.0048, h * 0.0012));
	float cw_x = (fbm2(wp * 0.0022 + vec2(4.1, 1.3)) - 0.5) * 2.8;
	float cw_y = (fbm2(wp * 0.0018 - vec2(2.7, 6.1)) - 0.5) * 2.6;
	mat2 rot_c1 = mat2(vec2(0.57, -0.82), vec2(0.82, 0.57));
	mat2 rot_c2 = mat2(vec2(0.36, -0.93), vec2(0.93, 0.36));
	vec2 p_x = rot_c1 * (vec2(wp.y, h) * 0.0062) + vec2(cw_x * 0.62, cw_y * 0.72);
	vec2 p_z = rot_c1 * (vec2(wp.x, h) * 0.0062) + vec2(-cw_x * 0.62, cw_y * 0.72);
	vec2 p_x2 = rot_c2 * (vec2(wp.y, h) * 0.0028) + vec2(0.41 + cw_y * 0.45, 0.23 + cw_x * 0.35);
	vec2 p_z2 = rot_c2 * (vec2(wp.x, h) * 0.0028) + vec2(0.41 - cw_x * 0.45, 0.23 - cw_y * 0.35);
	float p_sel = smoothstep(0.32, 0.68, n_patch);
	vec3 c_a = mix(texture(cliff_alb, p_z).rgb, texture(cliff_alb, p_x).rgb, wx);
	vec3 c_b = mix(texture(cliff_alb, p_z2).rgb, texture(cliff_alb, p_x2).rgb, wx);
	vec3 c_alb = mix(c_a, c_b, p_sel);
	float geo_mod = mix(0.62, 1.28, n_geo * 0.50 + gully * 0.50);
	float c_mod = clamp((0.95 + (dot(c_alb, vec3(0.2126, 0.7152, 0.0722)) - 0.145) * 3.6) * geo_mod, 0.28, 1.48);

	// 1. Lush alpine meadow & dark conifer forest floor with real photo grain
	vec3 meadow = mix(vec3(0.10, 0.185, 0.072), vec3(0.20, 0.265, 0.105), n_mac);
	vec3 forest = mix(vec3(0.042, 0.092, 0.042), vec3(0.085, 0.145, 0.064), n_med);
	float f_band = smoothstep(14.0, 110.0, h) * (1.0 - smoothstep(1550.0, 2000.0, h)) * smoothstep(0.26, 0.66, n_mac + (n_med - 0.5) * 0.52);
	vec3 alb = mix(meadow, forest, f_band * 0.86);
	float pasture = (1.0 - smoothstep(220.0, 820.0, h)) * smoothstep(0.50, 0.74, n_mac * 0.72 + n_med * 0.28) * (1.0 - smoothstep(0.07, 0.20, slope));
	alb = mix(alb, vec3(0.25, 0.225, 0.115), pasture * 0.42);
	alb = mix(alb, mix(alb * g_mod, g_det * 0.85, 0.24), det_fade * 0.92);

	// 2. Crisp dark charcoal alpine granite/slate with geological gully ribs (Dagger Flight contrast!)
	float rock_w = smoothstep(0.08, 0.26, slope + (n_fine - 0.5) * 0.06);
	float crag = fbm2(vec2(wp.x * 0.0042 + wp.y * 0.0029, h * 0.0035)) * 0.58 + gully * 0.42;
	vec3 granite = mix(vec3(0.055, 0.065, 0.082), vec3(0.21, 0.22, 0.235), crag) * mix(geo_mod, c_mod, 0.55 + 0.45 * det_fade);
	alb = mix(alb, granite, rock_w);

	// 3. Wind-sculpted sastrugi snow with cool glacial-blue shadows (eliminates blinding pure-white mounds!)
	float s_line = 1880.0 + (n_mac - 0.5) * 480.0;
	float snow_alt = smoothstep(s_line - 280.0, s_line + 320.0, h);
	float snow_slp = 1.0 - smoothstep(0.26, 0.48, slope + (n_med - 0.5) * 0.08);
	float snow_w = clamp(max(snow_alt * snow_slp, snow_msk * snow_slp * 0.88), 0.0, 1.0);
	float sastrugi = fbm2(vec2(wp.x * 0.0068 + wp.y * 0.0026, wp.y * 0.0019 - wp.x * 0.0008));
	float sastrugi2 = fbm2(vec2(wp.x * 0.028 + wp.y * 0.009, wp.y * 0.008));
	vec3 snow_col = mix(vec3(0.58, 0.68, 0.82), vec3(0.84, 0.87, 0.91), smoothstep(0.22, 0.78, sastrugi * 0.62 + sastrugi2 * 0.38));
	alb = mix(alb, snow_col, snow_w);

	// 4. Pebble shore shelf & shallow turquoise-to-navy seabed
	float shore = (1.0 - smoothstep(1.5, 22.0, h)) * step(-2.0, h) * (1.0 - smoothstep(0.18, 0.42, slope));
	alb = mix(alb, mix(vec3(0.42, 0.39, 0.31), s_alb * 1.15, det_fade * 0.55), shore * 0.68);
	if (h <= 0.0) {
		alb = mix(vec3(0.08, 0.38, 0.40), vec3(0.014, 0.062, 0.125), smoothstep(0.0, 0.42, depth_n));
	}

	alb *= 1.0 + (mix(n_mac, mix(n_mac, n_fine, 0.5), near_w) - 0.5) * 2.0 * detail_strength;

	// Fade baked 73 m/px normal map inside 3.5..14 km; drive close relief from stochastic CC0 normals + sastrugi!
	vec3 nmap = texture(normal_map, UV).rgb * 2.0 - 1.0;
	float nmap_far = smoothstep(3500.0, 14000.0, dist);
	vec3 world_nmap = vec3(nmap.x, 0.0, -nmap.y) * (normal_map_depth * 0.18 * nmap_far);

	vec2 gn = mix(unpack_xy(texture(grass_nrm, uv_b).rgb), unpack_xy(texture(grass_nrm, uv_a).rgb), 0.65);
	vec2 sn = mix(unpack_xy(texture(soil_nrm, uv_b * 1.1).rgb), unpack_xy(texture(soil_nrm, uv_s).rgb), 0.65);
	vec2 fn = mix(gn, sn, soil_w * 0.45);
	vec2 cn_a = mix(unpack_xy(texture(cliff_nrm, p_z).rgb), unpack_xy(texture(cliff_nrm, p_x).rgb), wx);
	vec2 cn_b = mix(unpack_xy(texture(cliff_nrm, p_z2).rgb), unpack_xy(texture(cliff_nrm, p_x2).rgb), wx);
	vec2 cn = mix(cn_a, cn_b, p_sel);
	float sg_x = (sastrugi - 0.5) * 0.55 + (sastrugi2 - 0.5) * 0.40;
	float sg_z = (sastrugi - 0.5) * 0.28 - (sastrugi2 - 0.5) * 0.30;
	vec3 det_n = mix(vec3(fn.x, 0.0, fn.y) * 1.15, vec3(cn.x * (1.0 - wx), cn.y * 0.85, cn.x * wx) * 1.45, rock_w);
	det_n = mix(det_n, vec3(sg_x, 0.0, sg_z) * 1.45, snow_w);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(world_nmap + det_n * det_fade, 0.0)).xyz);

	ALBEDO = alb;
	ROUGHNESS = mix(mix(0.88, 0.94, rock_w), 0.66, snow_w);
	SPECULAR = mix(0.22, 0.30, snow_w);
}
