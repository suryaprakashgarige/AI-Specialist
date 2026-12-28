shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// SYNC-PILOT Godot 4.8 Forward+ Animated Coastal Ocean Shader
// Swap directly onto Mat_Water_Ocean (Water_Ocean_Coastal at Y_up = -48.0 m)
uniform vec3 deep_ocean_color : source_color = vec3(0.015, 0.085, 0.165);
uniform vec3 coastal_teal_color : source_color = vec3(0.045, 0.22, 0.28);
uniform vec3 sky_reflect_tint : source_color = vec3(0.58, 0.75, 0.90);
uniform sampler2D wave_normal_map : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform float swell_speed : hint_range(0.0, 0.2) = 0.028;
uniform float uv_scale : hint_range(1.0, 40.0) = 14.0;
uniform float normal_depth : hint_range(0.0, 1.5) = 0.55;

void fragment() {
	vec2 uv1 = UV * uv_scale + vec2(TIME * swell_speed, TIME * swell_speed * 0.45);
	vec2 uv2 = UV * (uv_scale * 1.62) + vec2(-TIME * swell_speed * 0.60, TIME * swell_speed * 0.72);
	vec3 n1 = texture(wave_normal_map, uv1).rgb;
	vec3 n2 = texture(wave_normal_map, uv2).rgb;
	NORMAL_MAP = normalize(mix(n1, n2, 0.5));
	NORMAL_MAP_DEPTH = normal_depth;

	float ndotv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fresnel = pow(1.0 - ndotv, 4.2);
	vec3 base = mix(deep_ocean_color, coastal_teal_color, clamp(fresnel * 0.55, 0.0, 1.0));
	ALBEDO = mix(base, sky_reflect_tint, fresnel * 0.68);
	METALLIC = 0.0;
	ROUGHNESS = mix(0.065, 0.02, fresnel);
	SPECULAR = 0.72;
}
