// Sunline terrain: stylized, Fortnite-like grass with colour variation, dirt patches, rock cliffs on steep slopes (triplanar),
// beach sand, swamp mud, paved urban ground and road asphalt from the vertex-colour splat (r road, g paved, b sand, a swamp).
shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;
uniform sampler2D grass_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D sand_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D sand_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D paved_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
varying vec3 wpos;
varying vec3 wnrm;
void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnrm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}
vec3 tri(sampler2D t, vec3 p, vec3 n, float s) {
	vec3 b = pow(abs(n), vec3(4.0)); b /= (b.x + b.y + b.z);
	return texture(t, p.zy * s).rgb * b.x + texture(t, p.xz * s).rgb * b.y + texture(t, p.xy * s).rgb * b.z;
}
vec3 tri_n(sampler2D t, vec3 p, vec3 n, float s) {
	vec3 b = pow(abs(n), vec3(4.0)); b /= (b.x + b.y + b.z);
	return texture(t, p.zy * s).rgb * b.x + texture(t, p.xz * s).rgb * b.y + texture(t, p.xy * s).rgb * b.z;
}
void fragment() {
	vec2 uv = wpos.xz;
	float slope = 1.0 - clamp(wnrm.y, 0.0, 1.0);
	float big = texture(noise_tex, uv / 700.0).r;
	float mid = texture(noise_tex, uv / 110.0).r;
	float small = texture(noise_tex, uv / 17.0).r;
	vec3 g = mix(texture(grass_tex, uv / 7.0).rgb, texture(grass_tex, uv / 37.0).rgb, 0.45);
	float lum = dot(g, vec3(0.333));
	// real-world grass: lush olive green low down and in damp hollows, dry golden grass on ridges and high slopes (coastal hills)
	float dry = clamp(smoothstep(6.0, 45.0, wpos.y) * 0.65 + (big - 0.5) * 0.5 + slope * 0.4, 0.0, 1.0);
	vec3 lush = vec3(0.24, 0.33, 0.12);
	vec3 dryc = vec3(0.5, 0.44, 0.24);
	vec3 tint = mix(lush, dryc, dry);
	tint = mix(tint, tint * vec3(0.85, 1.0, 0.8), smoothstep(0.55, 0.8, mid) * 0.5);
	vec3 grass = tint * (0.62 + lum * 0.8) * (0.9 + 0.2 * small);
	vec3 dirt = vec3(0.47, 0.35, 0.22) * (0.8 + 0.4 * small);
	vec3 rock = tri(rock_tex, wpos, wnrm, 1.0 / 9.0) * vec3(0.96, 0.86, 0.72);
	rock = mix(rock, rock * vec3(0.88, 0.8, 0.7), (0.5 + 0.5 * sin(wpos.y * 1.3 + mid * 6.0)) * 0.35);
	vec3 sand = texture(sand_tex, uv / 6.0).rgb * vec3(1.02, 0.98, 0.9);
	vec3 paved = texture(paved_tex, uv / 4.0).rgb * 0.72;
	vec3 asph = texture(asphalt_tex, uv / 8.0).rgb;
	vec4 sp = COLOR;
	vec3 col = grass;
	float dirtw = smoothstep(0.7, 0.82, mid) * 0.45 * (1.0 - sp.g) + smoothstep(0.14, 0.24, slope) * 0.45;
	col = mix(col, dirt, clamp(dirtw, 0.0, 1.0));
	float rockw = smoothstep(0.22, 0.36, slope + (small - 0.5) * 0.08);
	col = mix(col, rock, rockw);
	col = mix(col, sand, sp.b);
	col = mix(col, vec3(0.2, 0.26, 0.15) * (0.8 + 0.4 * mid), sp.a * 0.85);
	col = mix(col, paved, sp.g);
	col = mix(col, asph, sp.r * 0.85);
	ALBEDO = col;
	ROUGHNESS = mix(0.95, 0.8, sp.r);
	vec3 ng = texture(grass_nrm, uv / 7.0).rgb;
	vec3 nr = tri_n(rock_nrm, wpos, wnrm, 1.0 / 9.0);
	vec3 ns = texture(sand_nrm, uv / 6.0).rgb;
	NORMAL_MAP = mix(mix(ng, nr, rockw), ns, sp.b);
	NORMAL_MAP_DEPTH = 1.2;
}
