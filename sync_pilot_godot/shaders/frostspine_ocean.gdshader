shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space ocean shader for Frostspine bay + Mirror Lake + outer horizon ring.
uniform sampler2D masks_map : repeat_disable, filter_linear_mipmap;
uniform sampler2D wave_normal_map : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec2 origin_xz = vec2(12800.0, -30720.0);
uniform float world_size_m = 61440.0;
uniform vec3 shallow_color : source_color = vec3(0.09, 0.38, 0.42);
uniform vec3 mid_color : source_color = vec3(0.03, 0.19, 0.27);
uniform vec3 deep_color : source_color = vec3(0.014, 0.068, 0.145);
uniform vec3 sky_reflect_tint : source_color = vec3(0.46, 0.66, 0.86);
uniform float night_rough_boost : hint_range(0.0, 0.3) = 0.0;

varying vec3 v_world_pos;

float w_hash(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float w_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(
		mix(w_hash(i), w_hash(i + vec2(1.0, 0.0)), f.x),
		mix(w_hash(i + vec2(0.0, 1.0)), w_hash(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

// Phase-warped multi-scale organic capillary ripples (ZERO striped tin-foil bands, ZERO grid creases!)
vec2 ocean_slope(vec2 p, float t, float wind_patch, float near_f, float mid_f) {
	// Smooth low-frequency organic phase warp bends every wavefront naturally
	float w0 = sin(dot(p, vec2(0.0021, 0.0017)) + t * 0.14) * 2.1 + cos(dot(p, vec2(-0.0016, 0.0024)) - t * 0.11) * 1.9;
	float w1 = sin(dot(p, vec2(0.0053, -0.0041)) - t * 0.21) * 1.4;
	vec2 s = vec2(0.0);
	// Mid-scale interlocking chop (short enough + warped enough to kill parallel horizon bars)
	float a_m = (0.28 + 0.72 * wind_patch) * mid_f;
	vec2 d0 = vec2( 0.941,  0.338); s += d0 * cos(dot(p, d0) * 0.092 + w0 + t * 0.92) * (0.022 * a_m);
	vec2 d1 = vec2(-0.427,  0.904); s += d1 * cos(dot(p, d1) * 0.127 - w0 + t * 1.08) * (0.020 * a_m);
	vec2 d2 = vec2( 0.264, -0.964); s += d2 * cos(dot(p, d2) * 0.171 + w1 - t * 1.24) * (0.018 * a_m);
	vec2 d3 = vec2(-0.882, -0.471); s += d3 * cos(dot(p, d3) * 0.229 - w1 + t * 1.45) * (0.015 * a_m);
	// Fine sunlit sparkle ripples (fade cleanly past Nyquist distance)
	float a_n = (0.35 + 0.65 * wind_patch) * near_f;
	vec2 d4 = vec2( 0.713,  0.701); s += d4 * cos(dot(p, d4) * 0.341 + w1 * 1.2 - t * 1.78) * (0.024 * a_n);
	vec2 d5 = vec2(-0.684,  0.729); s += d5 * cos(dot(p, d5) * 0.487 - w0 * 0.8 + t * 2.12) * (0.022 * a_n);
	vec2 d6 = vec2( 0.981, -0.194); s += d6 * cos(dot(p, d6) * 0.692 + w1 * 0.9 + t * 2.55) * (0.008 * a_n);
	vec2 d7 = vec2(-0.183, -0.983); s += d7 * cos(dot(p, d7) * 0.973 - w1 * 1.1 - t * 2.95) * (0.006 * a_n);
	return s;
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	vec2 uv_m = (wp - origin_xz) / world_size_m;
	bool inside = uv_m.x >= 0.0 && uv_m.x <= 1.0 && uv_m.y >= 0.0 && uv_m.y <= 1.0;
	vec4 msk = inside ? texture(masks_map, uv_m) : vec4(0.0, 1.0, 0.0, 0.15);
	float depth_n = msk.g;    // 0 at shore, 1 at >= 300 m deep
	float shore = msk.b;      // ocean-connected shore proximity (0 in Mirror Lake)

	float dist = length(v_world_pos - CAMERA_POSITION_WORLD);
	float near_fade = 1.0 - smoothstep(450.0, 3200.0, dist);
	float mid_fade = 1.0 - smoothstep(1800.0, 11000.0, dist);
	float wind_patch = w_noise(wp * 0.00042 + vec2(3.1, -1.7)) * 0.65 + w_noise(wp * 0.00125 - vec2(2.4, 4.9)) * 0.35;
	float t = TIME * 0.42;
	vec2 slope = ocean_slope(wp, t, wind_patch, near_fade, mid_fade);
	NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(slope.x, 0.0, slope.y, 0.0)).xyz);

	// Respect time-of-day uniforms so Night stays deep indigo and Golden stays crisp slate-blue!
	vec3 shallow_vivid = shallow_color;
	vec3 mid_teal = mid_color;
	vec3 deep_navy = deep_color;
	float night_m = clamp(night_rough_boost * 9.0, 0.0, 1.0);
	shallow_vivid = mix(shallow_vivid, deep_color * 1.9 + vec3(0.004, 0.014, 0.022), night_m * 0.80);
	mid_teal = mix(mid_teal, deep_color * 1.25, night_m * 0.82);
	vec3 water_col = mix(shallow_vivid, mid_teal, smoothstep(0.0, 0.24, depth_n));
	water_col = mix(water_col, deep_navy, smoothstep(0.16, 0.65, depth_n));

	// Visible organic animated white surf foam along ocean-connected coasts (cures C18 hard razor edge!)
	float fn = w_noise(wp * 0.036 + vec2(t * 0.18, t * 0.12)) * 0.6 + w_noise(wp * 0.11 - vec2(t * 0.22, -t * 0.09)) * 0.4;
	float foam = clamp(pow(shore, 2.2) * clamp((fn - 0.25) * 3.2, 0.0, 1.0), 0.0, 1.0);

	// Subtle Fresnel sky tint (most reflection comes from real Godot PBR sky/sun specular lobe!)
	float ndotv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fresnel = pow(1.0 - ndotv, 4.2);
	vec3 col = mix(water_col, sky_reflect_tint * 0.72, clamp(fresnel * 0.26, 0.0, 0.26));
	float foam_luma = clamp(dot(sky_reflect_tint, vec3(0.35, 0.45, 0.20)) * 1.45, 0.10, 0.88);
	col = mix(col, vec3(foam_luma), foam * 0.68);

	// Subtle emerald subsurface scatter in thin sunlit coastal shelf
	float sss = (1.0 - smoothstep(0.0, 0.20, depth_n)) * 0.07 * (1.0 - night_m);
	col += vec3(0.025, 0.14, 0.15) * max(sss, 0.0);

	ALBEDO = col;
	// Calm glassy wind-lanes sit next to rippled sparkling patches without blown-out night white sheets
	ROUGHNESS = clamp(0.055 + wind_patch * 0.072 + (1.0 - near_fade) * 0.045 + foam * 0.44 + night_rough_boost, 0.05, 0.78);
	SPECULAR = mix(0.58, 0.34, night_m);
	CLEARCOAT = mix(0.18, 0.04, night_m);
	CLEARCOAT_ROUGHNESS = mix(0.16, 0.28, night_m);
}
