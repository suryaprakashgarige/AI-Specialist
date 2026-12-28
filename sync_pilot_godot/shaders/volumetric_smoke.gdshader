shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, diffuse_burley;

// Soft depth-faded, sun-lit volumetric touchdown tire smoke puff (strictly WOW-gated in FlightFX).
uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_linear;
uniform vec3 smoke_color : source_color = vec3(0.92, 0.92, 0.94);
uniform float base_alpha : hint_range(0.0, 1.0) = 0.56;

varying vec4 v_part_col;

void vertex() {
	v_part_col = COLOR;
}

void fragment() {
	// Soft Fresnel spherical falloff so smoke puffs never read as hard plastic balls
	float ndotv = abs(dot(normalize(NORMAL), normalize(VIEW)));
	float soft_edge = pow(ndotv, 1.65);

	// Soft depth contact fade against runway asphalt
	float raw_depth = texture(depth_tex, SCREEN_UV).r;
	vec4 vp = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, raw_depth, 1.0);
	vp.xyz /= max(vp.w, 1e-5);
	float d_diff = clamp(-vp.z - (-VERTEX.z), 0.0, 2.0);
	float contact_fade = smoothstep(0.0, 0.65, d_diff);

	float n = 0.80 + 0.20 * sin(VERTEX.x * 5.0 + TIME * 2.2) * cos(VERTEX.y * 4.5 - TIME * 1.7);
	ALBEDO = smoke_color * (0.85 + 0.15 * n);
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	ALPHA = clamp(soft_edge * contact_fade * base_alpha * v_part_col.a * n, 0.0, 0.72);
}
