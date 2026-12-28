shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// SYNC-PILOT Godot 4.8 Forward+ Animated River Water Shader
// Drop directly onto Mat_Water_River (Water_River_Main + Water_Pond_*)
uniform vec3 deep_color : source_color = vec3(0.035, 0.14, 0.19);
uniform vec3 shallow_color : source_color = vec3(0.09, 0.28, 0.32);
uniform vec3 sky_tint : source_color = vec3(0.55, 0.72, 0.88);
uniform sampler2D normal_map_a : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform float flow_speed : hint_range(0.0, 0.25) = 0.035;
uniform float normal_scale : hint_range(0.0, 1.5) = 0.42;
uniform float uv_tile : hint_range(0.5, 12.0) = 3.0;
uniform float roughness_base : hint_range(0.02, 0.3) = 0.055;

void fragment() {
	// Dual scrolling flow layers along river UV.x (arc length) for zero static repetition
	vec2 uv1 = UV * uv_tile + vec2(-TIME * flow_speed, TIME * flow_speed * 0.18);
	vec2 uv2 = UV * (uv_tile * 1.73) + vec2(-TIME * flow_speed * 0.65, -TIME * flow_speed * 0.24);
	vec3 n1 = texture(normal_map_a, uv1).rgb;
	vec3 n2 = texture(normal_map_a, uv2).rgb;
	NORMAL_MAP = normalize(mix(n1, n2, 0.5));
	NORMAL_MAP_DEPTH = normal_scale;

	// Schlick Fresnel grazing reflection boost (looks realistic from 500 ft - 10,000 ft)
	float ndotv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fresnel = pow(1.0 - ndotv, 4.0);
	// Bank proximity tinting from UV.y (0 & 1 = shoreline, 0.5 = mid-channel)
	float edge = abs(UV.y - 0.5) * 2.0;
	vec3 water_col = mix(deep_color, shallow_color, smoothstep(0.55, 1.0, edge));
	ALBEDO = mix(water_col, sky_tint, fresnel * 0.62);
	METALLIC = 0.0;
	ROUGHNESS = mix(roughness_base, 0.02, fresnel);
	SPECULAR = 0.65;
}
