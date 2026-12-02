// Grass blades: dark at the root, bright at the tip, swaying in the wind.
shader_type spatial;
render_mode cull_disabled, diffuse_burley;
varying float tipv;
void vertex() {
	tipv = UV.y;
	vec3 o = MODEL_MATRIX[3].xyz;
	VERTEX.x += sin(TIME * 2.0 + o.x * 0.5 + o.z * 0.3) * 0.12 * UV.y;
	VERTEX.z += cos(TIME * 1.7 + o.z * 0.5) * 0.08 * UV.y;
}
void fragment() {
	vec3 base = vec3(0.12, 0.19, 0.07);
	vec3 tip = vec3(0.45, 0.48, 0.24);
	ALBEDO = mix(base, tip, tipv);
	ROUGHNESS = 0.8;
	BACKLIGHT = vec3(0.3, 0.45, 0.15) * tipv;
}
