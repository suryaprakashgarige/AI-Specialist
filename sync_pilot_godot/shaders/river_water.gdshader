shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// SYNC-PILOT Godot 4.8 Forward+ Animated River Water Shader
// Fixed: unpack [0,1] tangent-space normal RGB to [-1,1] before normalize() then repack.
uniform vec3 deep_color : source_color = vec3(0.035, 0.14, 0.19);
uniform vec3 shallow_color : source_color = vec3(0.09, 0.28, 0.32);
uniform vec3 sky_tint : source_color = vec3(0.56, 0.74, 0.90);
uniform sampler2D normal_map_a : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform float flow_speed : hint_range(0.0, 0.25) = 0.035;
uniform float normal_scale : hint_range(0.0, 1.5) = 0.34;
uniform float uv_tile : hint_range(0.5, 12.0) = 1.8;
uniform float roughness_base : hint_range(0.02, 0.3) = 0.06;

void fragment() {
	vec2 uv1 = UV * uv_tile + vec2(-TIME * flow_speed, TIME * flow_speed * 0.18);
	vec2 uv2 = UV * (uv_tile * 1.73) + vec2(-TIME * flow_speed * 0.65, -TIME * flow_speed * 0.24);
	vec3 n1 = texture(normal_map_a, uv1).rgb * 2.0 - 1.0;
	vec3 n2 = texture(normal_map_a, uv2).rgb * 2.0 - 1.0;
	vec3 blended = normalize(vec3(n1.xy + n2.xy, max(n1.z * n2.z, 0.2)));
	NORMAL_MAP = blended * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = normal_scale;

	float ndotv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fresnel = pow(1.0 - ndotv, 4.0);
	float edge = abs(UV.y - 0.5) * 2.0;
	vec3 water_col = mix(deep_color, shallow_color, smoothstep(0.55, 1.0, edge));
	ALBEDO = mix(water_col, sky_tint, fresnel * 0.66);
	METALLIC = 0.0;
	ROUGHNESS = mix(roughness_base, 0.02, fresnel);
	SPECULAR = 0.72;
}
