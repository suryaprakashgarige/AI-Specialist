shader_type spatial;
render_mode blend_add, depth_draw_never, cull_disabled, unshaded;

// Physically styled F-16C F110-GE-129 afterburner shock-diamond plasma plume.
// Tuned for AgX so the 5 Mach shock diamonds stay vivid blue-white/amber instead of clipping pure white.
uniform float ab_amount : hint_range(0.0, 1.0) = 0.0;
uniform float speed_flicker = 1.0;

varying float v_along;

void vertex() {
	// CylinderMesh(height=4.2): VERTEX.y spans [-2.1 nozzle .. +2.1 tip]
	v_along = clamp((VERTEX.y + 2.1) / 4.2, 0.0, 1.0);
}

void fragment() {
	float t = TIME * (32.0 + 16.0 * speed_flicker);
	float flicker = 0.90 + 0.10 * sin(t + v_along * 14.0) * sin(t * 1.73);

	// 4-5 glowing Mach shock diamonds embedded inside a continuous amber-orange exhaust plume
	float d_wave = pow(max(0.0, sin((v_along * 4.5 - TIME * 10.0) * 3.14159265)), 2.8);
	float envelope = smoothstep(0.0, 0.08, v_along) * (1.0 - smoothstep(0.08, 1.0, v_along));
	float tip_fade = 1.0 - smoothstep(0.08, 1.0, v_along);

	float ndotv = abs(dot(normalize(NORMAL), normalize(VIEW)));
	float soft_edge = pow(ndotv, 1.45);

	vec3 sheath_amber = vec3(1.0, 0.44, 0.08) * 1.65;
	vec3 diamond_blue = vec3(0.45, 0.70, 1.0) * 2.15;
	vec3 diamond_core = vec3(1.0, 0.90, 0.66) * 2.45;

	vec3 col = mix(sheath_amber, diamond_blue, d_wave * 0.52 * (1.0 - v_along * 0.30));
	col = mix(col, diamond_core, d_wave * pow(ndotv, 1.8) * (1.0 - v_along * 0.35) * 0.85);

	float alpha = clamp((tip_fade * 0.56 + d_wave * (0.24 + 0.42 * envelope)) * soft_edge * ab_amount * flicker, 0.0, 0.95);
	ALBEDO = col * alpha;
	ALPHA = alpha;
}
