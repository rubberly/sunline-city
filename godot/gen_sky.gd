# Part 2: realistic sky + city skyline reflection cubemaps for the browser game (car paint, glass, wet streets).
# Godot's PhysicalSkyMaterial is rendered from the street at 7 times/weathers into 6 faces each.
# Run (needs a window, not --headless):
#   Godot_v4.7.2-stable_win64_console.exe --path godot --rendering-method mobile --resolution 64x64 --script res://gen_sky.gd
extends SceneTree

const SIZE := 256
# name, game time-of-day (0..1, 0.25 = 6am), overcast
const SETS := [["dawn", 0.255, false], ["morning", 0.33, false], ["noon", 0.5, false], ["afternoon", 0.64, false], ["sunset", 0.742, false], ["overcast", 0.5, true], ["night", 0.02, false]]
# three.js CubeTexture slot order px,nx,py,ny,pz,nz -> view direction + up (three flips X, verified with a labelled test cube)
const VIEWS := [[Vector3(-1,0,0), Vector3.UP], [Vector3(1,0,0), Vector3.UP], [Vector3(0,1,0), Vector3(0,0,-1)], [Vector3(0,-1,0), Vector3(0,0,1)], [Vector3(0,0,1), Vector3.UP], [Vector3(0,0,-1), Vector3.UP]]

var vp: SubViewport; var cam: Camera3D; var sun: DirectionalLight3D; var env: Environment; var sky_mat: PhysicalSkyMaterial
var win_mats: Array = []
var job := 0; var wait := 0; var OUT := ""

func window_tex() -> ImageTexture:
	var img := Image.create(64, 128, false, Image.FORMAT_RGB8)
	img.fill(Color(0.08, 0.09, 0.11))
	for y in range(4, 124, 8):
		for x in range(3, 61, 6):
			var lit := randf() < 0.25
			img.fill_rect(Rect2i(x, y, 4, 5), Color(1.0, 0.82, 0.5) if lit else Color(0.15, 0.17, 0.2))
	return ImageTexture.create_from_image(img)

func _initialize() -> void:
	OUT = ProjectSettings.globalize_path("res://").path_join("../models/sky").simplify_path()
	DirAccess.make_dir_recursive_absolute(OUT)
	seed(7)
	vp = SubViewport.new(); vp.size = Vector2i(SIZE, SIZE); vp.render_target_update_mode = SubViewport.UPDATE_ALWAYS; vp.own_world_3d = true
	root.add_child(vp)
	var w := Node3D.new(); vp.add_child(w)
	env = Environment.new(); env.background_mode = Environment.BG_SKY
	sky_mat = PhysicalSkyMaterial.new(); sky_mat.ground_color = Color(0.25, 0.24, 0.22)
	var sky := Sky.new(); sky.sky_material = sky_mat; sky.radiance_size = Sky.RADIANCE_SIZE_64; env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY; env.tonemap_mode = Environment.TONE_MAPPER_ACES; env.tonemap_exposure = 1.0
	env.fog_enabled = true; env.fog_density = 0.0009; env.fog_sky_affect = 0.0; env.fog_aerial_perspective = 0.6
	var we := WorldEnvironment.new(); we.environment = env; w.add_child(we)
	sun = DirectionalLight3D.new(); w.add_child(sun)
	# ground
	var g := MeshInstance3D.new(); var pm := PlaneMesh.new(); pm.size = Vector2(5000, 5000); g.mesh = pm
	var gm := StandardMaterial3D.new(); gm.albedo_color = Color(0.22, 0.22, 0.23); gm.roughness = 0.95; g.material_override = gm; w.add_child(g)
	# a ring of city buildings on the horizon (windows light up at night)
	for i in 150:
		var a := randf() * TAU; var r := randf_range(160.0, 750.0)
		var bw := randf_range(18.0, 45.0); var bh := randf_range(12.0, 130.0) * (1.0 if r < 450.0 else 0.7)
		var b := MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = Vector3(bw, bh, bw); b.mesh = bm
		b.position = Vector3(cos(a) * r, bh * 0.5, sin(a) * r); b.rotation.y = randf() * TAU
		var m := StandardMaterial3D.new(); var tx := window_tex()
		m.albedo_texture = tx; m.albedo_color = [Color(0.85, 0.82, 0.76), Color(0.62, 0.66, 0.7), Color(0.75, 0.62, 0.52), Color(0.55, 0.6, 0.58)][i % 4]
		m.uv1_scale = Vector3(bw / 12.0, bh / 24.0, 1.0); m.roughness = 0.6; m.metallic = 0.1
		m.emission_enabled = true; m.emission_texture = tx; m.emission = Color(1, 0.85, 0.6); m.emission_energy_multiplier = 0.0
		b.material_override = m; w.add_child(b); win_mats.append(m)
	cam = Camera3D.new(); cam.fov = 90.0; cam.near = 0.1; cam.far = 4000.0; cam.position = Vector3(0, 2.2, 0); w.add_child(cam); cam.current = true
	setup_set(0)

func setup_set(i: int) -> void:
	var s = SETS[i]; var t: float = s[1]; var over: bool = s[2]
	var a := (t - 0.25) * TAU
	var d := Vector3(cos(a) * 0.85, sin(a), 0.45).normalized()   # same sun path as the game's updateSky()
	sun.look_at_from_position(Vector3.ZERO, -d, Vector3.UP if absf(d.y) < 0.99 else Vector3.FORWARD)
	var el := d.y
	var day := clampf(el * 3.0 + 0.25, 0.0, 1.0)
	sun.light_energy = (1.0 + 0.25 * day if el > -0.08 else 0.05) * (0.35 if over else 1.0)  # the physical sky is lit by the sun, keep it bright at dawn/dusk
	sun.light_color = Color(1.0, 0.96, 0.9).lerp(Color(1.0, 0.62, 0.35), exp(-pow(el / 0.25, 2.0)) * 0.9)
	sky_mat.rayleigh_coefficient = 2.0; sky_mat.mie_coefficient = 0.005; sky_mat.turbidity = 10.0; sky_mat.sun_disk_scale = 1.2
	sky_mat.energy_multiplier = 1.0
	if over:
		sky_mat.rayleigh_coefficient = 0.6; sky_mat.mie_coefficient = 0.08; sky_mat.turbidity = 40.0; sky_mat.sun_disk_scale = 0.0; sky_mat.mie_color = Color(0.7, 0.72, 0.75)
	else:
		sky_mat.mie_color = Color(0.69, 0.73, 0.81)
	env.fog_light_color = Color(0.7, 0.75, 0.82) if day > 0.3 else Color(0.25, 0.25, 0.35)
	env.fog_density = 0.002 if over else 0.0009
	var night := 1.0 - day
	env.background_mode = Environment.BG_SKY
	env.fog_enabled = el > -0.08
	if el < -0.08:
		env.background_mode = Environment.BG_COLOR; env.background_color = Color(0.03, 0.045, 0.1)   # moonlit navy night sky
	var dark := clampf((-el - 0.02) * 12.0, 0.0, 1.0)  # windows only light up once the sun is down
	for m in win_mats: m.emission_energy_multiplier = dark * 0.1
	env.tonemap_exposure = 1.0 + (0.35 if absf(el) < 0.1 else 0.0) + dark * 0.4

func _process(_delta: float) -> bool:
	if job >= SETS.size() * 6:
		print("done"); return true
	var si := job / 6; var fi := job % 6
	if wait == 0:
		if fi == 0: setup_set(si)
		var v = VIEWS[fi]
		cam.look_at_from_position(Vector3(0, 2.2, 0), Vector3(0, 2.2, 0) + v[0], v[1])
	wait += 1
	if wait < (90 if fi == 0 else 10): return false  # let shaders compile / sky settle after a change
	var img := vp.get_texture().get_image()
	var p := OUT.path_join("%s_%d.jpg" % [SETS[si][0], fi])
	img.save_jpg(p, 0.88)
	wait = 0; job += 1
	return false
