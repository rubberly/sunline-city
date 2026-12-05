# Prints the armature layout of a character .glb (used while building animations).
#   blender --background --factory-startup --python tools/blender/inspect_rig.py -- models/josh.glb
import bpy, sys
args = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=args[0])
for o in bpy.context.scene.objects:
    print('OBJ', o.name, o.type, 'parent=', o.parent.name if o.parent else None, 'loc', tuple(round(v, 3) for v in o.location), 'rot', tuple(round(v, 3) for v in o.rotation_euler), 'scale', tuple(round(v, 3) for v in o.scale))
arm = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
mw = arm.matrix_world
for b in arm.data.bones:
    if any(k in b.name for k in ('Hips', 'Spine', 'Head', 'Arm', 'ForeArm', 'Hand', 'UpLeg', 'Leg', 'Foot')) and 'Thumb' not in b.name and 'Index' not in b.name and 'Middle' not in b.name and 'Ring' not in b.name and 'Pinky' not in b.name:
        h = mw @ b.head_local; t = mw @ b.tail_local
        print('BONE', b.name, 'head', tuple(round(v, 3) for v in h), 'dir', tuple(round(v, 2) for v in (t - h).normalized()), 'len', round((t - h).length, 3))
print('ACTIONS', [a.name for a in bpy.data.actions])
