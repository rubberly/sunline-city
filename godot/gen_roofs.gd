# Part 11: roofs. shingles.jpg (neutral grey asphalt shingles, tinted per house in game), roofgravel.jpg (flat downtown roofs: gravel, tar seams, drains, stains).
# Run: Godot_v4.7.2-stable_win64_console.exe --headless --path godot --script res://gen_roofs.gd
extends SceneTree
const S := 512
func fn(seed: int, freq: float, type := FastNoiseLite.TYPE_SIMPLEX_SMOOTH, fractal := FastNoiseLite.FRACTAL_FBM, oct := 5) -> Image:
	var n := FastNoiseLite.new(); n.seed = seed; n.frequency = freq; n.noise_type = type; n.fractal_type = fractal; n.fractal_octaves = oct
	return n.get_seamless_image(S, S, false, false, 0.15, true)
func h2(a: int, b: int) -> float:
	return float(posmod((a * 73856093) ^ (b * 19349663), 10007)) / 10007.0
func _init() -> void:
	var OUT := ProjectSettings.globalize_path("res://").path_join("../models/tex").simplify_path()
	# shingles: 16 rows of 3-tab strips, staggered, each tab a slightly different shade, granule texture, dark shadow lines
	var gr := fn(301, 0.6, FastNoiseLite.TYPE_VALUE, FastNoiseLite.FRACTAL_NONE, 1); var wt := fn(302, 0.006)
	var sh := Image.create(S, S, false, Image.FORMAT_RGB8); var RH := 32; var TW := 64
	for y in S:
		var row := y / RH; var fy := y % RH
		for x in S:
			var xx := (x + (TW / 2 if row % 2 == 1 else 0)) % S; var tab := xx / TW; var fx := xx % TW
			var k := h2(tab, row)
			var v := 0.56 + 0.1 * (k - 0.5) + 0.12 * (gr.get_pixel(x, y).r - 0.5) + 0.06 * (wt.get_pixel(x, y).r - 0.5)
			if fy > RH - 4: v *= 0.55                     # shadow under the row above
			elif fx < 2: v *= 0.7                         # cut-out between tabs
			sh.set_pixel(x, y, Color(v, v, v * 1.01))
	print(sh.save_jpg(OUT.path_join("shingles.jpg"), 0.88))
	# flat roof: gravel ballast, tar seams in a grid, a couple of drains, water stains
	var g2 := fn(311, 0.9, FastNoiseLite.TYPE_VALUE, FastNoiseLite.FRACTAL_NONE, 1); var st := fn(312, 0.008); var pt := fn(313, 0.05)
	var rf := Image.create(S, S, false, Image.FORMAT_RGB8)
	for y in S:
		for x in S:
			var v := 0.55 + 0.16 * (g2.get_pixel(x, y).r - 0.5) + 0.05 * (pt.get_pixel(x, y).r - 0.5)
			v *= 1.0 - 0.18 * clampf((st.get_pixel(x, y).r - 0.6) * 3.0, 0.0, 1.0)
			if x % 128 < 3 or y % 128 < 3: v = 0.28 + 0.05 * g2.get_pixel(x, y).r   # tar seams
			rf.set_pixel(x, y, Color(v, v * 0.99, v * 0.96))
	for c in [Vector2i(190, 330), Vector2i(420, 90)]:   # drains
		for y in range(-9, 10):
			for x in range(-9, 10):
				var d := sqrt(x * x + y * y)
				if d < 9.0: rf.set_pixel(c.x + x, c.y + y, Color(0.2, 0.2, 0.21) if d > 6.5 or int(x + 9) % 3 == 0 else Color(0.36, 0.36, 0.37))
	print(rf.save_jpg(OUT.path_join("roofgravel.jpg"), 0.88)); quit()
