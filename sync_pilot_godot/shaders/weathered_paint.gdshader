shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Weathered, slightly scuffed painted runway markings (no stark plastic #FFFFFF!).

uniform bool use_tex = false;
uniform sampler2D base_tex : source_color, filter_linear_mipmap;
uniform vec3 paint_color : source_color = vec3(0.76, 0.75, 0.71);
uniform vec3 grime_color : source_color = vec3(0.20, 0.20, 0.20);
uniform float wear_amount : hint_range(0.0, 0.65) = 0.28;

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

void vertex() {
	v_world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 wp = v_world_pos.xz;
	vec3 src = paint_color;
	if (use_tex) {
		vec4 tex = texture(base_tex, UV);
		if (tex.a < 0.25) {
			discard;
		}
		src = tex.rgb * 0.80;
	}
	float scuff = vnoise(wp * 0.45) * 0.6 + vnoise(wp * 2.8) * 0.4;
	float chip = smoothstep(0.68, 0.90, vnoise(wp * 6.0));
	float mask = clamp((scuff * 0.65 + chip * 0.35) * wear_amount, 0.0, 0.65);
	ALBEDO = mix(src, grime_color, mask);
	ALPHA = 1.0;
	ROUGHNESS = clamp(0.74 + scuff * 0.20, 0.62, 0.96);
	SPECULAR = 0.22;
}
