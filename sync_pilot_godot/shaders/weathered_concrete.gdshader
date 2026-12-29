shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Dual-scale rotated anti-tiled poured concrete shader with lift seams, rainwater streaks,
// and configurable wet dark algae waterline band. Kills wallpaper dot tiling across bridges & dams.

uniform sampler2D conc_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D conc_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 base_tint : source_color = vec3(0.50, 0.50, 0.48);
uniform float uv_scale = 0.018;
uniform float wet_bottom_y = 1.2;
uniform float wet_top_y = 4.5;
uniform float wet_strength : hint_range(0.0, 1.0) = 1.0;
uniform float is_spillway : hint_range(0.0, 1.0) = 0.0;
uniform float seam_strength : hint_range(0.0, 1.0) = 0.35;

varying vec3 v_wp;
varying vec3 v_wn;

void vertex() {
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 wn = abs(normalize(v_wn));
	vec3 w = pow(wn, vec3(3.0));
	w /= max(w.x + w.y + w.z, 0.0001);

	mat2 rot = mat2(vec2(0.80, -0.60), vec2(0.60, 0.80));
	vec2 ux1 = v_wp.zy * uv_scale;
	vec2 ux2 = rot * (v_wp.zy * (uv_scale * 0.34)) + vec2(0.27, 0.61);
	vec2 uy1 = v_wp.xz * uv_scale;
	vec2 uy2 = rot * (v_wp.xz * (uv_scale * 0.34)) + vec2(0.27, 0.61);
	vec2 uz1 = v_wp.xy * uv_scale;
	vec2 uz2 = rot * (v_wp.xy * (uv_scale * 0.34)) + vec2(0.27, 0.61);

	vec3 c1 = texture(conc_alb, ux1).rgb * w.x + texture(conc_alb, uy1).rgb * w.y + texture(conc_alb, uz1).rgb * w.z;
	vec3 c2 = texture(conc_alb, ux2).rgb * w.x + texture(conc_alb, uy2).rgb * w.y + texture(conc_alb, uz2).rgb * w.z;
	float l1 = dot(c1, vec3(0.2126, 0.7152, 0.0722));
	float l2 = dot(c2, vec3(0.2126, 0.7152, 0.0722));
	float m = clamp(0.85 + (mix(l1, l2, 0.56) - 0.55) * 0.58, 0.64, 1.14);

	// Horizontal poured-lift form seams + vertical rainwater staining streaks
	float lift = smoothstep(0.94, 0.996, abs(sin(v_wp.y * 0.42)));
	float joint_h = smoothstep(0.955, 0.996, abs(sin((v_wp.x + v_wp.z) * 0.11)));
	float streak = 0.91 + 0.09 * sin(v_wp.x * 0.28 + v_wp.z * 0.26 + l2 * 5.2);

	vec3 col = base_tint * m * streak;
	col = mix(col, col * 0.72, max(lift, joint_h * 0.65) * seam_strength);

	float wet = (1.0 - smoothstep(wet_bottom_y, wet_top_y, v_wp.y)) * wet_strength;
	wet = max(wet, is_spillway * 0.88);
	vec3 wet_col = col * mix(0.46, 0.34, is_spillway) * vec3(0.82, 0.95, 0.89);
	ALBEDO = mix(col, wet_col, wet);

	vec2 n1 = (texture(conc_nrm, ux1).xy * 2.0 - 1.0) * w.x
		+ (texture(conc_nrm, uy1).xy * 2.0 - 1.0) * w.y
		+ (texture(conc_nrm, uz1).xy * 2.0 - 1.0) * w.z;
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(n1.x * 0.62, 0.0, n1.y * 0.62, 0.0)).xyz);
	ROUGHNESS = mix(0.89, mix(0.36, 0.20, is_spillway), wet);
	SPECULAR = mix(0.20, 0.56, wet);
}
