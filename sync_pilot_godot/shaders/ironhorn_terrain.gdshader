shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space shader for the attached 100 x 100 km Ironhorn Reach terrain (1:1 m scale, VEX=1.0).
// Consumes north-up albedo (2048), tangent-space normal (2048 from 4K build), and masks (1024).
uniform sampler2D albedo_map : source_color, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_map : hint_normal, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D masks_map : repeat_disable, filter_linear_mipmap;
uniform float detail_strength : hint_range(0.0, 0.35) = 0.11;
uniform float bump_strength : hint_range(0.0, 1.0) = 0.28;
uniform float normal_map_depth : hint_range(0.0, 2.0) = 0.90;
uniform float lava_emission : hint_range(0.0, 10.0) = 4.2;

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
	float snow = msk.a;

	float dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float near_w = 1.0 - smoothstep(2000.0, 28000.0, dist);
	float d_macro = fbm2(wp * 0.0018);
	float d_fine = fbm2(wp * 0.015);
	float mod_v = mix(d_macro, mix(d_macro, d_fine, 0.5), near_w);
	alb *= 1.0 + (mod_v - 0.5) * 2.0 * detail_strength;

	// Use baked 4K-derived normal map for crisp cliff/strata/canyon shading + gentle near micro-relief
	vec3 nmap = texture(normal_map, UV).rgb * 2.0 - 1.0;
	vec3 world_nmap = vec3(nmap.x, 0.0, -nmap.y) * normal_map_depth * 0.45;

	float e = 18.0;
	float h0 = fbm2(wp * 0.012);
	float gx = (fbm2((wp + vec2(e, 0.0)) * 0.012) - h0) / e;
	float gz = (fbm2((wp + vec2(0.0, e)) * 0.012) - h0) / e;
	float bump_fade = (1.0 - smoothstep(4000.0, 32000.0, dist)) * (1.0 - smoothstep(0.0, 0.5, lava));
	vec3 world_pert = world_nmap + vec3(-gx, 0.0, -gz) * (bump_strength * 36.0 * bump_fade);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(world_pert, 0.0)).xyz);

	ALBEDO = alb;
	ROUGHNESS = mix(0.88, 0.62, snow);
	SPECULAR = mix(0.22, 0.34, snow);
	EMISSION = alb * lava * lava_emission;
}
