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
bpy.ops.wm.obj_import(filepath=SRC)
o = [x for x in bpy.context.scene.objects if x.type == 'MESH'][0]
bpy.context.view_layer.objects.active = o
md = o.modifiers.new('d', 'DECIMATE'); md.ratio = 0.25; bpy.ops.object.modifier_apply(modifier='d')
bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
n = len(o.data.vertices); V = np.empty(n * 3); o.data.vertices.foreach_get('co', V); V = V.reshape(n, 3)
mn, mx = V.min(0), V.max(0)
s = SIZE / max(mx[0] - mn[0], mx[1] - mn[1])
V = (V - np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]])) * s
o.data.vertices.foreach_set('co', V.ravel()); o.data.update()
print('SCALE', round(s, 1), 'height', round(V[:, 2].max(), 1))
bvh = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())

# ---- survey: every upward-facing surface in every 1 m column (game x = bx, game z = -by)
gx0, gx1 = V[:, 0].min(), V[:, 0].max(); gz0, gz1 = -V[:, 1].max(), -V[:, 1].min()
NX = int((gx1 - gx0) / C) + 1; NZ = int((gz1 - gz0) / C) + 1
top = V[:, 2].max() + 5
cols = {}; lowest = np.full((NZ, NX), np.nan)
for j in range(NZ):
    gz = gz0 + (j + 0.5) * C
    for i in range(NX):
        gx = gx0 + (i + 0.5) * C
        org = Vector((gx, -gz, top)); hs = []
        for _ in range(12):
            loc, nor, idx, d = bvh.ray_cast(org, Vector((0, 0, -1)))
            if loc is None: break
            if nor.z > 0.8: hs.append(loc.z)
            org = Vector((gx, -gz, loc.z - 0.15))
        if hs:
            lowest[j, i] = hs[-1]; cols[(i, j)] = hs
vals = lowest[~np.isnan(lowest)]
hist, edges = np.histogram(vals, bins=200)
G = float(edges[np.argmax(hist)] + (edges[1] - edges[0]) / 2)
print('COLUMNS', len(cols), 'ground', round(G, 2), 'grid', NX, NZ)

# ---- nodes: deck tops above the ground plate, linked to same-height neighbours
nodes = []; at = {}
for (i, j), hs in cols.items():
    for h in hs:
        if h > G + 0.3:
            at.setdefault((i, j), []).append(len(nodes)); nodes.append([i, j, h - G])
N = len(nodes); H = np.array([nd[2] for nd in nodes])
nbr = [[] for _ in range(N)]
for k, (i, j, h) in enumerate(nodes):
    for di, dj in ((1, 0), (0, 1)):
        for k2 in at.get((i + di, j + dj), []):
            if abs(H[k2] - h) < 0.7: nbr[k].append(k2); nbr[k2].append(k)
# distance to the deck edge (BFS from nodes missing a neighbour); wide cores + their surroundings are not road
dist = np.full(N, 1e9); fr = [k for k in range(N) if len(nbr[k]) < 4]
for k in fr: dist[k] = 0
q = list(fr); qi = 0
while qi < len(q):
    k = q[qi]; qi += 1
    for k2 in nbr[k]:
        if dist[k2] > dist[k] + 1: dist[k2] = dist[k] + 1; q.append(k2)
alive = np.ones(N, bool); wide = [k for k in range(N) if dist[k] > MAX_HALF]
dd = {k: 0 for k in wide}; q = list(wide); qi = 0
while qi < len(q):
    k = q[qi]; qi += 1; alive[k] = False
    if dd[k] >= MAX_HALF + 1: continue
    for k2 in nbr[k]:
        if k2 not in dd: dd[k2] = dd[k] + 1; q.append(k2)
for k in range(N): nbr[k] = [k2 for k2 in nbr[k] if alive[k2]]
# components; keep big ones that actually rise (ramps / flyovers)
comp = np.full(N, -1); cid = 0; keep = set()
for k in range(N):
    if not alive[k] or comp[k] >= 0: continue
    st = [k]; comp[k] = cid; mem = []
    while st:
        a = st.pop(); mem.append(a)
        for b in nbr[a]:
            if comp[b] < 0: comp[b] = cid; st.append(b)
    if len(mem) >= 1500 and H[mem].max() > 5 and dist[mem].max() >= 4: keep.add(cid)
    cid += 1
ok = np.array([alive[k] and comp[k] in keep for k in range(N)])
for k in range(N): nbr[k] = [k2 for k2 in nbr[k] if ok[k2]]
# smooth the scan's bumps out of the decks, then let ramp feet meet the ground
for it in range(40):
    H2 = H.copy()
    for k in range(N):
        if ok[k] and nbr[k]: H2[k] = 0.4 * H[k] + 0.6 * np.mean(H[nbr[k]])
    H = H2
# drop pieces that are too steep to drive (scan noise like tilted slabs)
grade = np.array([max([abs(H[k] - H[k2]) for k2 in nbr[k]] or [0]) for k in range(N)])
bad = set()
for c_ in keep:
    mem = np.where((comp == c_) & ok)[0]
    if len(mem) and np.percentile(grade[mem], 75) > 0.14: bad.add(c_)
for k in range(N):
    if comp[k] in bad: ok[k] = False
for k in range(N): nbr[k] = [k2 for k2 in nbr[k] if ok[k2]]
print('STEEP dropped', len(bad))
low = H < 1.6; H[low] = np.maximum(0.03, (H[low] - 0.3) * (1.57 / 1.3))
print('DECK nodes', int(ok.sum()), 'components', len(keep), 'max h', round(float(H[ok].max()), 1))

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
bpy.data.objects.remove(o, do_unlink=True)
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
