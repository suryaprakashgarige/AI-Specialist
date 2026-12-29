shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space shader for the attached 61.44 x 61.44 km Frostspine terrain (1:1 m scale, VEX=1.0).
uniform sampler2D albedo_map : source_color, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D masks_map : repeat_disable, filter_linear_mipmap;
uniform float detail_strength : hint_range(0.0, 0.4) = 0.16;
uniform float bump_strength : hint_range(0.0, 1.0) = 0.38;
uniform float lava_emission : hint_range(0.0, 10.0) = 3.8;

varying vec3 v_world_pos;

float hash21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

float fbm2(vec2 p) {
	return vnoise(p) * 0.58 + vnoise(p * 2.37 + 13.7) * 0.28 + vnoise(p * 5.71 - 4.1) * 0.14;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	vec3 alb = texture(albedo_map, UV).rgb;
	vec4 msk = texture(masks_map, UV);
	float lava = msk.r;
	float rgh = clamp(msk.a, 0.12, 0.96);

	float dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float near_w = 1.0 - smoothstep(1500.0, 22000.0, dist);
	float d_macro = fbm2(wp * 0.0022);
	float d_fine = fbm2(wp * 0.018);
	float mod_v = mix(d_macro, mix(d_macro, d_fine, 0.55), near_w);
	alb *= 1.0 + (mod_v - 0.5) * 2.0 * detail_strength;

	// World-space gradient bump transformed to view space (needs no exported tangents)
	float e = 14.0;
	float h0 = fbm2(wp * 0.014);
	float gx = (fbm2((wp + vec2(e, 0.0)) * 0.014) - h0) / e;
	float gz = (fbm2((wp + vec2(0.0, e)) * 0.014) - h0) / e;
	float bump_fade = (1.0 - smoothstep(3500.0, 28000.0, dist)) * (1.0 - smoothstep(0.0, 0.5, lava));
	vec3 world_pert = vec3(-gx, 0.0, -gz) * (bump_strength * 42.0 * bump_fade);
	vec3 view_pert = (VIEW_MATRIX * vec4(world_pert, 0.0)).xyz;
	NORMAL = normalize(NORMAL + view_pert);

	ALBEDO = alb;
	ROUGHNESS = rgh;
	SPECULAR = 0.24;
	EMISSION = alb * lava * lava_emission;
}
