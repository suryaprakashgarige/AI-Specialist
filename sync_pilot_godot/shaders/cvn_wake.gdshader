shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_burley, specular_schlick_ggx;

// Translucent animated Kelvin V-wake + frothy stern propwash for CVN-09 Carrier Group.
// UV.x: [-0.5..+0.5] across wake width (0 = centerline); UV.y: [0.0 = stern .. 1.0 = far aft tail]

float w_hash(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float w_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(w_hash(i), w_hash(i + vec2(1.0, 0.0)), f.x),
		mix(w_hash(i + vec2(0.0, 1.0)), w_hash(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

void fragment() {
	float along = clamp(UV.y, 0.0, 1.0);
	float side = abs(UV.x - 0.5) * 2.0; // 0 = center, 1 = outer edge

	// Scroll turbulent froth aft
	float t = TIME * 0.35;
	float n1 = w_noise(vec2((UV.x - 0.5) * 14.0, along * 18.0 - t * 2.4));
	float n2 = w_noise(vec2((UV.x - 0.5) * 32.0 + 3.1, along * 42.0 - t * 4.2));
	float froth = n1 * 0.62 + n2 * 0.38;

	// Central propwash churning corridor widens gently aft
	float core_w = mix(0.16, 0.42, pow(along, 0.75));
	float core = (1.0 - smoothstep(core_w * 0.35, core_w, side)) * (0.45 + 0.55 * froth);

	// Diverging Kelvin V-wake arms (classic ~19.5 deg envelope)
	float arm_pos = mix(0.18, 0.90, pow(along, 0.85));
	float arm_thick = mix(0.045, 0.14, along);
	float arm = (1.0 - smoothstep(0.0, arm_thick, abs(side - arm_pos))) * (0.55 + 0.45 * froth);

	// Soft bow/stern start & gradual downstream dissolve
	float head_fade = smoothstep(0.0, 0.06, along);
	float tail_fade = 1.0 - smoothstep(0.32, 0.98, along);
	float edge_fade = 1.0 - smoothstep(0.84, 1.0, side);

	float foam = clamp((core * 0.88 + arm * 0.78) * head_fade * tail_fade * edge_fade, 0.0, 1.0);
	float alpha = smoothstep(0.05, 0.45, foam) * 0.88;
	vec3 col = mix(vec3(0.58, 0.79, 0.88), vec3(0.96, 0.98, 1.0), smoothstep(0.20, 0.65, foam));

	ALBEDO = col;
	EMISSION = col * (foam * 0.24);
	ALPHA = alpha;
	ROUGHNESS = mix(0.22, 0.68, foam);
	SPECULAR = 0.45;
}
