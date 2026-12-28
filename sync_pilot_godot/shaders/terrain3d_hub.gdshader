// Terrain3D v1.1.0 override shader for Intl_Hub_v1 8x4 km real-data tile.
// Blends real USGS orthoimagery (macro) into anti-tiled CC0 PBR grass/soil detail (near camera)
// and clean mowed CC0 turf inside the airport perimeter. Zero noise-only ground.
shader_type spatial;
render_mode blend_mix, depth_draw_opaque, cull_back, diffuse_burley, specular_schlick_ggx, skip_vertex_transform;

#define MAX_REGIONS 1024
#define DIV_255 0.003921568627450
#define DECODE_HOLE(control) bool(control >> 2u & 0x1u)

// Terrain3D private clipmap uniforms (exact v1.1.0 names from lightweight.gdshader)
group_uniforms private;
uniform vec3 _target_pos = vec3(0.0);
uniform float _mesh_size = 48.0;
uniform uint _background_mode = 0u; // NONE = 0
uniform uint _mouse_layer = 0x80000000u;
uniform float _vertex_spacing = 4.0;
uniform float _vertex_density = 0.25;
uniform float _subdiv = 1.0;
uniform float _region_size = 256.0;
uniform float _region_texel_size = 0.00390625;
uniform int _region_map_size = 32;
uniform int _region_map[1024];
uniform vec2 _region_locations[MAX_REGIONS];
uniform highp sampler2DArray _height_maps : repeat_disable;
uniform highp sampler2DArray _control_maps : repeat_disable;
group_uniforms;

// Public real-data & CC0 PBR uniforms
uniform sampler2D ortho_map : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D grass_lush_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_lush_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_lush_rgh : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_dry_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_dry_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D soil_alb : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D soil_nrm : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;

uniform vec2 tile_min_xz = vec2(-4096.0, -2048.0);
uniform vec2 tile_size_xz = vec2(8192.0, 5120.0);
uniform float ground_level = -0.05;
uniform float region_blend : hint_range(0.001, 1.0, 0.001) = 0.15;

varying vec3 v_vertex;
varying vec3 v_normal;
varying vec3 v_camera_pos;
varying float v_discard_vert;

ivec3 get_index_coord(const vec2 uv) {
	vec2 r_uv = round(uv);
	ivec2 pos = ivec2(floor(r_uv * _region_texel_size)) + (_region_map_size / 2);
	int bounds = int(uint(pos.x | pos.y) < uint(_region_map_size));
	int map_val = _region_map[pos.y * _region_map_size + pos.x];
	int raw_index = map_val - 1;
	int is_region = bounds * int(raw_index >= 0) * int(raw_index < MAX_REGIONS);
	int is_dummy = bounds * int(map_val < 0);
	int layer_index = is_region * raw_index
		+ is_dummy * (map_val - 1)
		- (1 - is_region - is_dummy);
	return ivec3(ivec2(mod(r_uv, _region_size)), layer_index);
}

bool is_none_bg(const vec2 uv) {
	ivec4 regions = ivec4(
		get_index_coord(uv - vec2(0.5, 0.0)).z,
		get_index_coord(uv - vec2(0.0, 0.5)).z,
		get_index_coord(uv + vec2(1.0, 0.0)).z,
		get_index_coord(uv + vec2(0.0, 1.0)).z);
	return any(equal(regions, ivec4(-1)));
}

float interpolated_height(vec2 pos) {
	const vec2 offsets = vec2(0, 1);
	vec2 index_id = floor(pos);
	ivec3 i0 = get_index_coord(index_id + offsets.xy);
	ivec3 i1 = get_index_coord(index_id + offsets.yy);
	ivec3 i2 = get_index_coord(index_id + offsets.yx);
	ivec3 i3 = get_index_coord(index_id + offsets.xx);
	float h0 = i0.z >= 0 ? texelFetch(_height_maps, i0, 0).r : ground_level;
	float h1 = i1.z >= 0 ? texelFetch(_height_maps, i1, 0).r : ground_level;
	float h2 = i2.z >= 0 ? texelFetch(_height_maps, i2, 0).r : ground_level;
	float h3 = i3.z >= 0 ? texelFetch(_height_maps, i3, 0).r : ground_level;
	vec2 f = fract(pos);
	vec2 i = 1.0 - f;
	return h0 * (i.x * f.y) + h1 * (f.x * f.y) + h2 * (f.x * i.y) + h3 * (i.x * i.y);
}

void vertex() {
	v_camera_pos = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
	v_vertex = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	v_discard_vert = 0.0;

	float scale = MODEL_MATRIX[0][0];
	float inv_scale = 1.0 / scale;
	float max_xz = max(abs(v_vertex.x - _target_pos.x), abs(v_vertex.z - _target_pos.z));
	float vertex_lerp = smoothstep(0.0, 1.0, (max_xz * inv_scale - _mesh_size - 4.0) / (_mesh_size - 4.0));
	vec2 vertex_fract = fract(VERTEX.xz * 0.5) * 2.0;
	vec2 shift = (scale < _vertex_spacing / _subdiv + 1e-6) ?
		mix(vertex_fract, vec2(vertex_fract.x, -vertex_fract.y),
			round(fract(round(mod(v_vertex.z * inv_scale, 4.0)) *
			round(mod(v_vertex.x * inv_scale, 4.0)) * 0.25))) :
		vertex_fract * round((fract(v_vertex.xz * 0.25 * inv_scale) - 0.5) * 4.0);
	vec2 start_pos = v_vertex.xz * _vertex_density;
	vec2 end_pos = (v_vertex.xz - shift * scale) * _vertex_density;
	v_vertex.xz -= shift * scale * vertex_lerp;

	UV = v_vertex.xz * _vertex_density;
	ivec3 v_region = get_index_coord(start_pos);
	uint control = v_region.z >= 0 ? floatBitsToUint(texelFetch(_control_maps, v_region, 0)).r : 0u;
	bool hole = DECODE_HOLE(control);

	if (!(CAMERA_VISIBLE_LAYERS == _mouse_layer) && (hole || is_none_bg(UV))) {
		v_vertex.x = 0.0 / 0.0;
		v_discard_vert = 1.0;
	} else {
		float h, u, v;
		if (scale < _vertex_spacing) {
			h = interpolated_height(UV);
			u = interpolated_height(UV + vec2(1, 0));
			v = interpolated_height(UV + vec2(0, 1));
		} else {
			ivec3 ca = get_index_coord(start_pos);
			ivec3 cb = get_index_coord(end_pos);
			ivec3 cua = get_index_coord(start_pos + vec2(1, 0));
			ivec3 cub = get_index_coord(end_pos + vec2(1, 0));
			ivec3 cva = get_index_coord(start_pos + vec2(0, 1));
			ivec3 cvb = get_index_coord(end_pos + vec2(0, 1));
			h = mix(ca.z >= 0 ? texelFetch(_height_maps, ca, 0).r : ground_level, cb.z >= 0 ? texelFetch(_height_maps, cb, 0).r : ground_level, vertex_lerp);
			u = mix(cua.z >= 0 ? texelFetch(_height_maps, cua, 0).r : ground_level, cub.z >= 0 ? texelFetch(_height_maps, cub, 0).r : ground_level, vertex_lerp);
			v = mix(cva.z >= 0 ? texelFetch(_height_maps, cva, 0).r : ground_level, cvb.z >= 0 ? texelFetch(_height_maps, cvb, 0).r : ground_level, vertex_lerp);
		}
		v_vertex.y = h;
		v_normal = normalize(vec3(h - u, _vertex_spacing, h - v));
	}

	VERTEX = (VIEW_MATRIX * vec4(v_vertex, 1.0)).xyz;
	vec3 w_tangent = normalize(cross(v_normal, vec3(0.0, 0.0, 1.0)));
	vec3 w_binormal = normalize(cross(v_normal, w_tangent));
	NORMAL = normalize((VIEW_MATRIX * vec4(v_normal, 0.0)).xyz);
	BINORMAL = normalize((VIEW_MATRIX * vec4(w_binormal, 0.0)).xyz);
	TANGENT = normalize((VIEW_MATRIX * vec4(w_tangent, 0.0)).xyz);
}

vec3 unpack_nrm(vec3 rgb) {
	vec2 xy = rgb.xy * 2.0 - 1.0;
	return vec3(xy, sqrt(max(1.0 - dot(xy, xy), 0.001)));
}

void fragment() {
	vec2 uv = UV;
	vec2 uv2 = UV2;
	if (v_discard_vert > 0.5) {
		discard;
	}
	vec2 wp = v_vertex.xz;
	vec2 ortho_uv = clamp((wp - tile_min_xz) / tile_size_xz, vec2(0.001), vec2(0.999));
	vec3 ortho_col = texture(ortho_map, ortho_uv).rgb;

	// Dual-scale rotated anti-tiled CC0 PBR lookup (eliminates square tiling grid at all altitudes)
	float dist = length(v_camera_pos - v_vertex);
	float near_w = 1.0 - smoothstep(180.0, 920.0, dist);
	mat2 rot_b = mat2(vec2(0.80, -0.60), vec2(0.60, 0.80));
	vec2 uv_a = wp * 0.085;
	vec2 uv_b = (rot_b * wp) * 0.031 + vec2(0.37, 0.19);
	vec2 uv_soil = (mat2(vec2(0.64, 0.77), vec2(-0.77, 0.64)) * wp) * 0.062;

	vec3 lush_a = texture(grass_lush_alb, uv_a).rgb;
	vec3 lush_b = texture(grass_lush_alb, uv_b).rgb;
	vec3 dry_a = texture(grass_dry_alb, uv_b).rgb;
	vec3 soil_c = texture(soil_alb, uv_soil).rgb;

	// Reconstruct Z explicitly because BC5/RGTC normal compression stores only RG (B=0 -> -1 if unpacked naively)
	vec3 n_lush = unpack_nrm(texture(grass_lush_nrm, uv_a).rgb);
	vec3 n_dry = unpack_nrm(texture(grass_dry_nrm, uv_b).rgb);
	vec3 n_soil = unpack_nrm(texture(soil_nrm, uv_soil).rgb);
	float r_lush = texture(grass_lush_rgh, uv_a).r;

	// Identify brown plowed fields vs green meadow directly from real ortho chroma
	float greenness = clamp((ortho_col.g - max(ortho_col.r, ortho_col.b) * 0.88) * 6.5, 0.0, 1.0);
	float dirt_mask = smoothstep(0.02, 0.18, ortho_col.r - ortho_col.g);

	// Gently ground overly bright bleached yellow-tan / pink-clay farmland values so terrain matches outer skirt
	float o_lum = dot(ortho_col, vec3(0.299, 0.587, 0.114));
	vec3 ortho_balanced = mix(vec3(o_lum), ortho_col, mix(0.86, 0.68, dirt_mask)) * mix(0.88, 0.80, smoothstep(0.32, 0.65, o_lum));

	// Inside airport perimeter (soft feathered edge) + urban interchange/hotel corridor:
	// prevent harvested mud fields from sitting directly under highways, hotel & final approach.
	float dx_ap = max(0.0, abs(wp.x) - 1685.0);
	float dz_ap = max(0.0, max(-395.0 - wp.y, wp.y - 395.0));
	float fence_jit = sin(wp.x * 0.0047 + wp.y * 0.0031) * 28.0 + sin(wp.x * 0.011 - wp.y * 0.009) * 14.0;
	float ap_mask = 1.0 - smoothstep(0.0, 165.0, max(dx_ap, dz_ap) + fence_jit * 0.5);

	float dx_urb = max(0.0, abs(wp.x) - 1260.0);
	float dz_urb = max(0.0, max(-2060.0 - wp.y, wp.y - (-340.0)));
	float urban_lawn_mask = 1.0 - smoothstep(0.0, 260.0, max(dx_urb, dz_urb) + fence_jit);

	float lawn_mask = max(ap_mask, urban_lawn_mask * 0.86);

	// Detail texture variation modulated relative to its mean so macro ortho hues remain honest
	vec3 grass_det = mix(lush_a, lush_b, 0.45);
	grass_det = mix(dry_a, grass_det, 0.68);
	vec3 pbr_det = mix(grass_det, soil_c, dirt_mask * 0.65 * (1.0 - lawn_mask));
	vec3 det_ratio = clamp(pbr_det / max(vec3(0.18, 0.21, 0.11), vec3(0.08)), vec3(0.58), vec3(1.52));

	// Far field = real USGS imagery; near/mid ground = real scanned CC0 detail layered in
	vec3 field_col = mix(ortho_balanced, ortho_balanced * det_ratio, 0.36 + near_w * 0.52);
	vec3 ap_col = mix(grass_det * vec3(0.76, 0.86, 0.70), ortho_balanced * vec3(0.84, 0.94, 0.78), 0.18);
	vec3 col = mix(field_col, ap_col, lawn_mask);

	// Fade subtle micro-normal with distance so zero shimmer/Moire appears from approach altitude
	vec3 blended_n = normalize(mix(n_dry, n_lush, 0.55 + lawn_mask * 0.25));
	blended_n = normalize(mix(blended_n, n_soil, dirt_mask * 0.35 * (1.0 - lawn_mask)));
	blended_n = normalize(mix(vec3(0.0, 0.0, 1.0), blended_n, 0.18 + near_w * 0.52));
	NORMAL_MAP = blended_n * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = mix(0.24, 0.68, near_w * (0.65 + 0.35 * lawn_mask));

	ALBEDO = col;
	ROUGHNESS = clamp(mix(0.90, r_lush, near_w * 0.65) + dirt_mask * 0.05 * (1.0 - lawn_mask) - greenness * 0.04, 0.72, 0.98);
	SPECULAR = 0.18;
	METALLIC = 0.0;
}
