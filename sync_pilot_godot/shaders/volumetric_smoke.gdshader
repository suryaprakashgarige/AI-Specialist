shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_disabled, diffuse_burley;

// Camera-facing billboard volumetric tire smoke puff with radial + 2D fBM cloud erosion & soft depth fade.
uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_linear;
uniform sampler2D cloud_tex : repeat_enable, filter_linear_mipmap, hint_default_white;
uniform float has_cloud_tex : hint_range(0.0, 1.0) = 0.0;
uniform vec3 smoke_color : source_color = vec3(0.95, 0.96, 0.98);
uniform float base_alpha : hint_range(0.0, 1.0) = 0.52;
uniform vec3 under_glow_color : source_color = vec3(1.0, 0.34, 0.06);
uniform float under_glow_strength : hint_range(0.0, 6.0) = 0.0;
uniform float rise_speed : hint_range(0.0, 2.0) = 0.25;
uniform float soft_fade_m : hint_range(0.2, 400.0) = 0.55;

varying vec4 v_part_col;
varying float v_seed;

float hash21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

// Smooth hardware-filtered dual-tap cloud density (avoids procedural floor/fract grid seams on Vulkan)
float sample_cloud(vec2 centered, float t) {
	if (has_cloud_tex > 0.5) {
		mat2 rot = mat2(vec2(0.80, -0.60), vec2(0.60, 0.80));
		vec2 uv1 = centered * 0.34 + vec2(v_seed * 0.071 + t * 0.035, v_seed * 0.043 + t * rise_speed * 0.16);
		vec2 uv2 = (rot * centered) * 0.62 + vec2(-v_seed * 0.037 - t * 0.022, v_seed * 0.061 + t * rise_speed * 0.27);
		float n1 = texture(cloud_tex, uv1).r;
		float n2 = texture(cloud_tex, uv2).r;
		return clamp(n1 * 0.62 + n2 * 0.44, 0.0, 1.0);
	}
	float s1 = sin(centered.x * 3.1 + v_seed + t * 0.25) * cos(centered.y * 2.7 - v_seed * 0.6 + t * rise_speed);
	float s2 = sin((centered.x * 0.7 - centered.y * 0.7) * 5.3 - t * 0.32) * cos((centered.x * 0.7 + centered.y * 0.7) * 4.9 + t * rise_speed * 1.3);
	return clamp(0.52 + s1 * 0.26 + s2 * 0.18, 0.0, 1.0);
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
	float radial = pow(clamp(1.0 - r * r, 0.0, 1.0), 1.85);

	float cloud = sample_cloud(centered, TIME);
	float wisp = smoothstep(0.16, 0.78, cloud * 0.78 + radial * 0.50);

	// Soft vertical shading across puff so upper rim catches daylight sun and base stays grounded
	float sun_lit = clamp(0.76 + (0.5 - UV.y) * 0.34 + cloud * 0.18, 0.65, 1.15);

	float raw_depth = texture(depth_tex, SCREEN_UV).r;
	vec4 vp = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, raw_depth, 1.0);
	vp.xyz /= max(vp.w, 1e-5);
	float d_diff = max(0.0, -vp.z - (-VERTEX.z));
	float contact_fade = smoothstep(0.0, soft_fade_m, d_diff);

	// Soft spherical-faded magma underglow premultiplied by wisp + radial (zero square/grid clipping!)
	float glow_mask = smoothstep(0.26, 0.90, UV.y) * smoothstep(0.18, 0.78, cloud) * radial * wisp * contact_fade * under_glow_strength;
	ALBEDO = smoke_color * sun_lit;
	EMISSION = under_glow_color * glow_mask * smoothstep(0.0, 0.32, radial);
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
	ALPHA = clamp(radial * wisp * contact_fade * base_alpha * max(v_part_col.a, 0.0), 0.0, 0.72);
}
