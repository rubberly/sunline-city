# Part 7: car details. Tyre tread (wraps the tyre: u = around, v = across), tyre sidewall (round cap UVs), licence plate background.
# Run: Godot_v4.7.2-stable_win64_console.exe --headless --path godot --script res://gen_car.gd
extends SceneTree
var OUT := ""

func nmap(h: PackedFloat32Array, w: int, hh: int, strength: float, wrapx := true) -> Image:
	var img := Image.create(w, hh, false, Image.FORMAT_RGB8)
	for y in hh:
		for x in w:
			var xl := posmod(x - 1, w) if wrapx else maxi(x - 1, 0); var xr := posmod(x + 1, w) if wrapx else mini(x + 1, w - 1)
			var nx := (h[y * w + xl] - h[y * w + xr]) * strength
			var ny := (h[mini(y + 1, hh - 1) * w + x] - h[maxi(y - 1, 0) * w + x]) * strength
			var n := Vector3(nx, ny, 1.0).normalized(); img.set_pixel(x, y, Color(n.x * 0.5 + 0.5, n.y * 0.5 + 0.5, n.z * 0.5 + 0.5))
	return img

func tread() -> void:
	var W := 512; var H := 64
	var alb := Image.create(W, H, false, Image.FORMAT_RGB8); var h := PackedFloat32Array(); h.resize(W * H)
	var n := FastNoiseLite.new(); n.seed = 3; n.frequency = 0.4
	for y in H:
		for x in W:
			var v := float(y) / H
			var groove := absf(v - 0.25) < 0.035 or absf(v - 0.5) < 0.04 or absf(v - 0.75) < 0.035   # 3 circumferential grooves
			var bx := fmod(float(x) + (8.0 if v > 0.5 else 0.0), 16.0)
			var sipe := absf(bx - 8.0 - 3.0 * sin(v * 18.0)) < 1.2 and not groove                    # zig-zag lateral sipes between blocks
			var shoulder := v < 0.08 or v > 0.92
			var hgt := 0.0 if groove else (0.35 if sipe else 1.0)
			if shoulder: hgt *= 0.7
			var c := 0.09 + 0.03 * n.get_noise_2d(x, y) + (0.0 if hgt > 0.5 else -0.04)
			alb.set_pixel(x, y, Color(c, c, c * 1.02)); h[y * W + x] = hgt
	print(alb.save_jpg(OUT.path_join("tire_tread.jpg"), 0.9), nmap(h, W, H, 2.5).save_jpg(OUT.path_join("tire_tread_n.jpg"), 0.9))

func wall() -> void:
	var S := 256; var c := S / 2.0
	var alb := Image.create(S, S, false, Image.FORMAT_RGB8); var h := PackedFloat32Array(); h.resize(S * S)
	for y in S:
		for x in S:
			var dx := (x - c) / c; var dy := (y - c) / c; var r := sqrt(dx * dx + dy * dy); var a := atan2(dy, dx)
			var hgt := 0.5; var col := 0.08
			if r > 0.66 and r < 0.98:
				hgt = 0.5 + 0.25 * sin((r - 0.66) / 0.32 * PI)                       # rounded sidewall bulge
				if absf(r - 0.73) < 0.008 or absf(r - 0.93) < 0.008: hgt += 0.15      # moulded rings
				var seg := fmod(a + PI, TAU / 28.0) / (TAU / 28.0)                  # raised "lettering" blocks around the wall
				if r > 0.8 and r < 0.86 and seg > 0.2 and seg < 0.75 and fmod(floor((a + PI) / (TAU / 28.0)), 7.0) < 5.0:
					hgt += 0.12; col = 0.13
			elif r >= 0.98:
				hgt = 0.3
			alb.set_pixel(x, y, Color(col, col, col)); h[y * S + x] = hgt
	print(alb.save_jpg(OUT.path_join("tire_wall.jpg"), 0.9), nmap(h, S, S, 3.0, false).save_jpg(OUT.path_join("tire_wall_n.jpg"), 0.9))

func plate() -> void:
	var W := 256; var H := 128
	var img := Image.create(W, H, false, Image.FORMAT_RGB8)
	var n := FastNoiseLite.new(); n.seed = 9; n.frequency = 0.05
	for y in H:
		for x in W:
			var e := mini(mini(x, W - 1 - x), mini(y, H - 1 - y))
			var base := Color(0.96, 0.95, 0.9).lerp(Color(0.86, 0.9, 0.95), float(y) / H * 0.5)
			if e < 4: base = Color(0.3, 0.33, 0.4)                       # embossed rim
			elif e < 6: base = base * 0.82
			base = base * (0.97 + 0.03 * n.get_noise_2d(x, y))
			var grime := clampf(1.0 - e / 22.0, 0.0, 1.0) * 0.12           # dirt toward the edges
			img.set_pixel(x, y, base * (1.0 - grime))
	for p in [Vector2i(22, 14), Vector2i(W - 23, 14), Vector2i(22, H - 15), Vector2i(W - 23, H - 15)]:   # bolts
		img.fill_rect(Rect2i(p.x - 3, p.y - 3, 7, 7), Color(0.55, 0.56, 0.58)); img.fill_rect(Rect2i(p.x - 1, p.y - 1, 3, 3), Color(0.3, 0.3, 0.32))
	# small palm emblem in the middle (trunk + fronds), the game prints the letters over the rest
	for t in 22:
		var px := 128 + int(sin(t * 0.08) * 3.0); img.fill_rect(Rect2i(px - 1, 96 - t, 3, 1), Color(0.55, 0.42, 0.28))
	for k in 5:
		var ang := -PI * 0.15 - k * PI * 0.17
		for s in 16:
			var fx := 128 + int(cos(ang) * s); var fy := 74 + int(sin(ang) * s * 0.6 + s * s * 0.02)
			img.fill_rect(Rect2i(fx, fy, 2, 2), Color(0.2, 0.55, 0.3)); img.fill_rect(Rect2i(256 - fx, fy, 2, 2), Color(0.2, 0.55, 0.3))
	print(img.save_jpg(OUT.path_join("plate.jpg"), 0.92))

func _init() -> void:
	OUT = ProjectSettings.globalize_path("res://").path_join("../models/tex").simplify_path()
	tread(); wall(); plate(); quit()
