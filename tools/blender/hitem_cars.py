# Turns the user's Hitem3D car scans into game-ready supercars: models/hicars.glb
#   blender --background --factory-startup --python tools/blender/hitem_cars.py -- models/hi <kind> [preview_dir]
# One car per run (the scans are big; several in one Blender session ran out of memory) -> models/hi/<kind>.glb
# Input (~/Downloads): hitem3d.glb gt, (1) proto, (2) super, (3) pickup, (4) sedan; 350-600k triangles + 4K texture each.
# Per car: scaled to the game length, front toward game +z, wheels on the ground; the four wheels are cut out into
# their own objects with their origin on the axle so the game can spin and steer them; everything is decimated and
# the texture shrunk to 2048 px JPEG. Objects: <kind>_body, <kind>_w_<fl|fr|rl|rr>.
import bpy, bmesh, sys, os, math
import numpy as np
from mathutils import Vector, Matrix

args = sys.argv[sys.argv.index('--') + 1:]
DL = os.path.join(os.path.expanduser('~'), 'Downloads')
# kind: (file, length m, body triangles, texture px). Traffic cars are common, so they get fewer triangles.
CARS = {'gt': ('hitem3d.glb', 4.54, 46000, 2048), 'proto': ('hitem3d (1).glb', 4.6, 46000, 2048), 'super': ('hitem3d (2).glb', 4.58, 46000, 2048),
        'pickup': ('hitem3d (3).glb', 5.6, 16000, 1024), 'sedan': ('hitem3d (4).glb', 4.8, 14000, 1024)}
WHEEL_TRIS, LOD_TRIS = 2600, 2600
OUTDIR, KIND = args[0], args[1]
os.makedirs(OUTDIR, exist_ok=True)
SRC = [(KIND, CARS[KIND][0], CARS[KIND][1])]
BODY_TRIS, TEX = CARS[KIND][2], CARS[KIND][3]

bpy.ops.wm.read_factory_settings(use_empty=True)

def verts_of(o):
    n = len(o.data.vertices); a = np.empty(n * 3, dtype=np.float64); o.data.vertices.foreach_get('co', a); return a.reshape(n, 3)

def decimate(o, target):
    n = len(o.data.polygons)
    if n <= target: return
    md = o.modifiers.new('dec', 'DECIMATE'); md.ratio = target / n
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='dec')

made = []; info = {}
for kind, fn, length in SRC:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(DL, fn))
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1: bpy.ops.object.join()
    o = meshes[0]
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for e in new:
        if e != o and e.name in bpy.data.objects: bpy.data.objects.remove(e, do_unlink=True)
    o.name = kind + '_body'
    V = verts_of(o); mn, mx = V.min(0), V.max(0)
    # front = the end with the lower top (no wing, sloping bonnet)
    span = mx[1] - mn[1]
    endA = V[V[:, 1] < mn[1] + 0.2 * span]; endB = V[V[:, 1] > mx[1] - 0.2 * span]
    front_neg = np.percentile(endA[:, 2], 97) < np.percentile(endB[:, 2], 97)
    s = length / span
    M = Matrix.Scale(s, 4) @ Matrix.Translation(Vector((-(mn[0] + mx[0]) / 2, -(mn[1] + mx[1]) / 2, -mn[2])))
    if not front_neg: M = Matrix.Rotation(math.pi, 4, 'Z') @ M     # game forward (+z) is Blender -y
    o.data.transform(M); o.data.update()
    V = verts_of(o)
    # wheels: contact patches are the lowest points; fit the tyre radius from how wide the tread is 10 cm up
    wheels = {}
    for tag, sx, sy in (('fl', 1, -1), ('fr', -1, -1), ('rl', 1, 1), ('rr', -1, 1)):
        Q = V[(np.sign(V[:, 0]) == sx) & (np.sign(V[:, 1]) == sy) & (np.abs(V[:, 1]) > 0.5)]
        sel = Q[Q[:, 2] < Q[:, 2].min() + 0.012]
        xc, yc = float(np.median(sel[:, 0])), float(np.median(sel[:, 1]))
        Rs = []
        z0 = float(sel[:, 2].min())
        for h in (0.03, 0.045, 0.06, 0.075, 0.09):
            band = V[(np.abs(V[:, 0] - xc) < 0.07) & (np.abs(V[:, 1] - yc) < 0.33) & (np.abs(V[:, 2] - z0 - h) < 0.005)]
            if len(band) < 4: continue
            d = np.percentile(np.abs(band[:, 1] - yc), 98)
            Rs.append((d * d + h * h) / (2 * h))
        print('  R fits', kind, tag, [round(r, 3) for r in Rs], 'z0', round(z0, 3))
        R = float(np.median(Rs)) if Rs else 0.34
        R = min(max(R, 0.3), 0.48)
        wheels[tag] = (xc, yc, R, z0)
    # make both axles symmetric (average left/right) and share one radius per axle
    for a, b in (('fl', 'fr'), ('rl', 'rr')):
        xa, ya, Ra, za = wheels[a]; xb, yb, Rb, zb = wheels[b]
        x = (abs(xa) + abs(xb)) / 2; y = (ya + yb) / 2; R = (Ra + Rb) / 2; z = (za + zb) / 2
        wheels[a] = (x, y, R + z, R); wheels[b] = (-x, y, R + z, R)   # (x, y, axle height, radius)
    print('WHEELS', kind, {k: tuple(round(v, 3) for v in w) for k, w in wheels.items()}, 'scale', round(s, 3))
    # cut the wheels out: faces fully inside the tyre cylinder, on the outer part of the car
    bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
    groups = {k: [] for k in wheels}
    for f in bm.faces:
        for k, (xc, yc, H, R) in wheels.items():
            ok = True
            for v in f.verts:
                c = v.co
                if math.copysign(1, c.x) != math.copysign(1, xc) or abs(c.x) < abs(xc) - 0.2 or math.hypot(c.y - yc, c.z - H) > R * 1.01:
                    ok = False; break
            if ok: groups[k].append(f); break
    wobjs = {}
    for k, fs in groups.items():
        if not fs: continue
        wb = bmesh.new(); vmap = {}
        uvl = bm.loops.layers.uv.active; wuv = wb.loops.layers.uv.new('UVMap') if uvl else None
        for f in fs:
            vs = []
            for v in f.verts:
                if v.index not in vmap: vmap[v.index] = wb.verts.new(v.co)
                vs.append(vmap[v.index])
            try:
                nf = wb.faces.new(vs)
            except ValueError:
                continue
            if uvl:
                for l0, l1 in zip(f.loops, nf.loops): l1[wuv].uv = l0[uvl].uv
        me = bpy.data.meshes.new(kind + '_w_' + k); wb.to_mesh(me); wb.free()
        me.materials.append(o.data.materials[0])
        wo = bpy.data.objects.new(kind + '_w_' + k, me); bpy.context.scene.collection.objects.link(wo)
        xc, yc, H, R = wheels[k]
        WV = verts_of(wo); cx = float((WV[:, 0].min() + WV[:, 0].max()) / 2)
        me.transform(Matrix.Translation(Vector((-cx, -yc, -H)))); wo.location = (cx, yc, H)
        wobjs[k] = wo
    bmesh.ops.delete(bm, geom=[f for fs in groups.values() for f in fs], context='FACES')
    bm.to_mesh(o.data); bm.free(); o.data.update()
    decimate(o, BODY_TRIS)
    for wo in wobjs.values(): decimate(wo, WHEEL_TRIS)
    for ob in [o] + list(wobjs.values()):
        for p in ob.data.polygons: p.use_smooth = True
        try: ob.data.set_sharp_from_angle(angle=math.radians(50))
        except Exception: pass
    # texture: shrink to 2048
    for m in o.data.materials:
        if not m or not m.use_nodes: continue
        for n in m.node_tree.nodes:
            if n.type == 'TEX_IMAGE' and n.image and n.image.size[0] > TEX:
                n.image.scale(TEX, TEX); n.image.name = kind + '_tex'
        m.name = kind + '_skin'
    # far-away model: body + wheels in one cheap mesh
    cps = []
    for ob in [o] + list(wobjs.values()):
        c2 = ob.copy(); c2.data = ob.data.copy(); bpy.context.scene.collection.objects.link(c2); cps.append(c2)
    bpy.ops.object.select_all(action='DESELECT')
    for c2 in cps: c2.select_set(True)
    bpy.context.view_layer.objects.active = cps[0]; bpy.ops.object.join(); lod = cps[0]; lod.name = kind + '_lod'
    decimate(lod, LOD_TRIS)
    made += [o.name, lod.name] + [w.name for w in wobjs.values()]
    info[kind] = wheels
    print('CAR', kind, 'body tris', len(o.data.polygons), 'wheels', {k: len(w.data.polygons) for k, w in wobjs.items()})

bpy.ops.object.select_all(action='DESELECT')
for n in made: bpy.data.objects[n].select_set(True)
OUT = os.path.join(OUTDIR, KIND + '.glb')
kw = dict(filepath=OUT, export_format='GLB', use_selection=True, export_apply=True, export_yup=True)
try:
    bpy.ops.export_scene.gltf(**kw, export_image_format='JPEG', export_jpeg_quality=82)
except TypeError:
    bpy.ops.export_scene.gltf(**kw)
print('HICARS_OK', made, os.path.getsize(OUT))

if len(args) > 2:
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT'
    sc.render.resolution_x, sc.render.resolution_y = 1500, 620
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0
    bpy.ops.object.light_add(type='SUN', rotation=(0.9, 0.2, 0.8)); bpy.context.object.data.energy = 3
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
    lodo = bpy.data.objects[KIND + '_lod']; lodo.location.x += 3.0
    for i, kind in enumerate([KIND]):
        off = Vector((0, 0, 0))
        for n in made:
            if n.startswith(kind + '_'): bpy.data.objects[n].location += off
        # spin the wheels a bit so a bad cut shows up as a wobble/gap
        for n in made:
            if n.startswith(kind + '_w_'): bpy.data.objects[n].rotation_euler = (0.6, 0, 0)
    for name, loc, look in (('front', (6.0, -7.5, 2.4), (1.5, 0, 0.6)), ('side', (12.0, 0.0, 1.3), (1.5, 0, 0.6)), ('rear', (-4.5, 7.5, 2.6), (1.5, 0, 0.6))):
        bpy.ops.object.camera_add(location=loc); cam = bpy.context.object
        cam.rotation_euler = (Vector(look) - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 40; sc.camera = cam
        sc.render.filepath = os.path.join(os.path.abspath(args[2]), KIND + '_' + name + '.png'); bpy.ops.render.render(write_still=True)
    print('PREVIEW_OK')
