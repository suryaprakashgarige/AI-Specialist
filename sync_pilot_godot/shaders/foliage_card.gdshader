shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_disabled, diffuse_burley, specular_schlick_ggx;

// Alpha-tested botanical foliage shader: two-sided translucency + soft wind sway + per-instance tint.

uniform sampler2D foliage_tex : source_color, filter_linear_mipmap, repeat_disable;
uniform float alpha_cutoff : hint_range(0.1, 0.8) = 0.42;
uniform float wind_strength = 0.18;
uniform float wind_speed = 1.35;
uniform float wind_height_scale = 0.14;
uniform float normal_lift = 0.62;
uniform vec3 tint_color : source_color = vec3(1.0, 1.0, 1.0);

varying float v_height;
varying vec4 v_inst_col;

void vertex() {
	v_height = clamp(VERTEX.y * wind_height_scale, 0.0, 1.0);
	v_inst_col = COLOR;
	vec3 inst_pos = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	float phase = inst_pos.x * 0.13 + inst_pos.z * 0.17;
	float sway = sin(TIME * wind_speed + phase) + 0.35 * sin(TIME * wind_speed * 2.1 + phase * 1.7);
	VERTEX.x += sway * wind_strength * v_height;
	VERTEX.z += sway * wind_strength * 0.55 * v_height;
	// Bend normals gently outward/upward for soft rounded canopy shading (configurable for grass tufts)
	vec3 radial = vec3(VERTEX.x, max(VERTEX.y - 2.0, 0.5) * 1.15, VERTEX.z);
	NORMAL = normalize(mix(NORMAL, normal_lift < 0.25 ? vec3(0.0, 1.0, 0.0) : normalize(radial), normal_lift));
}

void fragment() {
	vec4 tex = texture(foliage_tex, UV);
	if (tex.a < alpha_cutoff) {
		discard;
	}
	vec3 inst_tint = mix(vec3(1.0), v_inst_col.rgb, 0.85);
	ALBEDO = tex.rgb * tint_color * inst_tint;
	ROUGHNESS = 0.80;
	SPECULAR = 0.16;
	BACKLIGHT = tex.rgb * tint_color * inst_tint * 0.38;
}
