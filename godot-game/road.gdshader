// Roads: Godot asphalt with a dashed yellow centre line and white edge lines (UV.x across the road, UV.y in metres along it).
shader_type spatial;
render_mode cull_disabled;
uniform sampler2D asphalt : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_n : hint_normal, filter_linear_mipmap, repeat_enable;
void fragment() {
	vec2 wuv = vec2(UV.x * 10.0, UV.y);
	vec3 col = texture(asphalt, wuv / 6.0).rgb * 0.95;
	float x = UV.x;
	float centre = step(abs(x - 0.5), 0.012) * step(fract(UV.y / 9.0), 0.55);
	float edge = step(abs(x - 0.06), 0.008) + step(abs(x - 0.94), 0.008);
	col = mix(col, vec3(0.92, 0.72, 0.2), centre * 0.9);
	col = mix(col, vec3(0.9, 0.9, 0.86), clamp(edge, 0.0, 1.0) * 0.85);
	ALBEDO = col;
	ROUGHNESS = 0.85;
	NORMAL_MAP = texture(asphalt_n, wuv / 6.0).rgb;
}
