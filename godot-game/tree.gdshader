// Trees: vertex colours, soft wind sway that grows with height, slight colour variation per tree.
shader_type spatial;
render_mode diffuse_burley;
varying float vary;
void vertex() {
	vec3 o = MODEL_MATRIX[3].xyz;
	vary = fract(sin(dot(o.xz, vec2(12.9898, 78.233))) * 43758.5453);
	float h = max(VERTEX.y - 2.5, 0.0);
	VERTEX.x += sin(TIME * 1.3 + o.x * 0.1) * 0.035 * h;
	VERTEX.z += cos(TIME * 1.1 + o.z * 0.1) * 0.03 * h;
}
void fragment() {
	ALBEDO = COLOR.rgb * (0.85 + 0.3 * vary) * vec3(1.0, 1.05, 0.95);
	ROUGHNESS = 0.9;
}
