# Part 4: realistic building facades (512 px = 8 bays x 8 floors, 64 px per cell, same layout as the game's 256 px ones).
# Each style: albedo (.jpg), emissive night windows (_em.jpg), roughness/metalness (_rm.jpg: G = roughness, B = metalness, three.js convention).
# Run: Godot_v4.7.2-stable_win64_console.exe --headless --path godot --script res://gen_facades.gd
extends SceneTree
const S := 512
const C := 64
var OUT := ""
var rng := RandomNumberGenerator.new()

func noise(seed: int, freq: float) -> Image:
	var n := FastNoiseLite.new(); n.seed = seed; n.frequency = freq; n.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	return n.get_seamless_image(S, S, false, false, 0.15, true)

func rect(img: Image, x: int, y: int, w: int, h: int, c: Color) -> void:
	img.fill_rect(Rect2i(x, y, w, h), c)

# a glass pane: sky reflection at the top, darker interior lower down, per-window tint, sometimes blinds or curtains
func pane(alb: Image, x: int, y: int, w: int, h: int, tint: Color, grain: Image) -> void:
	var kind := rng.randf()
	var cur := Color(rng.randf_range(0.5, 0.9), rng.randf_range(0.4, 0.8), rng.randf_range(0.3, 0.7))
	for yy in h:
		var t := float(yy) / maxf(1.0, h - 1)
		var base := Color(0.62, 0.72, 0.80).lerp(Color(0.12, 0.16, 0.20), clampf(t * 1.3, 0.0, 1.0)) * tint
		for xx in w:
			var c := base * (0.92 + 0.16 * grain.get_pixel(posmod(x + xx, S), posmod(y + yy, S)).r)
			if kind < 0.22 and yy % 4 < 2: c = c.lerp(Color(0.80, 0.78, 0.72), 0.35)          # blinds
			elif kind > 0.86 and (xx < w * 0.22 or xx > w * 0.78): c = c.lerp(cur * 0.7, 0.6)   # curtains
			var refl := clampf(1.0 - absf(float(xx) / w - (0.25 + 0.5 * t)) * 4.0, 0.0, 1.0) * 0.12  # diagonal sky glint
			alb.set_pixel(x + xx, y + yy, Color(minf(c.r + refl, 1.0), minf(c.g + refl, 1.0), minf(c.b + refl, 1.0)))

func streaks(alb: Image, x: int, y: int, w: int, len: int, amt: float) -> void:
	for yy in len:
		var a := amt * (1.0 - float(yy) / len)
		for xx in w:
			if y + yy >= S: continue
			var p := alb.get_pixel(posmod(x + xx, S), y + yy)
			alb.set_pixel(posmod(x + xx, S), y + yy, p * (1.0 - a * (0.6 + 0.4 * sin(xx * 1.7))))

func lit(em: Image, x: int, y: int, w: int, h: int, p: float) -> void:
	if rng.randf() > p: return
	var col := Color(1.0, 0.82, 0.55) if rng.randf() < 0.7 else Color(0.82, 0.9, 1.0)
	col = col * rng.randf_range(0.55, 1.0)
	var part := rng.randf() < 0.25
	rect(em, x, y + (h / 2 if part else 0), w, h / 2 if part else h, col)

func save3(name: String, alb: Image, em: Image, rm: Image) -> void:
	for pair in [[name + ".jpg", alb], [name + "_em.jpg", em], [name + "_rm.jpg", rm]]:
		var p := OUT.path_join(pair[0]); print("saved ", p, " ", pair[1].save_jpg(p, 0.88))

func make(style: String) -> void:
	rng.seed = hash(style)
	var alb := Image.create(S, S, false, Image.FORMAT_RGB8); var em := Image.create(S, S, false, Image.FORMAT_RGB8); var rm := Image.create(S, S, false, Image.FORMAT_RGB8)
	em.fill(Color.BLACK); rm.fill(Color(0, 0.94, 0))
	var grain := noise(hash(style) % 1000, 0.35); var patch := noise(hash(style) % 1000 + 7, 0.008)
	var glassRM := Color(0, 0.1, 0.6)
	match style:
		"stucco":
			for y in S:
				for x in S:
					var v := 0.9 + 0.05 * (grain.get_pixel(x, y).r - 0.5) + 0.06 * (patch.get_pixel(x, y).r - 0.5)
					alb.set_pixel(x, y, Color(v, v * 0.985, v * 0.96))
			for cy in 8:
				for cx in 8:
					var px := cx * C; var py := cy * C
					rect(alb, px + 15, py + 11, 34, 40, Color(0.97, 0.96, 0.93))       # white frame
					pane(alb, px + 18, py + 14, 28, 34, Color(1, 1, 1), grain)
					rect(alb, px + 31, py + 14, 2, 34, Color(0.95, 0.94, 0.9))        # mullion
					rect(alb, px + 13, py + 51, 38, 3, Color(0.82, 0.8, 0.76))        # sill
					rect(rm, px + 18, py + 14, 28, 34, glassRM); lit(em, px + 18, py + 14, 28, 34, 0.38)
					if rng.randf() < 0.3:
						var sc: Color = [Color(0.18, 0.36, 0.3), Color(0.2, 0.3, 0.45), Color(0.45, 0.3, 0.2)][rng.randi() % 3]
						rect(alb, px + 6, py + 11, 8, 40, sc); rect(alb, px + 50, py + 11, 8, 40, sc)
					if rng.randf() < 0.1: rect(alb, px + 24, py + 54, 16, 9, Color(0.78, 0.79, 0.8))   # AC unit
					streaks(alb, px + 15, py + 54, 34, 9, 0.12)
		"brick":
			for y in S:
				var row := y / 8; var fy := y % 8
				for x in S:
					var xx := (x + (8 if row % 2 == 1 else 0)) % S; var bi := xx / 16; var fx := xx % 16
					var mortar := fy == 0 or fx == 0
					var k := float(hash(Vector2i(bi, row)) % 1000) / 1000.0
					var c := Color(0.55, 0.27, 0.2).lerp(Color(0.66, 0.36, 0.26), k) * (0.88 + 0.24 * grain.get_pixel(x, y).r)
					if mortar: c = Color(0.68, 0.65, 0.6) * (0.85 + 0.2 * grain.get_pixel(x, y).r)
					alb.set_pixel(x, y, c)
			for cy in 8:
				for cx in 8:
					var px := cx * C; var py := cy * C
					rect(alb, px + 9, py + 9, 46, 5, Color(0.84, 0.8, 0.72))          # stone lintel
					rect(alb, px + 12, py + 14, 40, 34, Color(0.92, 0.9, 0.85))       # frame
					pane(alb, px + 14, py + 16, 36, 30, Color(0.95, 0.97, 1), grain)
					rect(alb, px + 31, py + 16, 2, 30, Color(0.9, 0.88, 0.84)); rect(alb, px + 14, py + 30, 36, 2, Color(0.9, 0.88, 0.84))
					rect(alb, px + 8, py + 48, 48, 5, Color(0.82, 0.78, 0.7))         # stone sill
					rect(rm, px + 14, py + 16, 36, 30, glassRM); lit(em, px + 14, py + 16, 36, 30, 0.38)
					if rng.randf() < 0.12: rect(alb, px + 22, py + 53, 18, 9, Color(0.76, 0.77, 0.78))
					streaks(alb, px + 8, py + 53, 48, 10, 0.18)
		"office":
			for y in S:
				for x in S:
					var v := 0.8 + 0.05 * (grain.get_pixel(x, y).r - 0.5) + 0.07 * (patch.get_pixel(x, y).r - 0.5)
					alb.set_pixel(x, y, Color(v, v * 0.985, v * 0.955))
			for cy in 8:
				var py := cy * C
				pane(alb, 0, py + 16, S, 34, Color(0.92, 0.97, 1.0), grain)
				for x in range(0, S, 16): rect(alb, x, py + 16, 2, 34, Color(0.5, 0.5, 0.5))   # mullions
				rect(alb, 0, py + 50, S, 3, Color(0.35, 0.34, 0.33))                              # shadow under the ribbon
				rect(rm, 0, py + 16, S, 34, glassRM)
				for cx in 8: lit(em, cx * C, py + 16, C, 34, 0.42)
				for cx in 8: streaks(alb, cx * C + 4, py + 53, 56, 8, 0.1)
		"glass":
			for cy in 8:
				var py := cy * C
				rect(alb, 0, py, S, 10, Color(0.24, 0.3, 0.34))                     # spandrel at the floor slab
				rect(rm, 0, py, S, 10, Color(0, 0.3, 0.8))
				for cx in 8:
					var px := cx * C
					var tint := Color(1, 1, 1).lerp(Color(0.85, 0.95, 1.0), rng.randf())
					pane(alb, px + 2, py + 10, C - 4, C - 10, tint, grain)
					rect(rm, px + 2, py + 10, C - 4, C - 10, Color(0, 0.06, 0.75)); lit(em, px + 2, py + 10, C - 4, C - 10, 0.35)
				for x in range(0, S, C):
					rect(alb, x, py, 2, C, Color(0.55, 0.58, 0.6)); rect(rm, x, py, 2, C, Color(0, 0.4, 1.0))
					rect(alb, x + C / 2, py + 10, 1, C - 10, Color(0.45, 0.5, 0.52))
	save3(style, alb, em, rm)

func _init() -> void:
	OUT = ProjectSettings.globalize_path("res://").path_join("../models/facade").simplify_path()
	DirAccess.make_dir_recursive_absolute(OUT)
	for s in ["stucco", "brick", "office", "glass"]: make(s)
	quit()
