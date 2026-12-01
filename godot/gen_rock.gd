# Part 6: mountain rock (neutral grey so the game's height colours tint it) + normal map, seamless 512 px.
# Run: Godot_v4.7.2-stable_win64_console.exe --headless --path godot --script res://gen_rock.gd
extends SceneTree
const S := 512
func fnoise(seed: int, freq: float, type := FastNoiseLite.TYPE_SIMPLEX_SMOOTH, fractal := FastNoiseLite.FRACTAL_FBM, oct := 5) -> Image:
	var n := FastNoiseLite.new(); n.seed = seed; n.frequency = freq; n.noise_type = type; n.fractal_type = fractal; n.fractal_octaves = oct
	return n.get_seamless_image(S, S, false, false, 0.15, true)
func _init() -> void:
	var OUT := ProjectSettings.globalize_path("res://").path_join("../models/tex").simplify_path()
	var big := fnoise(91, 0.006); var mid := fnoise(92, 0.03); var fine := fnoise(93, 0.3, FastNoiseLite.TYPE_VALUE, FastNoiseLite.FRACTAL_NONE, 1)
	var crack := fnoise(94, 0.012, FastNoiseLite.TYPE_SIMPLEX_SMOOTH, FastNoiseLite.FRACTAL_RIDGED, 4); var lich := fnoise(95, 0.02)
	var alb := Image.create(S, S, false, Image.FORMAT_RGB8); var h := PackedFloat32Array(); h.resize(S * S)
	for y in S:
		for x in S:
			var b := big.get_pixel(x, y).r; var m := mid.get_pixel(x, y).r; var f := fine.get_pixel(x, y).r; var c := crack.get_pixel(x, y).r; var l := lich.get_pixel(x, y).r
			var strata := 0.5 + 0.5 * sin((float(y) / S) * TAU * 6.0 + b * 5.0 + m * 2.0)   # tilted layers, 6 per tile so it wraps
			var v := 0.62 + 0.14 * (b - 0.5) + 0.08 * (strata - 0.5) + 0.07 * (f - 0.5)
			var k := clampf((c - 0.8) * 6.0, 0.0, 1.0)
			v *= 1.0 - 0.45 * k
			var col := Color(v, v * 0.98, v * 0.95)
			col = col.lerp(Color(v * 0.8, v * 0.88, v * 0.62), clampf((l - 0.62) * 3.0, 0.0, 0.7))   # lichen
			alb.set_pixel(x, y, col)
			h[y * S + x] = b * 0.5 + m * 0.6 + strata * 0.25 + f * 0.15 - k * 0.8
	var nm := Image.create(S, S, false, Image.FORMAT_RGB8)
	for y in S:
		for x in S:
			var nx := (h[y * S + posmod(x - 1, S)] - h[y * S + posmod(x + 1, S)]) * 3.0
			var ny := (h[posmod(y + 1, S) * S + x] - h[posmod(y - 1, S) * S + x]) * 3.0
			var n := Vector3(nx, ny, 1.0).normalized(); nm.set_pixel(x, y, Color(n.x * 0.5 + 0.5, n.y * 0.5 + 0.5, n.z * 0.5 + 0.5))
	print(alb.save_jpg(OUT.path_join("rock.jpg"), 0.88), nm.save_jpg(OUT.path_join("rock_n.jpg"), 0.88)); quit()
