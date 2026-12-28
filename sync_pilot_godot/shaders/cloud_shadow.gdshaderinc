// Shared lightweight world-space cloud shadow helper (Godot 4.8 Forward+).
// Deterministic multi-octave drifting cumulus shadow patches aligned with sky look.

float _cs_hash21(vec2 p) {
	vec3 p3 = fract(vec3(p.xyx) * 0.1031);
	p3 += dot(p3, p3.yzx + 33.33);
	return fract((p3.x + p3.y) * p3.z);
}

float _cs_vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(
		mix(_cs_hash21(i), _cs_hash21(i + vec2(1.0, 0.0)), f.x),
		mix(_cs_hash21(i + vec2(0.0, 1.0)), _cs_hash21(i + vec2(1.0, 1.0)), f.x),
		f.y
	);
}

float cloud_shadow_factor(vec2 world_xz, vec2 sun_xz, float height_m, float strength, float cloud_cov) {
	if (strength <= 0.001) {
		return 1.0;
	}
	// Project along sun direction from a ~1400 m cloud deck with gentle drift
	vec2 p = world_xz - sun_xz * (1400.0 - height_m) * 0.45;
	vec2 uv = p * 0.00058 + vec2(TIME * 0.004, TIME * 0.0015);
	float n = _cs_vnoise(uv) * 0.62 + _cs_vnoise(uv * 2.13 + vec2(4.7, -2.9)) * 0.28 + _cs_vnoise(uv * 4.3 + vec2(-7.1, 3.4)) * 0.10;
	float edge = clamp(1.0 - cloud_cov, 0.18, 0.85);
	float occ = smoothstep(edge - 0.12, edge + 0.18, n);
	return 1.0 - occ * strength;
}
