shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_burley;

// Camera-facing billboard volumetric tire smoke puff with radial + 2D fBM cloud erosion & soft depth fade.
uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_linear;
uniform vec3 smoke_color : source_color = vec3(0.95, 0.96, 0.98);
uniform float base_alpha : hint_range(0.0, 1.0) = 0.52;

varying vec4 v_part_col;
varying float v_seed;

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float noise2(vec2 p) {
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
	float v = 0.0;
	float a = 0.52;
	mat2 rot = mat2(vec2(0.80, -0.60), vec2(0.60, 0.80));
	for (int i = 0; i < 4; i++) {
		v += a * noise2(p);
		p = rot * p * 2.08 + vec2(7.3, -4.1);
		a *= 0.48;
	}
	return v;
}

void vertex() {
	v_part_col = COLOR;
	// Stable per-particle seed from world origin before billboarding
	vec3 w_org = (MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz;
	v_seed = hash21(w_org.xz * 0.73 + w_org.y) * 19.7;
	// Cylindrical/spherical camera billboard preserving instance scale from MODEL_MATRIX
	float sx = length(MODEL_MATRIX[0].xyz);
	float sy = length(MODEL_MATRIX[1].xyz);
	float sz = length(MODEL_MATRIX[2].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(
		vec4(INV_VIEW_MATRIX[0].xyz * sx, 0.0),
		vec4(INV_VIEW_MATRIX[1].xyz * sy, 0.0),
		vec4(INV_VIEW_MATRIX[2].xyz * sz, 0.0),
		MODEL_MATRIX[3]
	);
	MODELVIEW_NORMAL_MATRIX = mat3(MODELVIEW_MATRIX);
}

void fragment() {
	vec2 centered = UV * 2.0 - 1.0;
	float r = length(centered);
	if (r > 1.0) {
		discard;
	}
	float radial = pow(clamp(1.0 - r * r, 0.0, 1.0), 1.65);

	vec2 np = centered * 2.1 + vec2(v_seed, v_seed * 0.61) + vec2(TIME * 0.25, -TIME * 0.18);
	float cloud = fbm2(np);
	float wisp = smoothstep(0.18, 0.76, cloud * 0.78 + radial * 0.52);

	// Soft vertical shading across puff so upper rim catches daylight sun and base stays grounded
	float sun_lit = clamp(0.76 + (0.5 - UV.y) * 0.34 + cloud * 0.18, 0.65, 1.15);

	float raw_depth = texture(depth_tex, SCREEN_UV).r;
	vec4 vp = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, raw_depth, 1.0);
	vp.xyz /= max(vp.w, 1e-5);
	float d_diff = max(0.0, -vp.z - (-VERTEX.z));
	float contact_fade = smoothstep(0.0, 0.55, d_diff);

	ALBEDO = smoke_color * sun_lit;
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	ALPHA = clamp(radial * wisp * contact_fade * base_alpha * max(v_part_col.a, 0.0), 0.0, 0.72);
}
