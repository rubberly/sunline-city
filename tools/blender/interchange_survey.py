# survey part of interchange.py (exec'd by it; reads the scan, finds the drivable decks)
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
