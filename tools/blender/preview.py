# Renders a preview image of a .glb's root objects side by side.
#   blender --background --factory-startup --python tools/blender/preview.py -- in.glb out.png
import bpy, sys, math
from mathutils import Vector
args = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=args[0])
roots = [o for o in bpy.context.scene.objects if o.parent is None and o.type == 'MESH']
x = 0.0
for o in roots:
    o.location = (x, 0, 0); o.rotation_euler = (0, 0, math.pi / 2)  # barrels point right
    x += 0.32
sc = bpy.context.scene
sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT'
sc.render.resolution_x, sc.render.resolution_y = 1200, 500
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.8, 0.82, 0.86, 1)
bpy.ops.object.light_add(type='SUN', rotation=(0.8, 0.2, 0.6)); bpy.context.object.data.energy = 4
cx = (x - 0.32) / 2
bpy.ops.object.camera_add(location=(cx, -1.1, 1.0)); cam = bpy.context.object
d = Vector((cx, 0, -0.35)) - cam.location; cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 30
sc.camera = cam
sc.render.filepath = args[1]
bpy.ops.render.render(write_still=True)
print('PREVIEW_OK', [o.name for o in roots])
