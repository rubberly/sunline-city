# Part 1: seamless realistic surface textures (albedo + normal) for the browser game.
# Run: Godot_v4.7.2-stable_win64_console.exe --headless --path godot --script res://gen_surfaces.gd
extends SceneTree

const S := 512
var OUT := ""

func noise(seed: int, freq: float, type := FastNoiseLite.TYPE_SIMPLEX_SMOOTH, fractal := FastNoiseLite.FRACTAL_FBM, oct := 4) -> Image:
	var n := FastNoiseLite.new()
	n.seed = seed; n.frequency = freq; n.noise_type = type; n.fractal_type = fractal; n.fractal_octaves = oct
	return n.get_seamless_image(S, S, false, false, 0.15, true)

func cell(seed: int, freq: float) -> Image:
	var n := FastNoiseLite.new()
	n.seed = seed; n.frequency = freq; n.noise_type = FastNoiseLite.TYPE_CELLULAR
	n.cellular_return_type = FastNoiseLite.RETURN_DISTANCE; n.fractal_type = FastNoiseLite.FRACTAL_NONE
	return n.get_seamless_image(S, S, false, false, 0.15, true)

func v(img: Image, x: int, y: int) -> float:
	return img.get_pixel(posmod(x, S), posmod(y, S)).r

# height map -> tangent-space normal map (OpenGL / three.js convention), wrapping at the edges so it tiles
func normal_from(h: PackedFloat32Array, strength: float) -> Image:
	var img := Image.create(S, S, false, Image.FORMAT_RGB8)
	for y in S:
		for x in S:
			var l := h[y * S + posmod(x - 1, S)]; var r := h[y * S + posmod(x + 1, S)]
			var u := h[posmod(y - 1, S) * S + x]; var d := h[posmod(y + 1, S) * S + x]
			var nx := (l - r) * strength; var ny := (d - u) * strength
			var n := Vector3(nx, ny, 1.0).normalized()
			img.set_pixel(x, y, Color(n.x * 0.5 + 0.5, n.y * 0.5 + 0.5, n.z * 0.5 + 0.5))
	return img

func save(name: String, img: Image, png := false) -> void:
	var p := OUT + "/" + name
	var err := img.save_png(p) if png else img.save_jpg(p, 0.86)
	print("saved ", p, " err=", err)

func asphalt() -> void:
	var tone := noise(11, 0.004); var agg := cell(12, 0.09); var grain := noise(13, 0.45, FastNoiseLite.TYPE_VALUE, FastNoiseLite.FRACTAL_NONE, 1)
	var crack := noise(14, 0.006, FastNoiseLite.TYPE_SIMPLEX_SMOOTH, FastNoiseLite.FRACTAL_RIDGED, 3); var stain := noise(15, 0.003)
	var alb := Image.create(S, S, false, Image.FORMAT_RGB8); var h := PackedFloat32Array(); h.resize(S * S)
	for y in S:
		for x in S:
			var t := tone.get_pixel(x, y).r; var a := agg.get_pixel(x, y).r; var g := grain.get_pixel(x, y).r
			var c := crack.get_pixel(x, y).r; var s := stain.get_pixel(x, y).r
			var b := 0.19 + 0.06 * (t - 0.5) + 0.05 * (g - 0.5)
			var chip := clampf((0.35 - a) * 3.0, 0.0, 1.0)  # light stone chips in the asphalt
			b += chip * 0.09
			var k := clampf((c - 0.86) * 9.0, 0.0, 1.0)     # thin cracks
			b *= 1.0 - 0.45 * k
			var oil := clampf((s - 0.72) * 4.0, 0.0, 1.0)
			b *= 1.0 - 0.3 * oil
			alb.set_pixel(x, y, Color(b * 0.97, b * 0.99, b * 1.05))
			h[y * S + x] = chip * 0.6 + g * 0.35 - k * 0.9
	save("asphalt.jpg", alb); save("asphalt_n.jpg", normal_from(h, 2.2))

func concrete() -> void:
	var tone := noise(21, 0.005); var grain := noise(22, 0.5, FastNoiseLite.TYPE_VALUE, FastNoiseLite.FRACTAL_NONE, 1)
	var pits := cell(23, 0.12); var stain := noise(24, 0.004)
	var alb := Image.create(S, S, false, Image.FORMAT_RGB8); var h := PackedFloat32Array(); h.resize(S * S)
	for y in S:
		for x in S:
			var t := tone.get_pixel(x, y).r; var g := grain.get_pixel(x, y).r; var p := pits.get_pixel(x, y).r; var s := stain.get_pixel(x, y).r
			var b := 0.74 + 0.07 * (t - 0.5) + 0.05 * (g - 0.5)
			var pit := clampf((0.08 - p) * 10.0, 0.0, 1.0)
			b -= pit * 0.12
			b *= 1.0 - 0.18 * clampf((s - 0.7) * 3.5, 0.0, 1.0)
			var e := mini(mini(x, S - 1 - x), mini(y, S - 1 - y))  # slab seam at the texture edge
			var seam := clampf(1.0 - float(e) / 5.0, 0.0, 1.0)
			b *= 1.0 - 0.35 * seam
			alb.set_pixel(x, y, Color(b * 1.0, b * 0.98, b * 0.94))
			h[y * S + x] = g * 0.25 - pit * 0.6 - seam * 1.2
	save("concrete.jpg", alb); save("concrete_n.jpg", normal_from(h, 2.0))

func grass() -> void:
	var clump := noise(31, 0.012); var blades := noise(32, 0.35, FastNoiseLite.TYPE_VALUE, FastNoiseLite.FRACTAL_NONE, 1)
	var dry := noise(33, 0.004); var dirt := noise(34, 0.006); var fine := noise(35, 0.09)
	var alb := Image.create(S, S, false, Image.FORMAT_RGB8); var h := PackedFloat32Array(); h.resize(S * S)
	for y in S:
		for x in S:
			var c := clump.get_pixel(x, y).r; var b := blades.get_pixel(x, y).r; var dr := dry.get_pixel(x, y).r; var di := dirt.get_pixel(x, y).r; var f := fine.get_pixel(x, y).r
			var col := Color(0.30, 0.47, 0.20).lerp(Color(0.40, 0.58, 0.26), c).lerp(Color(0.62, 0.62, 0.34), clampf((dr - 0.62) * 2.5, 0.0, 0.8))
			col = col * (0.82 + 0.36 * b) * (0.9 + 0.2 * f)
			var bare := clampf((di - 0.8) * 5.0, 0.0, 1.0)
			col = col.lerp(Color(0.42, 0.34, 0.24) * (0.85 + 0.3 * b), bare * 0.8)
			alb.set_pixel(x, y, Color(col.r, col.g, col.b))
			h[y * S + x] = b * 0.7 + c * 0.3 - bare * 0.4
	save("grass.jpg", alb); save("grass_n.jpg", normal_from(h, 1.6))

func sand() -> void:
	var warp := noise(41, 0.006); var grain := noise(42, 0.6, FastNoiseLite.TYPE_VALUE, FastNoiseLite.FRACTAL_NONE, 1); var tone := noise(43, 0.004)
	var alb := Image.create(S, S, false, Image.FORMAT_RGB8); var h := PackedFloat32Array(); h.resize(S * S)
	for y in S:
		for x in S:
			var w := warp.get_pixel(x, y).r; var g := grain.get_pixel(x, y).r; var t := tone.get_pixel(x, y).r
			var rip := sin((float(y) / S) * TAU * 18.0 + w * 6.0) * 0.5 + 0.5   # wind ripples, 18 per tile so it wraps
			var b := 0.86 + 0.05 * (t - 0.5) + 0.06 * (g - 0.5) - 0.04 * rip
			alb.set_pixel(x, y, Color(b * 0.98, b * 0.88, b * 0.66))
			h[y * S + x] = rip * 0.8 + g * 0.3
	save("sand.jpg", alb); save("sand_n.jpg", normal_from(h, 1.4))

func _init() -> void:
	OUT = ProjectSettings.globalize_path("res://").path_join("../models/tex").simplify_path()
	DirAccess.make_dir_recursive_absolute(OUT)
	var t0 := Time.get_ticks_msec()
	asphalt(); concrete(); grass(); sand()
	print("done in ", (Time.get_ticks_msec() - t0) / 1000.0, " s")
	quit()
