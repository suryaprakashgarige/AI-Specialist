shader_type sky;

uniform vec3 sky_top_color : source_color = vec3(0.09, 0.28, 0.66);
uniform vec3 sky_horizon_color : source_color = vec3(0.56, 0.72, 0.89);
uniform vec3 ground_color : source_color = vec3(0.14, 0.16, 0.13);
uniform vec3 sun_color : source_color = vec3(1.0, 0.91, 0.74);
uniform vec3 cloud_lit_color : source_color = vec3(0.96, 0.97, 1.0);
uniform vec3 cloud_shadow_color : source_color = vec3(0.52, 0.60, 0.72);
uniform float cloud_coverage : hint_range(0.0, 1.0) = 0.48;
uniform float star_strength : hint_range(0.0, 1.0) = 0.0;
uniform float sky_energy = 0.82;

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	mat2 rot = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	for (int i = 0; i < 4; i++) {
		v += a * vnoise(p);
		p = rot * p * 2.05 + vec2(13.7, 7.1);
		a *= 0.5;
	}
	return v;
}

void sky() {
	vec3 dir = normalize(EYEDIR);
	float h = dir.y;
	vec3 col;
	if (h >= 0.0) {
		float t = pow(clamp(h, 0.0, 1.0), 0.46);
		col = mix(sky_horizon_color, sky_top_color, t);

		// Soft drifting multi-layer clouds projected onto high dome (zero seam/hole!)
		float proj_y = max(h, 0.06);
		vec2 uv = dir.xz / proj_y * 0.72 + vec2(TIME * 0.008, TIME * 0.003);
		float n_main = fbm(uv);
		float n_wisp = fbm(uv * 2.35 + vec2(4.2, -TIME * 0.004));
		float density = smoothstep(1.0 - cloud_coverage, 1.0 - cloud_coverage + 0.34, n_main * 0.78 + n_wisp * 0.28);
		float horizon_fade = smoothstep(0.02, 0.24, h);
		density *= horizon_fade;

		// Lit cloud tops vs cool undersides facing sun
		vec3 sun_dir = LIGHT0_ENABLED ? normalize(LIGHT0_DIRECTION) : normalize(vec3(0.55, 0.42, 0.72));
		float sun_dot = max(dot(dir, sun_dir), 0.0);
		float shade = smoothstep(0.28, 0.78, n_main - fbm(uv + sun_dir.xz * 0.16) * 0.35 + 0.32);
		vec3 ccol = mix(cloud_shadow_color, cloud_lit_color, clamp(shade + pow(sun_dot, 5.0) * 0.45, 0.0, 1.0));
		col = mix(col, ccol, density * 0.86);

		// Sun disc & Mie glow
		float sun_disc = smoothstep(0.9994, 0.99985, sun_dot);
		float mie = pow(sun_dot, 18.0) * 0.32 + pow(sun_dot, 180.0) * 0.75;
		col += sun_color * (mie + sun_disc * 4.5) * (1.0 - density * 0.65);

		// Subtle stars at night
		if (star_strength > 0.01) {
			vec2 suv = floor(dir.xz / proj_y * 140.0);
			float st = smoothstep(0.994, 0.9995, hash21(suv));
			col += vec3(0.82, 0.88, 1.0) * st * star_strength * horizon_fade;
		}
	} else {
		float g = pow(clamp(-h, 0.0, 1.0), 0.4);
		// Warm ground bounce prevents crushed black shadows on undercarriage/gear bays (#08)
		col = mix(sky_horizon_color * 0.72, ground_color * 1.45, g);
	}
	COLOR = col * sky_energy;
}
