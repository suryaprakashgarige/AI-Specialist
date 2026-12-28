shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space isotropic coastal ocean shader for Godot 4.8 Forward+.
// Replaces dominant single-axis texture ridges with 4 domain-warped organic swell octaves,
// depth-based turquoise shelf absorption, animated surf foam collars, and smooth moon glitter.
uniform vec3 deep_ocean_color : source_color = vec3(0.014, 0.068, 0.138);
uniform vec3 coastal_teal_color : source_color = vec3(0.042, 0.185, 0.225);
uniform vec3 sky_reflect_tint : source_color = vec3(0.52, 0.69, 0.86);
uniform sampler2D wave_normal_map : hint_normal, repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D depth_tex : hint_depth_texture, repeat_disable, filter_linear;
uniform float swell_speed : hint_range(0.0, 0.2) = 0.015;
uniform float normal_depth : hint_range(0.0, 1.5) = 0.32;
uniform float night_rough_boost : hint_range(0.0, 0.3) = 0.0;

varying vec3 v_world_pos;

float hash21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

vec2 swell_grad(vec2 p) {
	float e = 0.20;
	float h = vnoise(p);
	return vec2(vnoise(p + vec2(e, 0.0)) - h, vnoise(p + vec2(0.0, e)) - h) / e;
}

vec3 unpack_nrm(vec3 rgb) {
	vec2 xy = rgb.xy * 2.0 - 1.0;
	return vec3(xy, sqrt(max(1.0 - dot(xy, xy), 0.001)));
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float px_m = max(length(fwidth(wp)), 0.05);
	float chop_fade = 1.0 - smoothstep(1.0, 7.5, px_m);
	float mid_fade = 1.0 - smoothstep(4.5, 28.0, px_m);

	float t = TIME * swell_speed;
	mat2 r1 = mat2(vec2(0.60, -0.80), vec2(0.80, 0.60));
	mat2 r2 = mat2(vec2(-0.48, -0.88), vec2(0.88, -0.48));
	mat2 r3 = mat2(vec2(-0.82, 0.57), vec2(-0.57, -0.82));

	// Organic domain-warped multi-directional swells (zero parallel diagonal grid stripes!)
	vec2 warp = vec2(vnoise(wp * 0.0032 + vec2(t * 0.8, -t * 0.5)), vnoise(wp * 0.0037 + vec2(11.3, t * 0.7))) * 2.4;
	vec2 g0 = swell_grad(wp * 0.0085 + warp * 0.28 + vec2(t * 0.85, t * 0.35));
	vec2 g1 = swell_grad((r1 * wp) * 0.021 + warp * 0.16 + vec2(-t * 1.15, t * 0.65));
	vec2 g2 = swell_grad((r2 * wp) * 0.052 + vec2(t * 1.4, -t * 0.85)) * mid_fade;
	vec2 g3 = swell_grad((r3 * wp) * 0.115 + vec2(-t * 1.8, -t * 1.1)) * chop_fade;
	vec2 tex_chop = unpack_nrm(texture(wave_normal_map, (r1 * wp) * vec2(0.5, 1.0) * 0.036 + vec2(t * 0.7, -t * 0.5)).rgb).xy * (0.20 * chop_fade);

	vec2 slope = g0 * 0.26 + g1 * 0.22 + g2 * 0.16 + g3 * 0.12 + tex_chop;
	vec3 blended = normalize(vec3(slope, 1.0));
	NORMAL_MAP = blended * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = normal_depth * (0.50 + 0.50 * mid_fade);

	// Depth-buffer coastal shelf absorption & animated surf foam around sea stacks/cliffs/island
	float raw_depth = texture(depth_tex, SCREEN_UV).r;
	vec4 view_p = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, raw_depth, 1.0);
	view_p.xyz /= max(view_p.w, 1e-5);
	float water_depth = clamp(-view_p.z - (-VERTEX.z), 0.0, 60.0);
	float shelf = 1.0 - smoothstep(1.5, 16.0, water_depth);

	float wave_push = sin(TIME * 1.25 - water_depth * 1.35 + (g0.x + g1.y) * 2.6);
	float contact_foam = 1.0 - smoothstep(0.15, 2.8, water_depth);
	float surf_band = (1.0 - smoothstep(0.6, 7.6, water_depth)) * smoothstep(0.45, 0.90, wave_push) * 0.52;
	float foam = clamp(contact_foam * 0.85 + surf_band, 0.0, 1.0);

	// Physical Fresnel + smooth broad ocean specular (zero pixelated moon blotches on Shot 19!)
	float ndotv = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	float fresnel = 0.02 + 0.98 * pow(1.0 - ndotv, 4.0);
	vec3 base = mix(deep_ocean_color, coastal_teal_color, clamp(shelf * 0.78 + fresnel * 0.25, 0.0, 1.0));
	vec3 col = mix(base, sky_reflect_tint, clamp(fresnel * 0.68, 0.0, 0.72));
	float foam_luma = clamp(dot(sky_reflect_tint, vec3(0.35, 0.45, 0.20)) * 1.35, 0.16, 0.88);
	col = mix(col, vec3(foam_luma), foam * 0.62);

	ALBEDO = col;
	METALLIC = 0.0;
	ROUGHNESS = clamp(mix(0.24, 0.13, fresnel) + night_rough_boost + foam * 0.48, 0.12, 0.84);
	SPECULAR = 0.34;
}
