# Builds Sunline City's supercars in Blender and exports models/supercars.glb.
#   blender --background --factory-startup --python tools/blender/supercars.py -- models/supercars.glb [preview_dir]
#
# Three original designs (low, wide, mid-engined hypercar proportions; no real brand's shapes or badges):
#   super  - "Vortex": swoopy wedge, teardrop canopy, deep side intakes, raised rear wing
#   proto  - "Raiden": concept racer, long low nose, big fenders, LED light lines down the flanks, fin + big wing
#   gt     - "Meridian": smooth grand tourer, two-tone sides, oval grille, quad exhaust
# Game space: x = car's left, y = up, z = forward; converted to Blender (x, -z, y), glTF exports it back.
# Objects per car: <kind> (paint, glass, trim, chrome, gap, head, tail, interior, carbon, led), <kind>_door (origin on
# the hinge). Shared: swheel_tire (tread + wall), swheel_rim (rim + trim), swheel_caliper (caliper), radius 0.36 m.
import bpy, sys, math, os
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from carkit import *
init_mats()
MAT['paint'].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.75, 0.25, 0.03, 1)

D = {
 'super': dict(L=2.27, W=2.0, R=0.355, wf=1.33, wr=-1.32, sill=0.12, nose_w=0.6, tail_w=0.86, hip_f=0.035, hip_r=0.075, waist=0.1, zw=-0.4,
   ntop=2.4, nbot=5.0, tumble=0.18, fr_f=0.1, fr_r=0.08, intake=True, wing='raised', ty=0.8, lights='swept', twotone=False, roofm='carbon', exh='center2',
   top=[(-2.27, 0.84), (-1.9, 0.94), (-1.2, 0.97), (-0.6, 0.92), (0.3, 0.8), (1.0, 0.7), (1.7, 0.6), (2.1, 0.5), (2.27, 0.4)],
   zA=0.55, zW=-0.05, zR=-0.75, zC=-1.75, roof=[(0.55, 0), (0.25, 0.22), (-0.05, 0.35), (-0.5, 0.37), (-0.9, 0.29), (-1.4, 0.12), (-1.75, 0)],
   cw=[(0.55, 0.5), (0.0, 0.68), (-0.6, 0.66), (-1.2, 0.5), (-1.75, 0.3)]),
 'proto': dict(L=2.4, W=1.98, R=0.35, wf=1.45, wr=-1.36, sill=0.1, nose_w=0.5, tail_w=0.8, hip_f=0.06, hip_r=0.09, waist=0.14, zw=-0.3,
   ntop=2.2, nbot=5.0, tumble=0.22, fr_f=0.16, fr_r=0.12, intake=False, wing='race', ty=0.74, lights='blade', twotone=False, roofm='paint', exh='twin',
   top=[(-2.4, 0.78), (-2.0, 0.88), (-1.3, 0.93), (-0.6, 0.86), (0.2, 0.71), (1.0, 0.59), (1.7, 0.47), (2.2, 0.36), (2.4, 0.28)],
   zA=0.45, zW=0.0, zR=-0.55, zC=-1.6, roof=[(0.45, 0), (0.18, 0.24), (-0.1, 0.35), (-0.5, 0.34), (-1.0, 0.2), (-1.6, 0)],
   cw=[(0.45, 0.38), (0.0, 0.55), (-0.5, 0.55), (-1.1, 0.38), (-1.6, 0.2)]),
 'gt': dict(L=2.27, W=2.04, R=0.36, wf=1.36, wr=-1.36, sill=0.12, nose_w=0.7, tail_w=0.88, hip_f=0.03, hip_r=0.05, waist=0.04, zw=-0.2,
   ntop=2.6, nbot=5.0, tumble=0.15, fr_f=0.06, fr_r=0.07, intake=True, wing='lip', ty=0.82, lights='dots', twotone=True, roofm='paint', exh='quad',
   top=[(-2.27, 0.82), (-1.9, 0.92), (-1.2, 0.95), (-0.5, 0.92), (0.3, 0.84), (1.0, 0.76), (1.7, 0.68), (2.1, 0.6), (2.27, 0.48)],
   zA=0.62, zW=0.0, zR=-0.7, zC=-1.85, roof=[(0.62, 0), (0.28, 0.23), (0.0, 0.32), (-0.5, 0.33), (-1.0, 0.24), (-1.5, 0.1), (-1.85, 0)],
   cw=[(0.62, 0.55), (0.0, 0.72), (-0.7, 0.7), (-1.3, 0.55), (-1.85, 0.35)]),
}

def apply_mods(o):
    bpy.context.view_layer.objects.active = o
    for md in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=md.name)

def build(kind):
    T = D[kind]; L, W, R, sill = T['L'], T['W'], T['R'], T['sill']; wf, wr = T['wf'], T['wr']
    ytc = spline(T['top'])
    def hw(z):
        t = z / L
        f = 1 - (1 - T['nose_w']) * sstep(0.42, 1.0, t) ** 1.5 if t > 0 else 1 - (1 - T['tail_w']) * sstep(0.62, 1.0, -t) ** 2
        f *= math.sqrt(max(0.0, 1 - min(1.0, abs(t)) ** 10)) * 0.92 + 0.08 if abs(t) > 0.97 else 1.0
        return W / 2 * f + T['hip_f'] * math.exp(-((z - wf) / 0.55) ** 2) + T['hip_r'] * math.exp(-((z - wr) / 0.6) ** 2) - T['waist'] * math.exp(-((z - T['zw']) / 0.45) ** 2)
    def yb(z): return sill + 0.1 * sstep(0.72, 1.0, abs(z) / L) ** 2
    def fr(z): return T['fr_f'] * math.exp(-((z - wf) / 0.7) ** 2) + T['fr_r'] * math.exp(-((z - wr) / 0.75) ** 2)
    def body_pt(z, a):
        b, t = yb(z), max(ytc(z), yb(z) + 0.15); n = T['ntop'] if math.sin(a) > 0 else T['nbot']
        cx, cy = se(a, n); up = max(0.0, cy)
        x = hw(z) * cx * (1 - T['tumble'] * up ** 1.5)
        y = (b + t) / 2 + (t - b) / 2 * cy + fr(z) * cx * cx * up ** 0.6
        return (x, y, z)

    mb = MB(); NZ, NA = 84, 68
    zs = [-L * math.cos(math.pi * i / (NZ - 1)) for i in range(NZ)]
    rows = [[body_pt(z, 2 * math.pi * j / NA) for j in range(NA)] for z in zs]
    def bodymat(i, j):
        if not T['twotone']: return 'paint'
        z = zs[i]; p = rows[i][j]
        line = 0.36 + 0.12 * math.exp(-((z - (wf + wr) / 2) / 1.1) ** 2)
        return 'carbon' if p[1] < line else 'paint'
    ids = mb.grid(rows, 'paint', closed_u=True, flip=True, mats=bodymat)
    mb.fan(ids[0], 'paint', flip=False); mb.fan(ids[-1], 'paint', flip=True)
    body = mb.obj(kind + '_lower')
    bv = body.modifiers.new('bv', 'BEVEL'); bv.width = 0.035; bv.segments = 3; bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(40)
    apply_mods(body)
    cutters = []
    for wz in (wf, wr):
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=R + 0.055, depth=W + 0.8, location=G2B((0, R + 0.01, wz)), rotation=(0, math.pi / 2, 0))
        cutters.append(bpy.context.object)
    zi = wr + R + 0.42
    if T['intake']:
        for sd in (1, -1):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1, location=G2B((sd * (hw(zi) + 0.02), 0.6, zi)))
            s = bpy.context.object; s.scale = (0.3, 0.55, 0.2); cutters.append(s)
    for ct in cutters:
        bo = body.modifiers.new('cut', 'BOOLEAN'); bo.object = ct; bo.operation = 'DIFFERENCE'; bo.solver = 'EXACT'
    # driver's door (left, +x), behind the front arch
    zF = wf - R - 0.13; zB = zF - 1.12 if not T['intake'] else max(zF - 1.12, zi + 0.36)
    belt = ytc((zF + zB) / 2) + 0.02
    bpy.ops.mesh.primitive_cube_add(size=1, location=G2B((W / 2 + 0.2, (sill + 0.06 + belt) / 2, (zF + zB) / 2)))
    dcut = bpy.context.object; dcut.scale = (0.6, zF - zB - 0.008, belt - sill - 0.06)
    door = body.copy(); door.data = body.data.copy(); door.name = kind + '_door'; bpy.context.scene.collection.objects.link(door); door.modifiers.clear()
    bo = body.modifiers.new('door', 'BOOLEAN'); bo.object = dcut; bo.operation = 'DIFFERENCE'; bo.solver = 'EXACT'
    for wz in (wf,):
        bo2 = door.modifiers.new('arch', 'BOOLEAN'); bo2.object = cutters[0]; bo2.operation = 'DIFFERENCE'; bo2.solver = 'EXACT'
    bo3 = door.modifiers.new('door', 'BOOLEAN'); bo3.object = dcut; bo3.operation = 'INTERSECT'; bo3.solver = 'EXACT'
    apply_mods(body); apply_mods(door)
    for o in cutters + [dcut]: bpy.data.objects.remove(o, do_unlink=True)

    # surface probes on the finished shell (for lights, vents, trim that sit on the skin)
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(body, dg)
    def hit(o, d):
        r = bvh.ray_cast(G2B(o), Vector(d))
        return None if r[0] is None else Vector((r[0].x, r[0].z, -r[0].y))  # back to game space
    def down(x, z):
        h = hit((x, 3.0, z), (0, 0, -1)); return h.y if h else ytc(z)
    def side(sd, y, z):
        h = hit((sd * 3.0, y, z), (-sd, 0, 0)); return abs(h.x) if h else hw(z)
    def front(x, y):
        h = hit((x, y, L + 2), (0, 1, 0)); return h.z if h else L
    def back(x, y):
        h = hit((x, y, -L - 2), (0, -1, 0)); return h.z if h else -L
    def nrm_at(o, d):
        r = bvh.ray_cast(G2B(o), Vector(d))
        return None if r[0] is None else (Vector((r[0].x, r[0].z, -r[0].y)), Vector((r[1].x, r[1].z, -r[1].y)))

    # ---- canopy: teardrop glass bubble, roof panel, buttresses
    gm = MB(); rf = spline(T['roof']); cwf = spline(T['cw']); NZc, NK = 34, 22
    def base_y(z, x): return down(min(abs(x), hw(z) - 0.05), z) - 0.015
    crows = []; zc = [T['zC'] + (T['zA'] - T['zC']) * (1 - math.cos(math.pi * i / (NZc - 1))) / 2 for i in range(NZc)]
    for z in zc:
        cwb = cwf(z); row = []
        for k in range(NK + 1):
            a = math.pi * k / NK; ca, sa = math.cos(a), math.sin(a)
            x = cwb * ca * (1 - 0.2 * sa ** 1.3); yb_ = base_y(z, cwb * ca)
            row.append((x, yb_ + max(0.0, rf(z)) * sa ** 0.75 + 0.012 * sa, z))
        crows.append(row)
    def cmat(i, j):
        z = (zc[i] + zc[i + 1]) / 2; a = math.pi * (j + 0.5) / NK; topband = abs(a - math.pi / 2) < 0.62
        if z > T['zW']: return 'glass'
        if z > T['zR']: return T['roofm'] if topband else 'glass'
        if kind == 'super' and topband: return 'glass'
        return 'paint'
    gm.grid(crows, 'glass', flip=True, mats=cmat)
    # dark frame around the side glass
    for sd in (1, -1):
        fr_ = []
        for i in range(NZc):
            z = zc[i]
            if z < T['zR'] - 0.05 or z > T['zA'] - 0.02: continue
            k = 3 if sd == 1 else NK - 3; p = crows[i][k]; q = crows[i][k - 1 if sd == 1 else k + 1]
            fr_.append([(p[0] + sd * 0.004, p[1], z), (q[0] + sd * 0.004, q[1], z)])
        if len(fr_) > 1: gm.grid(fr_, 'trim', flip=(sd == -1))
    green = gm.obj(kind + '_canopy')

    # ---- details on the skin
    tm = MB(); lm = MB(); parts = []
    def strip(pts, wid, m, lift=0.006, nrm=None):
        """ribbon along points (game space) laid on the skin; nrm(i) gives the offset direction"""
        rows_ = []
        for i, p in enumerate(pts):
            p = Vector(p); n = nrm(i) if nrm else Vector((0, 1, 0))
            t = Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)]); t.normalize()
            b = t.cross(n); b.normalize()
            rows_.append([tuple(p + n * lift - b * wid / 2), tuple(p + n * lift + b * wid / 2)])
        tm.grid(rows_, m)
        tm.grid(rows_, m, flip=True)
    for sd in (1, -1):
        hwN = hw(L - 0.05)
        if T['lights'] == 'swept':   # teardrop lens sweeping back over the front fender, LED brow inside
            rows_ = []
            for i in range(9):
                u = i / 8; z = L - 0.06 - 0.6 * u; xo = hw(z) * 0.95; wdt = 0.26 - 0.2 * u
                row = []
                for j in range(4):
                    x = xo - wdt * j / 3; row.append((sd * x, down(x, z) + 0.007, z))
                rows_.append(row)
            tm.grid(rows_, 'carbon', flip=(sd == -1))   # dark glossy housing; the projectors and LED brow are the light
            for u, rr in ((0.12, 0.05), (0.3, 0.04)):   # twin projectors inside the lens
                z = L - 0.06 - 0.6 * u; x = hw(z) * 0.95 - (0.26 - 0.2 * u) * 0.45
                hn = nrm_at((sd * x, 3.0, z), (0, 0, -1))
                if hn: projector(tm, tuple(hn[0] + hn[1] * 0.01), hn[1], rr)
            strip([(sd * (hw(L - 0.08 - 0.5 * u) * 0.95 - 0.03), down(hw(L - 0.08 - 0.5 * u) * 0.95 - 0.03, L - 0.08 - 0.5 * u) + 0.012, L - 0.08 - 0.5 * u) for u in [k / 10 for k in range(11)]], 0.018, 'led')
        elif T['lights'] == 'blade':  # razor-thin lens, then a glowing line runs from it down the whole flank
            strip([(sd * (hw(L - 0.1 - 0.45 * u) * 0.93), down(hw(L - 0.1 - 0.45 * u) * 0.93, L - 0.1 - 0.45 * u) + 0.008, L - 0.1 - 0.45 * u) for u in [k / 10 for k in range(11)]], 0.06, 'head')
            for u in (0.15, 0.4, 0.65):   # three tiny projectors in the blade
                z = L - 0.1 - 0.45 * u; x = hw(z) * 0.93
                hn = nrm_at((sd * x, 3.0, z), (0, 0, -1))
                if hn: projector(tm, tuple(hn[0] + hn[1] * 0.012), hn[1], 0.022)
            line = []
            z0_, z1_ = wf - R - 0.12, wr + R + 0.2
            for k in range(30):
                u = k / 29; z = z0_ + (z1_ - z0_) * u
                y = 0.5 - 0.1 * math.sin(math.pi * u) + 0.06 * u
                line.append((sd * (side(sd, y, z) + 0.003), y, z))
            strip(line, 0.022, 'led', lift=0.004, nrm=lambda i, sd=sd: Vector((sd, 0, 0)))
        else:  # 'dots': three short LED bars stacked in a lens on the nose
            for k in range(3):
                x0 = hwN * 0.62 + 0.0; z = L - 0.12 - k * 0.07; x = hw(z) * 0.82 - k * 0.02
                box(tm, (sd * x, down(x, z) + 0.006, z), (0.12, 0.012, 0.035), 'led')
            rows_ = [[(sd * (hw(L - 0.06 - 0.3 * u) * 0.9 - 0.19 * j / 3), down(hw(L - 0.06 - 0.3 * u) * 0.9 - 0.19 * j / 3, L - 0.06 - 0.3 * u) + 0.004, L - 0.06 - 0.3 * u) for j in range(4)] for u in [i / 6 for i in range(7)]]
            tm.grid(rows_, 'carbon', flip=(sd == -1))
            for k in range(2):   # round projectors under the LED bars
                z = L - 0.1 - k * 0.12; x = hw(z) * 0.72 - k * 0.04
                hn = nrm_at((sd * x, 3.0, z), (0, 0, -1))
                if hn: projector(tm, tuple(hn[0] + hn[1] * 0.012), hn[1], 0.038)
        # mirrors: aero teardrop housings on slim carbon stalks, mirror glass facing back
        mz = T['zA'] - 0.12; mx = cwf(mz) + 0.05; my = base_y(mz, cwf(mz)) + 0.12
        parts.append(bev_cube('stalk', (sd * (mx + 0.07), my - 0.02, mz + 0.01), (0.16, 0.018, 0.035), 'carbon', bevel=0.007, rotz=-sd * 0.35))
        parts.append(ellipsoid('mirror', (sd * (mx + 0.17), my + 0.03, mz - 0.02), (0.085, 0.045, 0.1), 'paint', seg=20, ring=10))
        disc_ring(tm, (sd * (mx + 0.17), my + 0.03, mz - 0.075), (0, 0, -1), 0.0, 0.04, 'chrome', seg=16)
        # flush door handle and a dark slot behind it
        hz = zB + 0.2; hy = belt - 0.09
        hx = side(sd, hy, hz)
        box(tm, (sd * (hx + 0.003), hy, hz), (0.006, 0.022, 0.16), 'gap')
        box(tm, (sd * (hx + 0.006), hy + 0.002, hz), (0.005, 0.012, 0.13), 'chrome')
        # carbon side skirt between the arches
        sk = []
        for k in range(16):
            z = (wr + R + 0.1) + ((wf - R - 0.1) - (wr + R + 0.1)) * k / 15
            sk.append([(sd * (side(sd, sill + 0.03, z) + 0.03), sill + 0.0, z), (sd * (side(sd, sill + 0.13, z) + 0.008), sill + 0.13, z)])
        tm.grid(sk, 'carbon', flip=(sd == 1))
        # arch liners so you can't see into the body
        for wz in (wf, wr):
            ra = R + 0.05; xin = hw(wz) - 0.45
            liner = []; last = None
            for k in range(25):
                ang = math.pi * (-0.06 + 1.12 * k / 24); ca, sa = math.cos(ang), math.sin(ang)
                yy = R + 0.01 + ra * sa; zz = wz + ra * ca
                # probe just outside the opening so the liner's outer edge tucks under the fender lip
                h = hit((sd * 3.0, R + 0.01 + (ra + 0.03) * sa, wz + (ra + 0.03) * ca), (-sd, 0, 0))
                xo = abs(h.x) - 0.03 if h else (last if last is not None else hw(wz) - 0.06)
                last = xo
                cap = min(down(xo, zz), down(xin, zz)) - 0.02   # never poke out above a low fender
                liner.append([(sd * xo, min(yy, cap), zz), (sd * xin, min(yy, cap), zz)])
            lm.grid(liner, 'gap'); lm.grid(liner, 'gap', flip=True)
        # side intake liner (inside-out shell, only seen from the opening) + fins
        if T['intake']:
            cx_ = hw(zi) + 0.02; sh = []
            for i in range(13):
                th = math.pi * i / 12; row = []
                for j in range(17):
                    ph = 2 * math.pi * j / 16
                    row.append((sd * (cx_ - 0.29 * math.sin(th)), 0.6 + 0.195 * math.cos(th), zi + 0.54 * math.sin(th) * math.cos(ph) * 0 + 0.54 * math.cos(ph) * math.sin(th) ** 0.5 * 0.0))
                sh.append(row)
            # simple dark backing plate + three fins
            box(tm, (sd * (cx_ - 0.24), 0.6, zi), (0.02, 0.36, 0.95), 'gap')
            for f in range(5):   # thin carbon vanes stepping into the duct
                yy = 0.48 + f * 0.055; ww = 0.85 * math.sqrt(max(0.05, 1 - ((yy - 0.6) / 0.2) ** 2))
                box(tm, (sd * (cx_ - 0.13), yy, zi), (0.22, 0.007, ww), 'carbon', rotz=sd * 0.25)
    # front: intakes and splitter
    for (x0, x1, y0, y1) in ((-0.42, 0.42, sill + 0.06, sill + 0.22), (0.5, 0.82, sill + 0.06, sill + 0.24), (-0.82, -0.5, sill + 0.06, sill + 0.24)):
        if T['lights'] == 'dots' and x0 < 0 < x1:
            continue
        g = [[(x0 + (x1 - x0) * i / 10, y0 + (y1 - y0) * j / 4, 0) for j in range(5)] for i in range(11)]
        g = [[(p[0], p[1], front(p[0], p[1]) + 0.006) for p in row] for row in g]
        tm.grid(g, 'gap', flip=True)
        # honeycomb-style diamond mesh in front of the opening, following the nose's curve per bar
        nv0 = len(tm.v)
        lattice(tm, Vector(((x0 + x1) / 2, (y0 + y1) / 2, 0.0)), Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1)),
                x1 - x0 - 0.03, y1 - y0 - 0.02, 0.045, 'carbon', bar=0.008, depth=0.012)
        for vi in range(nv0, len(tm.v)):   # wrap the flat mesh onto the curved nose
            vx, vy, vz = tm.v[vi]; tm.v[vi] = (vx, vy, front(vx, vy) + 0.004 + vz)
        # carbon surround
        for (yy, hh) in ((y0 - 0.008, 0.012), (y1 + 0.008, 0.012)):
            rowp = [[(x, yy - hh / 2, front(x, yy) + 0.008), (x, yy + hh / 2, front(x, yy) + 0.008)] for x in [x0 + (x1 - x0) * i / 10 for i in range(11)]]
            tm.grid(rowp, 'carbon', flip=True)
    if T['lights'] == 'dots':   # oval grille with a bright surround
        ring_o, ring_i = [], []
        for k in range(33):
            a = 2 * math.pi * k / 32; x, y = 0.25 * math.cos(a), 0.31 + 0.1 * math.sin(a)
            ring_o.append((x * 1.08, (y - 0.31) * 1.12 + 0.31)); ring_i.append((x, y))
        rr = [[(p[0], p[1], front(p[0], p[1]) + 0.012) for p in (ring_o[k], ring_i[k])] for k in range(33)]
        tm.grid(rr, 'chrome', flip=True)
        g = [[(0.245 * (2 * i / 8 - 1), 0.31 + 0.095 * (2 * j / 4 - 1), 0) for j in range(5)] for i in range(9)]
        g = [[(p[0] * math.sqrt(max(0.05, 1 - ((p[1] - 0.31) / 0.1) ** 2)), p[1], 0) for p in row] for row in g]
        g = [[(p[0], p[1], front(p[0], p[1]) + 0.008) for p in row] for row in g]
        tm.grid(g, 'trim', flip=True)
    box(tm, (0, sill + 0.015, L - 0.26), (2 * hw(L - 0.26) * 0.86, 0.018, 0.26), 'carbon')
    # rear: tail light bar, diffuser, exhausts
    tl = []
    for k in range(25):
        x = (2 * k / 24 - 1) * hw(-L + 0.1) * 0.9
        tl.append([(x, T['ty'] - 0.02, back(x, T['ty'] - 0.02) - 0.006), (x, T['ty'] + 0.025, back(x, T['ty'] + 0.025) - 0.006)])
    tm.grid(tl, 'tail')
    tb = [[(x, T['ty'] - 0.035, back(x, T['ty'] - 0.035) - 0.003), (x, T['ty'] + 0.04, back(x, T['ty'] + 0.04) - 0.003)] for x in [(2 * k / 24 - 1) * hw(-L + 0.1) * 0.93 for k in range(25)]]
    tm.grid(tb, 'gap')   # dark surround behind the light bar
    for k in range(-5, 6):   # segmented look: thin dark dividers across the bar
        x = k * hw(-L + 0.1) * 0.9 / 5.5
        box(tm, (x, T['ty'] + 0.002, back(x, T['ty']) - 0.008), (0.006, 0.05, 0.006), 'gap')
    # rear mesh panel between the lights and the diffuser
    px = hw(-L + 0.1) * 0.62; py0, py1 = sill + 0.2, T['ty'] - 0.09
    if py1 - py0 > 0.12:
        g = [[(-px + 2 * px * i / 12, py0 + (py1 - py0) * j / 4, 0) for j in range(5)] for i in range(13)]
        tm.grid([[(p_[0], p_[1], back(p_[0], p_[1]) - 0.005) for p_ in row] for row in g], 'gap')
        nv0 = len(tm.v)
        lattice(tm, Vector((0, (py0 + py1) / 2, 0)), Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, -1)), 2 * px - 0.03, py1 - py0 - 0.02, 0.05, 'carbon', bar=0.008, depth=0.012)
        for vi in range(nv0, len(tm.v)):
            vx, vy, vz = tm.v[vi]; tm.v[vi] = (vx, vy, back(vx, vy) - 0.007 + vz)
    dwid = 2 * hw(-L + 0.25) * 0.78
    box(tm, (0, sill + 0.03, -L + 0.3), (dwid, 0.03, 0.42), 'carbon')
    for f in range(-4, 5):   # diffuser strakes, taller toward the outside
        box(tm, (f * dwid / 9.5, sill + 0.08 + 0.012 * abs(f), -L + 0.27), (0.008, 0.11 + 0.025 * abs(f), 0.36), 'carbon')
    ex = {'center2': [(-0.1, 0.55), (0.1, 0.55)], 'twin': [(-0.32, 0.3), (0.32, 0.3)], 'quad': [(-0.2, 0.26), (-0.07, 0.26), (0.07, 0.26), (0.2, 0.26)]}[T['exh']]
    for (x, y) in ex:
        z = back(x, y)
        cyl(tm, (x, y, z + 0.03), 0.056, 0.03, 'gap', axis='z', seg=24)               # dark recess in the bodywork
        cyl(tm, (x, y, z + 0.02), 0.048, 0.14, 'chrome', axis='z', seg=24)            # polished tip
        cyl(tm, (x, y, z - 0.047), 0.04, 0.008, 'gap', axis='z', seg=24)              # soot-dark inside
    # panel gaps on the nose (luggage lid) and the engine cover
    def gap_loop(z0, z1, xf0, xf1):
        pts = []
        for k in range(14): z = z0 + (z1 - z0) * k / 13; pts.append((hw(z) * (xf0 + (xf1 - xf0) * k / 13), z))
        loop = pts + [(-x, z) for (x, z) in reversed(pts)]
        line = [(x, down(x, z) + 0.003, z) for (x, z) in loop] + [(loop[0][0], down(loop[0][0], loop[0][1]) + 0.003, loop[0][1])]
        strip(line, 0.007, 'gap', lift=0.0015)
    gap_loop(T['zA'] + 0.08, L - 0.32, 0.5, 0.42)
    gap_loop(T['zC'] - 0.08, -L + 0.5, 0.55, 0.6)
    # nose badge: small chrome oval
    parts.append(ellipsoid('badge', (0, down(0, L - 0.24) + 0.002, L - 0.24), (0.045, 0.008, 0.03), 'chrome', seg=16, ring=6))
    # wings
    if T['wing'] in ('raised', 'race'):
        span = 1.62 if T['wing'] == 'raised' else 1.86; zw_ = -L + 0.3; yd = down(0.3, zw_); hgt = 0.22 if T['wing'] == 'raised' else 0.36
        for sd in (1, -1):   # swan-neck stands
            parts.append(bev_cube('st', (sd * 0.34, yd + hgt * 0.45, zw_ + 0.06), (0.022, hgt * 0.95, 0.1), 'carbon', bevel=0.008, rotx=0.25))
            parts.append(bev_cube('st2', (sd * 0.34, yd + hgt + 0.035, zw_ - 0.02), (0.022, 0.06, 0.14), 'carbon', bevel=0.008))
        airfoil(tm, (0, yd + hgt + 0.05, zw_), span, 0.34, 0.13, 'carbon', pitch=-0.14)
        airfoil(tm, (0, yd + hgt + 0.11, zw_ - 0.2), span - 0.02, 0.13, 0.12, 'carbon', pitch=-0.45)
        for sd in (1, -1):   # end plates
            parts.append(bev_cube('ep', (sd * (span / 2 + 0.006), yd + hgt + 0.06, zw_ - 0.06), (0.012, 0.2 if T['wing'] == 'race' else 0.15, 0.5), 'carbon', bevel=0.005))
        if T['wing'] == 'race':
            fz0, fz1 = T['zR'] - 0.1, zw_
            fin = []
            for k in range(8):
                z = fz0 + (fz1 - fz0) * k / 7; yb2 = down(0, z); yt2 = max(yb2 + 0.04, (yd + hgt) * (k / 7) + (yb2 + 0.12) * (1 - k / 7))
                fin.append([(0.006, yb2 - 0.01, z), (0.006, yt2, z)])
            tm.grid(fin, 'paint'); tm.grid([[(-p[0], p[1], p[2]) for p in r] for r in fin], 'paint', flip=True)
    else:
        lip = [[(x, down(x, -L + 0.06) + 0.01, -L + 0.06), (x, down(x, -L + 0.06) + 0.045, -L + 0.0)] for x in [(2 * k / 16 - 1) * hw(-L + 0.06) * 0.85 for k in range(17)]]
        tm.grid(lip, 'paint', flip=True)
    # interior: two bucket seats, dash, racing wheel
    sz = T['zW'] - 0.45
    for x in (0.33, -0.33):
        box(tm, (x, sill + 0.22, sz), (0.46, 0.12, 0.5), 'interior')
        box(tm, (x, sill + 0.5, sz - 0.3), (0.46, 0.62, 0.1), 'interior', rotx=-0.35)
    box(tm, (0, base_y(T['zA'] - 0.2, 0.2) - 0.07, T['zA'] - 0.2), (2 * cwf(T['zA'] - 0.2) * 0.8, 0.1, 0.3), 'interior')
    cyl(tm, (0.33, base_y(T['zA'] - 0.3, 0.33) + 0.02, T['zA'] - 0.42), 0.16, 0.03, 'carbon', axis='z', seg=18)
    det = tm.obj(kind + '_detail')
    print('flipped', orient_open(det, body))
    parts.append(lm.obj(kind + '_liners'))
    # join; door hinge at its front edge like the game's
    bpy.ops.object.select_all(action='DESELECT')
    for o in [body, green, det] + parts: o.select_set(True)
    bpy.context.view_layer.objects.active = body; bpy.ops.object.join(); body.name = kind
    bpy.context.scene.cursor.location = G2B((W / 2 + 0.006, 0, zF))
    bpy.ops.object.select_all(action='DESELECT'); door.select_set(True); bpy.context.view_layer.objects.active = door
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    for o in (body, door):
        for p in o.data.polygons: p.use_smooth = True
        try: o.data.set_sharp_from_angle(angle=math.radians(38))
        except Exception: pass
        wn = o.modifiers.new('wn', 'WEIGHTED_NORMAL'); wn.keep_sharp = True; wn.mode = 'FACE_AREA_WITH_ANGLE'; wn.weight = 50
        apply_mods(o)
    bake_ao(body, occluders=[door], samples=24, dist=0.7, strength=0.75, floor=0.4)
    bake_ao(door, occluders=[body], samples=24, dist=0.7, strength=0.75, floor=0.4)
    print('BUILT', kind, 'door', round(zB, 2), round(zF, 2), 'belt', round(belt, 2), 'roof', round(max(v.co.z for v in body.data.vertices), 2))
    return body, door

out = args[0]; made = []
for k in D:
    b, d = build(k); made += [b.name, d.name]
t, r, c = wheel('swheel', R0=0.36, rim_r=0.27, width=0.27, spokes=10, style='split', caliper=True); made += [t.name, r.name, c.name]
ex = export(out, made)
print('SUPERCARS_OK', made, out, 'export opts', ex)

if len(args) > 1:
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT'
    sc.render.resolution_x, sc.render.resolution_y = 1500, 620
    try: sc.eevee.taa_render_samples = 24
    except Exception: pass
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    nt = w.node_tree; bg = nt.nodes['Background']; sky = nt.nodes.new('ShaderNodeTexGradient'); mp = nt.nodes.new('ShaderNodeMapping'); tc = nt.nodes.new('ShaderNodeTexCoord'); ramp = nt.nodes.new('ShaderNodeValToRGB')
    mp.inputs['Rotation'].default_value = (0, -math.pi / 2, 0)
    nt.links.new(tc.outputs['Generated'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], sky.inputs['Vector']); nt.links.new(sky.outputs['Color'], ramp.inputs['Fac'])
    ramp.color_ramp.elements[0].color = (0.25, 0.22, 0.2, 1); ramp.color_ramp.elements[1].color = (0.75, 0.85, 1.0, 1)
    nt.links.new(ramp.outputs['Color'], bg.inputs['Color']); bg.inputs['Strength'].default_value = 1.2
    bpy.ops.object.light_add(type='SUN', rotation=(0.9, 0.2, 0.8)); bpy.context.object.data.energy = 4
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
    gm_ = bpy.data.materials.new('ground'); gm_.use_nodes = True; gm_.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.35, 0.35, 0.36, 1)
    bpy.context.object.data.materials.append(gm_)
    for m in bpy.data.materials:
        if m.name == 'ground' or not m.use_nodes or 'Principled BSDF' not in m.node_tree.nodes: continue
        m.use_backface_culling = True
        nt2 = m.node_tree; bsdf = nt2.nodes['Principled BSDF']; ca = nt2.nodes.new('ShaderNodeVertexColor'); ca.layer_name = 'Col'
        mx = nt2.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs['Factor'].default_value = 1.0
        mx.inputs[6].default_value = bsdf.inputs['Base Color'].default_value[:]
        nt2.links.new(ca.outputs['Color'], mx.inputs[7]); nt2.links.new(mx.outputs[2], bsdf.inputs['Base Color'])
    cols = {'super': (0.85, 0.28, 0.02), 'proto': (0.05, 0.08, 0.14), 'gt': (0.62, 0.64, 0.68)}
    for i, k in enumerate(D):
        T = D[k]; off = Vector(((i - 1) * 5.4, 0, 0))
        pm = MAT['paint'].copy(); [n_ for n_ in pm.node_tree.nodes if n_.type == 'MIX'][0].inputs[6].default_value = (*cols[k], 1)
        for n in (k, k + '_door'):
            o = bpy.data.objects[n]; o.location += off
            for si, sl in enumerate(o.material_slots):
                if sl.material and sl.material.name.startswith('paint'): o.material_slots[si].material = pm
        for wz, wx in ((T['wf'], 1), (T['wf'], -1), (T['wr'], 1), (T['wr'], -1)):
            for n in ('swheel_tire', 'swheel_rim', 'swheel_caliper'):
                cc = bpy.data.objects[n].copy(); bpy.context.scene.collection.objects.link(cc)
                cc.scale = (T['R'] / 0.36,) * 3; cc.location = off + G2B((wx * (T['W'] / 2 - 0.2), T['R'], wz))
    for n in ('swheel_tire', 'swheel_rim', 'swheel_caliper'): bpy.data.objects[n].hide_render = True
    for name, loc, look in (('front', (9.5, -9.0, 2.6), (0, 0, 0.5)), ('side', (-2.0, -15.0, 3.0), (0, 0, 0.5)), ('rear', (-9.0, 8.5, 3.2), (0, 0, 0.5)), ('close', (-1.6, -4.6, 1.2), (-5.4, 0, 0.45)), ('closer', (1.6, 4.6, 1.4), (0, 0.2, 0.45)), ('gtclose', (8.6, -4.4, 1.3), (5.4, 0, 0.45))):
        bpy.ops.object.camera_add(location=loc); cam = bpy.context.object
        cam.rotation_euler = (Vector(look) - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 40; sc.camera = cam
        sc.render.filepath = os.path.join(os.path.abspath(args[1]), 'super_' + name + '.png'); bpy.ops.render.render(write_still=True)
    print('PREVIEW_OK')
