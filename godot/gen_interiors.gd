# Part 10: interior surfaces. parquet (herringbone oak), marble (white with grey veins), plaster (neutral, tinted in game), carpet. Seamless 512 px.
# Run: Godot_v4.7.2-stable_win64_console.exe --headless --path godot --script res://gen_interiors.gd
extends SceneTree
const S := 512
var OUT := ""
func fn(seed: int, freq: float, type := FastNoiseLite.TYPE_SIMPLEX_SMOOTH, fractal := FastNoiseLite.FRACTAL_FBM, oct := 5) -> Image:
	var n := FastNoiseLite.new(); n.seed = seed; n.frequency = freq; n.noise_type = type; n.fractal_type = fractal; n.fractal_octaves = oct
	return n.get_seamless_image(S, S, false, false, 0.15, true)
func h2(a: int, b: int) -> float:
	return float(posmod((a * 73856093) ^ (b * 19349663), 10007)) / 10007.0
func parquet() -> void:
	var grain := fn(201, 0.02); var fine := fn(202, 0.4, FastNoiseLite.TYPE_VALUE, FastNoiseLite.FRACTAL_NONE, 1)
	var img := Image.create(S, S, false, Image.FORMAT_RGB8); var P := 64.0; var W := 16.0
	for y in S:
		for x in S:
			# herringbone: rotate 45 deg into plank space, alternate plank direction per row (tiles every 128 px)
			var u := (x + y) / sqrt(2.0); var v := (x - y) / sqrt(2.0)
			var row := floorf(v / W); var shift := fmod(row, 2.0) * P * 0.5
			var col := floorf((u + shift) / P); var fu := fmod(u + shift, P); var fv := fmod(v, W)
			if fu < 0: fu += P
			if fv < 0: fv += W
			var gap := fu < 1.2 or fv < 1.0
			var k := h2(int(col), int(row))
			var base := Color(0.62, 0.43, 0.26).lerp(Color(0.74, 0.54, 0.33), k).lerp(Color(0.52, 0.36, 0.22), h2(int(row), int(col) + 7) * 0.5)
			var streak := 0.5 + 0.5 * sin(fu * 0.35 + grain.get_pixel(x, y).r * 9.0)
			var c := base * (0.86 + 0.12 * streak + 0.06 * fine.get_pixel(x, y).r)
			if gap: c = c * 0.55
			img.set_pixel(x, y, c)
	print(img.save_jpg(OUT.path_join("parquet.jpg"), 0.88))
func marble() -> void:
	var a := fn(211, 0.004); var b := fn(212, 0.012, FastNoiseLite.TYPE_SIMPLEX_SMOOTH, FastNoiseLite.FRACTAL_RIDGED, 5); var c := fn(213, 0.03)
	var img := Image.create(S, S, false, Image.FORMAT_RGB8)
	for y in S:
		for x in S:
			var vein := pow(clampf((b.get_pixel(x, y).r - 0.62) * 3.2, 0.0, 1.0), 1.5)
			var base := 0.9 + 0.06 * (a.get_pixel(x, y).r - 0.5) + 0.03 * (c.get_pixel(x, y).r - 0.5)
			var tile := mini(mini(x % 256, 255 - x % 256), mini(y % 256, 255 - y % 256)) < 1   # 2x2 slabs with fine joints
			var col := Color(base, base * 0.99, base * 0.97).lerp(Color(0.48, 0.47, 0.48), vein * 0.75)
			if tile: col = col * 0.8
			img.set_pixel(x, y, col)
	print(img.save_jpg(OUT.path_join("marble.jpg"), 0.88))
func plaster() -> void:
	var a := fn(221, 0.01); var b := fn(222, 0.25, FastNoiseLite.TYPE_VALUE, FastNoiseLite.FRACTAL_NONE, 1)
	var img := Image.create(S, S, false, Image.FORMAT_RGB8)
	for y in S:
		for x in S:
			var v := 0.93 + 0.04 * (a.get_pixel(x, y).r - 0.5) + 0.035 * (b.get_pixel(x, y).r - 0.5)
			img.set_pixel(x, y, Color(v, v, v))
	print(img.save_jpg(OUT.path_join("plaster.jpg"), 0.88))
func carpet() -> void:
	var a := fn(231, 0.008); var f := fn(232, 0.7, FastNoiseLite.TYPE_VALUE, FastNoiseLite.FRACTAL_NONE, 1)
	var img := Image.create(S, S, false, Image.FORMAT_RGB8)
	for y in S:
		for x in S:
			var v := 0.86 + 0.06 * (a.get_pixel(x, y).r - 0.5) + 0.12 * (f.get_pixel(x, y).r - 0.5)
			img.set_pixel(x, y, Color(v, v * 0.98, v * 0.96))
	print(img.save_jpg(OUT.path_join("carpet.jpg"), 0.88))
func _init() -> void:
	OUT = ProjectSettings.globalize_path("res://").path_join("../models/tex").simplify_path()
	parquet(); marble(); plaster(); carpet(); quit()
