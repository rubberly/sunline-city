# Blender smoke test: builds a mesh and exports a .glb. Run:
#   blender --background --factory-startup --python tools/blender/smoke.py -- out.glb
import bpy, sys
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_monkey_add()
out = sys.argv[sys.argv.index('--') + 1]
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB')
print('EXPORT_OK', bpy.app.version_string)
