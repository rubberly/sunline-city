// Ocean: two drifting ripple layers, depth-based colour (turquoise shallows to deep blue), shoreline foam, glossy reflections.
shader_type spatial;
render_mode specular_schlick_ggx, cull_disabled;
uniform sampler2D nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D DEPTH_TEXTURE : hint_depth_texture, filter_linear_mipmap;
void fragment() {
	vec3 w = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 n1 = texture(nrm, w.xz * 0.025 + TIME * vec2(0.012, 0.007)).rgb;
	vec3 n2 = texture(nrm, w.xz * 0.06 - TIME * vec2(0.009, -0.013)).rgb;
	NORMAL_MAP = normalize(n1 + n2 - 1.0) * 0.5 + 0.5;
	NORMAL_MAP_DEPTH = 0.9;
	float d = texture(DEPTH_TEXTURE, SCREEN_UV).r;
	vec4 v = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, d, 1.0); v.xyz /= v.w;
	float depth = clamp(VERTEX.z - v.z, 0.0, 60.0);
	vec3 shallow = vec3(0.18, 0.78, 0.76);
	vec3 deep = vec3(0.02, 0.2, 0.36);
	vec3 col = mix(shallow, deep, smoothstep(0.0, 9.0, depth));
	float foam = (1.0 - smoothstep(0.0, 1.2, depth)) * (0.6 + 0.4 * sin(TIME * 2.0 + w.x * 0.3 + w.z * 0.2));
	col = mix(col, vec3(0.95), foam * 0.8);
	ALBEDO = col;
	ROUGHNESS = 0.06;
	METALLIC = 0.0;
	SPECULAR = 0.65;
}
