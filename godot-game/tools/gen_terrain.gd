# Generates terrain16.bin: hills and mountains on every open piece of land, sized by how much open space there is,
# then hydraulic erosion so slopes look like real land (gullies, ridges, smooth valleys).
# Roads, building footprints, dense city cores and water stay flat (they are the "obstacles").
# Output: uint16 per 8 m cell = height * 20 (0.05 m steps), same grid as world.json.
# Run: Godot_v4.7.2-stable_win64_console.exe --headless --path godot-game --script res://tools/gen_terrain.gd
extends SceneTree

var NX := 0
var NZ := 0
var C := 8.0
var X0 := 0.0
var Z0 := 0.0

func cell(x: float, z: float) -> Vector2i:
	return Vector2i(int(round((x - X0) / C)), int(round((z - Z0) / C)))

func stamp_rect(obs: PackedByteArray, x: float, z: float, w: float, d: float, yaw: float, margin: float) -> void:
	var r := (Vector2(w, d).length() * 0.5 + margin)
	var c := cell(x, z); var rc := int(ceil(r / C))
	var cs := cos(yaw); var sn := sin(yaw)
	for j in range(c.y - rc, c.y + rc + 1):
		for i in range(c.x - rc, c.x + rc + 1):
			if i < 0 or j < 0 or i >= NX or j >= NZ: continue
			var px := X0 + i * C - x; var pz := Z0 + j * C - z
			var lx := px * cs - pz * sn; var lz := px * sn + pz * cs
			if absf(lx) <= w * 0.5 + margin and absf(lz) <= d * 0.5 + margin: obs[j * NX + i] = 1

func stamp_seg(obs: PackedByteArray, ax: float, az: float, bx: float, bz: float, r: float) -> void:
	var L := Vector2(bx - ax, bz - az).length(); var n := maxi(1, int(ceil(L / 4.0))); var rc := int(ceil(r / C))
	for s in range(n + 1):
		var c := cell(lerpf(ax, bx, float(s) / n), lerpf(az, bz, float(s) / n))
		for j in range(c.y - rc, c.y + rc + 1):
			for i in range(c.x - rc, c.x + rc + 1):
				if i >= 0 and j >= 0 and i < NX and j < NZ: obs[j * NX + i] = 1

func blur(A: PackedFloat32Array, r: int) -> PackedFloat32Array:
	var T := PackedFloat32Array(); T.resize(A.size()); var B := PackedFloat32Array(); B.resize(A.size())
	for j in NZ:
		var acc := 0.0; var cnt := 0
		for i in range(-r, NX + r):
			if i + r < NX: acc += A[j * NX + i + r]; cnt += 1
			if i - r - 1 >= 0: acc -= A[j * NX + i - r - 1]; cnt -= 1
			if i >= 0 and i < NX: T[j * NX + i] = acc / maxi(cnt, 1)
	for i in NX:
		var acc := 0.0; var cnt := 0
		for j in range(-r, NZ + r):
			if j + r < NZ: acc += T[(j + r) * NX + i]; cnt += 1
			if j - r - 1 >= 0: acc -= T[(j - r - 1) * NX + i]; cnt -= 1
			if j >= 0 and j < NZ: B[j * NX + i] = acc / maxi(cnt, 1)
	return B

# GTA-style road shapes: each countryside road gets a smooth driving profile (blurred land, smoothed along the road,
# grade capped at 9%); within ~6 m of the road the ground takes the road height, then blends back to the hills (banks/cuts)
func road_profiles(W: Dictionary, H: PackedFloat32Array, obs: PackedByteArray) -> void:
	var Hs := blur(blur(H, 6), 6)
	var bestW := PackedFloat32Array(); bestW.resize(H.size())
	var bestH := PackedFloat32Array(); bestH.resize(H.size())
	for pl in W.roads2:
		var pts: Array = []
		for q in range(pl.size() - 1):
			var a := Vector2(pl[q][0], pl[q][1]); var b := Vector2(pl[q + 1][0], pl[q + 1][1]); var L := a.distance_to(b); var n := maxi(1, int(L / 4.0))
			for s in range(n): pts.append(a.lerp(b, float(s) / n))
		pts.append(Vector2(pl[pl.size() - 1][0], pl[pl.size() - 1][1]))
		var hs := PackedFloat32Array(); hs.resize(pts.size())
		for k in pts.size():
			var c := cell(pts[k].x, pts[k].y)
			hs[k] = Hs[clampi(c.y, 0, NZ - 1) * NX + clampi(c.x, 0, NX - 1)] if c.x >= 0 and c.y >= 0 and c.x < NX and c.y < NZ else 0.0
		for _it in 3:   # smooth along the road
			var tmp := hs.duplicate()
			for k in hs.size():
				var acc := 0.0; var cnt := 0
				for o in range(-8, 9):
					var kk := k + o
					if kk >= 0 and kk < hs.size(): acc += tmp[kk]; cnt += 1
				hs[k] = acc / cnt
		for k in range(1, hs.size()): hs[k] = clampf(hs[k], hs[k - 1] - 0.36, hs[k - 1] + 0.36)       # max 9% grade (4 m steps)
		for k in range(hs.size() - 2, -1, -1): hs[k] = clampf(hs[k], hs[k + 1] - 0.36, hs[k + 1] + 0.36)
		for k in pts.size():
			var p: Vector2 = pts[k]; var c := cell(p.x, p.y); var rc := 3
			for j in range(c.y - rc, c.y + rc + 1):
				for i in range(c.x - rc, c.x + rc + 1):
					if i < 0 or j < 0 or i >= NX or j >= NZ: continue
					var kk := j * NX + i
					if obs[kk]: continue
					var d := Vector2(X0 + i * C - p.x, Z0 + j * C - p.y).length()
					var w := 1.0 - smoothstep(6.0, 22.0, d)
					if w > bestW[kk]: bestW[kk] = w; bestH[kk] = hs[k]
	for k in H.size():
		if bestW[k] > 0.0: H[k] = lerpf(H[k], bestH[k], bestW[k])

func dist(D: PackedFloat32Array) -> void:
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

func _init() -> void:
	var t0 := Time.get_ticks_msec()
	var W: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://world.json"))
	var g: Dictionary = W.grid
	C = g.C; X0 = g.x0; Z0 = g.z0; NX = int(g.NX); NZ = int(g.NZ)
	var flags := Marshalls.base64_to_raw(g.flags)
	var n := NX * NZ
	# ---- obstacles: water, roads (+ shoulders), dense downtown / city cores, every building footprint
	var obs := PackedByteArray(); obs.resize(n)
	var half: float = W.downtown.HALF
	for j in NZ:
		for i in NX:
			var k := j * NX + i; var f := flags[k]; var x := X0 + i * C; var z := Z0 + j * C
			var dense := absf(x) < half + 10 and absf(z) < half + 10
			for c in W.cities:
				if x > c.x0 - 10 and x < c.x1 + 10 and z > c.z0 - 10 and z < c.z1 + 10: dense = true
			if (f & 1) == 0 or dense: obs[k] = 1
	# highways stay flat (their decks have fixed heights); countryside roads follow the hills (see road profiles below)
	for s in W.hwy: stamp_seg(obs, s[0], s[1], s[3], s[4], float(s[6]) + 8.0)
	for b in W.built: stamp_rect(obs, b[0], b[1], b[2], b[3], 0.0, 4.0)
	for l in W.lots: stamp_rect(obs, l[1], l[2], l[4], l[5], l[3], 3.0)
	for t in W.towers: stamp_rect(obs, t[0], t[1], t[2], t[3], t[5], 5.0)
	for h in W.houses: stamp_rect(obs, h[0], h[1], h[3], h[4], h[2], 3.0)
	for p in W.publics: stamp_rect(obs, p[1], p[2], p[3], p[4], p[6], 8.0)
	# ---- how open each spot is (cells to the nearest obstacle)
	var D := PackedFloat32Array(); D.resize(n)
	for k in n: D[k] = 0.0 if obs[k] else 1e9
	dist(D)
	# ---- noise: domain-warped rolling hills + ridged mountains, sized by openness
	var hills := FastNoiseLite.new(); hills.seed = 11; hills.frequency = 1.0 / 260.0; hills.fractal_octaves = 5; hills.domain_warp_enabled = true; hills.domain_warp_amplitude = 60.0; hills.domain_warp_frequency = 1.0 / 400.0
	var ridge := FastNoiseLite.new(); ridge.seed = 12; ridge.frequency = 1.0 / 700.0; ridge.fractal_type = FastNoiseLite.FRACTAL_RIDGED; ridge.fractal_octaves = 6; ridge.fractal_gain = 0.5
	var bump := FastNoiseLite.new(); bump.seed = 13; bump.frequency = 1.0 / 40.0; bump.fractal_octaves = 3
	var H := PackedFloat32Array(); H.resize(n)
	for j in NZ:
		for i in NX:
			var k := j * NX + i
			if obs[k] and not ((flags[k] & 1) and (flags[k] & 64)): continue
			var x := X0 + i * C; var z := Z0 + j * C; var f := flags[k]; var d := D[k]
			var edge := smoothstep(0.0, 2.5, d)                         # meets roads / yards / water flat
			var small := 1.2 + 1.2 * bump.get_noise_2d(x, z)            # every open patch gets gentle mounds
			var roll := (hills.get_noise_2d(x, z) * 0.5 + 0.5) * (4.0 + 22.0 * smoothstep(2.0, 14.0, d))
			var r := ridge.get_noise_2d(x, z) * 0.5 + 0.5
			var mtn := pow(r, 2.2) * 120.0 * smoothstep(10.0, 34.0, d)  # mountains only where there is lots of room
			var h := small + roll + mtn
			if f & 32: h *= 0.35      # farmland: gentle
			if f & 8: h *= 0.12       # swamp: nearly flat
			if f & 64: h = minf(h, 1.5 + 1.0 * bump.get_noise_2d(x * 2.0, z * 2.0))   # beaches: low dunes
			H[k] = maxf(0.0, h * edge)
	# ---- existing mountain landmarks from the browser game stay where they are
	for m in W.mtn:
		var mx: float = m[0]; var mz: float = m[1]; var rr: float = m[2]; var mh: float = m[3]
		var c := cell(mx, mz); var rc := int(rr / C) + 2
		for j in range(maxi(0, c.y - rc), mini(NZ, c.y + rc)):
			for i in range(maxi(0, c.x - rc), mini(NX, c.x + rc)):
				var k := j * NX + i
				if obs[k] and (flags[k] & 2): continue
				var dd := Vector2(X0 + i * C - mx, Z0 + j * C - mz).length() / rr
				if dd < 1.0: H[k] = maxf(H[k], mh * pow(1.0 - dd, 1.3) * (1.0 + 0.1 * ridge.get_noise_2d(i * 9.0, j * 9.0)))
	print("noise done ", (Time.get_ticks_msec() - t0) / 1000.0, " s")
	# ---- hydraulic erosion (droplets): carve gullies, deposit in valleys; obstacles never change
	var rng := RandomNumberGenerator.new(); rng.seed = 99
	var drops := 70000
	for dI in drops:
		var px := rng.randf_range(1.0, NX - 2.0); var pz := rng.randf_range(1.0, NZ - 2.0)
		var dx := 0.0; var dz := 0.0; var speed := 1.0; var water := 1.0; var sed := 0.0
		for step in 40:
			var i := int(px); var j := int(pz)
			if i < 1 or j < 1 or i >= NX - 2 or j >= NZ - 2: break
			var k := j * NX + i
			if obs[k] and H[k] <= 0.01: break
			var u := px - i; var v := pz - j
			var h00 := H[k]; var h10 := H[k + 1]; var h01 := H[k + NX]; var h11 := H[k + NX + 1]
			var gx := (h10 - h00) * (1.0 - v) + (h11 - h01) * v
			var gz := (h01 - h00) * (1.0 - u) + (h11 - h10) * u
			dx = dx * 0.3 - gx * 0.7; dz = dz * 0.3 - gz * 0.7
			var len := sqrt(dx * dx + dz * dz)
			if len < 1e-5: break
			dx /= len; dz /= len
			var hOld := h00 * (1.0 - u) * (1.0 - v) + h10 * u * (1.0 - v) + h01 * (1.0 - u) * v + h11 * u * v
			px += dx; pz += dz
			var ni := int(px); var nj := int(pz)
			if ni < 1 or nj < 1 or ni >= NX - 2 or nj >= NZ - 2: break
			var nk := nj * NX + ni; var nu := px - ni; var nv := pz - nj
			var hNew := H[nk] * (1.0 - nu) * (1.0 - nv) + H[nk + 1] * nu * (1.0 - nv) + H[nk + NX] * (1.0 - nu) * nv + H[nk + NX + 1] * nu * nv
			var dh := hNew - hOld
			var cap := maxf(-dh, 0.01) * speed * water * 4.0
			if sed > cap or dh > 0.0:
				var dep := minf(dh, sed) if dh > 0.0 else (sed - cap) * 0.3
				sed -= dep
				if not obs[k]:
					H[k] += dep * (1.0 - u) * (1.0 - v); H[k + 1] += dep * u * (1.0 - v); H[k + NX] += dep * (1.0 - u) * v; H[k + NX + 1] += dep * u * v
			else:
				var ero := minf((cap - sed) * 0.3, -dh)
				if not obs[k]:
					for o in [0, 1, NX, NX + 1]:
						var kk: int = k + o
						if not obs[kk]: H[kk] = maxf(0.0, H[kk] - ero * 0.25)
					sed += ero
			speed = sqrt(maxf(0.0, speed * speed + dh * -4.0))
			water *= 0.98
	print("erosion done ", (Time.get_ticks_msec() - t0) / 1000.0, " s")
	road_profiles(W, H, obs)
	print("road profiles done ", (Time.get_ticks_msec() - t0) / 1000.0, " s")
	var out := PackedByteArray(); out.resize(n * 2)
	var mx := 0.0; var open := 0
	for k in n:
		var hv := clampf(H[k], 0.0, 3000.0); mx = maxf(mx, hv)
		if hv > 0.5: open += 1
		out.encode_u16(k * 2, int(round(hv * 20.0)))
	var fa := FileAccess.open("res://terrain16.bin", FileAccess.WRITE); fa.store_buffer(out); fa.close()
	print("terrain16.bin written: ", NX, "x", NZ, " max ", snapped(mx, 0.1), " m, cells with relief ", open, " (", snapped(100.0 * open / n, 0.1), "%) in ", (Time.get_ticks_msec() - t0) / 1000.0, " s")
	quit()
