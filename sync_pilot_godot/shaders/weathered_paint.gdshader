shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// Weathered, slightly scuffed painted runway markings (no stark plastic #FFFFFF!).

uniform bool use_tex = false;
uniform sampler2D base_tex : source_color, filter_linear_mipmap;
uniform vec3 paint_color : source_color = vec3(0.76, 0.75, 0.71);
uniform vec3 grime_color : source_color = vec3(0.20, 0.20, 0.20);
uniform float wear_amount : hint_range(0.0, 0.75) = 0.38;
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

void fragment() {
	vec2 wp = v_world_pos.xz;
	vec3 src = paint_color;
	if (use_tex) {
		vec4 tex = texture(base_tex, UV);
		if (tex.a < 0.25) {
			discard;
		}
		src = tex.rgb * 0.78;
	}
	float scuff = vnoise(wp * 0.38) * 0.55 + vnoise(wp * 2.4) * 0.45;
	float chip = smoothstep(0.56, 0.86, vnoise(wp * 5.2));
	// Tyre rubber scuffs cutting right across centerline & TDZ markings
	float dz = abs(wp.y - rwy_z);
	float d_end = rwy_half_len - abs(wp.x);
	float tdz_rub = smoothstep(90.0, 290.0, d_end) * (1.0 - smoothstep(420.0, 1080.0, d_end)) * exp(-pow(dz / 9.5, 2.0));
	float skid = smoothstep(0.32, 0.82, vnoise(vec2(wp.x * 0.015, wp.y * 1.4)));
	float mask = clamp((scuff * 0.52 + chip * 0.48) * wear_amount + tdz_rub * skid * 0.58, 0.0, 0.78);
	ALBEDO = mix(src, grime_color, mask);
	ALPHA = 1.0;
	ROUGHNESS = clamp(0.70 + scuff * 0.24 - tdz_rub * skid * 0.26, 0.42, 0.96);
	SPECULAR = mix(0.22, 0.45, tdz_rub * skid);
}
