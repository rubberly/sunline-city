# Shared Blender helpers for Sunline City's car builders (cars.py, supercars.py).
# Game space: x = car's left, y = up, z = forward. Blender = (x, -z, y); the glTF exporter converts back.
import bpy, math, random
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

def G2B(p):
    return Vector((p[0], -p[2], p[1]))

def B2G(v):
    return Vector((v.x, v.z, -v.y))

MATDEF = {
    'paint': ((0.6, 0.05, 0.05), 0.5, 0.2), 'glass': ((0.03, 0.04, 0.05), 0.3, 0.04), 'trim': ((0.015, 0.015, 0.017), 0.0, 0.55),
    'chrome': ((0.85, 0.85, 0.87), 1.0, 0.1), 'gap': ((0.004, 0.004, 0.004), 0.0, 0.9), 'head': ((0.85, 0.87, 0.9), 0.4, 0.05),
    'tail': ((0.6, 0.01, 0.015), 0.1, 0.15), 'interior': ((0.05, 0.05, 0.055), 0.0, 0.7), 'carbon': ((0.03, 0.032, 0.036), 0.3, 0.3),
    'led': ((0.95, 0.97, 1.0), 0.0, 0.2), 'tread': ((0.03, 0.03, 0.03), 0.0, 0.9), 'wall': ((0.035, 0.035, 0.035), 0.0, 0.8),
    'rim': ((0.7, 0.71, 0.73), 0.9, 0.25), 'caliper': ((0.75, 0.05, 0.03), 0.2, 0.35)}
MLIST = list(MATDEF.keys())
MAT = {}
# brightness each material stands for in the single-material far-away (LOD) model
LODCOL = {'paint': 1.0, 'glass': 0.05, 'trim': 0.05, 'chrome': 0.75, 'gap': 0.03, 'head': 0.9, 'tail': 0.18, 'interior': 0.05, 'carbon': 0.07,
          'led': 1.0, 'tread': 0.03, 'wall': 0.04, 'rim': 0.6, 'caliper': 0.3}

def init_mats():
    for k, (rgb, metal, rough) in MATDEF.items():
        m = bpy.data.materials.get(k) or bpy.data.materials.new(k); m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
        if k == 'glass': b.inputs['Alpha'].default_value = 0.55
        if k == 'led':
            try: b.inputs['Emission Color'].default_value = (0.9, 0.95, 1, 1); b.inputs['Emission Strength'].default_value = 5.0
            except Exception: pass
        MAT[k] = m

def set_mats(o, mname=None):
    me = o.data
    me.materials.clear()
    for mm in MLIST: me.materials.append(MAT[mm])
    if mname:
        for p in me.polygons: p.material_index = MLIST.index(mname)

class MB:
    """mesh builder in game space"""
    def __init__(self):
        self.v, self.f, self.m, self.uv = [], [], [], []
    def vert(self, p):
        self.v.append(tuple(p)); return len(self.v) - 1
    def face(self, idx, m, uv=None):
        self.f.append(tuple(idx)); self.m.append(MLIST.index(m)); self.uv.append(uv)
    def grid(self, pts, m, closed_u=False, flip=False, mats=None):
        ids = [[self.vert(p) for p in row] for row in pts]
        R, C = len(ids), len(ids[0])
        for i in range(R - 1):
            for j in range(C - (0 if closed_u else 1)):
                j2 = (j + 1) % C
                q = [ids[i][j], ids[i + 1][j], ids[i + 1][j2], ids[i][j2]]
                if flip: q.reverse()
                self.face(q, mats(i, j) if mats else m)
        return ids
    def fan(self, ring_ids, m, flip=False):
        c = Vector((0, 0, 0))
        for i in ring_ids: c += Vector(self.v[i])
        ci = self.vert(c / len(ring_ids)); n = len(ring_ids)
        for k in range(n):
            t = [ring_ids[k], ring_ids[(k + 1) % n], ci]
            if flip: t.reverse()
            self.face(t, m)
    def obj(self, name, smooth=True):
        me = bpy.data.meshes.new(name)
        me.from_pydata([G2B(p) for p in self.v], [], self.f)
        for mm in MLIST: me.materials.append(MAT[mm])
        for poly, mi in zip(me.polygons, self.m): poly.material_index = mi; poly.use_smooth = smooth
        if any(u is not None for u in self.uv):
            uvl = me.uv_layers.new(name='UVMap')
            for poly, u in zip(me.polygons, self.uv):
                for k, li in enumerate(poly.loop_indices):
                    uvl.data[li].uv = u[k] if u else (0, 0)
        me.validate(); me.update()
        o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
        return o

def box(mb, c, s, m, rot=0.0, rotx=0.0, rotz=0.0):
    hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
    R = Matrix.Rotation(rot, 3, 'Y') @ Matrix.Rotation(rotx, 3, 'X') @ Matrix.Rotation(rotz, 3, 'Z')
    P = [Vector(c) + R @ Vector((x, y, z)) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
    I = [mb.vert(p) for p in P]
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        mb.face([I[k] for k in q], m)

def frame_box(mb, o, ux, uy, n, cx, cy, sx, sy, d, m, ang=0.0):
    """box in a local frame (o, ux, uy, n): centre (cx, cy) in the plane, size sx * sy, depth d along n, turned ang in-plane"""
    ca, sa = math.cos(ang), math.sin(ang); a = ux * ca + uy * sa; b = -ux * sa + uy * ca
    c = o + ux * cx + uy * cy
    P = [c + a * (x * sx / 2) + b * (y * sy / 2) + n * (z * d) for x in (-1, 1) for y in (-1, 1) for z in (0, 1)]
    I = [mb.vert(tuple(p)) for p in P]
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        mb.face([I[k] for k in q], m)

def cyl(mb, c, r, length, m, axis='x', seg=16, r2=None, caps=True):
    r2 = r if r2 is None else r2; ring = []
    for end, rr in ((-1, r), (1, r2)):
        row = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            if axis == 'x': p = (c[0] + end * length / 2, c[1] + rr * math.cos(a), c[2] + rr * math.sin(a))
            else: p = (c[0] + rr * math.cos(a), c[1] + rr * math.sin(a), c[2] + end * length / 2)
            row.append(mb.vert(p))
        ring.append(row)
    for k in range(seg):
        k2 = (k + 1) % seg
        mb.face([ring[0][k], ring[0][k2], ring[1][k2], ring[1][k]], m)
    if caps:
        mb.face(list(reversed(ring[0])), m); mb.face(ring[1], m)

def disc_ring(mb, c, n, r0, r1, m, seg=24, flip=False):
    """flat ring (or disc if r0 == 0) facing n"""
    n = Vector(n).normalized(); t = n.orthogonal().normalized(); b = n.cross(t)
    rows = []
    for rr in (r1, r0):
        rows.append([tuple(Vector(c) + (t * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg)) * rr) for k in range(seg)])
    ids = mb.grid(rows, m, closed_u=True, flip=not flip)
    return ids

def spline(pts):
    P = sorted(pts)
    def f(z):
        if z <= P[0][0]: return P[0][1]
        if z >= P[-1][0]: return P[-1][1]
        for i in range(len(P) - 1):
            if P[i][0] <= z <= P[i + 1][0]:
                p0 = P[max(0, i - 1)][1]; p1 = P[i][1]; p2 = P[i + 1][1]; p3 = P[min(len(P) - 1, i + 2)][1]
                t = (z - P[i][0]) / (P[i + 1][0] - P[i][0])
                return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)
        return P[-1][1]
    return f

def sstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)

def se(a, n):
    c, s = math.cos(a), math.sin(a)
    return (math.copysign(abs(c) ** (2 / n), c), math.copysign(abs(s) ** (2 / n), s))

# ---------- shaped parts made as real Blender objects (bevelled), joined into the car later ----------
def bev_cube(name, c, s, mname, bevel=0.02, seg=3, roty=0.0, rotx=0.0, rotz=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=G2B(c))
    o = bpy.context.object; o.name = name
    o.scale = (s[0], s[2], s[1])
    o.rotation_mode = 'YXZ'
    # game rotations: about y (up) -> Blender z; about x -> Blender x; about z (forward) -> Blender -y
    o.rotation_euler = (rotx, -rotz, roty)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    md = o.modifiers.new('bv', 'BEVEL'); md.width = bevel; md.segments = seg; md.limit_method = 'NONE'
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='bv')
    set_mats(o, mname)
    for p in o.data.polygons: p.use_smooth = True
    return o

def ellipsoid(name, c, r, mname, seg=24, ring=12, roty=0.0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=ring, radius=1, location=G2B(c))
    o = bpy.context.object; o.name = name; o.scale = (r[0], r[2], r[1]); o.rotation_euler = (0, 0, roty)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    set_mats(o, mname)
    for p in o.data.polygons: p.use_smooth = True
    return o

def airfoil(mb, c, span, chord, thick, m, pitch=0.0, nseg=14):
    """a wing with a cambered aerofoil section, spanning x, chord along z (leading edge toward +z)"""
    sec = []
    for k in range(nseg):
        t = k / (nseg - 1)
        x = (1 - math.cos(math.pi * t)) / 2  # 0 at LE .. 1 at TE
        yt = 5 * thick * (0.2969 * math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x ** 3 - 0.1036 * x ** 4)
        camb = 0.06 * chord * math.sin(math.pi * x)
        sec.append((x, yt * chord + camb))
    low = [(x, -0.4 * (y - 0.06 * chord * math.sin(math.pi * x)) + 0.06 * chord * math.sin(math.pi * x) * 0.7) for (x, y) in sec]
    prof = [(x, y) for (x, y) in sec] + [(x, y) for (x, y) in reversed(low[1:-1])]
    cp, sp = math.cos(pitch), math.sin(pitch)
    rows = []
    for e in (-1, 1):
        row = []
        for (x, y) in prof:
            zz = chord * (0.5 - x); yy = y
            z2 = zz * cp - yy * sp; y2 = zz * sp + yy * cp
            row.append((c[0] + e * span / 2, c[1] + y2, c[2] + z2))
        rows.append(row)
    ids = mb.grid(rows, m, closed_u=True, flip=False)
    mb.face(list(reversed(ids[0])), m); mb.face(ids[1], m)

def projector(mb, c, n, r, flip=False):
    """headlight projector: chrome reflector bowl, glass lens, LED ring, all facing n"""
    n = Vector(n).normalized(); C = Vector(c)
    t = n.orthogonal().normalized(); b = n.cross(t)
    seg = 18
    rows = []
    for (rr, dd) in ((r, 0.0), (r * 0.75, -0.035), (r * 0.35, -0.06)):
        rows.append([tuple(C + n * dd + (t * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg)) * rr) for k in range(seg)])
    mb.grid(rows, 'chrome', closed_u=True, flip=flip)
    lens = [tuple(C + n * 0.004 + (t * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg)) * r * 0.55) for k in range(seg)]
    ids = [mb.vert(p) for p in lens]; mb.fan(ids, 'head', flip=flip)
    ring = [[tuple(C + n * 0.003 + (t * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg)) * rr) for k in range(seg)] for rr in (r * 1.08, r * 0.95)]
    mb.grid(ring, 'led', closed_u=True, flip=flip)

def lattice(mb, o, ux, uy, n, w, h, cell, m_bar, bar=0.012, depth=0.02, ang=math.pi / 4):
    """diamond grille mesh: two sets of crossing bars filling a w*h rectangle (local frame)"""
    L = math.hypot(w, h)
    for a in (ang, -ang):
        da = Vector((math.cos(a), math.sin(a))); pa = Vector((-da.y, da.x))
        k = -int(L / cell)
        while k * cell < L:
            off = pa * (k * cell)
            # clip the bar line against the rectangle
            pts = []
            for t in (-L, L):
                pass
            t0, t1 = -1e9, 1e9
            for ax, lo, hi in ((0, -w / 2, w / 2), (1, -h / 2, h / 2)):
                d = da[ax]; p = off[ax]
                if abs(d) < 1e-9:
                    if p < lo or p > hi: t0, t1 = 1, 0
                    continue
                ta, tb = (lo - p) / d, (hi - p) / d
                t0 = max(t0, min(ta, tb)); t1 = min(t1, max(ta, tb))
            if t1 > t0 + 0.01:
                mid = off + da * ((t0 + t1) / 2)
                frame_box(mb, o, ux, uy, n, mid.x, mid.y, t1 - t0, bar, depth, m_bar, ang=a)
            k += 1

# ---------- surface probe ----------
class Probe:
    def __init__(self, objs):
        dg = bpy.context.evaluated_depsgraph_get()
        if len(objs) == 1:
            self.bvh = BVHTree.FromObject(objs[0], dg)
        else:
            verts, polys = [], []
            for o in objs:
                me = o.evaluated_get(dg).to_mesh(); base = len(verts)
                verts += [o.matrix_world @ v.co for v in me.vertices]; polys += [[base + i for i in p.vertices] for p in me.polygons]
                o.evaluated_get(dg).to_mesh_clear()
            self.bvh = BVHTree.FromPolygons(verts, polys)
    def hit(self, o, d):
        r = self.bvh.ray_cast(G2B(o), G2B(d) if not isinstance(d, Vector) or len(d) == 3 else d)
        return None if r[0] is None else (B2G(r[0]), B2G(r[1]))

# ---------- baked ambient occlusion into a vertex colour (multiplied with each material's colour in the game) ----------
def _dirs(n):
    out = []; ga = math.pi * (3 - math.sqrt(5))
    for i in range(n):
        z = 1 - (i + 0.5) / n
        r = math.sqrt(max(0, 1 - z * z)); th = ga * i
        out.append(Vector((r * math.cos(th), r * math.sin(th), z)))
    return out

def bake_ao(o, occluders=(), samples=22, dist=0.65, ground=True, strength=0.9, floor=0.28, tint=None, smooth=2):
    """per-vertex AO (Blender space, z up) stored in colour attribute 'Col'; tint(material_name)->brightness multiplies it"""
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for ob in [o] + list(occluders):
        me = ob.evaluated_get(dg).to_mesh(); base = len(verts)
        verts += [ob.matrix_world @ v.co for v in me.vertices]; polys += [[base + i for i in p.vertices] for p in me.polygons]
        ob.evaluated_get(dg).to_mesh_clear()
    bvh = BVHTree.FromPolygons(verts, polys)
    D = _dirs(samples); me = o.data
    me.calc_loop_triangles() if hasattr(me, 'calc_loop_triangles') else None
    ao = [1.0] * len(me.vertices)
    for v in me.vertices:
        n = v.normal.copy()
        if n.length < 1e-6: continue
        p = o.matrix_world @ v.co
        t = n.orthogonal().normalized(); b = n.cross(t); occ = 0.0
        for d0 in D:
            d = (t * d0.x + b * d0.y + n * d0.z).normalized()
            q = p + n * 0.004
            h = bvh.ray_cast(q, d, dist)
            w = d0.z  # cosine weight
            if h[0] is not None:
                occ += w * (1 - (h[3] / dist) ** 2 * 0.5)
            elif ground and d.z < -0.05:
                tg = -q.z / d.z
                if tg < dist * 1.6: occ += w * 0.8 * (1 - tg / (dist * 1.6))
        tot = sum(d0.z for d0 in D)
        ao[v.index] = max(floor, 1 - strength * occ / tot)
    nb = [[] for _ in me.vertices]
    for e in me.edges:
        a, b = e.vertices; nb[a].append(b); nb[b].append(a)
    for _ in range(smooth):
        ao = [(ao[i] * 2 + sum(ao[j] for j in nb[i])) / (2 + len(nb[i])) if nb[i] else ao[i] for i in range(len(ao))]
    # per-vertex material brightness (for the LOD model), then write
    vb = [1.0] * len(me.vertices)
    if tint:
        acc = [[0.0, 0] for _ in me.vertices]
        for poly in me.polygons:
            mn = me.materials[poly.material_index].name.split('.')[0]; tv = tint(mn)
            for vi in poly.vertices: acc[vi][0] += tv; acc[vi][1] += 1
        vb = [a / c if c else 1.0 for a, c in acc]
    attr = me.color_attributes.get('Col') or me.color_attributes.new(name='Col', type='FLOAT_COLOR', domain='POINT')
    for i in range(len(me.vertices)):
        g = ao[i] * vb[i]; attr.data[i].color = (g, g, g, 1.0)
    try:
        me.color_attributes.active_color = attr; me.color_attributes.render_color_index = me.color_attributes.find('Col')
    except Exception:
        pass

def make_lod(name, objs, wheels, ratio=0.12):
    """one cheap single-material model for far away: copies joined, decimated, material brightness + AO in vertex colour"""
    cps = []
    for o in objs:
        c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c); cps.append(c)
    for (pos, r, w) in wheels:
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=r, depth=w, location=G2B(pos), rotation=(0, math.pi / 2, 0))
        wc = bpy.context.object; set_mats(wc, 'tread'); cps.append(wc)
    bpy.ops.object.select_all(action='DESELECT')
    for c in cps: c.select_set(True)
    bpy.context.view_layer.objects.active = cps[0]; bpy.ops.object.join(); lo = cps[0]; lo.name = name
    # bake material brightness before collapsing materials
    bake_ao(lo, samples=10, dist=0.6, tint=lambda mn: LODCOL.get(mn, 1.0))
    md = lo.modifiers.new('dec', 'DECIMATE'); md.ratio = ratio
    bpy.context.view_layer.objects.active = lo; bpy.ops.object.modifier_apply(modifier='dec')
    for p in lo.data.polygons: p.material_index = MLIST.index('paint'); p.use_smooth = True
    return lo

def join(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.join(); objs[0].name = name
    return objs[0]

def export(path, names):
    bpy.ops.object.select_all(action='DESELECT')
    for n in names: bpy.data.objects[n].select_set(True)
    kw = dict(filepath=path, export_format='GLB', use_selection=True, export_apply=True, export_yup=True)
    for extra in ({'export_vertex_color': 'ACTIVE'}, {'export_colors': True}, {}):
        try:
            bpy.ops.export_scene.gltf(**kw, **extra); return extra
        except TypeError:
            continue
    return None

# ---------- detailed wheels ----------
def wheel(prefix, R0=0.36, rim_r=0.255, width=0.23, spokes=10, style='split', caliper=False):
    """tyre (tread + wall with shoulders and grooves), rim (lip, spokes, lug nuts, centre cap, disc), optional caliper"""
    seg = 48; hw = width / 2; tm = MB()
    prof = [(rim_r + 0.005, -hw + 0.012), (rim_r + 0.03, -hw - 0.006), ((rim_r + R0) / 2 + 0.01, -hw - 0.012), (R0 - 0.022, -hw - 0.006), (R0 - 0.006, -hw + 0.012), (R0, -hw + 0.04),
            (R0, -hw * 0.45), (R0 - 0.008, -hw * 0.42), (R0 - 0.008, -hw * 0.3), (R0, -hw * 0.27), (R0, hw * 0.27), (R0 - 0.008, hw * 0.3), (R0 - 0.008, hw * 0.42), (R0, hw * 0.45),
            (R0, hw - 0.04), (R0 - 0.006, hw - 0.012), (R0 - 0.022, hw + 0.006), ((rim_r + R0) / 2 + 0.01, hw + 0.012), (rim_r + 0.03, hw + 0.006), (rim_r + 0.005, hw - 0.012)]
    ids = []
    for k in range(seg + 1):
        a = 2 * math.pi * k / seg
        ids.append([tm.vert((x, r * math.cos(a), r * math.sin(a))) for (r, x) in prof])
    nt = len(prof)
    for k in range(seg):
        for j in range(nt - 1):
            r0, x0 = prof[j]; r1, x1 = prof[j + 1]; q = [ids[k][j], ids[k][j + 1], ids[k + 1][j + 1], ids[k + 1][j]]
            tread = 5 <= j <= nt - 7
            if tread:
                uv = [(k / seg * 5, (x0 + hw) / width), (k / seg * 5, (x1 + hw) / width), ((k + 1) / seg * 5, (x1 + hw) / width), ((k + 1) / seg * 5, (x0 + hw) / width)]
            else:
                def wuv(r, kk): a = 2 * math.pi * kk / seg; return (0.5 + math.cos(a) * r / (2 * R0), 0.5 + math.sin(a) * r / (2 * R0))
                uv = [wuv(r0, k), wuv(r1, k), wuv(r1, k + 1), wuv(r0, k + 1)]
            tm.face(q, 'tread' if tread else 'wall', uv)
    tire = tm.obj(prefix + '_tire')
    rm = MB()
    for sd in (1, -1):
        X = sd * (hw - 0.004)
        # lip: polished outer ring, then the barrel step
        lip = [[rm.vert((sd * x, r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg))) for (r, x) in ((rim_r + 0.012, hw - 0.002), (rim_r + 0.006, hw + 0.004), (rim_r - 0.012, hw), (rim_r - 0.016, hw - 0.03))] for k in range(seg + 1)]
        for k in range(seg):
            for j in range(3):
                q = [lip[k][j], lip[k][j + 1], lip[k + 1][j + 1], lip[k + 1][j]]
                rm.face(q if sd == 1 else list(reversed(q)), 'chrome' if j == 0 else 'rim')
        # spokes: tapered prisms from hub to lip, dished inward toward the hub
        hub_r = 0.075; tip_r = rim_r - 0.018
        for s_ in range(spokes):
            base_a = 2 * math.pi * s_ / spokes
            pair = (-0.07, 0.07) if style == 'split' else (0.0,)
            for tw in pair:
                a = base_a + tw * (1.0 if style == 'split' else 0)
                ca, sa = math.cos(a), math.sin(a)
                w0 = 0.032 if style != 'split' else 0.02; w1 = 0.022 if style != 'split' else 0.014
                perp = (-sa, ca)
                pts = []
                for (rr, ww, xx) in ((hub_r, w0, hw - 0.075), (tip_r, w1, hw - 0.02)):
                    for e in (-1, 1):
                        y = ca * rr + perp[0] * ww * e; z = sa * rr + perp[1] * ww * e
                        pts.append([(sd * xx, y, z), (sd * (xx - 0.03), y, z)])
                I = [[rm.vert(p) for p in pr] for pr in pts]
                (a0, a1), (b0, b1), (c0, c1), (d0, d1) = I
                for q in ([a0, b0, d0, c0], [a1, c1, d1, b1], [a0, c0, c1, a1], [b0, b1, d1, d0], [a0, a1, b1, b0], [c0, d0, d1, c1]):
                    rm.face(q if sd == 1 else list(reversed(q)), 'rim')
        # hub, centre cap, five lug nuts
        cyl(rm, (sd * (hw - 0.08), 0, 0), hub_r + 0.008, 0.03, 'rim', axis='x', seg=24)
        cyl(rm, (sd * (hw - 0.062), 0, 0), 0.032, 0.012, 'chrome', axis='x', seg=20)
        for k in range(5):
            a = 2 * math.pi * k / 5
            cyl(rm, (sd * (hw - 0.068), 0.05 * math.cos(a), 0.05 * math.sin(a)), 0.009, 0.016, 'chrome', axis='x', seg=8)
    cyl(rm, (0, 0, 0), rim_r - 0.035, 0.028, 'trim', axis='x', seg=36)          # brake disc
    for k in range(12):                                                          # disc vents
        a = 2 * math.pi * k / 12
        for sd in (1, -1):
            box(rm, (sd * 0.0145, (rim_r - 0.08) * math.cos(a), (rim_r - 0.08) * math.sin(a)), (0.002, 0.07, 0.008), 'gap', rotx=-a + math.pi / 2)
    cyl(rm, (0, 0, 0), rim_r - 0.012, width - 0.05, 'trim', axis='x', seg=seg, caps=False)  # barrel
    rim = rm.obj(prefix + '_rim')
    cal = None
    if caliper:
        cm = MB()
        for k in range(7):
            a = math.pi * (0.55 + 0.35 * k / 6)
            box(cm, (0, (rim_r - 0.05) * math.sin(a), (rim_r - 0.05) * math.cos(a)), (0.1, 0.055, 0.068), 'caliper', rotx=-a + math.pi / 2)
        cal = cm.obj(prefix + '_caliper')
    bake_ao(rim, occluders=[tire], samples=14, dist=0.12, ground=False, strength=0.8, floor=0.35)
    bake_ao(tire, occluders=[rim], samples=10, dist=0.1, ground=False, strength=0.6, floor=0.5)
    if cal: bake_ao(cal, occluders=[rim], samples=8, dist=0.08, ground=False, strength=0.5, floor=0.5)
    return tire, rim, cal

def orient_open(o, ref):
    """flip faces of open (non-closed) pieces so they face the same way as the nearest surface of ref (the body shell);
    the game draws front faces only, so a sheet wound the wrong way would vanish"""
    import bmesh
    dg = bpy.context.evaluated_depsgraph_get()
    rb = BVHTree.FromObject(ref, dg)
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
    seen = set(); flips = 0
    for f0 in bm.faces:
        if f0.index in seen: continue
        isl = []; stack = [f0]; seen.add(f0.index); closed = True
        while stack:
            f = stack.pop(); isl.append(f)
            for e in f.edges:
                if len(e.link_faces) < 2: closed = False
                for g in e.link_faces:
                    if g.index not in seen: seen.add(g.index); stack.append(g)
        if closed: continue
        for f in isl:
            c = o.matrix_world @ f.calc_center_median()
            loc, n, i, d = rb.find_nearest(c)
            if loc is None or d > 0.25: continue
            if f.normal.dot(n) < 0: f.normal_flip(); flips += 1
    bm.to_mesh(o.data); bm.free(); o.data.update()
    return flips
