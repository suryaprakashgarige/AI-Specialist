shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Clean Dagger Flight-style procedural PBR terrain shader for the 150 x 150 km Valencroft Alps.
// Replaces zebra rock stripes & hard checkerboard farms with natural slope/altitude/fBm shading!
uniform sampler2D albedo_map : source_color, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_map : hint_normal, repeat_disable, filter_linear_mipmap_anisotropic;
uniform sampler2D masks_map : repeat_disable, filter_linear_mipmap;
uniform float detail_strength : hint_range(0.0, 0.35) = 0.14;
uniform float normal_map_depth : hint_range(0.0, 2.0) = 0.85;

varying vec3 v_world_pos;
varying vec3 v_world_nrm;

float hash21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(
		mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

float fbm2(vec2 p) {
	return vnoise(p) * 0.56 + vnoise(p * 2.41 + 9.3) * 0.29 + vnoise(p * 5.83 - 3.7) * 0.15;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_world_nrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float h = v_world_pos.y;
	float slope = 1.0 - clamp(v_world_nrm.y, 0.0, 1.0); // 0=flat, 1=vertical cliff
	vec4 msk = texture(masks_map, UV);
	float depth_n = msk.g;
	float snow_msk = msk.a;

	float n_mac = fbm2(wp * 0.00055);
	float n_med = fbm2(wp * 0.0035);
	float n_fine = fbm2(wp * 0.022);
	float dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float near_w = 1.0 - smoothstep(2500.0, 32000.0, dist);

	// 1. Lush alpine meadow & dark conifer forest base (zero checkerboard, rich delta breakup!)
	vec3 meadow = mix(vec3(0.13, 0.215, 0.092), vec3(0.24, 0.305, 0.135), n_mac);
	vec3 forest = mix(vec3(0.058, 0.118, 0.055), vec3(0.105, 0.175, 0.082), n_med);
	float f_band = smoothstep(14.0, 110.0, h) * (1.0 - smoothstep(1550.0, 2000.0, h)) * smoothstep(0.26, 0.66, n_mac + (n_med - 0.5) * 0.52);
	vec3 alb = mix(meadow, forest, f_band * 0.86);

	// Subtle organic warm pasture / alpine meadow / delta soil patches (no grid squares)
	float pasture = (1.0 - smoothstep(220.0, 820.0, h)) * smoothstep(0.50, 0.74, n_mac * 0.72 + n_med * 0.28) * (1.0 - smoothstep(0.07, 0.20, slope));
	alb = mix(alb, vec3(0.30, 0.275, 0.135), pasture * 0.46);
	float wet_plain = (1.0 - smoothstep(10.0, 65.0, h)) * smoothstep(0.45, 0.72, n_med) * (1.0 - smoothstep(0.02, 0.08, slope));
	alb = mix(alb, vec3(0.15, 0.21, 0.10), wet_plain * 0.35);

	// 2. Clean fractured cool alpine granite/slate on steep slopes (NO zebra stripes!)
	float rock_w = smoothstep(0.14, 0.38, slope + (n_fine - 0.5) * 0.07);
	float crag = fbm2(vec2(wp.x * 0.0055, h * 0.0085)) * 0.65 + n_fine * 0.35;
	vec3 granite = mix(vec3(0.13, 0.14, 0.155), vec3(0.29, 0.29, 0.285), crag);
	alb = mix(alb, granite, rock_w);

	// 3. Natural slope-masked alpine snow (sharp dark ribs poke crisply through peaks!)
	float s_line = 1980.0 + (n_mac - 0.5) * 480.0;
	float snow_alt = smoothstep(s_line - 280.0, s_line + 340.0, h);
	float snow_slp = 1.0 - smoothstep(0.28, 0.52, slope + (n_med - 0.5) * 0.08);
	float snow_w = clamp(max(snow_alt * snow_slp, snow_msk * snow_slp * 0.85), 0.0, 1.0);
	alb = mix(alb, mix(vec3(0.76, 0.82, 0.89), vec3(0.88, 0.91, 0.95), n_fine), snow_w);

	// 4. Sandy/pebble shore shelf & shallow turquoise-to-navy seabed
	float shore = smoothstep(22.0, 1.5, h) * step(-2.0, h) * (1.0 - smoothstep(0.18, 0.42, slope));
	alb = mix(alb, vec3(0.46, 0.44, 0.35), shore * 0.62);
	if (h <= 0.0) {
		vec3 shal = vec3(0.08, 0.38, 0.40);
		vec3 deep = vec3(0.014, 0.062, 0.125);
		alb = mix(shal, deep, smoothstep(0.0, 0.42, depth_n));
	}

	// Subtle distance-faded fBm breakup
	alb *= 1.0 + (mix(n_mac, mix(n_mac, n_fine, 0.5), near_w) - 0.5) * 2.0 * detail_strength;

	// Fade baked 73 m/px normal map gently up close & lean on multi-octave procedural crag relief
	vec3 nmap = texture(normal_map, UV).rgb * 2.0 - 1.0;
	float nmap_far = smoothstep(1200.0, 5500.0, dist);
	vec3 world_nmap = vec3(nmap.x, 0.0, -nmap.y) * (normal_map_depth * 0.18 * (0.30 + 0.70 * nmap_far));
	float e = 18.0;
	float h0 = fbm2(wp * 0.011) + fbm2(wp * 0.036) * 0.38;
	float gx = (fbm2((wp + vec2(e, 0.0)) * 0.011) + fbm2((wp + vec2(e, 0.0)) * 0.036) * 0.38 - h0) / e;
	float gz = (fbm2((wp + vec2(0.0, e)) * 0.011) + fbm2((wp + vec2(0.0, e)) * 0.036) * 0.38 - h0) / e;
	float b_fade = (1.0 - smoothstep(5000.0, 42000.0, dist)) * (0.45 + 0.55 * rock_w);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(world_nmap + vec3(-gx, 0.0, -gz) * (28.0 * b_fade), 0.0)).xyz);

	ALBEDO = alb;
	ROUGHNESS = mix(0.88, 0.58, snow_w);
	SPECULAR = mix(0.22, 0.36, snow_w);
}
