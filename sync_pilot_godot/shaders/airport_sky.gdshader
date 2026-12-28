shader_type sky;

// Step 6 sky upgrade: 3-slice parallax volumetric cumulus cloud layer + crisp gold/blue Rayleigh-Mie.
uniform vec3 sky_top_color : source_color = vec3(0.075, 0.24, 0.62);
uniform vec3 sky_horizon_color : source_color = vec3(0.54, 0.72, 0.92);
uniform vec3 ground_color : source_color = vec3(0.16, 0.19, 0.15);
uniform vec3 sun_color : source_color = vec3(1.0, 0.94, 0.82);
uniform vec3 cloud_lit_color : source_color = vec3(0.98, 0.98, 1.0);
uniform vec3 cloud_shadow_color : source_color = vec3(0.50, 0.60, 0.74);
uniform float cloud_coverage : hint_range(0.0, 1.0) = 0.42;
uniform float horizon_pow : hint_range(0.15, 1.2) = 0.42;
uniform int cloud_slices = 3;
uniform float star_strength : hint_range(0.0, 1.0) = 0.0;
uniform float sky_energy = 1.12;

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

float fbm(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	mat2 rot = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	for (int i = 0; i < 4; i++) {
		v += a * vnoise(p);
		p = rot * p * 2.04 + vec2(13.7, 7.1);
		a *= 0.5;
	}
	return v;
}

float cloud_density_at(vec2 uv, float cov) {
	vec2 warp = vec2(fbm(uv * 0.65 + vec2(2.3, 5.1)), fbm(uv * 0.65 - vec2(4.7, 1.9))) - 0.5;
	vec2 wuv = uv + warp * 0.52;
	float base = fbm(wuv);
	float detail = fbm(wuv * 2.55 + vec2(4.2, -TIME * 0.004));
	return smoothstep(1.0 - cov, 1.0 - cov + 0.21, base * 0.78 + detail * 0.26);
}

void sky() {
	vec3 dir = normalize(EYEDIR);
	float h = dir.y;
	vec3 col;
	if (h >= 0.0) {
		float t = pow(clamp(h, 0.0, 1.0), horizon_pow);
		col = mix(sky_horizon_color, sky_top_color, t);

		vec3 sun_dir = LIGHT0_ENABLED ? normalize(LIGHT0_DIRECTION) : normalize(vec3(0.55, 0.42, 0.72));
		float sun_dot = max(dot(dir, sun_dir), 0.0);
		float horizon_fade = smoothstep(0.03, 0.22, h);
		float proj_y = max(h, 0.08);

		// Crisp warm Mie scatter around sun azimuth (zero mauve wash across zenith)
		float mie = pow(sun_dot, 14.0) * 0.26 + pow(sun_dot, 160.0) * 0.72;
		float h_glow = pow(1.0 - clamp(h, 0.0, 1.0), 4.2) * pow(sun_dot, 2.5) * 0.30;
		float sun_disc = smoothstep(0.99945, 0.99986, sun_dot);

		// 3-slice parallax volumetric cumulus layer (tier-gated via cloud_slices: 3 HIGH / 2 MED / 1 LOW)
		vec2 drift = vec2(TIME * 0.006, TIME * 0.0025);
		float acc_a = 0.0;
		vec3 acc_c = vec3(0.0);
		float heights[3] = float[3](0.86, 1.12, 1.44);
		float weights[3] = float[3](0.54, 0.62, 0.48);
		float cov_off[3] = float[3](-0.02, 0.03, -0.04);
		int slices = clamp(cloud_slices, 1, 3);
		for (int i = 0; i < slices; i++) {
			vec2 uv_s = dir.xz / proj_y * heights[i] + drift * (0.85 + float(i) * 0.15);
			float d = cloud_density_at(uv_s, clamp(cloud_coverage + cov_off[i], 0.08, 0.88)) * horizon_fade;
			// Directional self-shadow sample toward sun gives crisp sunlit crowns & cool undersides
			float d_lit = cloud_density_at(uv_s + sun_dir.xz * 0.18, clamp(cloud_coverage + cov_off[i], 0.08, 0.88));
			float light_t = clamp((0.36 + float(i) * 0.24) + (d - d_lit) * 0.95 + pow(sun_dot, 4.0) * 0.32, 0.0, 1.0);
			vec3 c_layer = mix(cloud_shadow_color, cloud_lit_color * 1.12, light_t);
			float alpha_s = d * weights[i] * (1.0 - acc_a);
			acc_c += c_layer * alpha_s;
			acc_a += alpha_s;
		}
		// High thin wispy cirrus deck above cumulus
		vec2 c_uv = dir.xz / max(h, 0.12) * 0.52 + drift * 0.45 + vec2(9.2, -3.4);
		float cirrus = smoothstep(0.62, 0.90, fbm(c_uv * vec2(1.0, 2.2))) * horizon_fade * 0.20;
		col = mix(col, cloud_lit_color, cirrus * (1.0 - acc_a));

		col += sun_color * (mie + h_glow + sun_disc * 4.4) * (1.0 - acc_a * 0.72);
		if (acc_a > 0.001) {
			vec3 cloud_col = acc_c / acc_a;
			// Forward-scattered silver lining right around sun disc
			cloud_col += sun_color * pow(sun_dot, 8.0) * (1.0 - acc_a * 0.45) * 0.42;
			col = mix(col, cloud_col, clamp(acc_a * 0.95, 0.0, 0.95));
		}

		// Crisp stars at night
		if (star_strength > 0.01) {
			vec2 suv = floor(dir.xz / proj_y * 140.0);
			float st = smoothstep(0.994, 0.9995, hash21(suv));
			col += vec3(0.82, 0.88, 1.0) * st * star_strength * horizon_fade * (1.0 - acc_a);
		}
	} else {
		float g = pow(clamp(-h, 0.0, 1.0), 0.4);
		col = mix(sky_horizon_color * 0.72, ground_color * 1.45, g);
	}
	COLOR = col * sky_energy;
}
