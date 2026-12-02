# Part 9: cumulus cloud texture for the sky dome. R = density (billowy puffs), G = lighting (dark dense bellies, bright silver edges, self-shadow).
# Run: Godot_v4.7.2-stable_win64_console.exe --headless --path godot --script res://gen_clouds.gd
extends SceneTree
const S := 512
func _init() -> void:
	var OUT := ProjectSettings.globalize_path("res://").path_join("../models/tex").simplify_path()
	var a := FastNoiseLite.new(); a.seed = 101; a.frequency = 0.006; a.fractal_octaves = 6; a.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	var b := FastNoiseLite.new(); b.seed = 102; b.frequency = 0.012; b.noise_type = FastNoiseLite.TYPE_CELLULAR; b.cellular_return_type = FastNoiseLite.RETURN_DISTANCE; b.fractal_type = FastNoiseLite.FRACTAL_FBM; b.fractal_octaves = 3
	var ia := a.get_seamless_image(S, S, false, false, 0.15, true); var ib := b.get_seamless_image(S, S, false, false, 0.15, true)
	var d := PackedFloat32Array(); d.resize(S * S)
	for y in S:
		for x in S:
			var v := ia.get_pixel(x, y).r * 0.7 + (1.0 - ib.get_pixel(x, y).r) * 0.45   # puffy: simplex body + inverted cells for round billows
			d[y * S + x] = clampf((v - 0.42) * 2.2, 0.0, 1.0)
	var img := Image.create(S, S, false, Image.FORMAT_RGB8)
	for y in S:
		for x in S:
			var v := d[y * S + x]
			var behind := d[posmod(y + 6, S) * S + posmod(x + 6, S)]      # denser cloud toward the light -> shadowed
			var lit := clampf(0.55 + (v - behind) * 1.6 + (1.0 - v) * 0.45, 0.0, 1.0)
			img.set_pixel(x, y, Color(v, lit, 0.0))
	print(img.save_jpg(OUT.path_join("clouds.jpg"), 0.9)); quit()
