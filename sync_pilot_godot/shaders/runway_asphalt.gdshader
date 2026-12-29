shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// CC0 scanned PBR weathered asphalt shader (Poly Haven aerial_asphalt_01)
// blended with rotated multi-scale anti-tiling + longitudinal tire rubber wear.

uniform sampler2D asphalt_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_rgh : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 base_color : source_color = vec3(0.16, 0.168, 0.182);
uniform vec3 tire_dark : source_color = vec3(0.055, 0.058, 0.066);
uniform float grain_scale = 0.14;
uniform float wear_strength : hint_range(0.0, 1.0) = 0.62;
uniform bool is_runway = false;
uniform bool world_seams = true;
uniform float rwy_z = 240.0;
uniform float rwy_half_len = 1500.0;

varying vec3 v_world_pos;

float hash21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
	return mix(
		mix(hash21(i), hash21(i + vec2(1.0, 0.0)), f.x),
		mix(hash21(i + vec2(0.0, 1.0)), hash21(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec3 unpack_nrm(vec3 rgb) {
	vec2 xy = rgb.xy * 2.0 - 1.0;
	return vec3(xy, sqrt(max(1.0 - dot(xy, xy), 0.001)));
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	float px_m = max(length(fwidth(wp)), 0.001);
	float fine_fade = 1.0 - smoothstep(0.10, 1.05, px_m);
	float mid_fade = 1.0 - smoothstep(0.35, 3.2, px_m);

	mat2 rot = mat2(vec2(0.76, -0.65), vec2(0.65, 0.76));
	vec2 uv1 = wp * grain_scale;
	vec2 uv2 = (rot * wp) * (grain_scale * 0.37) + vec2(0.41, 0.27);
	vec2 uv3 = wp * (grain_scale * 0.085) + vec2(0.17, 0.63);

	vec3 alb1 = texture(asphalt_alb, uv1).rgb;
	vec3 alb2 = texture(asphalt_alb, uv2).rgb;
	vec3 alb3 = texture(asphalt_alb, uv3).rgb;
	vec3 scan_alb = mix(mix(alb3, alb2, 0.55), alb1, 0.45);

	// Macro bitumen aging patches + oil/tar variation (kills uniform plastic grey!)
	float macro = vnoise(wp * 0.028) * 0.55 + vnoise(wp * 0.095) * 0.30 + vnoise(wp * 0.32) * 0.15;
	float patch_tar = smoothstep(0.56, 0.80, vnoise(wp * 0.062 + vec2(4.2, -7.1)));
	vec3 col = scan_alb * (base_color / vec3(0.31)) * (0.76 + macro * 0.50);
	col *= mix(1.0, 0.74, patch_tar * 0.45);

	// Subtle asphalt paving lane seams (~4.5 m) & transverse expansion joints (~36 m)
	float seam = 0.0;
	if (world_seams) {
		float seam_l = smoothstep(0.08, 0.0, abs(fract((wp.y - rwy_z) / 4.5 + 0.5) - 0.5)) * mid_fade;
		float seam_t = smoothstep(0.03, 0.0, abs(fract(wp.x / 36.0 + 0.5) - 0.5)) * mid_fade;
		seam = clamp(seam_l * 0.22 + seam_t * 0.28, 0.0, 0.38);
		col *= 1.0 - seam * 0.48;
	}

	// Concentrated touchdown-zone rubber tyre deposits (paired main gear tracks around centerline!)
	float rubber = 0.0;
	if (is_runway) {
		float dz = abs(wp.y - rwy_z);
		float d_end = rwy_half_len - abs(wp.x);
		float tdz_env = smoothstep(90.0, 290.0, d_end) * (1.0 - smoothstep(420.0, 1080.0, d_end));
		float roll_env = smoothstep(50.0, 240.0, d_end) * 0.28;
		float track_lat = exp(-pow((dz - 3.6) / 3.4, 2.0)) + exp(-pow((dz - 1.1) / 1.8, 2.0)) * 0.55;
		float wide_lat = exp(-pow(dz / 9.2, 2.0)) * 0.52;
		float streaks = vnoise(vec2(wp.x * 0.0085, wp.y * 0.72)) * 0.62 + vnoise(vec2(wp.x * 0.024, wp.y * 1.95)) * 0.38;
		float skids = smoothstep(0.28, 0.80, streaks);
		rubber = clamp((tdz_env * 0.92 + roll_env) * (track_lat * 0.88 + wide_lat * 0.45) * skids * wear_strength * 1.35, 0.0, 0.90);
		// Fine black rubber micro-streaks visible from 50 ft on final
		float fine_skid = smoothstep(0.55, 0.88, vnoise(vec2(wp.x * 0.045, wp.y * 2.8))) * smoothstep(140.0, 420.0, d_end) * exp(-pow(dz / 7.5, 2.0));
		rubber = clamp(rubber + fine_skid * 0.24 * wear_strength, 0.0, 0.92);
	} else {
		float streaks = vnoise(vec2(wp.x * 0.014, wp.y * 0.35));
		rubber = smoothstep(0.45, 0.85, streaks) * wear_strength * 0.35;
	}
	col = mix(col, tire_dark, rubber * 0.78);

	// Crisp aggregate micro-normal (kept alive past 50 ft final approach!)
	vec3 n1 = unpack_nrm(texture(asphalt_nrm, uv1).rgb);
	vec3 n2 = unpack_nrm(texture(asphalt_nrm, uv2).rgb);
	vec3 bn = normalize(mix(vec3(0.0, 0.0, 1.0), normalize(n1 * 0.62 + n2 * 0.38), fine_fade * 0.92));

	float r1 = texture(asphalt_rgh, uv1).r;
	float r2 = texture(asphalt_rgh, uv2).r;
	float base_rgh = clamp(mix(r2, r1, 0.55) * 0.94 + (macro - 0.5) * 0.24 + seam * 0.14, 0.58, 0.96);
	// Rubber deposits are noticeably smoother/glossier than rough weathered aggregate -> catches low sun!
	float rgh = mix(base_rgh, 0.38, rubber * 0.78);

	ALBEDO = col;
	NORMAL_MAP = bn * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = 0.95 * fine_fade + 0.22 * mid_fade;
	ROUGHNESS = rgh;
	SPECULAR = mix(0.32, 0.62, rubber);
	METALLIC = 0.0;
}
