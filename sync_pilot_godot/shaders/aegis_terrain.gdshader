shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Clean procedural PBR shader for Aegis Bay & Proving Plains (120 x 120 km).
// Preserves Voronoi farmland parcels, crisp urban asphalt, limestone sloped ridges,
// and featureless low-contrast Arctic whiteout snow/ice with C2 quintic detail breakup.
uniform sampler2D albedo_map : source_color, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_map : hint_normal, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D masks_map : repeat_disable, filter_linear_mipmap;

varying vec3 v_world_pos;
varying vec3 v_world_nrm;

float h21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vn2(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(
		mix(h21(i), h21(i + vec2(1.0, 0.0)), f.x),
		mix(h21(i + vec2(0.0, 1.0)), h21(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

float fbm(vec2 p) {
	return vn2(p) * 0.56 + vn2(p * 2.31 + 7.1) * 0.29 + vn2(p * 5.47 - 4.3) * 0.15;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float h = v_world_pos.y;
	float slope = 1.0 - clamp(v_world_nrm.y, 0.0, 1.0);
	vec3 base_alb = texture(albedo_map, UV).rgb;
	vec4 msk = texture(masks_map, UV);
	float city_m = msk.r;
	float depth_n = msk.g;
	float ice_m = msk.a;

	float dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float near_w = 1.0 - smoothstep(2500.0, 28000.0, dist);
	float n_fine = fbm(wp * 0.018);

	vec3 alb = base_alb;
	// Subtle limestone crag contrast on Zone 4 steep slopes
	float rock_w = smoothstep(0.08, 0.28, slope) * (1.0 - ice_m) * (1.0 - city_m);
	alb = mix(alb, mix(vec3(0.18, 0.19, 0.20), vec3(0.36, 0.36, 0.35), n_fine), rock_w * 0.65);

	// Distance-faded organic micro-detail (minimal on Arctic whiteout so IFR horizon stays featureless!)
	float det_amp = mix(0.11, 0.025, ice_m) * (0.4 + 0.6 * near_w);
	alb *= 1.0 + (n_fine - 0.5) * 2.0 * det_amp;

	// Shallow turquoise-to-navy seabed beneath transparent ocean edges
	if (h <= 0.0) {
		alb = mix(vec3(0.08, 0.44, 0.46), vec3(0.014, 0.056, 0.130), smoothstep(0.0, 0.32, depth_n));
	}

	// Fade baked 58 m/px normal map smoothly up close + light procedural relief
	vec3 nmap = texture(normal_map, UV).rgb * 2.0 - 1.0;
	float nmap_far = smoothstep(1000.0, 5000.0, dist);
	vec3 world_nmap = vec3(nmap.x, 0.0, -nmap.y) * (0.28 * nmap_far * (1.0 - ice_m));
	float e = 16.0;
	float h0 = fbm(wp * 0.014);
	float gx = (fbm((wp + vec2(e, 0.0)) * 0.014) - h0) / e;
	float gz = (fbm((wp + vec2(0.0, e)) * 0.014) - h0) / e;
	float b_fade = (1.0 - smoothstep(4000.0, 34000.0, dist)) * mix(0.45, 0.12, ice_m);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(world_nmap + vec3(-gx, 0.0, -gz) * (18.0 * b_fade), 0.0)).xyz);

	ALBEDO = alb;
	ROUGHNESS = mix(0.88, 0.62, ice_m);
	SPECULAR = mix(0.20, 0.38, ice_m);
}
