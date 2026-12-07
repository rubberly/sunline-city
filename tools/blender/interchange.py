# Turns the user's Hitem3D interchange scan (hitem3d (6).glb, converted to OBJ by glb2obj.py) into a clean, drivable
# Sunline City landmark. The scan is only used as a survey: its drivable deck tops are sampled into a layered height grid,
# and the visible model is rebuilt from that grid (smooth asphalt decks, concrete barriers and fascia, edge lines, pillars),
# which holds up far better close up than the blotchy photo-scan mesh.
#   blender --background --factory-startup --python tools/blender/interchange.py -- _t/h6obj/car.obj models/ix [preview_dir]
# Writes models/ix/interchange.glb (materials asphalt, concrete, line) and models/ix/ix.bin (physics grid, game space:
# header int32 NX, NZ, K, then float32 x0, z0, C, then uint16 heights cm+1 [K][NZ][NX], 0 = no deck).
import bpy, bmesh, sys, os, math, struct
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT = args[0], args[1]; PREV = args[2] if len(args) > 2 else None
os.makedirs(OUT, exist_ok=True)
SIZE = 440.0          # metres across (longest side)
C = 1.0               # physics grid cell
VC = 3                # visual mesh = every VC-th cell
DECK_T = 1.4          # deck thickness
WALL_H = 1.0
MAX_HALF = 14.0       # wider than ~28 m is not a road (roofs, plazas, ground plate)

bpy.ops.wm.read_factory_settings(use_empty=True)
CACHE = os.path.join(OUT, '..', '..', '_t', 'ix_survey.npz')
if os.path.exists(CACHE) and '--fresh' not in args:
    Z = np.load(CACHE, allow_pickle=True)
    nodes = [list(x) for x in Z['nodes']]; H = Z['H']; ok = Z['ok']; comp = Z['comp']; dist = Z['dist']
    gx0, gz0, NX, NZ = float(Z['gx0']), float(Z['gz0']), int(Z['NX']), int(Z['NZ']); N = len(nodes); o = None
    print('SURVEY from cache', N)
else:
  exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'interchange_survey.py'), encoding='utf8').read())
  np.savez(CACHE, nodes=np.array(nodes, dtype=object), H=H, ok=ok, comp=comp, dist=dist, gx0=gx0, gz0=gz0, NX=NX, NZ=NZ)

# ---- on/off ramps: the scan's decks all stop ~3.5 m up (they ended at the model's base plate), so nothing reached the
# ground. Pick a few low deck edges with a clear corridor and run a straight 10 m-wide ramp from each down to the ground.
# They join the deck's component, so the mesh, barriers (open at the foot) and physics grid treat them as normal road.
PAD = 90                                   # grid grows by this many cells on every side so ramps fit
for nd in nodes: nd[0] += PAD; nd[1] += PAD
gx0 -= PAD * C; gz0 -= PAD * C; NX += 2 * PAD; NZ += 2 * PAD
H = np.array(H, dtype=float); ok = np.array(ok, dtype=bool); comp = np.array(comp); dist = np.array(dist, dtype=float)
at = {}
for k, nd in enumerate(nodes): at.setdefault((nd[0], nd[1]), []).append(k)
def occ(i, j): return [H[k] for k in at.get((i, j), []) if ok[k]]
ROAD_T = np.array([70.0, -280.0])          # nearest city road, relative to the stack centre (game x, z)
GRADE, HW = 0.075, 5
cands = []
for k in range(len(nodes)):
    if not ok[k] or dist[k] > 0 or H[k] > 5.0: continue
    i, j, c, h0 = nodes[k][0], nodes[k][1], comp[k], H[k]
    si = sj = n = 0
    for a in range(-7, 8):
        for b in range(-7, 8):
            for k2 in at.get((i + a, j + b), []):
                if ok[k2] and comp[k2] == c and abs(H[k2] - h0) < 1.5: si += a; sj += b; n += 1
    if n < 40: continue
    v = -np.array([si / n, sj / n]); ln = np.linalg.norm(v)
    if ln < 1.2: continue
    ang = round(math.atan2(v[1], v[0]) / (math.pi / 8)) * (math.pi / 8); d = np.array([math.cos(ang), math.sin(ang)]); pp = np.array([-d[1], d[0]])
    # the deck behind the edge must be road-wide
    if any(not any(abs(hh - h0) < 0.8 for hh in occ(int(round(i - d[0] * 3 + pp[0] * s_)), int(round(j - d[1] * 3 + pp[1] * s_)))) for s_ in range(-4, 5)): continue
    L = int(math.ceil(h0 / GRADE)) + 3; clear = True
    for t in range(1, L + 6):
        hr = max(0.0, h0 * (1 - t / L))
        for s_ in range(-HW - 2, HW + 3):
            ci, cj = int(round(i + d[0] * t + pp[0] * s_)), int(round(j + d[1] * t + pp[1] * s_))
            for hh in occ(ci, cj):
                if t <= 2 and abs(hh - h0) < 0.6: continue
                if hh > hr - 2.0 and hh < hr + 6.5: clear = False; break
            if not clear: break
        if not clear: break
    if not clear: continue
    gx, gz = gx0 + (i + 0.5) * C, gz0 + (j + 0.5) * C
    tg = ROAD_T - np.array([gx, gz]); tn = tg / (np.linalg.norm(tg) + 1e-9)
    cands.append((h0 * 6 - 30 * float(d @ tn) + np.linalg.norm(tg) / 25, k, d, pp, L, gx, gz))
cands.sort(key=lambda x: x[0]); exits = []
for cd in cands:
    if all(math.hypot(cd[5] - e[5], cd[6] - e[6]) > 110 for e in exits): exits.append(cd)
    if len(exits) >= 4: break
RAMPS = []
for sc, k, d, pp, L, gx, gz in exits:
    i, j, c, h0 = nodes[k][0], nodes[k][1], comp[k], H[k]; added = 0
    for t2 in range(0, 2 * L + 1):
        t = t2 / 2; hr = max(0.03, h0 - (h0 - 0.03) * (t / L))
        for s2 in range(-2 * HW, 2 * HW + 1):
            s_ = s2 / 2; ci, cj = int(round(i + d[0] * t + pp[0] * s_)), int(round(j + d[1] * t + pp[1] * s_))
            if any(abs(H[k2] - hr) < 0.7 for k2 in at.get((ci, cj), []) if ok[k2]): continue
            nodes.append([ci, cj, hr]); H = np.append(H, hr); ok = np.append(ok, True); comp = np.append(comp, c); dist = np.append(dist, HW - abs(s_))
            at.setdefault((ci, cj), []).append(len(nodes) - 1); added += 1
    fx, fz = gx + d[0] * L, gz + d[1] * L
    RAMPS.append((round(gx, 1), round(gz, 1), round(fx, 1), round(fz, 1), round(float(h0), 2)))
    print('RAMP from', round(gx), round(gz), 'h', round(float(h0), 1), 'dir', round(math.degrees(math.atan2(d[1], d[0]))), 'len', L, 'foot', round(fx), round(fz), 'cells', added)
N = len(nodes)
with open(os.path.join(OUT, 'ramps.json'), 'w') as f:   # game: connect each foot to the road network
    import json; json.dump([{'x': r[0], 'z': r[1], 'fx': r[2], 'fz': r[3], 'h': r[4]} for r in RAMPS], f)

# ---- physics grid
per = {}
for k in range(N):
    if ok[k]: per.setdefault((nodes[k][0], nodes[k][1]), []).append(H[k])
K = max(len(v) for v in per.values())
A = np.zeros((K, NZ, NX), np.uint16)
for (i, j), hs in per.items():
    for li, h in enumerate(sorted(hs)): A[li, j, i] = int(round(h * 100)) + 1
with open(os.path.join(OUT, 'ix.bin'), 'wb') as f:   # server.js gzips it on the wire
    f.write(struct.pack('<3i3f', NX, NZ, K, gx0, gz0, C)); f.write(A.tobytes())
print('IXBIN', NX, NZ, K, os.path.getsize(os.path.join(OUT, 'ix.bin')))

# ---- visible model, rebuilt from the grid
if o is not None: bpy.data.objects.remove(o, do_unlink=True)
mats = {}
for nm, rgb in (('asphalt', (0.12, 0.12, 0.13)), ('concrete', (0.55, 0.54, 0.5)), ('line', (0.9, 0.9, 0.85))):
    m = bpy.data.materials.new(nm); m.use_nodes = True; m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*rgb, 1); mats[nm] = m
ML = ['asphalt', 'concrete', 'line']
def gpos(i, j, h): return Vector((gx0 + (i + 0.5) * C, -(gz0 + (j + 0.5) * C), h))   # Blender coords
bm = bmesh.new(); vid = {}
for k in range(N):
    i, j = nodes[k][0], nodes[k][1]
    if ok[k] and i % VC == 0 and j % VC == 0:
        vid[k] = bm.verts.new(gpos(i, j, H[k]))
def find(i, j, c, h):
    for k2 in at.get((i, j), []):
        if ok[k2] and comp[k2] == c and abs(H[k2] - h) < 0.7 * VC + 0.5 and k2 in vid: return k2
    return None
made = set()
for k, v in list(vid.items()):
    i, j = nodes[k][0], nodes[k][1]; c = comp[k]
    a = find(i + VC, j, c, H[k]); b = find(i + VC, j + VC, c, H[k]); d = find(i, j + VC, c, H[k])
    quad = [x for x in (k, a, b, d) if x is not None]
    if len(quad) >= 3:
        key = tuple(sorted(quad))
        if key in made: continue
        made.add(key)
        try: bm.faces.new([vid[x] for x in quad])
        except ValueError: pass
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    if f.normal.z < 0: f.normal_flip()
# smooth the stair-stepped outline
for it in range(8):
    newp = {}
    for v in bm.verts:
        if v.is_boundary:
            nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if len(nb) == 2: newp[v] = v.co * 0.5 + (nb[0].co + nb[1].co) * 0.25
    for v, p in newp.items(): v.co = p
for f in bm.faces: f.material_index = 0
# outward direction at each boundary vertex
outn = {}
for e in bm.edges:
    if not e.is_boundary: continue
    f = e.link_faces[0]; a, b = e.verts; t = (b.co - a.co); t.z = 0
    nrm = Vector((t.y, -t.x, 0)).normalized()
    mid = (a.co + b.co) / 2
    if (mid - f.calc_center_median()).xy.dot(nrm.xy) < 0: nrm = -nrm
    for v in (a, b): outn[v] = outn.get(v, Vector()) + nrm
for v in outn: outn[v].z = 0; outn[v].normalize()
bedges = [e for e in bm.edges if e.is_boundary]
deck_faces = list(bm.faces)
# underside
under = {}
for v in list(bm.verts): under[v] = bm.verts.new(v.co - Vector((0, 0, DECK_T)))
for f in deck_faces:
    try: nf = bm.faces.new([under[v] for v in reversed(f.verts)]); nf.material_index = 1
    except ValueError: pass
def quad(p, mi):
    try: f = bm.faces.new([bm.verts.new(x) for x in p]); f.material_index = mi
    except ValueError: pass
for e in bedges:
    a, b = e.verts
    # keep edge order so the outer wall faces outward
    f = e.link_faces[0]
    loop = [l for l in f.loops if l.edge == e][0]
    if loop.vert != a: a, b = b, a
    if a.co.z < 0.9 and b.co.z < 0.9: continue   # ramp foot: open, so you can drive on/off
    na, nb_ = outn[a] * 0.35, outn[b] * 0.35; up = Vector((0, 0, WALL_H)); dn = Vector((0, 0, -DECK_T))
    quad([b.co, a.co, a.co + up, b.co + up], 1)                                 # inner face of the barrier
    quad([a.co + na + dn, b.co + nb_ + dn, b.co + nb_ + up, a.co + na + up], 1)    # outer face + fascia
    quad([a.co + up, a.co + na + up, b.co + nb_ + up, b.co + up], 1)              # barrier top
    quad([a.co + dn, b.co + dn, b.co + nb_ + dn, a.co + na + dn], 1)              # under the fascia
    ia, ib = -outn[a], -outn[b]; lz = Vector((0, 0, 0.035))
    quad([a.co + ia * 0.75 + lz, b.co + ib * 0.75 + lz, b.co + ib * 0.95 + lz, a.co + ia * 0.95 + lz], 2)   # white edge line
# pillars under the flyovers, spaced along each deck's middle
pil = []
order = sorted([k for k in range(N) if ok[k] and H[k] > 5 and dist[k] >= 3], key=lambda k: -dist[k])
for k in order:
    i, j = nodes[k][0], nodes[k][1]
    if any((i - a) ** 2 + (j - b) ** 2 < 30 ** 2 and abs(H[k] - hb) < 3 for a, b, hb in pil): continue
    # nothing else right under this spot (another deck) -> pillar reaches the ground
    if any(h < H[k] - 2 for h in per.get((i, j), [])): continue   # another deck underneath: no pillar through it
    base = 0.0
    if H[k] - DECK_T - base < 2: continue
    pil.append((i, j, H[k]))
    c = gpos(i, j, 0)
    for (r, z0_, z1_) in ((0.9, base, H[k] - DECK_T - 0.5), (1.7, H[k] - DECK_T - 0.6, H[k] - DECK_T)):
        ring0 = [bm.verts.new((c.x + r * math.cos(a), c.y + r * math.sin(a), z0_)) for a in [2 * math.pi * t / 16 for t in range(16)]]
        ring1 = [bm.verts.new((v.co.x, v.co.y, z1_)) for v in ring0]
        for t in range(16):
            u = (t + 1) % 16
            try: f = bm.faces.new([ring0[t], ring0[u], ring1[u], ring1[t]]); f.material_index = 1
            except ValueError: pass
print('PILLARS', len(pil))
me = bpy.data.meshes.new('interchange'); bm.to_mesh(me); bm.free()
for nm in ML: me.materials.append(mats[nm])
uvl = me.uv_layers.new(name='UVMap')
for poly in me.polygons:
    poly.use_smooth = poly.material_index == 0
    for li in poly.loop_indices:
        co = me.vertices[me.loops[li].vertex_index].co
        uvl.data[li].uv = (co.x / 6, co.y / 6) if poly.material_index != 1 else ((co.x + co.y) / 4, co.z / 4)
ob = bpy.data.objects.new('interchange', me); bpy.context.scene.collection.objects.link(ob)
try: me.set_sharp_from_angle(angle=math.radians(35))
except Exception: pass
print('TRIS', sum(len(p.vertices) - 2 for p in me.polygons))
bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True)
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, 'interchange.glb'), export_format='GLB', use_selection=True, export_apply=True, export_yup=True)
print('IX_OK', os.path.getsize(os.path.join(OUT, 'interchange.glb')))

if PREV:
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT'
    sc.render.resolution_x, sc.render.resolution_y = 1400, 700
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    bpy.ops.object.light_add(type='SUN', rotation=(0.8, 0.3, 0.9)); bpy.context.object.data.energy = 3
    bpy.ops.mesh.primitive_plane_add(size=900, location=(0, 0, 0))
    gm = bpy.data.materials.new('g'); gm.use_nodes = True; gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.25, 0.32, 0.18, 1); bpy.context.object.data.materials.append(gm)
    hh = max(p[2] for p in pil) if pil else 30
    for nm, loc, look in (('wide', (330, -330, 260), (0, 0, 0)), ('low', (120, -160, 25), (0, 0, 15)), ('deck', (gpos(*pil[0][:2], 0).x + 30, gpos(*pil[0][:2], 0).y - 30, pil[0][2] + 6) if pil else (60, -60, 30), (gpos(*pil[0][:2], 0).x, gpos(*pil[0][:2], 0).y, pil[0][2]) if pil else (0, 0, 10))):
        bpy.ops.object.camera_add(location=loc); cam = bpy.context.object
        cam.rotation_euler = (Vector(look) - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 30; cam.data.clip_end = 3000; sc.camera = cam
        sc.render.filepath = os.path.join(os.path.abspath(PREV), 'ix_' + nm + '.png'); bpy.ops.render.render(write_still=True)
    print('PREVIEW_OK')
