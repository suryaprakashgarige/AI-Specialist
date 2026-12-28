shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back, unshaded;

// Lightweight screen-space refractive jet exhaust heat-haze shimmer cone.
// Faded strongly by live speed (strong at idle/takeoff roll, clean at cruise) & disabled on LOW tier.
uniform sampler2D screen_tex : hint_screen_texture, repeat_disable, filter_linear;
uniform float haze_strength : hint_range(0.0, 1.0) = 0.0;

uniform float cone_half_h = 2.3;
varying float v_along;

void vertex() {
	v_along = clamp((VERTEX.y + cone_half_h) / max(cone_half_h * 2.0, 0.01), 0.0, 1.0);
}

void fragment() {
	float along = v_along;
	float edge = pow(abs(dot(normalize(NORMAL), normalize(VIEW))), 1.6);
	float env = sin(clamp(along, 0.0, 1.0) * 3.14159265) * edge * haze_strength;

	float w1 = sin(SCREEN_UV.y * 120.0 + TIME * 24.0 + SCREEN_UV.x * 45.0);
	float w2 = cos(SCREEN_UV.x * 95.0 - TIME * 19.0 + SCREEN_UV.y * 60.0);
	vec2 offset = vec2(w1 + w2 * 0.5, w2 - w1 * 0.4) * 0.0028 * env;

	vec3 bg = texture(screen_tex, clamp(SCREEN_UV + offset, vec2(0.001), vec2(0.999))).rgb;
	ALBEDO = bg;
	ALPHA = clamp(env * 0.90, 0.0, 0.92);
}
