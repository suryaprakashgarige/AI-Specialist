shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space Bay Intl airport island PBR ground overlay (y = 5.22 m, cleanly under runways 5.65 m).
// Layers mowed coastal grass medians, concrete slab aprons, asphalt parallel taxiways,
// cross-connectors, painted yellow taxiway centerlines, and subtle night lead-in glow.

uniform sampler2D grass_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D conc_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D conc_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float night_factor : hint_range(0.0, 1.0) = 0.0;

varying vec3 v_wp;

float h21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vn2(vec2 p) {
	vec2 i = floor(p); vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x), mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x), f.y);
}

float sd_rect(vec2 p, vec2 c, vec2 half_ext) {
	vec2 q = abs(p - c) - half_ext;
	return length(max(q, vec2(0.0))) + min(max(q.x, q.y), 0.0);
}

void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_wp.xz;
	float x = wp.x;
	float z = wp.y;
	float dist_cam = length(v_wp - CAMERA_POSITION_WORLD);
	float aa_fade = 1.0 - smoothstep(2200.0, 9500.0, dist_cam);

	// 1. Mowed coastal airfield grass base with dual-scale CC0 texture + lawn-mower stripes
	mat2 rot = mat2(vec2(0.80, -0.60), vec2(0.60, 0.80));
	vec2 g_uv1 = wp * 0.045;
	vec2 g_uv2 = rot * (wp * 0.013) + vec2(0.31, 0.77);
	vec3 g_tex = mix(texture(grass_alb, g_uv2).rgb, texture(grass_alb, g_uv1).rgb, 0.56);
	float g_lum = dot(g_tex, vec3(0.2126, 0.7152, 0.0722));
	float g_mod = clamp(0.95 + (g_lum - 0.14) * 5.2, 0.48, 1.55);
	float mow = 0.94 + 0.06 * smoothstep(-0.3, 0.3, sin(x * 0.24));
	float dry_patch = vn2(wp * 0.0022) * 0.6 + vn2(wp * 0.0075) * 0.4;
	vec3 grass_col = mix(vec3(0.18, 0.25, 0.12), vec3(0.26, 0.27, 0.15), smoothstep(0.32, 0.76, dry_patch)) * g_mod * mow;

	// 2. Parallel asphalt taxiways (Alpha west of 18L, Bravo east of 18L, Charlie west of 18R, Delta east of 18R)
	// Plus perimeter service road & cross-connectors tying runways to terminal apron!
	float d_twy = 9999.0;
	d_twy = min(d_twy, sd_rect(wp, vec2(14990.0, 73500.0), vec2(14.0, 1690.0))); // Alpha
	d_twy = min(d_twy, sd_rect(wp, vec2(15385.0, 73500.0), vec2(14.0, 1690.0))); // Bravo
	d_twy = min(d_twy, sd_rect(wp, vec2(16365.0, 73500.0), vec2(14.0, 1690.0))); // Charlie
	d_twy = min(d_twy, sd_rect(wp, vec2(16760.0, 73500.0), vec2(14.0, 1690.0))); // Delta
	// 5 cross-connector taxiways linking runways 15200 & 16550 to parallel taxiways & terminal apron
	d_twy = min(d_twy, sd_rect(wp, vec2(15875.0, 71835.0), vec2(885.0, 13.0)));
	d_twy = min(d_twy, sd_rect(wp, vec2(15875.0, 72560.0), vec2(885.0, 13.0)));
	d_twy = min(d_twy, sd_rect(wp, vec2(15875.0, 73500.0), vec2(885.0, 13.0)));
	d_twy = min(d_twy, sd_rect(wp, vec2(15875.0, 74440.0), vec2(885.0, 13.0)));
	d_twy = min(d_twy, sd_rect(wp, vec2(15875.0, 75165.0), vec2(885.0, 13.0)));
	// Outer perimeter service ring inside the seawall
	d_twy = min(d_twy, sd_rect(wp, vec2(13880.0, 73500.0), vec2(8.0, 2240.0)));
	d_twy = min(d_twy, sd_rect(wp, vec2(17820.0, 73500.0), vec2(8.0, 2240.0)));
	d_twy = min(d_twy, sd_rect(wp, vec2(15860.0, 71060.0), vec2(1700.0, 8.0)));
	d_twy = min(d_twy, sd_rect(wp, vec2(15860.0, 75930.0), vec2(1700.0, 8.0)));

	float is_twy = 1.0 - smoothstep(-0.4, 0.8, d_twy);

	// Painted yellow taxiway centerline
	float dc = 9999.0;
	dc = min(dc, abs(x - 14990.0) + step(1690.0, abs(z - 73500.0)) * 999.0);
	dc = min(dc, abs(x - 15385.0) + step(1690.0, abs(z - 73500.0)) * 999.0);
	dc = min(dc, abs(x - 16365.0) + step(1690.0, abs(z - 73500.0)) * 999.0);
	dc = min(dc, abs(x - 16760.0) + step(1690.0, abs(z - 73500.0)) * 999.0);
	dc = min(dc, abs(z - 71835.0) + step(885.0, abs(x - 15875.0)) * 999.0);
	dc = min(dc, abs(z - 72560.0) + step(885.0, abs(x - 15875.0)) * 999.0);
	dc = min(dc, abs(z - 73500.0) + step(885.0, abs(x - 15875.0)) * 999.0);
	dc = min(dc, abs(z - 74440.0) + step(885.0, abs(x - 15875.0)) * 999.0);
	dc = min(dc, abs(z - 75165.0) + step(885.0, abs(x - 15875.0)) * 999.0);
	float yellow_line = (1.0 - smoothstep(0.28, 0.72, dc)) * is_twy * aa_fade;
	// Subtle taxiway edge shoulder white line
	float edge_line = smoothstep(-2.4, -1.7, d_twy) * (1.0 - smoothstep(-1.1, -0.4, d_twy)) * is_twy * aa_fade;

	// 3. Expanded weathered concrete terminal apron & ramp slabs (x=15390..16360, z=72320..74680)
	float is_apron = (1.0 - smoothstep(480.0, 488.0, abs(x - 15875.0))) * (1.0 - smoothstep(1170.0, 1180.0, abs(z - 73500.0)));
	// Paved coastal shoulder/blast strip running inland of seawall (first 55 m inside plateau)
	float is_seawall_apron = smoothstep(17780.0, 17820.0, x) + (1.0 - smoothstep(13860.0, 13900.0, x))
		+ smoothstep(75880.0, 75920.0, z) + (1.0 - smoothstep(71060.0, 71100.0, z));
	is_seawall_apron = clamp(is_seawall_apron, 0.0, 1.0);

	// Dual-scale CC0 asphalt + concrete textures (zero tiling dots!)
	vec2 a_uv1 = wp * 0.055; vec2 a_uv2 = rot * (wp * 0.017) + vec2(0.41, 0.19);
	vec3 a_tex = mix(texture(asphalt_alb, a_uv2).rgb, texture(asphalt_alb, a_uv1).rgb, 0.56);
	float a_lum = dot(a_tex, vec3(0.2126, 0.7152, 0.0722));
	float a_mod = clamp(0.84 + (a_lum - 0.12) * 3.0, 0.58, 1.24);
	// Subtle rubber wear near runway connector lines
	float wear = 0.86 + 0.14 * vn2(wp * 0.024);
	vec3 asp_col = vec3(0.145, 0.150, 0.158) * a_mod * wear;

	vec2 c_uv1 = wp * 0.028; vec2 c_uv2 = rot * (wp * 0.009) + vec2(0.13, 0.52);
	vec3 c_tex = mix(texture(conc_alb, c_uv2).rgb, texture(conc_alb, c_uv1).rgb, 0.55);
	float c_lum = dot(c_tex, vec3(0.2126, 0.7152, 0.0722));
	float c_mod = clamp(0.86 + (c_lum - 0.55) * 0.55, 0.68, 1.12);
	// 18 m x 18 m concrete expansion joints + oil staining patches on apron stands
	float slab_x = smoothstep(0.95, 0.992, abs(sin(x * 0.1745)));
	float slab_z = smoothstep(0.95, 0.992, abs(sin(z * 0.1745)));
	float slab_seam = max(slab_x, slab_z) * aa_fade;
	float stain = 1.0 - 0.22 * smoothstep(0.55, 0.88, vn2(wp * 0.022));
	vec3 conc_col = vec3(0.41, 0.41, 0.39) * c_mod * stain * mix(1.0, 0.66, slab_seam * 0.55);

	vec3 alb = mix(grass_col, conc_col, max(is_apron, is_seawall_apron * 0.72));
	alb = mix(alb, asp_col, is_twy);
	alb = mix(alb, vec3(0.76, 0.76, 0.72), edge_line * 0.78);
	alb = mix(alb, vec3(0.88, 0.68, 0.14), yellow_line * 0.92);

	// Ground-level green taxiway centerline LED dots & subtle warm apron bounce at night
	float twy_led = yellow_line * pow(0.5 + 0.5 * cos((x + z) * 0.26), 16.0);
	float apron_glow = is_apron * (0.14 + 0.18 * vn2(wp * 0.012));
	vec3 emis = vec3(0.18, 0.95, 0.38) * twy_led * night_factor * 1.65
		+ vec3(1.0, 0.74, 0.42) * apron_glow * night_factor * 0.28;

	// Blended CC0 normal detail
	vec2 gn = texture(grass_nrm, g_uv1).xy * 2.0 - 1.0;
	vec2 an = texture(asphalt_nrm, a_uv1).xy * 2.0 - 1.0;
	vec2 cn = texture(conc_nrm, c_uv1).xy * 2.0 - 1.0;
	vec2 fn = mix(mix(gn, cn, is_apron), an, is_twy);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(fn.x * 0.48 * aa_fade, 0.0, fn.y * 0.48 * aa_fade, 0.0)).xyz);

	ALBEDO = alb;
	ROUGHNESS = mix(mix(0.92, 0.84, is_apron), 0.76, is_twy);
	SPECULAR = mix(0.14, 0.28, max(is_twy, is_apron));
	EMISSION = emis;
}
