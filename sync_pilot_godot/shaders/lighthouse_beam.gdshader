shader_type spatial;
render_mode blend_add, depth_draw_never, cull_back, unshaded, fog_disabled;

// Soft volumetric additive lighthouse beam cone with Fresnel edge fade & axial falloff.
// Uses local VERTEX.y (CylinderMesh: bottom_radius at -half_h, top_radius at +half_h) so edges vanish cleanly.
uniform vec3 beam_color : source_color = vec3(1.0, 0.95, 0.84);
uniform float beam_strength : hint_range(0.0, 4.0) = 1.15;
uniform float half_height = 82.5;

varying float v_dist_t;

void vertex() {
	v_dist_t = clamp((VERTEX.y + half_height) / (2.0 * half_height), 0.0, 1.0);
}

void fragment() {
	float ndotv = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
	float edge_fade = pow(ndotv, 2.5);
	float start_fade = smoothstep(0.0, 0.05, v_dist_t);
	float axial_fade = pow(1.0 - v_dist_t, 2.35);
	// Soft inner lens flare right next to the Fresnel lamp housing
	float core_boost = 1.0 + exp(-v_dist_t * 14.0) * 1.4;
	float intensity = edge_fade * start_fade * axial_fade * core_boost * beam_strength;
	ALBEDO = beam_color * intensity;
	ALPHA = clamp(intensity, 0.0, 1.0);
}
