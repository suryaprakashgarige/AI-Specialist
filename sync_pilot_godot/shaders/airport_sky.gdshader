shader_type sky;

// Step 6 sky upgrade: 3-slice parallax volumetric cumulus cloud layer + crisp gold/blue Rayleigh-Mie.
uniform vec3 sky_top_color : source_color = vec3(0.075, 0.24, 0.62);
uniform vec3 sky_mid_color : source_color = vec3(0.28, 0.50, 0.80);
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

float fbm3(vec2 p) {
	float v = 0.0;
	float a = 0.5;
	mat2 rot = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8));
	for (int i = 0; i < 3; i++) {
		v += a * vnoise(p);
		p = rot * p * 2.04 + vec2(13.7, 7.1);
		a *= 0.5;
	}
	return v;
}

float cloud_density_fast(vec2 uv, float cov, out vec2 out_wuv) {
	vec2 warp = vec2(vnoise(uv * 0.85 + vec2(2.3, 5.1)), vnoise(uv * 0.85 - vec2(4.7, 1.9))) - 0.5;
	out_wuv = uv + warp * 0.48;
	float base = fbm(out_wuv);
	float detail = 0.66 * vnoise(out_wuv * 2.55 + vec2(4.2, -TIME * 0.004)) + 0.34 * vnoise(out_wuv * 5.2 + vec2(11.3, 3.7));
	return smoothstep(1.0 - cov, 1.0 - cov + 0.21, base * 0.78 + detail * 0.26);
}

void cloud_slice(vec2 dir_xz, float proj_y, vec2 drift, float h_scale, float weight, float cov_bias, float slice_base, float horizon_fade, vec2 sun_xz, float sun_boost, inout vec3 acc_c, inout float acc_a) {
	vec2 uv_s = dir_xz / proj_y * h_scale + drift;
	float cov = clamp(cloud_coverage + cov_bias, 0.08, 0.88);
	vec2 wuv;
	float d = cloud_density_fast(uv_s, cov, wuv) * horizon_fade;
	// Lightweight 3-octave directional self-shadow sample reusing wuv (3x faster than double warp)
	float d_lit = smoothstep(1.0 - cov, 1.0 - cov + 0.21, fbm3(wuv + sun_xz * 0.18) * 1.02);
	float light_t = clamp(slice_base + (d - d_lit) * 0.95 + sun_boost, 0.0, 1.0);
	vec3 c_layer = mix(cloud_shadow_color, cloud_lit_color * 1.12, light_t);
	float alpha_s = d * weight * (1.0 - acc_a);
	acc_c += c_layer * alpha_s;
	acc_a += alpha_s;
}

void sky() {
	vec3 dir = normalize(EYEDIR);
	float h = dir.y;
	vec3 col;
	if (h >= 0.0) {
		float t = pow(clamp(h, 0.0, 1.0), horizon_pow);
		vec3 low_to_mid = mix(sky_horizon_color, sky_mid_color, smoothstep(0.0, 0.56, t));
		col = mix(low_to_mid, sky_top_color, smoothstep(0.32, 0.96, t));

		vec3 sun_dir = LIGHT0_ENABLED ? normalize(LIGHT0_DIRECTION) : normalize(vec3(0.55, 0.42, 0.72));
		float sun_dot = max(dot(dir, sun_dir), 0.0);
		float horizon_fade = smoothstep(0.095, 0.22, h);
		float proj_y = max(h, 0.095);

		// Soft atmospheric Mie scatter around sun azimuth
		float mie = pow(sun_dot, 10.0) * 0.24 + pow(sun_dot, 120.0) * 0.62;
		float h_glow = pow(1.0 - clamp(h, 0.0, 1.0), 3.2) * pow(sun_dot, 1.8) * 0.34;
		float sun_disc = smoothstep(0.99945, 0.99986, sun_dot);

		// 3-slice parallax volumetric cumulus layer (uniform branch per tier: 3 HIGH / 2 MED / 1 LOW)
		vec2 drift = vec2(TIME * 0.006, TIME * 0.0025);
		float sun_boost = pow(sun_dot, 4.0) * 0.32;
		float acc_a = 0.0;
		vec3 acc_c = vec3(0.0);
		if (horizon_fade > 0.002) {
			cloud_slice(dir.xz, proj_y, drift * 0.85, 0.86, 0.54, -0.02, 0.36, horizon_fade, sun_dir.xz, sun_boost, acc_c, acc_a);
			if (cloud_slices >= 2) {
				cloud_slice(dir.xz, proj_y, drift * 1.00, 1.12, 0.62, 0.03, 0.60, horizon_fade, sun_dir.xz, sun_boost, acc_c, acc_a);
			}
			if (cloud_slices >= 3) {
				cloud_slice(dir.xz, proj_y, drift * 1.15, 1.44, 0.48, -0.04, 0.84, horizon_fade, sun_dir.xz, sun_boost, acc_c, acc_a);
			}
		}
		// High thin wispy cirrus deck extending closer to alpine peaks
		vec2 c_uv = dir.xz / max(h, 0.11) * 0.48 + drift * 0.45 + vec2(9.2, -3.4);
		float cirrus = smoothstep(0.56, 0.88, fbm3(c_uv * vec2(1.0, 2.4))) * smoothstep(0.11, 0.24, h) * 0.28;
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
		// Smooth sea-horizon continuation (kills hard 28% brown step right at h == 0!)
		float g = smoothstep(0.0, 0.42, -h);
		col = mix(sky_horizon_color, ground_color * 1.15, g);
	}
	COLOR = col * sky_energy;
}
