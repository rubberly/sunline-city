# Builds Sunline City's weapon models and exports models/weapons.glb.
#   blender --background --factory-startup --python tools/blender/weapons.py -- models/weapons.glb
# Conventions: metres; each weapon is one root object named after it; origin = where the hand grips;
# barrel points along Blender -Y (becomes +Z in three.js), grip hangs down -Z (becomes -Y).
import bpy, bmesh, sys, math
from mathutils import Vector, Matrix

bpy.ops.wm.read_factory_settings(use_empty=True)

def mat(name, rgb, metal=0.0, rough=0.5):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    return m

BLACK = mat('gun_black', (0.035, 0.035, 0.04), 0.6, 0.35)
STEEL = mat('gun_steel', (0.32, 0.33, 0.35), 0.9, 0.3)
POLY  = mat('gun_poly', (0.09, 0.09, 0.1), 0.0, 0.7)
WOOD  = mat('gun_wood', (0.38, 0.2, 0.08), 0.0, 0.55)
BATW  = mat('bat_wood', (0.72, 0.55, 0.32), 0.0, 0.45)
GRIPT = mat('bat_tape', (0.06, 0.06, 0.07), 0.0, 0.9)
PB_B  = mat('pb_blue', (0.05, 0.35, 0.9), 0.2, 0.4)
PB_Y  = mat('pb_yellow', (1.0, 0.82, 0.05), 0.0, 0.4)
PB_G  = mat('pb_green', (0.2, 0.85, 0.25), 0.0, 0.35)

def part(kind, size, loc, m, rot=(0, 0, 0), parent=None, name='p'):
    if kind == 'box':
        bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
        o = bpy.context.object; o.scale = size
    elif kind == 'cyl':  # size = (radius, depth); axis along local Z
        bpy.ops.mesh.primitive_cylinder_add(vertices=14, radius=size[0], depth=size[1], location=loc, rotation=rot)
        o = bpy.context.object
    elif kind == 'cone':  # size = (r1, r2, depth)
        bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=size[0], radius2=size[1], depth=size[2], location=loc, rotation=rot)
        o = bpy.context.object
    elif kind == 'sph':
        bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=8, radius=size, location=loc)
        o = bpy.context.object
    elif kind == 'torus':
        bpy.ops.mesh.primitive_torus_add(major_radius=size[0], minor_radius=size[1], location=loc, rotation=rot, major_segments=14, minor_segments=6)
        o = bpy.context.object
    o.name = name
    o.data.materials.append(m)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return o

X90 = (math.pi / 2, 0, 0)  # turns a Z-axis cylinder to lie along Y

def join(root_name, objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.object; o.name = root_name
    # bevel-ish smoothing: auto smooth by angle keeps hard edges on boxes
    for p in o.data.polygons: p.use_smooth = False
    return o

def pistol(x):
    P = [part('box', (0.032, 0.19, 0.034), (x, -0.07, 0.035), BLACK, name='slide'),
         part('box', (0.03, 0.15, 0.022), (x, -0.05, 0.008), POLY, name='frame'),
         part('box', (0.03, 0.045, 0.11), (x, 0.012, -0.045), POLY, rot=(-0.28, 0, 0), name='grip'),
         part('cyl', (0.0075, 0.02), (x, -0.17, 0.035), STEEL, rot=X90, name='muzzle'),
         part('torus', (0.018, 0.004), (x, -0.035, -0.01), POLY, rot=(0, math.pi / 2, 0), name='guard'),
         part('box', (0.008, 0.012, 0.008), (x, -0.155, 0.056), STEEL, name='sight')]
    return join('pistol', P)

def smg(x):
    P = [part('box', (0.04, 0.3, 0.06), (x, -0.08, 0.03), BLACK, name='body'),
         part('cyl', (0.011, 0.12), (x, -0.28, 0.035), STEEL, rot=X90, name='barrel'),
         part('box', (0.03, 0.04, 0.1), (x, 0.0, -0.045), POLY, rot=(-0.2, 0, 0), name='grip'),
         part('box', (0.026, 0.035, 0.16), (x, -0.1, -0.07), BLACK, rot=(0.12, 0, 0), name='mag'),
         part('box', (0.03, 0.17, 0.025), (x, 0.13, 0.025), POLY, name='stock'),
         part('box', (0.035, 0.03, 0.07), (x, 0.21, 0.01), POLY, name='butt'),
         part('box', (0.012, 0.08, 0.02), (x, -0.09, 0.07), STEEL, name='rail')]
    return join('smg', P)

def shotgun(x):
    P = [part('cyl', (0.012, 0.62), (x, -0.36, 0.045), STEEL, rot=X90, name='barrel'),
         part('cyl', (0.011, 0.5), (x, -0.31, 0.018), BLACK, rot=X90, name='tube'),
         part('box', (0.042, 0.16, 0.05), (x, -0.32, 0.018), WOOD, name='pump'),
         part('box', (0.042, 0.2, 0.06), (x, -0.02, 0.035), BLACK, name='receiver'),
         part('box', (0.034, 0.05, 0.09), (x, 0.07, -0.025), WOOD, rot=(-0.35, 0, 0), name='grip'),
         part('box', (0.04, 0.3, 0.07), (x, 0.24, 0.005), WOOD, rot=(0.12, 0, 0), name='stock'),
         part('box', (0.044, 0.02, 0.12), (x, 0.39, -0.01), POLY, rot=(0.12, 0, 0), name='pad')]
    return join('shotgun', P)

def bat(x):
    # held at the handle, the barrel points along -Y
    P = [part('cone', (0.016, 0.034, 0.5), (x, -0.42, 0), BATW, rot=X90, name='taper'),
         part('cyl', (0.034, 0.3), (x, -0.82, 0), BATW, rot=X90, name='barrel'),
         part('sph', 0.034, (x, -0.97, 0), BATW, name='end'),
         part('cyl', (0.017, 0.2), (x, -0.06, 0), GRIPT, rot=X90, name='tape'),
         part('cyl', (0.026, 0.02), (x, 0.05, 0), BATW, rot=X90, name='knob')]
    return join('bat', P)

def paintball(x):
    P = [part('box', (0.04, 0.22, 0.055), (x, -0.05, 0.03), PB_B, name='body'),
         part('cyl', (0.014, 0.28), (x, -0.29, 0.04), STEEL, rot=X90, name='barrel'),
         part('box', (0.03, 0.04, 0.1), (x, 0.03, -0.045), POLY, rot=(-0.2, 0, 0), name='grip'),
         part('sph', 0.055, (x, -0.06, 0.11), PB_Y, name='hopper'),
         part('cyl', (0.03, 0.2), (x, 0.13, -0.03), PB_G, rot=(math.pi / 2 - 0.3, 0, 0), name='tank')]
    return join('paintball', P)

objs = [pistol(0.0), smg(0.0), shotgun(0.0), bat(0.0), paintball(0.0)]  # all share the world origin = the hand grip

out = sys.argv[sys.argv.index('--') + 1]
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_apply=True, export_yup=True)
print('WEAPONS_OK', [o.name for o in objs], out)
