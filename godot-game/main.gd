# Sunline City in Godot: builds the island from world.json (exported from the browser game) and lets you walk / fly around.
# Controls: WASD move, Shift run, Space jump, mouse look (click to capture), F toggle fly camera, Esc release mouse.
# Screenshot mode (for testing): godot --path godot-game -- shot=out.png pos=x,y,z look=x,y,z frames=90
extends Node3D

const SEA := -0.6
var W: Dictionary
var C := 8.0
var X0 := 0.0
var Z0 := 0.0
var NX := 0
var NZ := 0
var flags := PackedByteArray()
var H := PackedFloat32Array()
var tex := {}
var player: CharacterBody3D
var cam: Camera3D
var yaw := 0.0
var pitch := -0.25
var fly := false
var grass_mm: MultiMeshInstance3D
var grass_at := Vector3(1e9, 0, 1e9)
var args := {}
var frames := 0

func T(name: String) -> Texture2D:
	if tex.has(name): return tex[name]
	var img := Image.load_from_file(ProjectSettings.globalize_path("res://tex/" + name))
	img.generate_mipmaps()
	var t := ImageTexture.create_from_image(img)
	tex[name] = t
	return t

func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		var kv: PackedStringArray = a.split("=", true, 1)
		if kv.size() == 2: args[kv[0]] = kv[1]
	W = JSON.parse_string(FileAccess.get_file_as_string("res://world.json"))
	var g: Dictionary = W.grid
	C = g.C; X0 = g.x0; Z0 = g.z0; NX = int(g.NX); NZ = int(g.NZ)
	flags = Marshalls.base64_to_raw(g.flags)
	# hills/mountains on every open space (tools/gen_terrain.gd); fall back to the browser's own heights
	var tb := FileAccess.get_file_as_bytes("res://terrain16.bin")
	if tb.size() == NX * NZ * 2:
		var h10 := PackedByteArray(); h10.resize(tb.size())
		for k in NX * NZ: h10.encode_u16(k * 2, int(tb.decode_u16(k * 2) / 2))
		build_heights(h10)
	else:
		build_heights(Marshalls.base64_to_raw(g.h10))
	build_environment()
	build_terrain()
	build_water()
	build_roads()
	build_buildings()
	build_trees()
	build_grass()
	build_player()

# ---------- heights: hills from the browser terrain, mountains, beaches sloping into the sea ----------
func build_heights(h10: PackedByteArray) -> void:
	var n := NX * NZ
	H.resize(n)
	var din := PackedFloat32Array(); din.resize(n)
	var dout := PackedFloat32Array(); dout.resize(n)
	for k in n:
		var land := (flags[k] & 1) == 1
		din[k] = 1e9 if land else 0.0
		dout[k] = 0.0 if land else 1e9
	_dist(din); _dist(dout)
	for k in n:
		var hh := float(h10.decode_u16(k * 2)) / 10.0
		if flags[k] & 1:
			var beach := clampf(din[k] / 3.0, 0.0, 1.0)
			H[k] = lerpf(SEA - 0.4, 0.0, beach) + hh
		else:
			H[k] = SEA - 0.4 - minf(dout[k] * 1.2, 9.0)
	for m in W.mtn:
		var mx: float = m[0]; var mz: float = m[1]; var r: float = m[2]; var mh: float = m[3]
		var ci := int((mx - X0) / C); var cj := int((mz - Z0) / C); var rc := int(r / C) + 2
		for j in range(maxi(0, cj - rc), mini(NZ, cj + rc)):
			for i in range(maxi(0, ci - rc), mini(NX, ci + rc)):
				var x := X0 + i * C; var z := Z0 + j * C
				var d := Vector2(x - mx, z - mz).length() / r
				if d < 1.0:
					var wob := 1.0 + 0.12 * sin(atan2(z - mz, x - mx) * 5.0 + mx) + 0.06 * sin(d * 23.0)
					H[j * NX + i] = maxf(H[j * NX + i], mh * pow(1.0 - d, 1.25) * wob)

func _dist(D: PackedFloat32Array) -> void:
	for j in NZ:
		for i in NX:
			var k := j * NX + i
			if D[k] == 0.0: continue
			var d := D[k]
			if i > 0: d = minf(d, D[k - 1] + 1.0)
			if j > 0: d = minf(d, D[k - NX] + 1.0)
			if i > 0 and j > 0: d = minf(d, D[k - NX - 1] + 1.414)
			if j > 0 and i < NX - 1: d = minf(d, D[k - NX + 1] + 1.414)
			D[k] = d
	for j in range(NZ - 1, -1, -1):
		for i in range(NX - 1, -1, -1):
			var k := j * NX + i
			if D[k] == 0.0: continue
			var d := D[k]
			if i < NX - 1: d = minf(d, D[k + 1] + 1.0)
			if j < NZ - 1: d = minf(d, D[k + NX] + 1.0)
			if i < NX - 1 and j < NZ - 1: d = minf(d, D[k + NX + 1] + 1.414)
			if j < NZ - 1 and i > 0: d = minf(d, D[k + NX - 1] + 1.414)
			D[k] = d

func height_at(x: float, z: float) -> float:
	var fx := (x - X0) / C; var fz := (z - Z0) / C
	var i := clampi(int(fx), 0, NX - 2); var j := clampi(int(fz), 0, NZ - 2)
	var u := clampf(fx - i, 0.0, 1.0); var v := clampf(fz - j, 0.0, 1.0)
	var k := j * NX + i
	return lerpf(lerpf(H[k], H[k + 1], u), lerpf(H[k + NX], H[k + NX + 1], u), v)

func flag_at(x: float, z: float) -> int:
	var i := clampi(int(round((x - X0) / C)), 0, NX - 1); var j := clampi(int(round((z - Z0) / C)), 0, NZ - 1)
	return flags[j * NX + i]

func in_downtown(x: float, z: float) -> bool:
	var half: float = W.downtown.HALF
	return absf(x) < half + 8 and absf(z) < half + 8

func in_city(x: float, z: float) -> bool:
	for c in W.cities:
		if x > c.x0 and x < c.x1 and z > c.z0 and z < c.z1: return true
	return false

# ---------- sky, sun, fog, post ----------
func build_environment() -> void:
	var env := Environment.new()
	var sky := Sky.new(); var sm := PhysicalSkyMaterial.new()   # physically based sky (real-world look)
	sm.rayleigh_coefficient = 2.0; sm.mie_coefficient = 0.006; sm.turbidity = 8.0; sm.ground_color = Color(0.32, 0.31, 0.27); sm.energy_multiplier = 9.0
	sky.sky_material = sm; env.sky = sky; env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color(0.62, 0.67, 0.74); env.ambient_light_energy = 0.75
	env.tonemap_mode = Environment.TONE_MAPPER_ACES; env.tonemap_exposure = 0.92; env.tonemap_white = 6.0
	env.ssao_enabled = true; env.ssao_radius = 1.5; env.ssao_intensity = 1.6
	env.glow_enabled = true; env.glow_intensity = 0.4; env.glow_bloom = 0.04
	env.fog_enabled = true; env.fog_density = 0.00045; env.fog_light_color = Color(0.68, 0.79, 0.93); env.fog_sky_affect = 0.1; env.fog_aerial_perspective = 0.3
	env.adjustment_enabled = true; env.adjustment_saturation = 0.95; env.adjustment_contrast = 1.04
	env.fog_density = 0.00035; env.fog_aerial_perspective = 0.75   # distant hills fade into atmospheric haze like real landscapes
	var we := WorldEnvironment.new(); we.environment = env; add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(deg_to_rad(-48), deg_to_rad(-35), 0)
	sun.light_energy = 1.25; sun.light_color = Color(1.0, 0.96, 0.88)
	sun.shadow_enabled = true; sun.directional_shadow_max_distance = 260.0; sun.shadow_blur = 1.5
	add_child(sun)

# ---------- terrain: chunked mesh, splat in vertex colours (r road, g paved, b sand, a swamp), shader blends by slope ----------
func build_terrain() -> void:
	var noise := FastNoiseLite.new(); noise.frequency = 0.02; noise.fractal_octaves = 4
	var nimg := noise.get_seamless_image(256, 256, false, false, 0.2, true); nimg.generate_mipmaps()
	var mat := ShaderMaterial.new(); mat.shader = load("res://terrain.gdshader")
	mat.set_shader_parameter("grass_tex", T("grass.jpg")); mat.set_shader_parameter("grass_nrm", T("grass_n.jpg"))
	mat.set_shader_parameter("rock_tex", T("rock.jpg")); mat.set_shader_parameter("rock_nrm", T("rock_n.jpg"))
	mat.set_shader_parameter("sand_tex", T("sand.jpg")); mat.set_shader_parameter("sand_nrm", T("sand_n.jpg"))
	mat.set_shader_parameter("paved_tex", T("concrete.jpg")); mat.set_shader_parameter("asphalt_tex", T("asphalt.jpg"))
	mat.set_shader_parameter("noise_tex", ImageTexture.create_from_image(nimg))
	var CH := 48
	for cj in range(0, NZ - 1, CH):
		for ci in range(0, NX - 1, CH):
			var iw := mini(CH, NX - 1 - ci); var jw := mini(CH, NZ - 1 - cj)
			var verts := PackedVector3Array(); var norms := PackedVector3Array(); var cols := PackedColorArray(); var idx := PackedInt32Array()
			var allsea := true
			for j in range(jw + 1):
				for i in range(iw + 1):
					var gi := ci + i; var gj := cj + j; var k := gj * NX + gi
					var x := X0 + gi * C; var z := Z0 + gj * C; var y := H[k]
					if y > SEA - 3.0: allsea = false
					verts.append(Vector3(x, y, z))
					var hl := H[gj * NX + maxi(gi - 1, 0)]; var hr := H[gj * NX + mini(gi + 1, NX - 1)]
					var hd := H[maxi(gj - 1, 0) * NX + gi]; var hu := H[mini(gj + 1, NZ - 1) * NX + gi]
					norms.append(Vector3(hl - hr, 2.0 * C, hd - hu).normalized())
					var f := flags[k]
					var paved := 0.0
					if (f & 1) and (in_downtown(x, z) or in_city(x, z)): paved = 1.0
					elif f & 4: paved = 0.25
					var sand := 1.0 if (f & 64) or ((f & 1) == 0) else 0.0
					cols.append(Color(1.0 if f & 2 else 0.0, paved, sand, 1.0 if f & 8 else 0.0))
			if allsea: continue
			var vw := iw + 1
			for j in jw:
				for i in iw:
					var a := j * vw + i
					idx.append_array([a, a + 1, a + vw, a + 1, a + vw + 1, a + vw])
			var arr := []; arr.resize(Mesh.ARRAY_MAX)
			arr[Mesh.ARRAY_VERTEX] = verts; arr[Mesh.ARRAY_NORMAL] = norms; arr[Mesh.ARRAY_COLOR] = cols; arr[Mesh.ARRAY_INDEX] = idx
			var am := ArrayMesh.new(); am.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arr)
			var mi := MeshInstance3D.new(); mi.mesh = am; mi.material_override = mat; add_child(mi)
	var shape := HeightMapShape3D.new(); shape.map_width = NX; shape.map_depth = NZ; shape.map_data = H
	var body := StaticBody3D.new(); var cs := CollisionShape3D.new(); cs.shape = shape
	cs.scale = Vector3(C, 1.0, C)
	body.position = Vector3(X0 + (NX - 1) * C * 0.5, 0.0, Z0 + (NZ - 1) * C * 0.5)
	body.add_child(cs); add_child(body)

# ---------- ocean ----------
func build_water() -> void:
	var pm := PlaneMesh.new(); pm.size = Vector2(9000, 9000)
	var mat := ShaderMaterial.new(); mat.shader = load("res://water.gdshader"); mat.set_shader_parameter("nrm", T("water_n.jpg"))
	var mi := MeshInstance3D.new(); mi.mesh = pm; mi.material_override = mat; mi.position = Vector3(-450, SEA, 0); add_child(mi)

# ---------- roads ----------
func road_y(p: Vector3, a: Vector3, b: Vector3, t: float) -> float:
	if maxf(a.y, b.y) > 1.0: return lerpf(a.y, b.y, t)
	return height_at(p.x, p.z)

func ribbon(a: Vector3, b: Vector3, width: float, lift: float, st: SurfaceTool) -> void:
	var dir := b - a; dir.y = 0.0
	var L := dir.length()
	if L < 0.01 or not is_finite(L) or L > 6000.0: return
	var side := Vector3(-dir.z, 0, dir.x).normalized() * width * 0.5
	var steps := clampi(int(L / 8.0), 1, 800)
	for s in steps:
		var t0 := float(s) / steps; var t1 := float(s + 1) / steps
		var p0 := a.lerp(b, t0); var p1 := a.lerp(b, t1)
		p0.y = road_y(p0, a, b, t0) + lift; p1.y = road_y(p1, a, b, t1) + lift
		var va := L * t0; var vb := L * t1
		st.set_uv(Vector2(0, va)); st.add_vertex(p0 - side)
		st.set_uv(Vector2(1, va)); st.add_vertex(p0 + side)
		st.set_uv(Vector2(0, vb)); st.add_vertex(p1 - side)
		st.set_uv(Vector2(1, va)); st.add_vertex(p0 + side)
		st.set_uv(Vector2(1, vb)); st.add_vertex(p1 + side)
		st.set_uv(Vector2(0, vb)); st.add_vertex(p1 - side)

func build_roads() -> void:
	var mat := ShaderMaterial.new(); mat.shader = load("res://road.gdshader"); mat.set_shader_parameter("asphalt", T("asphalt.jpg")); mat.set_shader_parameter("asphalt_n", T("asphalt_n.jpg"))
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES); st.set_normal(Vector3.UP)
	var d: Dictionary = W.downtown; var half: float = d.HALF; var cell: float = d.CELL; var road: float = d.ROAD; var n := int(round(2.0 * half / cell))
	for i in range(n + 1):
		var p := -half + i * cell
		ribbon(Vector3(p, 0, -half - road * 0.5), Vector3(p, 0, half + road * 0.5), road, 0.06, st)
		ribbon(Vector3(-half - road * 0.5, 0, p), Vector3(half + road * 0.5, 0, p), road, 0.065, st)
	for pl in W.roads2:
		for q in range(pl.size() - 1):
			ribbon(Vector3(pl[q][0], 0, pl[q][1]), Vector3(pl[q + 1][0], 0, pl[q + 1][1]), 10.0, 0.08, st)
	var deck := StandardMaterial3D.new(); deck.albedo_color = Color(0.62, 0.61, 0.58); deck.roughness = 0.9
	for s in W.hwy:
		var a := Vector3(s[0], s[2], s[1]); var b := Vector3(s[3], s[5], s[4]); var hw: float = s[6]
		ribbon(a, b, hw * 2.0, 0.12, st)
		if maxf(a.y, b.y) > 2.0:
			var L := Vector2(b.x - a.x, b.z - a.z).length()
			var cnt := int(L / 32.0)
			for k in range(cnt + 1):
				var p := a.lerp(b, float(k) / maxf(1.0, cnt))
				var gy := height_at(p.x, p.z)
				if p.y - gy > 2.5:
					var pil := MeshInstance3D.new(); var cm := BoxMesh.new(); cm.size = Vector3(1.6, p.y - gy, 1.6); pil.mesh = cm
					pil.position = Vector3(p.x, gy + (p.y - gy) * 0.5, p.z); pil.material_override = deck; add_child(pil)
	st.generate_tangents()
	var mi := MeshInstance3D.new(); mi.mesh = st.commit(); mi.material_override = mat; add_child(mi)

# ---------- buildings ----------
func facade_mat(kind: String) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_texture = T("facade_%s.jpg" % kind); m.uv1_triplanar = true; m.uv1_world_triplanar = true; m.uv1_scale = Vector3(1.0 / 40.0, 1.0 / 32.0, 1.0 / 40.0)
	m.roughness = 0.35 if kind == "glass" else 0.85; m.metallic = 0.4 if kind == "glass" else 0.0
	return m

func add_box(pos: Vector3, size: Vector3, mat: Material, yaw := 0.0, collide := true) -> void:
	var mi := MeshInstance3D.new(); var bm := BoxMesh.new(); bm.size = size; mi.mesh = bm; mi.material_override = mat
	mi.position = pos; mi.rotation.y = yaw; add_child(mi)
	if collide:
		var sb := StaticBody3D.new(); var cs := CollisionShape3D.new(); var sh := BoxShape3D.new(); sh.size = size; cs.shape = sh
		sb.position = pos; sb.rotation.y = yaw; sb.add_child(cs); add_child(sb)

func build_buildings() -> void:
	var mats := {"glass": facade_mat("glass"), "office": facade_mat("office"), "brick": facade_mat("brick"), "stucco": facade_mat("stucco")}
	var roofm := StandardMaterial3D.new(); roofm.albedo_texture = T("roofgravel.jpg"); roofm.uv1_triplanar = true; roofm.uv1_world_triplanar = true; roofm.uv1_scale = Vector3(0.08, 0.08, 0.08)
	var rng := RandomNumberGenerator.new(); rng.seed = 7
	for b in W.built:
		var x: float = b[0]; var z: float = b[1]; var w: float = b[2]; var d: float = b[3]; var h: float = b[4]
		var gy := height_at(x, z)
		var kind := "brick"
		var r := rng.randf()
		if h > 50: kind = "glass" if r < 0.6 else "office"
		elif h > 24: kind = "office" if r < 0.4 else ("stucco" if r < 0.7 else "brick")
		else: kind = "stucco" if r < 0.6 else "brick"
		add_box(Vector3(x, gy + h * 0.5, z), Vector3(w, h, d), mats[kind])
		add_box(Vector3(x, gy + h + 0.2, z), Vector3(w + 0.4, 0.4, d + 0.4), roofm, 0.0, false)
	for t in W.towers:
		add_box(Vector3(t[0], height_at(t[0], t[1]) + t[4] * 0.5, t[1]), Vector3(t[2], t[4], t[3]), mats.office, t[5])
	for p in W.publics:
		add_box(Vector3(p[1], height_at(p[1], p[2]) + p[5] * 0.5, p[2]), Vector3(p[3], p[5], p[4]), mats.stucco, p[6])
	var houses := []
	for l in W.lots: houses.append([l[1], l[2], l[3], l[4], l[5], l[6], l[0]])
	for hh in W.houses: houses.append([hh[0], hh[1], hh[2], hh[3], hh[4], 6.0 if hh[5] == 2 else 3.4, "house"])
	var wall_mm := MultiMesh.new(); wall_mm.transform_format = MultiMesh.TRANSFORM_3D; wall_mm.use_colors = true; wall_mm.mesh = BoxMesh.new(); wall_mm.instance_count = houses.size()
	var roof_mesh := PrismMesh.new(); roof_mesh.left_to_right = 0.5
	var roof_mm := MultiMesh.new(); roof_mm.transform_format = MultiMesh.TRANSFORM_3D; roof_mm.use_colors = true; roof_mm.mesh = roof_mesh; roof_mm.instance_count = houses.size()
	var wallc := [Color(0.95, 0.92, 0.85), Color(0.91, 0.86, 0.76), Color(0.85, 0.78, 0.66), Color(0.74, 0.8, 0.84), Color(0.96, 0.8, 0.76), Color(0.75, 0.85, 0.82), Color(0.98, 0.9, 0.62)]
	var roofc := [Color(0.42, 0.29, 0.23), Color(0.35, 0.35, 0.36), Color(0.24, 0.29, 0.36), Color(0.48, 0.35, 0.23), Color(0.55, 0.23, 0.16)]
	for k in houses.size():
		var q: Array = houses[k]; var x: float = q[0]; var z: float = q[1]; var yaw: float = q[2]; var w: float = q[3]; var d: float = q[4]; var h: float = q[5]
		var gy := height_at(x, z)
		var basis := Basis(Vector3.UP, yaw)
		wall_mm.set_instance_transform(k, Transform3D(basis.scaled(Vector3(w, h, d)), Vector3(x, gy + h * 0.5, z)))
		wall_mm.set_instance_color(k, wallc[k % wallc.size()] if q[6] == "house" else Color(0.82, 0.8, 0.76))
		var rh := 2.4 if q[6] == "house" else 0.01
		roof_mm.set_instance_transform(k, Transform3D(basis.scaled(Vector3(w + 0.8, rh, d + 1.0)), Vector3(x, gy + h + rh * 0.5, z)))
		roof_mm.set_instance_color(k, roofc[k % roofc.size()])
	var wm := StandardMaterial3D.new(); wm.vertex_color_use_as_albedo = true; wm.roughness = 0.9
	var rm := StandardMaterial3D.new(); rm.vertex_color_use_as_albedo = true; rm.albedo_texture = T("shingles.jpg"); rm.uv1_scale = Vector3(4, 2, 1)
	var a := MultiMeshInstance3D.new(); a.multimesh = wall_mm; a.material_override = wm; add_child(a)
	var rr := MultiMeshInstance3D.new(); rr.multimesh = roof_mm; rr.material_override = rm; add_child(rr)

# ---------- trees ----------
# merge primitive meshes into one mesh with a colour on every vertex (SurfaceTool.append_from drops colours)
func _add_part(st: SurfaceTool, m: PrimitiveMesh, xf: Transform3D, col: Color) -> void:
	var a := m.get_mesh_arrays()
	var v: PackedVector3Array = a[Mesh.ARRAY_VERTEX]; var nn: PackedVector3Array = a[Mesh.ARRAY_NORMAL]; var ix: PackedInt32Array = a[Mesh.ARRAY_INDEX]
	for k in ix:
		st.set_color(col); st.set_normal((xf.basis * nn[k]).normalized()); st.add_vertex(xf * v[k])

func tree_mesh(pine: bool) -> ArrayMesh:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var trunk := CylinderMesh.new(); trunk.top_radius = 0.18; trunk.bottom_radius = 0.3; trunk.height = 3.0; trunk.radial_segments = 6
	_add_part(st, trunk, Transform3D(Basis(), Vector3(0, 1.5, 0)), Color(0.45, 0.31, 0.2))
	if pine:
		for t in 3:
			var c := CylinderMesh.new(); c.top_radius = 0.0; c.bottom_radius = 2.4 - t * 0.6; c.height = 3.2; c.radial_segments = 9
			_add_part(st, c, Transform3D(Basis(), Vector3(0, 3.6 + t * 1.7, 0)), Color(0.08, 0.17, 0.08).lerp(Color(0.13, 0.25, 0.11), t / 2.0))
	else:
		var offs := [Vector3(0, 5.0, 0), Vector3(1.1, 4.4, 0.4), Vector3(-1.0, 4.6, -0.5), Vector3(0.2, 6.0, -0.6)]
		for t in 4:
			var s := SphereMesh.new(); s.radius = 1.8 - t * 0.2; s.height = 3.2 - t * 0.3; s.radial_segments = 10; s.rings = 6
			_add_part(st, s, Transform3D(Basis(), offs[t]), Color(0.16, 0.27, 0.1).lerp(Color(0.26, 0.37, 0.14), t / 3.0))
	return st.commit()

func build_trees() -> void:
	var rng := RandomNumberGenerator.new(); rng.seed = 42
	var pines := []; var oaks := []
	for j in NZ:
		for i in NX:
			var f := flags[j * NX + i]
			if (f & 1) == 0 or (f & 2) or (f & 64) or (f & 32): continue
			var x := X0 + i * C; var z := Z0 + j * C
			if in_downtown(x, z) or in_city(x, z): continue
			var p := 0.07
			if f & 16: p = 0.4
			elif f & 4: p = 0.012
			elif f & 8: p = 0.06
			if rng.randf() > p: continue
			var px := x + rng.randf_range(-3.5, 3.5); var pz := z + rng.randf_range(-3.5, 3.5)
			var y := height_at(px, pz)
			var tr := Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3.ONE * rng.randf_range(0.8, 1.4)), Vector3(px, y - 0.2, pz))
			if (f & 16 and rng.randf() < 0.6) or y > 12.0: pines.append(tr)
			else: oaks.append(tr)
	var mat := ShaderMaterial.new(); mat.shader = load("res://tree.gdshader")
	for pair in [[pines, true], [oaks, false]]:
		var list: Array = pair[0]
		var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = tree_mesh(pair[1]); mm.instance_count = list.size()
		for k in list.size(): mm.set_instance_transform(k, list[k])
		var mmi := MultiMeshInstance3D.new(); mmi.multimesh = mm; mmi.material_override = mat; add_child(mmi)
	print("trees: pines=", pines.size(), " oaks=", oaks.size())

# ---------- grass blades around the player ----------
func build_grass() -> void:
	var st := SurfaceTool.new(); st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rng := RandomNumberGenerator.new(); rng.seed = 3
	for b in 7:
		var a := rng.randf() * TAU; var o := Vector3(rng.randf_range(-0.25, 0.25), 0, rng.randf_range(-0.25, 0.25))
		var s := Vector3(cos(a), 0, sin(a)) * 0.06; var h := rng.randf_range(0.45, 0.8); var lean := Vector3(rng.randf_range(-0.15, 0.15), 0, rng.randf_range(-0.15, 0.15))
		st.set_uv(Vector2(0, 0)); st.add_vertex(o - s); st.set_uv(Vector2(1, 0)); st.add_vertex(o + s); st.set_uv(Vector2(0.5, 1)); st.add_vertex(o + lean + Vector3(0, h, 0))
	st.generate_normals()
	var mm := MultiMesh.new(); mm.transform_format = MultiMesh.TRANSFORM_3D; mm.mesh = st.commit(); mm.instance_count = 14000; mm.visible_instance_count = 0
	var mat := ShaderMaterial.new(); mat.shader = load("res://grass.gdshader")
	grass_mm = MultiMeshInstance3D.new(); grass_mm.multimesh = mm; grass_mm.material_override = mat; grass_mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF; add_child(grass_mm)

func update_grass(center: Vector3) -> void:
	if center.distance_to(grass_at) < 12.0: return
	grass_at = center
	var mm := grass_mm.multimesh; var n := 0; var R := 48.0; var step := 0.85
	var rng := RandomNumberGenerator.new()
	var gx0 := int(floor((center.x - R) / step)); var gz0 := int(floor((center.z - R) / step)); var cnt := int(2.0 * R / step)
	for i in cnt:
		for j in cnt:
			if n >= mm.instance_count: break
			var gx := gx0 + i; var gz := gz0 + j
			rng.seed = hash(Vector2i(gx, gz))
			var x := gx * step + rng.randf() * step; var z := gz * step + rng.randf() * step
			if Vector2(x - center.x, z - center.z).length() > R: continue
			var f := flag_at(x, z)
			if (f & 1) == 0 or (f & 2) or (f & 64) or in_downtown(x, z) or in_city(x, z): continue
			var y := height_at(x, z)
			mm.set_instance_transform(n, Transform3D(Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3.ONE * rng.randf_range(0.7, 1.3)), Vector3(x, y, z)))
			n += 1
	mm.visible_instance_count = n

# ---------- player ----------
func build_player() -> void:
	player = CharacterBody3D.new(); add_child(player)
	var cs := CollisionShape3D.new(); var cap := CapsuleShape3D.new(); cap.radius = 0.35; cap.height = 1.8; cs.shape = cap; cs.position.y = 0.9; player.add_child(cs)
	var body := MeshInstance3D.new(); var cm := CapsuleMesh.new(); cm.radius = 0.32; cm.height = 1.75; body.mesh = cm; body.position.y = 0.9
	var pm := StandardMaterial3D.new(); pm.albedo_color = Color(0.2, 0.22, 0.3); body.material_override = pm; player.add_child(body)
	var head := MeshInstance3D.new(); var hm := SphereMesh.new(); hm.radius = 0.16; hm.height = 0.32; head.mesh = hm; head.position.y = 1.72
	var sk := StandardMaterial3D.new(); sk.albedo_color = Color(0.86, 0.66, 0.52); head.material_override = sk; player.add_child(head)
	var s: Dictionary = W.start
	player.position = Vector3(s.x, height_at(s.x, s.z) + 1.0, s.z)
	cam = Camera3D.new(); cam.far = 3000.0; cam.fov = 70.0; add_child(cam)
	if args.has("pos"):
		var p: PackedStringArray = (args.pos as String).split(",")
		player.position = Vector3(float(p[0]), float(p[1]), float(p[2])); fly = true

func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventMouseButton and e.pressed: Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	if e is InputEventKey and e.pressed and e.physical_keycode == KEY_ESCAPE: Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	if e is InputEventKey and e.pressed and not e.echo and e.physical_keycode == KEY_F: fly = not fly
	if e is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		yaw -= e.relative.x * 0.003; pitch = clampf(pitch - e.relative.y * 0.003, -1.3, 0.6)

func _physics_process(dt: float) -> void:
	if args.has("pos"): return
	var inp := Vector2(float(Input.is_physical_key_pressed(KEY_D)) - float(Input.is_physical_key_pressed(KEY_A)), float(Input.is_physical_key_pressed(KEY_S)) - float(Input.is_physical_key_pressed(KEY_W)))
	var fwd := Vector3(-sin(yaw), 0, -cos(yaw)); var right := Vector3(cos(yaw), 0, -sin(yaw))
	var sp := 14.0 if Input.is_physical_key_pressed(KEY_SHIFT) else 5.0
	if fly:
		var v := (fwd * -inp.y + right * inp.x) * sp * 6.0
		v.y = (float(Input.is_physical_key_pressed(KEY_SPACE)) - float(Input.is_physical_key_pressed(KEY_CTRL))) * sp * 3.0
		player.position += v * dt
		return
	var wish := (fwd * -inp.y + right * inp.x).normalized() * sp
	player.velocity.x = wish.x; player.velocity.z = wish.z
	if player.is_on_floor():
		if Input.is_physical_key_pressed(KEY_SPACE): player.velocity.y = 6.0
	else:
		player.velocity.y -= 20.0 * dt
	player.move_and_slide()
	if wish.length() > 0.1: player.rotation.y = lerp_angle(player.rotation.y, atan2(wish.x, wish.z), 0.2)

func _process(_dt: float) -> void:
	var target := player.position + Vector3(0, 1.6, 0)
	if args.has("look"):
		var l: PackedStringArray = (args.look as String).split(",")
		cam.position = player.position; cam.look_at(Vector3(float(l[0]), float(l[1]), float(l[2])))
	elif fly:
		cam.position = player.position + Vector3(0, 1.7, 0); cam.rotation = Vector3(pitch, yaw, 0)
	else:
		var back := Vector3(sin(yaw) * cos(pitch), -sin(pitch) + 0.15, cos(yaw) * cos(pitch)) * 5.5
		cam.position = target + back; cam.look_at(target)
	for ch in player.get_children():
		if ch is MeshInstance3D: ch.visible = not fly
	update_grass(player.position)
	frames += 1
	if args.has("shot") and frames == int(args.get("frames", "90")):
		var img := get_viewport().get_texture().get_image()
		img.save_png(args.shot); print("shot saved ", args.shot); get_tree().quit()
