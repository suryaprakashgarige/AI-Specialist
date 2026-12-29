shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx;

// World-space corrugated steel shipping-container shader (zero UV dependency, fwidth anti-aliased).
// Replaces flat pastel eraser blocks on Aegis Container Port (AC_03).

uniform vec3 base_tint : source_color = vec3(0.42, 0.14, 0.11);
uniform vec3 alt_tint : source_color = vec3(0.26, 0.10, 0.09);

varying vec3 v_wp;
varying vec3 v_wn;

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
	v_wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_wn = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 wn = normalize(cross(dFdx(v_wp), dFdy(v_wp)));
	if (dot(wn, v_wn) < 0.0) wn = -wn;
	vec3 vn = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
	if (dot(vn, NORMAL) < 0.0) vn = -vn;
	NORMAL = vn;

	// Container-level color/weathering randomization at 6 m bay scale
	vec2 cid = floor(v_wp.xz / 6.0);
	float cr = hash21(cid);
	vec3 col = mix(base_tint, alt_tint, cr);
	float is_top = smoothstep(0.55, 0.80, abs(wn.y));

	// Vertical corrugation ribs (~0.32 m pitch) along walls & roof
	float rib_coord = (abs(wn.x) > abs(wn.z)) ? v_wp.z : v_wp.x;
	if (is_top > 0.5) rib_coord = v_wp.x;
	float fw = fwidth(rib_coord / 0.34);
	float aa = smoothstep(0.18, 0.68, fw);
	float rib = sin(rib_coord * (6.28318 / 0.34)) * (1.0 - aa);

	// Steel box framing seams every 2.45 m vertically & 12 m longitudinally
	float frame_x = 1.0 - smoothstep(0.0, 0.12, min(fract(rib_coord / 12.0), 1.0 - fract(rib_coord / 12.0)));
	float frame_y = (1.0 - is_top) * (1.0 - smoothstep(0.0, 0.08, min(fract(v_wp.y / 2.6), 1.0 - fract(v_wp.y / 2.6))));
	float frame = max(frame_x, frame_y) * (1.0 - aa * 0.6);

	// Smooth maritime rust streaks & salt fade (zero blocky pixel noise)
	float grime = vnoise(vec2(rib_coord * 0.35, v_wp.y * 0.25)) * 0.65 + vnoise(vec2(rib_coord * 1.4, v_wp.y * 0.45)) * 0.35;
	vec3 rust = vec3(0.16, 0.07, 0.03);
	col = mix(col, rust, smoothstep(0.60, 0.88, grime) * 0.36);
	col *= mix(0.84, 1.12, rib * 0.5 + 0.5);
	col *= mix(1.0, 0.62, frame * 0.65);

	ALBEDO = col;
	METALLIC = mix(0.42, 0.25, smoothstep(0.68, 0.96, grime));
	ROUGHNESS = clamp(0.48 + grime * 0.28 - rib * 0.06, 0.34, 0.86);
	SPECULAR = 0.55;
	if (is_top < 0.5) {
		float slope_x = cos(rib_coord * (6.28318 / 0.34)) * 0.22 * (1.0 - aa);
		vec3 dp = (abs(wn.x) > abs(wn.z)) ? vec3(0.0, 0.0, slope_x) : vec3(slope_x, 0.0, 0.0);
		NORMAL = normalize(NORMAL + (VIEW_MATRIX * vec4(dp, 0.0)).xyz);
	}
}
