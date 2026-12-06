# Builds Sunline City's car bodies and wheel in Blender and exports models/cars.glb.
#   blender --background --factory-startup --python tools/blender/cars.py -- models/cars.glb [preview_dir]
#
# Every body type matches the game's CAR_TYPES table (length, width, wheel spots, glass outline), so physics,
# doors, plates and police/taxi extras still line up. Geometry is written in game space (x = car's left,
# y = up, z = forward) and converted to Blender (x, -z, y), which the glTF exporter turns back into game space.
# Objects per type: <kind> (body: paint, glass, trim, chrome, gap, head, tail, interior), <kind>_door (driver's
# door, origin on its hinge). Shared: wheel_tire (tread + wall), wheel_rim (radius 0.36 m; the game scales it).
import bpy, bmesh, sys, math, os
from mathutils import Vector, Matrix

args = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)

def G2B(p):
    return Vector((p[0], -p[2], p[1]))

# ---------- materials (names are what the game swaps to its own materials) ----------
def mat(name, rgb, metal=0.0, rough=0.5, alpha=1.0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha
    return m
MAT = {k: mat(k, *v) for k, v in {
    'paint': ((0.6, 0.05, 0.05), 0.4, 0.25), 'glass': ((0.05, 0.08, 0.1), 0.2, 0.05, 0.4), 'trim': ((0.02, 0.02, 0.02), 0.0, 0.6),
    'chrome': ((0.8, 0.8, 0.82), 1.0, 0.15), 'gap': ((0.005, 0.005, 0.005), 0.0, 0.9), 'head': ((0.95, 0.95, 0.9), 0.1, 0.1),
    'tail': ((0.7, 0.02, 0.02), 0.1, 0.2), 'interior': ((0.06, 0.06, 0.07), 0.0, 0.8), 'tread': ((0.03, 0.03, 0.03), 0.0, 0.9),
    'wall': ((0.04, 0.04, 0.04), 0.0, 0.8), 'rim': ((0.75, 0.76, 0.78), 1.0, 0.25)}.items()}
MLIST = list(MAT.keys())

class MB:
    """mesh builder in game space: quads/tris with a material and optional UVs"""
    def __init__(self):
        self.v, self.f, self.m, self.uv = [], [], [], []
    def vert(self, p):
        self.v.append(tuple(p)); return len(self.v) - 1
    def face(self, idx, m, uv=None):
        self.f.append(tuple(idx)); self.m.append(MLIST.index(m)); self.uv.append(uv)
    def grid(self, pts, m, closed_u=False, flip=False, mats=None):
        """pts[i][j] -> quads; i along rows, j along columns"""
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
        ci = self.vert(c / len(ring_ids))
        n = len(ring_ids)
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

def box(mb, c, s, m, rot=0.0, rotx=0.0):
    """box centred at c (game space), size s, turned rot about y and rotx about x"""
    cx, cy, cz = c; hx, hy, hz = s[0] / 2, s[1] / 2, s[2] / 2
    R = Matrix.Rotation(rot, 3, 'Y') @ Matrix.Rotation(rotx, 3, 'X')
    P = [Vector(c) + R @ Vector((x, y, z)) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
    I = [mb.vert(p) for p in P]
    for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
        mb.face([I[k] for k in q], m)

def cyl(mb, c, r, length, m, axis='x', seg=14):
    ring = []
    for end in (-1, 1):
        row = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            if axis == 'x': p = (c[0] + end * length / 2, c[1] + r * math.cos(a), c[2] + r * math.sin(a))
            else: p = (c[0] + r * math.cos(a), c[1] + r * math.sin(a), c[2] + end * length / 2)
            row.append(mb.vert(p))
        ring.append(row)
    for k in range(seg):
        k2 = (k + 1) % seg
        mb.face([ring[0][k], ring[0][k2], ring[1][k2], ring[1][k]], m)
    mb.face(list(reversed(ring[0])), m); mb.face(ring[1], m)

# ---------- the game's car types (same numbers as CAR_TYPES in index.html) ----------
CT = {
  'sedan': dict(L=2.38, W=1.84, R=0.35, wf=1.43, wr=-1.4, sill=0.3, hy=0.78, ty=0.86, doors=4,
    top=[[-2.38, 0.6], [-2.37, 0.9, -2.15, 0.97], [-1.5, 1.0], [0.85, 1.0], [1.7, 0.98, 2.3, 0.84], [2.39, 0.8, 2.38, 0.6]], G=[[-1.5, 0.99], [-0.72, 1.43], [0.2, 1.45], [0.88, 0.99]]),
  'hatch': dict(L=2.05, W=1.78, R=0.33, wf=1.27, wr=-1.25, sill=0.3, hy=0.8, ty=0.98, doors=4, tailV=True,
    top=[[-2.05, 0.6], [-2.06, 0.98], [-1.98, 1.04], [0.6, 1.0], [1.4, 0.96, 1.98, 0.82], [2.07, 0.78, 2.05, 0.6]], G=[[-1.98, 1.03], [-1.82, 1.47], [-0.1, 1.5], [0.62, 1.0]]),
  'suv': dict(L=2.38, W=1.94, R=0.41, wf=1.45, wr=-1.45, sill=0.42, hy=0.98, ty=1.12, doors=4, tailV=True, rails=True,
    top=[[-2.38, 0.75], [-2.38, 1.12], [-2.3, 1.17], [0.95, 1.16], [1.8, 1.12, 2.32, 1.0], [2.4, 0.95, 2.39, 0.75]], G=[[-2.28, 1.16], [-2.16, 1.76], [0.42, 1.79], [1.0, 1.16]]),
  'pickup': dict(L=2.72, W=1.98, R=0.42, wf=1.75, wr=-1.62, sill=0.45, hy=1.0, ty=1.0, doors=2, tailV=True, bed=[-2.62, -0.7],
    top=[[-2.72, 0.8], [-2.72, 1.15], [-0.62, 1.15], [-0.62, 1.17], [1.02, 1.17], [1.95, 1.13, 2.66, 1.03], [2.74, 0.99, 2.73, 0.8]], G=[[-0.6, 1.16], [-0.52, 1.84], [0.48, 1.86], [1.04, 1.16]]),
  'van': dict(L=2.5, W=1.96, R=0.37, wf=1.72, wr=-1.5, sill=0.38, hy=0.9, ty=1.3, doors=4, tailV=True,
    top=[[-2.5, 0.6], [-2.5, 1.16], [1.35, 1.16], [2.05, 1.09, 2.45, 0.95], [2.52, 0.88, 2.5, 0.6]], G=[[-2.44, 1.16], [-2.42, 2.08], [0.95, 2.12], [1.6, 1.16]]),
  'coupe': dict(L=2.3, W=1.88, R=0.36, wf=1.38, wr=-1.35, sill=0.26, hy=0.66, ty=0.8, doors=2,
    top=[[-2.3, 0.56], [-2.3, 0.84, -2.1, 0.89], [-1.4, 0.92], [0.65, 0.92], [1.6, 0.86, 2.25, 0.7], [2.33, 0.66, 2.31, 0.5]], G=[[-1.45, 0.91], [-0.55, 1.27], [0.05, 1.29], [0.7, 0.91]])}

def profile_sampler(top):
    """the side outline (z, y) from the game's point list (lines and quadratic curves) -> y(z)"""
    pts = [tuple(top[0])]
    for p in top[1:]:
        if len(p) == 4:
            a = Vector(pts[-1]); c = Vector((p[0], p[1])); b = Vector((p[2], p[3]))
            for k in range(1, 9):
                t = k / 8; q = a * (1 - t) ** 2 + c * 2 * t * (1 - t) + b * t * t; pts.append((q.x, q.y))
        else:
            pts.append((p[0], p[1]))
    pts.sort(key=lambda q: q[0])
    def y(z):
        if z <= pts[0][0]: return pts[0][1]
        for i in range(len(pts) - 1):
            (z0, y0), (z1, y1) = pts[i], pts[i + 1]
            if z0 <= z <= z1:
                if z1 - z0 < 1e-6: return max(y0, y1)
                return y0 + (y1 - y0) * (z - z0) / (z1 - z0)
        return pts[-1][1]
    return y

def se(a, n):  # superellipse direction for angle a (rounded-rectangle cross sections)
    c, s = math.cos(a), math.sin(a)
    return (math.copysign(abs(c) ** (2 / n), c), math.copysign(abs(s) ** (2 / n), s))

def build(kind):
    T = CT[kind]; L, W, R, y0 = T['L'], T['W'], T['R'], T['sill']
    rb, rt, ft, fb = T['G']
    ytop = profile_sampler(T['top'])
    NSE = 5.0
    def halfw(z):  # plan view: straight flanks, rounded corners at nose and tail
        zn = min(1.0, abs(z) / L); p = 4.0 if z > 0 else 5.0; mn = 0.8 if z > 0 else 0.86
        return W / 2 * (mn + (1 - mn) * (1 - zn ** p) ** (1 / p))
    def ybot(z):
        zn = abs(z) / L
        return y0 + 0.07 * max(0.0, (zn - 0.82) / 0.18) ** 2
    def body_pt(z, a):
        hw = halfw(z); yb, yt = ybot(z), max(ytop(z), ybot(z) + 0.12)
        cx, cy = se(a, NSE)
        return (hw * cx, (yb + yt) / 2 + (yt - yb) / 2 * cy, z)
    def side_x(z, y):  # where the body side is at height y (for seams, skirts, handles)
        yb, yt = ybot(z), max(ytop(z), ybot(z) + 0.12); hh = (yt - yb) / 2; t = (y - (yb + yt) / 2) / hh
        t = max(-0.999, min(0.999, t)); sa = math.copysign(abs(t) ** (NSE / 2), t); ca = math.sqrt(max(0.0, 1 - sa * sa))
        return halfw(z) * ca ** (2 / NSE)

    mb = MB()
    # ---- lower body: loft of rounded sections, closed with flat bumper faces
    NZ, NA = 46, 36
    zs = [-L * math.cos(math.pi * i / (NZ - 1)) for i in range(NZ)]  # denser near nose and tail
    rows = [[body_pt(z, 2 * math.pi * j / NA) for j in range(NA)] for z in zs]
    ids = mb.grid(rows, 'paint', closed_u=True, flip=True)
    mb.fan(ids[0], 'paint', flip=False); mb.fan(ids[-1], 'paint', flip=True)
    body = mb.obj(kind + '_lower')
    # round the bumper edges, then cut the wheel arches
    bv = body.modifiers.new('bv', 'BEVEL'); bv.width = 0.05; bv.segments = 3; bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(35)
    for wz in (T['wf'], T['wr']):
        bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=R + 0.075, depth=W + 0.6, location=G2B((0, R + 0.02, wz)), rotation=(0, math.pi / 2, 0))
        cut = bpy.context.object
        bo = body.modifiers.new('arch', 'BOOLEAN'); bo.object = cut; bo.operation = 'DIFFERENCE'; bo.solver = 'EXACT'
    # the driver's door (left, +x): cut it out of the body; it becomes its own hinged object
    zB = (rb[0] + fb[0]) / 2 + 0.08 if T['doors'] == 4 else rb[0] + (fb[0] - rb[0]) * 0.22
    zF = fb[0] - 0.05
    belt = (ytop(zB) + ytop(zF)) / 2
    dz0, dz1 = zB + 0.004, zF - 0.004
    bpy.ops.mesh.primitive_cube_add(size=1, location=G2B((W / 2 + 0.05, (y0 + 0.03 + belt + 0.05) / 2, (dz0 + dz1) / 2)))
    dcut = bpy.context.object; dcut.scale = (0.26, dz1 - dz0, belt + 0.05 - (y0 + 0.03))
    door = body.copy(); door.data = body.data.copy(); door.name = kind + '_door'; bpy.context.scene.collection.objects.link(door)
    door.modifiers.clear()
    bo = body.modifiers.new('door', 'BOOLEAN'); bo.object = dcut; bo.operation = 'DIFFERENCE'; bo.solver = 'EXACT'
    bo2 = door.modifiers.new('door', 'BOOLEAN'); bo2.object = dcut; bo2.operation = 'INTERSECT'; bo2.solver = 'EXACT'
    for o in (body, door):
        bpy.context.view_layer.objects.active = o
        for md in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=md.name)
    for o in [ob for ob in bpy.context.scene.objects if ob.type == 'MESH' and ob.name.startswith(('Cylinder', 'Cube'))]:
        bpy.data.objects.remove(o, do_unlink=True)

    # ---- greenhouse: glass sides and windscreens, painted roof and pillars
    gm = MB()
    def gh(s, v, side, out=0.0):
        zb_ = rb[0] + (fb[0] - rb[0]) * s; yb_ = rb[1] + (fb[1] - rb[1]) * s
        zt_ = rt[0] + (ft[0] - rt[0]) * s; yt_ = rt[1] + (ft[1] - rt[1]) * s
        z = zb_ + (zt_ - zb_) * v; y = yb_ + (yt_ - yb_) * v + 0.035 * math.sin(math.pi * s) * v
        wb = side_x(max(-L, min(L, z)), yb_) - 0.06
        return (side * (wb * (1 - 0.2 * v ** 1.2) + out), y, z)
    NS, NV, NR = 20, 6, 10
    def gh_row(s, out=0.0):
        pts = [gh(s, v / (NV - 1), 1, out) for v in range(NV)]  # left side up
        a = gh(s, 1, 1, out); b = gh(s, 1, -1, out)
        for k in range(1, NR):  # roof across, crowned
            t = k / NR; x = a[0] + (b[0] - a[0]) * t
            pts.append((x, a[1] + 0.045 * (1 - (2 * t - 1) ** 2), a[2]))
        pts += [gh(s, v / (NV - 1), -1, out) for v in reversed(range(NV))]
        return pts
    grows = [gh_row(i / (NS - 1)) for i in range(NS)]
    roof0, roof1 = NV - 1, NV - 1 + NR
    gids = gm.grid(grows, 'glass', flip=True, mats=lambda i, j: 'paint' if roof0 <= j < roof1 else 'glass')
    gm.fan(gids[0], 'glass', flip=True); gm.fan(gids[-1], 'glass', flip=False)
    # pillars and window trim as painted strips just outside the glass
    def patch(fn, nu, nv, m, flip=False):
        gm.grid([[fn(i / (nu - 1), j / (nv - 1)) for j in range(nv)] for i in range(nu)], m, flip=flip)
    for side in (1, -1):
        patch(lambda a, b, sd=side: gh(0.94 + 0.06 * a, b, sd, 0.006 * sd), 3, 6, 'paint', side == 1)       # A pillar
        cw = 0.16 if T.get('tailV') else 0.26
        patch(lambda a, b, sd=side: gh(cw * a, b, sd, 0.006 * sd), 3, 6, 'paint', side == 1)                 # C pillar
        def bp(a, b, sd=side):  # B pillar: upright at the door line
            v = b; A = (1 - v) * rb[0] + v * rt[0]; Bv = (1 - v) * (fb[0] - rb[0]) + v * (ft[0] - rt[0])
            s0 = (zB - A) / Bv; return gh(min(1, max(0, s0 + (a - 0.5) * 0.07)), v, sd, 0.007 * sd)
        patch(bp, 3, 6, 'trim' if kind in ('sedan', 'coupe') else 'paint', side == 1)
        patch(lambda a, b, sd=side: gh(a, b * 0.06, sd, 0.008 * sd), 12, 2, 'chrome' if kind in ('sedan', 'coupe') else 'trim', side == 1)  # belt trim
    green = gm.obj(kind + '_green')

    dm = MB()  # driver's door window, moves with the door
    def dwin(a, b):
        v = b * 0.92; A = (1 - v) * rb[0] + v * rt[0]; Bv = (1 - v) * (fb[0] - rb[0]) + v * (ft[0] - rt[0])
        sB = (zB - A) / Bv + 0.035; sF = 0.93
        return gh(sB + (sF - sB) * a, v, 1, 0.004)
    dm.grid([[dwin(i / 7, j / 5) for j in range(6)] for i in range(8)], 'glass', flip=True)
    dwin_o = dm.obj(kind + '_dwin')

    # ---- details
    tm = MB()
    hw_n = halfw(L)
    for sd in (1, -1):
        # headlights and tail lights: lenses that wrap from the nose/tail face round onto the fender
        def lamp(z0, z1, yc, hh, m, face_z, x0, x1, sd=sd):
            rows = []
            for i in range(6):
                z = z0 + (z1 - z0) * i / 5
                rows.append([(sd * (side_x(z, yc - hh + 2 * hh * j / 3) + 0.012), yc - hh + 2 * hh * j / 3, z) for j in range(4)])
            tm.grid(rows, m, flip=(sd == 1) == (face_z > 0))
            fz = face_z + (0.006 if face_z > 0 else -0.006)
            box(tm, (sd * (x0 + x1) / 2, yc, fz), (x1 - x0, 2 * hh, 0.02), m)
        hwr = halfw(-L)
        lamp(L - 0.34, L - 0.07, T['hy'], 0.06, 'head', L, hw_n - 0.5, hw_n - 0.09)
        box(tm, (sd * (hw_n - 0.3), T['hy'] - 0.075, L + 0.004), (0.36, 0.016, 0.02), 'chrome')
        if T.get('tailV'):
            lamp(-L + 0.07, -L + 0.2, T['ty'], 0.2, 'tail', -L, hwr - 0.2, hwr - 0.07)
        else:
            lamp(-L + 0.07, -L + 0.26, T['ty'], 0.06, 'tail', -L, hwr - 0.55, hwr - 0.08)
        # mirrors
        mz = fb[0] - 0.14; mx = side_x(mz, fb[1] - 0.02)
        box(tm, (sd * (mx + 0.05), fb[1] + 0.02, mz), (0.1, 0.04, 0.07), 'trim')
        box(tm, (sd * (mx + 0.14), fb[1] + 0.09, mz), (0.13, 0.11, 0.16), 'paint')
        box(tm, (sd * (mx + 0.14), fb[1] + 0.09, mz - 0.082), (0.11, 0.09, 0.005), 'chrome')
        # side skirts between the arches
        zs0, zs1 = T['wr'] + R + 0.12, T['wf'] - R - 0.12
        sx = side_x((zs0 + zs1) / 2, y0 + 0.06)
        box(tm, (sd * (sx - 0.005), y0 + 0.05, (zs0 + zs1) / 2), (0.05, 0.09, zs1 - zs0), 'trim')
        # door seams and handles (body side)
        seams = [zB, zF] + ([rb[0] + 0.06] if T['doors'] == 4 else [])
        for zz in seams:
            if sd == 1 and zz in (zB, zF):
                continue  # the driver's door is cut out of the body; its edge is the seam
            for k in range(8):
                y1 = y0 + 0.07 + (belt - 0.04 - y0 - 0.07) * k / 8; y2 = y0 + 0.07 + (belt - 0.04 - y0 - 0.07) * (k + 1) / 8
                x1, x2 = side_x(zz, y1) + 0.002, side_x(zz, y2) + 0.002
                a, b, c, d = tm.vert((sd * x1, y1, zz - 0.004)), tm.vert((sd * x1, y1, zz + 0.004)), tm.vert((sd * x2, y2, zz + 0.004)), tm.vert((sd * x2, y2, zz - 0.004))
                tm.face([a, b, c, d] if sd == 1 else [d, c, b, a], 'gap')
        hy_ = belt - 0.13
        for zz in [zB + 0.32] + ([rb[0] + 0.38] if T['doors'] == 4 else []):
            if sd == 1 and zz == zB + 0.32:
                continue
            box(tm, (sd * (side_x(zz, hy_) + 0.012), hy_, zz), (0.025, 0.035, 0.17), 'chrome')
        # wheel arch lips
        for wz in (T['wf'], T['wr']):
            ra, rb_ = R + 0.075, R + 0.115
            xin = side_x(wz, R + 0.02) - 0.1; xout = side_x(wz, R + 0.02) + 0.012
            ring = []
            for k in range(15):
                ang = math.pi * (-0.06 + 1.12 * k / 14)
                row = []
                for (rr, xx) in ((ra, xin), (ra, xout), (rb_, xout), (rb_, xin)):
                    row.append(tm.vert((sd * xx, R + 0.02 + rr * math.sin(ang), wz + rr * math.cos(ang))))
                ring.append(row)
            lip = 'trim' if kind in ('suv', 'pickup') else 'paint'
            for k in range(14):
                for e in range(4):
                    q = [ring[k][e], ring[k + 1][e], ring[k + 1][(e + 1) % 4], ring[k][(e + 1) % 4]]
                    tm.face(q if sd == 1 else list(reversed(q)), lip)
            # inner arch liner so you don't see into the body
            liner = []
            for k in range(15):
                ang = math.pi * (-0.06 + 1.12 * k / 14)
                liner.append([tm.vert((sd * xx, R + 0.02 + (ra - 0.004) * math.sin(ang), wz + (ra - 0.004) * math.cos(ang))) for xx in (xout, side_x(wz, R) - 0.35)])
            for k in range(14):
                q = [liner[k][0], liner[k][1], liner[k + 1][1], liner[k + 1][0]]
                tm.face(q if sd == 1 else list(reversed(q)), 'trim')
    # grille, intake, plates area, diffuser, exhausts
    gw = hw_n * 0.95
    box(tm, (0, T['hy'] - 0.02, L - 0.01), (gw, 0.17, 0.06), 'chrome')
    box(tm, (0, T['hy'] - 0.02, L + 0.004), (gw - 0.05, 0.13, 0.06), 'trim')
    box(tm, (0, y0 + 0.1, L - 0.02), (hw_n * 1.3, 0.12, 0.08), 'trim')
    box(tm, (0, y0 + 0.08, -L + 0.0), (halfw(-L) * 1.5, 0.1, 0.08), 'trim')
    for sd in (1, -1):
        cyl(tm, (sd * 0.55, y0 + 0.05, -L - 0.01), 0.04, 0.16, 'chrome', axis='z', seg=12)
    if kind in ('sedan', 'coupe'):
        box(tm, (0, ytop(-L + 0.2) + 0.03, -L + 0.2), (W - 0.6, 0.03, 0.14), 'paint')  # small boot spoiler
    if T.get('rails'):
        for sd in (1, -1):
            box(tm, (sd * (gh(0.5, 1, 1)[0] - 0.1), max(rt[1], ft[1]) + 0.09, (rt[0] + ft[0]) / 2), (0.05, 0.05, (ft[0] - rt[0]) * 0.85), 'trim')
    if T.get('bed'):
        b0, b1 = T['bed']
        box(tm, (0, 1.17, (b0 + b1) / 2), (W - 0.14, 0.03, b1 - b0), 'trim')  # tonneau cover
        for sd in (1, -1):
            box(tm, (sd * (W / 2 - 0.05), 1.18, (b0 + b1) / 2), (0.06, 0.04, b1 - b0), 'paint')
    # interior: seats, dash, wheel
    sx_ = (fb[0] - rb[0]); fz = fb[0] - 0.85; sy = y0 + 0.35; ix = W / 2 - 0.5
    for x in (ix, -ix):
        box(tm, (x, sy, fz), (0.48, 0.14, 0.52), 'interior'); box(tm, (x, sy + 0.37, fz - 0.26), (0.48, 0.64, 0.12), 'interior', rotx=-0.18)
        box(tm, (x, sy + 0.76, fz - 0.3), (0.26, 0.16, 0.1), 'interior')
    if T['doors'] == 4 and not T.get('bed'):
        box(tm, (0, sy, rb[0] + 0.62), (W - 0.45, 0.14, 0.5), 'interior'); box(tm, (0, sy + 0.34, rb[0] + 0.38), (W - 0.45, 0.6, 0.12), 'interior', rotx=-0.15)
    box(tm, (0, fb[1] - 0.12, fb[0] - 0.2), (W - 0.3, 0.24, 0.38), 'interior')
    cyl(tm, (ix, fb[1] - 0.04, fb[0] - 0.44), 0.18, 0.03, 'trim', axis='z', seg=18)
    det = tm.obj(kind + '_detail')

    # join the body pieces into one object; the door keeps its window
    for o in (body, green, det, door, dwin_o):
        o.select_set(False)
    bpy.ops.object.select_all(action='DESELECT')
    for o in (body, green, det): o.select_set(True)
    bpy.context.view_layer.objects.active = body; bpy.ops.object.join(); body.name = kind
    bpy.ops.object.select_all(action='DESELECT')
    for o in (door, dwin_o): o.select_set(True)
    bpy.context.view_layer.objects.active = door; bpy.ops.object.join(); door.name = kind + '_door'
    # hinge at the door's front edge, like the game's door pivot
    hinge = G2B((W / 2 + 0.006, 0, fb[0] - 0.05))
    bpy.context.scene.cursor.location = hinge
    bpy.ops.object.select_all(action='DESELECT'); door.select_set(True); bpy.context.view_layer.objects.active = door
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    for o in (body, door):
        for p in o.data.polygons: p.use_smooth = True
        try:
            o.data.set_sharp_from_angle(angle=math.radians(40))
        except Exception:
            pass
    return body, door

def wheel():
    R0 = 0.36
    tm = MB(); seg = 36
    prof = [(0.245, -0.118), (0.30, -0.123), (0.338, -0.116), (0.356, -0.1), (0.36, -0.07), (0.36, 0.07), (0.356, 0.1), (0.338, 0.116), (0.30, 0.123), (0.245, 0.118)]
    ids = []
    for k in range(seg + 1):
        a = 2 * math.pi * k / seg
        ids.append([tm.vert((x, r * math.cos(a), r * math.sin(a))) for (r, x) in prof])
    for k in range(seg):
        for j in range(len(prof) - 1):
            r0, x0 = prof[j]; r1, x1 = prof[j + 1]
            q = [ids[k][j], ids[k][j + 1], ids[k + 1][j + 1], ids[k + 1][j]]
            tread = 3 <= j <= 5
            if tread:
                uv = [(k / seg * 4, (x0 + 0.1) / 0.2), (k / seg * 4, (x1 + 0.1) / 0.2), ((k + 1) / seg * 4, (x1 + 0.1) / 0.2), ((k + 1) / seg * 4, (x0 + 0.1) / 0.2)]
            else:
                def wuv(r, kk): a = 2 * math.pi * kk / seg; return (0.5 + math.cos(a) * r / (2 * R0), 0.5 + math.sin(a) * r / (2 * R0))
                uv = [wuv(r0, k), wuv(r1, k), wuv(r1, k + 1), wuv(r0, k + 1)]
            tm.face(q, 'tread' if tread else 'wall', uv)
    tire = tm.obj('wheel_tire')
    rm = MB()
    # barrel, lip, dished face with ten spokes on both sides, hub, brake disc
    for sd in (1, -1):
        lip = [[rm.vert((sd * x, r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg))) for (r, x) in ((0.247, 0.118), (0.235, 0.1), (0.228, 0.06))] for k in range(seg + 1)]
        for k in range(seg):
            for j in range(2):
                q = [lip[k][j], lip[k][j + 1], lip[k + 1][j + 1], lip[k + 1][j]]
                rm.face(q if sd == 1 else list(reversed(q)), 'rim')
        for s_ in range(10):
            a = 2 * math.pi * s_ / 10 + (0.12 if s_ % 2 else -0.12)
            ca, sa = math.cos(a), math.sin(a)
            c = Vector((sd * 0.085, ca * 0.14, sa * 0.14))
            box(rm, c, (0.03, 0.17, 0.035), 'rim', rotx=-a + math.pi / 2)
        cyl(rm, (sd * 0.09, 0, 0), 0.062, 0.04, 'rim', axis='x', seg=16)
    cyl(rm, (0, 0, 0), 0.2, 0.025, 'trim', axis='x', seg=24)  # brake disc
    cyl(rm, (0, 0, 0), 0.232, 0.2, 'trim', axis='x', seg=seg)  # barrel
    rim = rm.obj('wheel_rim')
    return tire, rim

out = args[0]
made = []
for k in CT:
    b, d = build(k); made += [b.name, d.name]
t, r = wheel(); made += [t.name, r.name]
bpy.ops.object.select_all(action='DESELECT')
for n in made: bpy.data.objects[n].select_set(True)
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', use_selection=True, export_apply=True, export_yup=True)
print('CARS_OK', made, out)

if len(args) > 1:  # preview: all six side by side
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT'
    sc.render.resolution_x, sc.render.resolution_y = 1400, 700
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.7, 0.75, 0.82, 1)
    bpy.ops.object.light_add(type='SUN', rotation=(0.8, 0.3, 0.7)); bpy.context.object.data.energy = 4
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
    xs = 0
    for i, k in enumerate(CT):
        T = CT[k]; off = Vector(((i % 3) * 6.5 - 6.5, (i // 3) * 7.0 - 3.5, 0))
        for n in (k, k + '_door'):
            bpy.data.objects[n].location += off
        for wz, wx in ((T['wf'], 1), (T['wf'], -1), (T['wr'], 1), (T['wr'], -1)):
            for n in ('wheel_tire', 'wheel_rim'):
                c = bpy.data.objects[n].copy(); bpy.context.scene.collection.objects.link(c)
                c.scale = (T['R'] / 0.36,) * 3; c.location = off + G2B((wx * (T['W'] / 2 - 0.16), T['R'], wz))
    bpy.data.objects['wheel_tire'].hide_render = True; bpy.data.objects['wheel_rim'].hide_render = True
    bpy.ops.object.camera_add(location=(14, -16, 9)); cam = bpy.context.object
    cam.rotation_euler = (Vector((0, 0, 0.6)) - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 38; sc.camera = cam
    sc.render.filepath = os.path.join(os.path.abspath(args[1]), 'cars.png'); bpy.ops.render.render(write_still=True)
    print('PREVIEW_OK')
