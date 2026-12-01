# Part 3: brick pavers, cobblestones and ocean wave normals (seamless 512 px).
# Run: Godot_v4.7.2-stable_win64_console.exe --headless --path godot --script res://gen_part3.gd
extends SceneTree
const S := 512
var OUT := ""

func fnoise(seed: int, freq: float, type := FastNoiseLite.TYPE_SIMPLEX_SMOOTH, fractal := FastNoiseLite.FRACTAL_FBM, oct := 4) -> Image:
	var n := FastNoiseLite.new(); n.seed = seed; n.frequency = freq; n.noise_type = type; n.fractal_type = fractal; n.fractal_octaves = oct
	return n.get_seamless_image(S, S, false, false, 0.15, true)

func normal_from(h: PackedFloat32Array, strength: float) -> Image:
	var img := Image.create(S, S, false, Image.FORMAT_RGB8)
	for y in S:
		for x in S:
			var nx := (h[y * S + posmod(x - 1, S)] - h[y * S + posmod(x + 1, S)]) * strength
			var ny := (h[posmod(y + 1, S) * S + x] - h[posmod(y - 1, S) * S + x]) * strength
			var n := Vector3(nx, ny, 1.0).normalized()
			img.set_pixel(x, y, Color(n.x * 0.5 + 0.5, n.y * 0.5 + 0.5, n.z * 0.5 + 0.5))
	return img

func hash2(a: int, b: int) -> float:
	var h := (a * 73856093) ^ (b * 19349663)
	h = (h ^ (h >> 13)) * 1274126177
	return float(posmod(h, 10007)) / 10007.0

# running-bond brick pavers: 10 bricks across, 20 rows per 2 m tile
func brick() -> void:
	var grain := fnoise(51, 0.5, FastNoiseLite.TYPE_VALUE, FastNoiseLite.FRACTAL_NONE, 1); var dirt := fnoise(52, 0.006); var chip := fnoise(53, 0.08)
	var alb := Image.create(S, S, false, Image.FORMAT_RGB8); var h := PackedFloat32Array(); h.resize(S * S)
	var rows := 20; var cols := 10; var rh := float(S) / rows; var cw := float(S) / cols
	var pal := [Color(0.62, 0.30, 0.22), Color(0.70, 0.36, 0.25), Color(0.55, 0.26, 0.20), Color(0.66, 0.42, 0.30), Color(0.50, 0.28, 0.24)]
	for y in S:
		var r := int(y / rh); var fy := fmod(float(y), rh)
		for x in S:
			var off := cw * 0.5 if r % 2 == 1 else 0.0
			var xx := fmod(float(x) + off, float(S)); var c := int(xx / cw); var fx := fmod(xx, cw)
			var edge := minf(minf(fx, cw - fx), minf(fy, rh - fy))
			var mortar := clampf(1.5 - edge, 0.0, 1.0)
			var bevel := clampf(edge / 3.5, 0.0, 1.0)
			var k := hash2(c + (r * 37), r)
			var col: Color = pal[int(k * pal.size()) % pal.size()]
			col = col * (0.88 + 0.24 * grain.get_pixel(x, y).r) * (0.9 + 0.2 * k)
			col = col * (1.0 - 0.25 * clampf((dirt.get_pixel(x, y).r - 0.6) * 3.0, 0.0, 1.0))
			col = col.lerp(Color(0.42, 0.40, 0.37) * (0.85 + 0.3 * grain.get_pixel(x, y).r), mortar)
			alb.set_pixel(x, y, Color(col.r, col.g, col.b))
			h[y * S + x] = bevel * (0.85 + 0.15 * chip.get_pixel(x, y).r) * (1.0 - mortar)
	OUT_save("brick.jpg", alb); OUT_save("brick_n.jpg", normal_from(h, 3.0))

# cobblestones: rounded stones from a tiling Voronoi pattern (wraps exactly at the edges), grey mortar in the gaps
func cobble() -> void:
	var N := 14; var cs := float(S) / N; var pts := []
	for j in N:
		for i in N:
			pts.append(Vector2((i + 0.15 + 0.7 * hash2(i, j * 3 + 1)) * cs, (j + 0.15 + 0.7 * hash2(i * 5 + 2, j)) * cs))
	var grain := fnoise(62, 0.5, FastNoiseLite.TYPE_VALUE, FastNoiseLite.FRACTAL_NONE, 1); var moss := fnoise(63, 0.01)
	var alb := Image.create(S, S, false, Image.FORMAT_RGB8); var h := PackedFloat32Array(); h.resize(S * S)
	for y in S:
		for x in S:
			var gi := int(x / cs); var gj := int(y / cs); var f1 := 1e9; var f2 := 1e9; var id := 0
			for dj in range(-1, 2):
				for di in range(-1, 2):
					var ci := posmod(gi + di, N); var cj := posmod(gj + dj, N)
					var p: Vector2 = pts[cj * N + ci] + Vector2((gi + di - ci) * cs, (gj + dj - cj) * cs)
					var d := Vector2(x, y).distance_to(p)
					if d < f1: f2 = f1; f1 = d; id = cj * N + ci
					elif d < f2: f2 = d
			var e := (f2 - f1) / cs; var v := hash2(id, id * 7 + 3); var g := grain.get_pixel(x, y).r
			var gap := clampf((0.09 - e) * 18.0, 0.0, 1.0)
			var stone := Color(0.52, 0.50, 0.47).lerp(Color(0.67, 0.64, 0.59), v) * (0.86 + 0.28 * g)
			var col := stone.lerp(Color(0.30, 0.31, 0.27).lerp(Color(0.28, 0.36, 0.22), clampf((moss.get_pixel(x, y).r - 0.55) * 3.0, 0.0, 1.0)), gap)
			alb.set_pixel(x, y, Color(col.r, col.g, col.b))
			h[y * S + x] = (1.0 - gap) * clampf(e * 3.0, 0.0, 1.0) + g * 0.06
	OUT_save("cobble.jpg", alb); OUT_save("cobble_n.jpg", normal_from(h, 2.6))

# ocean ripples: layered simplex with a ridged component for sharper crests
func water() -> void:
	var a := fnoise(71, 0.012, FastNoiseLite.TYPE_SIMPLEX_SMOOTH, FastNoiseLite.FRACTAL_FBM, 5)
	var b := fnoise(72, 0.02, FastNoiseLite.TYPE_SIMPLEX_SMOOTH, FastNoiseLite.FRACTAL_RIDGED, 3)
	var h := PackedFloat32Array(); h.resize(S * S)
	for y in S:
		for x in S:
			h[y * S + x] = a.get_pixel(x, y).r * 0.7 + b.get_pixel(x, y).r * 0.45
	OUT_save("water_n.jpg", normal_from(h, 4.0))

func OUT_save(name: String, img: Image) -> void:
	var p := OUT.path_join(name); print("saved ", p, " err=", img.save_jpg(p, 0.88))

func _init() -> void:
	OUT = ProjectSettings.globalize_path("res://").path_join("../models/tex").simplify_path()
	brick(); cobble(); water(); quit()
