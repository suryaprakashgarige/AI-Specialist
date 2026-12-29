shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space procedural urban street grid, sidewalks, parking lots, pocket parks & night streetlamps.
// Grounded tightly to terrain height (opaque pass, fwidth anti-aliased — zero moire, zero sorting issues).

uniform float night_factor : hint_range(0.0, 1.0) = 0.0;
uniform sampler2D asphalt_alb : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D conc_alb : source_color, filter_linear_mipmap, repeat_enable;

varying vec3 v_wp;

float hash21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 xz = v_wp.xz;
	// 140 m major arterial avenues + 70 m secondary cross-streets
	vec2 g_maj = xz / 140.0;
	vec2 g_min = xz / 70.0;
	float fw_maj = max(fwidth(g_maj.x), fwidth(g_maj.y));
	float fw_min = max(fwidth(g_min.x), fwidth(g_min.y));
	float aa_maj = smoothstep(0.08, 0.35, fw_maj);
	float aa_min = smoothstep(0.10, 0.38, fw_min);

	// Distance from street centerline in meters
	float dm_x = abs(fract(g_maj.x + 0.5) - 0.5) * 140.0;
	float dm_z = abs(fract(g_maj.y + 0.5) - 0.5) * 140.0;
	float dn_x = abs(fract(g_min.x + 0.5) - 0.5) * 70.0;
	float dn_z = abs(fract(g_min.y + 0.5) - 0.5) * 70.0;

	float road_maj = max(1.0 - smoothstep(7.2, 8.2, dm_x), 1.0 - smoothstep(7.2, 8.2, dm_z));
	float road_min = max(1.0 - smoothstep(4.2, 5.0, dn_x), 1.0 - smoothstep(4.2, 5.0, dn_z));
	float sidewalk = max(
		max(1.0 - smoothstep(10.8, 11.8, dm_x), 1.0 - smoothstep(10.8, 11.8, dm_z)),
		max(1.0 - smoothstep(6.8, 7.6, dn_x), 1.0 - smoothstep(6.8, 7.6, dn_z))
	);

	// Subtle lane dashes on major avenues (faded out safely with distance AA)
	float dash_x = step(0.45, fract(xz.x * 0.08)) * (1.0 - smoothstep(0.12, 0.32, dm_z));
	float dash_z = step(0.45, fract(xz.y * 0.08)) * (1.0 - smoothstep(0.12, 0.32, dm_x));
	float is_dash = max(dash_x, dash_z) * (1.0 - aa_maj);

	// Block interior variety (parking/plaza concrete vs dark tarmac vs pocket park grass)
	vec2 blk = floor(g_min + 0.5);
	float br = hash21(blk);
	vec3 asp_tex = texture(asphalt_alb, xz * 0.04).rgb;
	vec3 cnc_tex = texture(conc_alb, xz * 0.035).rgb;
	float asp_m = clamp(0.75 + dot(asp_tex, vec3(0.3, 0.59, 0.11)) * 1.1, 0.62, 1.18);
	float cnc_m = clamp(0.78 + dot(cnc_tex, vec3(0.3, 0.59, 0.11)) * 0.55, 0.68, 1.12);

	vec3 col_road = vec3(0.11, 0.115, 0.125) * asp_m;
	vec3 col_side = vec3(0.36, 0.36, 0.34) * cnc_m;
	vec3 col_plaza = mix(vec3(0.28, 0.28, 0.27) * cnc_m, vec3(0.18, 0.19, 0.20) * asp_m, step(0.48, br));
	vec3 col_park = vec3(0.16, 0.23, 0.11) * (0.85 + 0.30 * hash21(floor(xz * 0.25)));
	vec3 col_lot = (br < 0.18) ? col_park : col_plaza;

	float is_road = clamp(max(road_maj, road_min), 0.0, 1.0);
	vec3 alb = mix(col_lot, col_side, clamp(sidewalk - is_road, 0.0, 1.0));
	alb = mix(alb, col_road, is_road);
	alb = mix(alb, vec3(0.68, 0.62, 0.34), is_dash * 0.62);

	// Distance-safe warm sodium + cool LED avenue streetlamps at night (cures black void floor!)
	float lamp_x = pow(0.5 + 0.5 * cos(xz.x * 0.2244), 10.0) * (1.0 - smoothstep(4.5, 11.5, dm_z));
	float lamp_z = pow(0.5 + 0.5 * cos(xz.y * 0.2244), 10.0) * (1.0 - smoothstep(4.5, 11.5, dm_x));
	float lamp_pool = clamp(max(lamp_x, lamp_z), 0.0, 1.0);
	float min_pool = pow(0.5 + 0.5 * cos((xz.x + xz.y) * 0.18), 8.0) * road_min * 0.42;
	float street_glow = mix(max(lamp_pool * 0.95, min_pool), (road_maj * 0.34 + road_min * 0.14), max(aa_maj, aa_min));
	vec3 lamp_col = mix(vec3(1.0, 0.62, 0.24), vec3(0.84, 0.88, 0.96), step(0.82, hash21(blk + vec2(3.7, 1.9))));

	ALBEDO = alb;
	ROUGHNESS = mix(0.88, 0.72, is_road);
	SPECULAR = mix(0.20, 0.34, is_road);
	EMISSION = lamp_col * street_glow * night_factor * 0.58;
}
