shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space anti-aliased coastal ocean shader (zero tiling grid / Moire at 5 m - 24 km).
uniform vec3 deep_ocean_color : source_color = vec3(0.015, 0.085, 0.165);
uniform vec3 coastal_teal_color : source_color = vec3(0.045, 0.21, 0.27);
uniform vec3 sky_reflect_tint : source_color = vec3(0.58, 0.75, 0.90);
uniform sampler2D wave_normal_map : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform float swell_speed : hint_range(0.0, 0.2) = 0.016;
uniform float normal_depth : hint_range(0.0, 1.5) = 0.36;

varying vec3 v_world_pos;

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float px_m = max(length(fwidth(wp)), 0.05);
	float chop_fade = 1.0 - smoothstep(1.2, 7.5, px_m);

	vec2 uv1 = wp * 0.0042 + vec2(TIME * swell_speed, TIME * swell_speed * 0.38);
	vec2 uv2 = (mat2(vec2(0.84, -0.54), vec2(0.54, 0.84)) * wp) * 0.0117 + vec2(-TIME * swell_speed * 0.72, TIME * swell_speed * 0.54);
	vec2 uv3 = (mat2(vec2(0.62, 0.78), vec2(-0.78, 0.62)) * wp) * 0.029 + vec2(TIME * swell_speed * 0.9, -TIME * swell_speed * 0.4);

	vec3 n1 = texture(wave_normal_map, uv1).rgb * 2.0 - 1.0;
	vec3 n2 = texture(wave_normal_map, uv2).rgb * 2.0 - 1.0;
	vec3 n3 = texture(wave_normal_map, uv3).rgb * 2.0 - 1.0;
	vec2 slope = n1.xy * 0.55 + n2.xy * 0.35 + n3.xy * (0.28 * chop_fade);
	vec3 blended = normalize(vec3(slope, 1.0));
	NORMAL_MAP = blended * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = normal_depth * (0.65 + 0.35 * chop_fade);

	float ndotv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fresnel = pow(1.0 - ndotv, 4.0);
	vec3 base = mix(deep_ocean_color, coastal_teal_color, clamp(fresnel * 0.5, 0.0, 1.0));
	ALBEDO = mix(base, sky_reflect_tint, fresnel * 0.68);
	METALLIC = 0.0;
	ROUGHNESS = mix(0.09, 0.025, fresnel);
	SPECULAR = 0.72;
}
