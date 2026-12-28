shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, unshaded;

// Fresnel-softened transonic Prandtl-Glauert condensation vapor cone (F-16C M 0.94..1.05).
uniform float vapor_amount : hint_range(0.0, 1.0) = 0.0;
uniform vec3 tint_color : source_color = vec3(0.92, 0.95, 0.99);

varying float v_y;

void vertex() {
	// CylinderMesh(height=3.8): +Y = narrow nose tip, -Y = wide aft skirt
	v_y = clamp((1.9 - VERTEX.y) / 3.8, 0.0, 1.0);
}

void fragment() {
	float ndotv = abs(dot(normalize(NORMAL), normalize(VIEW)));
	float rim = smoothstep(0.05, 0.72, ndotv);
	float band = smoothstep(0.0, 0.35, v_y) * (1.0 - smoothstep(0.55, 1.0, v_y));
	float n = 0.78 + 0.22 * sin(v_y * 28.0 - TIME * 32.0 + ndotv * 9.0);
	float a = clamp(band * rim * n * vapor_amount * 0.55, 0.0, 0.65);
	ALBEDO = tint_color;
	ALPHA = a;
}
