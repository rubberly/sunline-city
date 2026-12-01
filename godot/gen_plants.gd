# Part 5: palm fronds, leaf clusters and bark.
# frond.png (RGBA, base at the top, tip at the bottom), leaves.png (RGBA leaf cluster), palm_bark.jpg (rings), tree_bark.jpg (furrows)
# Run: Godot_v4.7.2-stable_win64_console.exe --headless --path godot --script res://gen_plants.gd
extends SceneTree
var OUT := ""
var rng := RandomNumberGenerator.new()

func noise(seed: int, freq: float, w: int, h: int) -> Image:
	var n := FastNoiseLite.new(); n.seed = seed; n.frequency = freq
	return n.get_seamless_image(w, h, false, false, 0.15, true)

func blend(img: Image, x: int, y: int, c: Color) -> void:
	if x < 0 or y < 0 or x >= img.get_width() or y >= img.get_height(): return
	img.set_pixel(x, y, c)

func frond() -> void:
	var W := 256; var H := 512
	var img := Image.create(W, H, false, Image.FORMAT_RGBA8); img.fill(Color(0, 0, 0, 0))
	var cx := W / 2
	# leaflets: pairs every few pixels along the stem, angled toward the tip, longest in the middle
	for y in range(18, H - 6, 5):
		var t := float(y) / H
		var L := (sin(clampf(t * 1.15, 0.0, 1.0) * PI) * 0.9 + 0.1) * (W * 0.47) / 0.82
		for side in [-1, 1]:
			var ang := deg_to_rad(rng.randf_range(50.0, 62.0))
			var droop := rng.randf_range(0.0, 0.25)
			var g := Color(0.20, 0.42, 0.16).lerp(Color(0.38, 0.58, 0.22), rng.randf()).lerp(Color(0.55, 0.52, 0.25), clampf((t - 0.75) * 2.0, 0.0, 0.6) * rng.randf())
			var steps := int(L)
			for s in steps:
				var u := float(s) / steps
				var px: float = cx + side * s * sin(ang)
				var py: float = y + s * cos(ang) * 0.9 + droop * s * u * 0.6
				var wdt := 2.6 * (1.0 - u * 0.75)
				for k in range(-int(wdt), int(wdt) + 1):
					var shade := 1.0 - absf(k) / (wdt + 1.0) * 0.35
					blend(img, int(px), int(py) + k, Color(g.r * shade, g.g * shade, g.b * shade, 1.0))
	# the stem (rachis)
	for y in H:
		var w := int(lerpf(5.0, 1.5, float(y) / H))
		for k in range(-w, w + 1):
			blend(img, cx + k, y, Color(0.42, 0.40, 0.22).lerp(Color(0.30, 0.44, 0.18), float(y) / H))
	print("frond ", img.save_png(OUT.path_join("frond.png")))

func leaves() -> void:
	var S := 256
	var img := Image.create(S, S, false, Image.FORMAT_RGBA8); img.fill(Color(0, 0, 0, 0))
	for i in 520:
		var x := rng.randf_range(0, S); var y := rng.randf_range(0, S)
		var a := rng.randf() * TAU; var len := rng.randf_range(7.0, 13.0); var wid := len * rng.randf_range(0.35, 0.5)
		var g := Color(0.20, 0.36, 0.14).lerp(Color(0.40, 0.56, 0.22), rng.randf())
		var ca := cos(a); var sa := sin(a)
		for yy in range(-int(len), int(len) + 1):
			for xx in range(-int(len), int(len) + 1):
				var lx := xx * ca + yy * sa; var ly := -xx * sa + yy * ca
				var e := (lx * lx) / (len * len) + (ly * ly) / (wid * wid)
				if e <= 1.0:
					var sh := 0.8 + 0.25 * (lx / len) - 0.1 * absf(ly / wid)   # lit on one side, midrib darker
					var px := posmod(int(x) + xx, S); var py := posmod(int(y) + yy, S)
					img.set_pixel(px, py, Color(g.r * sh, g.g * sh, g.b * sh, 1.0))
	print("leaves ", img.save_png(OUT.path_join("leaves.png")))

func barks() -> void:
	var S := 256
	var n := noise(81, 0.03, S, S); var f := noise(82, 0.25, S, S)
	var palm := Image.create(S, S, false, Image.FORMAT_RGB8); var tree := Image.create(S, S, false, Image.FORMAT_RGB8)
	for y in S:
		for x in S:
			var ring := 0.5 + 0.5 * sin(float(y) / S * TAU * 10.0 + n.get_pixel(x, y).r * 2.0)   # 10 rings per tile, wraps
			var g := f.get_pixel(x, y).r
			var c := Color(0.50, 0.44, 0.36).lerp(Color(0.66, 0.60, 0.50), ring * 0.7 + g * 0.3) * (1.0 - 0.35 * pow(1.0 - ring, 6.0))
			palm.set_pixel(x, y, c)
			var furrow := 0.5 + 0.5 * sin(float(x) / S * TAU * 9.0 + n.get_pixel(x, y).r * 5.0)   # vertical furrows, 9 per tile
			var t := Color(0.30, 0.24, 0.18).lerp(Color(0.46, 0.38, 0.30), furrow * 0.7 + g * 0.3) * (1.0 - 0.4 * pow(1.0 - furrow, 5.0))
			tree.set_pixel(x, y, t)
	print("palm_bark ", palm.save_jpg(OUT.path_join("palm_bark.jpg"), 0.88), " tree_bark ", tree.save_jpg(OUT.path_join("tree_bark.jpg"), 0.88))

func _init() -> void:
	OUT = ProjectSettings.globalize_path("res://").path_join("../models/tex").simplify_path()
	rng.seed = 5
	frond(); leaves(); barks(); quit()
