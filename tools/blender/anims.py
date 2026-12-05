# Keyframes Sunline City's character animations on the Mixamo rig and writes one three.js AnimationClip .json per clip.
#   blender --background --factory-startup --python tools/blender/anims.py -- models/josh.glb models/anim
#
# Poses are written as directions in the character's own frame, D(forward, up, right): each limb bone is
# turned so it points that way (shoulder->elbow, elbow->wrist, hip->knee ...). Units are the rig's (cm).
# Each track holds a bone's world-space rotation change from its rest pose (glTF axes) and Hips.position in model
# space ('space': 'world-delta'). The game converts them into local rotations against the real skeleton when it
# loads, so the clips don't depend on how Blender or the .glb orient their bones.
import bpy, sys, math, json, os
from mathutils import Vector, Matrix, Quaternion

args = sys.argv[sys.argv.index('--') + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=args[0])
arm = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='POSE')
PB = arm.pose.bones
for pb in PB:
    pb.rotation_mode = 'QUATERNION'
FPS = 30
bpy.context.scene.render.fps = FPS

F, U, R = Vector((0, -1, 0)), Vector((0, 0, 1)), Vector((-1, 0, 0))  # character forward / up / right in Blender
AX = {'F': F, 'U': U, 'R': R, 'L': -R}

def D(f, u, r):
    return (F * f + U * u + R * r).normalized()

def upd():
    bpy.context.view_layer.update()

def rot_about(pb, axis, ang):
    if abs(ang) < 1e-5 or axis.length < 1e-6:
        return
    h = pb.head.copy()
    pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(ang, 4, axis.normalized()) @ Matrix.Translation(-h) @ pb.matrix
    upd()

CHILD = {'LeftArm': 'LeftForeArm', 'LeftForeArm': 'LeftHand', 'LeftHand': 'LeftHandMiddle1', 'RightArm': 'RightForeArm',
         'RightForeArm': 'RightHand', 'RightHand': 'RightHandMiddle1', 'LeftUpLeg': 'LeftLeg', 'LeftLeg': 'LeftFoot',
         'LeftFoot': 'LeftToeBase', 'RightUpLeg': 'RightLeg', 'RightLeg': 'RightFoot', 'RightFoot': 'RightToeBase'}

def aim(name, d):
    pb = PB.get(name)
    if not pb or d is None:
        return
    ch = PB.get(CHILD.get(name, ''))
    cur = ((ch.head if ch else pb.tail) - pb.head).normalized()
    q = cur.rotation_difference(d)
    rot_about(pb, q.axis, q.angle)

def length(name):
    b = arm.data.bones[name]
    return (arm.data.bones[CHILD[name]].head_local - b.head_local).length

THIGH, SHIN = length('LeftUpLeg'), length('LeftLeg')

def crouch(drop, side):
    """thigh + shin directions that lower the hips by `drop` with the foot still under the hip"""
    lo, hi = 0.0, 1.5
    for _ in range(40):  # thigh angle a (forward from vertical); shin angle b back so the foot stays under the hip
        a = (lo + hi) / 2
        sb = min(1.0, THIGH * math.sin(a) / SHIN); b = math.asin(sb)
        h = THIGH * math.cos(a) + SHIN * math.cos(b)
        if (THIGH + SHIN) - h < drop: lo = a
        else: hi = a
    return D(math.sin(a), -math.cos(a), side), D(-math.sin(b), -math.cos(b), side * 0.5)

# ---------- pose building ----------
RELAX = {'L': (D(0.05, -1, -0.13), D(0.25, -1, -0.03), None), 'R': (D(0.05, -1, 0.13), D(0.25, -1, 0.03), None)}
STAND = {'L': (D(0.02, -1, -0.07), D(0, -1, -0.02), D(0.85, -0.5, -0.05)), 'R': (D(0.02, -1, 0.07), D(0, -1, 0.02), D(0.85, -0.5, 0.05))}

def pose(p):
    """p keys: hip (df,du,dr), hipRot [(axis,ang)], spine [(axis,ang)] spread over 3 bones, head [(axis,ang)],
    arms {'L':(upper,fore,hand)}, legs {'L':(thigh,shin,foot)}; anything missing uses the relaxed stand"""
    for pb in PB:
        pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0)
    upd()
    hip = PB['Hips']
    if 'hip' in p:
        df, du, dr = p['hip']
        m = hip.matrix.copy(); m.translation = m.translation + F * df + U * du + R * dr; hip.matrix = m; upd()
    for ax, ang in p.get('hipRot', []):
        rot_about(hip, AX[ax], ang)
    for ax, ang in p.get('spine', []):
        for n in ('Spine', 'Spine1', 'Spine2'):
            rot_about(PB[n], AX[ax], ang / 3)
    for ax, ang in p.get('head', []):
        rot_about(PB['Neck'], AX[ax], ang * 0.4); rot_about(PB['Head'], AX[ax], ang * 0.6)
    arms = dict(RELAX); arms.update(p.get('arms', {}))
    for s in ('L', 'R'):
        side = 'Left' if s == 'L' else 'Right'
        up_, fo, ha = arms[s]
        aim(side + 'Arm', up_); aim(side + 'ForeArm', fo); aim(side + 'Hand', ha or fo)
    legs = dict(STAND); legs.update(p.get('legs', {}))
    for s in ('L', 'R'):
        side = 'Left' if s == 'L' else 'Right'
        th, sh, ft = legs[s]
        aim(side + 'UpLeg', th); aim(side + 'Leg', sh); aim(side + 'Foot', ft or D(0.85, -0.5, 0))

def key(frame, upper_only=False):
    for pb in PB:
        if '.' in pb.name:
            continue
        pb.keyframe_insert('rotation_quaternion', frame=frame)
    PB['Hips'].keyframe_insert('location', frame=frame)

OUT = args[1]
os.makedirs(OUT, exist_ok=True)
BASE = [pb for pb in PB if '.' not in pb.name]
REST = {pb.name: arm.data.bones[pb.name].matrix_local.to_quaternion() for pb in BASE}

def g_quat(q):  # Blender (Z up) -> glTF/three (Y up), three's [x, y, z, w] order
    return [q.x, q.z, -q.y, q.w]

def clip(name, keys):
    act = bpy.data.actions.new(name); act.use_fake_user = True
    if not arm.animation_data:
        arm.animation_data_create()
    arm.animation_data.action = act
    for t, p in keys:
        pose(p); key(round(t * FPS))
    # sample every frame and write the clip in the game's bone frames
    last = round(keys[-1][0] * FPS)
    times, rot, pos = [], {pb.name: [] for pb in BASE}, []
    for f in range(0, last + 1):
        bpy.context.scene.frame_set(f); upd()
        for pb in BASE:  # world-space change from the rest pose; the game turns these into its own local rotations
            q = pb.matrix.to_quaternion() @ REST[pb.name].inverted()
            rot[pb.name] += [round(v, 5) for v in g_quat(q)]
        h = PB['Hips'].head
        pos += [round(h.x, 3), round(h.z, 3), round(-h.y, 3)]
        times.append(round(f / FPS, 4))
    tracks = [{'name': 'Hips.position', 'times': times, 'values': pos, 'type': 'vector'}]
    tracks += [{'name': n + '.quaternion', 'times': times, 'values': v, 'type': 'quaternion'} for n, v in rot.items()]
    with open(os.path.join(OUT, name + '.json'), 'w') as fh:
        json.dump({'name': name, 'duration': times[-1], 'tracks': tracks, 'space': 'world-delta', 'uuid': 'sunline-' + name, 'blendMode': 2500}, fh, separators=(',', ':'))
    return act

def M(a):  # mirror an arm/leg direction left<->right
    return Vector((-a.x, a.y, a.z))

# common upper-body pieces
GUARD = {'L': (D(0.35, -0.9, -0.3), D(0.55, 0.8, 0.22), None), 'R': (D(0.35, -0.9, 0.3), D(0.55, 0.8, -0.22), None)}
HOLD = {'L': (D(0.55, -0.75, -0.2), D(0.85, 0.35, 0.38), None), 'R': (D(0.5, -0.78, 0.3), D(0.9, 0.3, -0.25), None)}

# ---------- the clips ----------
clip('rest', [(0, {'arms': {}, 'legs': {}}), (1 / FPS, {})])

clip('punch', [
    (0.0, {'arms': GUARD}),
    (0.16, {'arms': {'L': GUARD['L'], 'R': (D(1, 0.12, -0.04), D(1, 0.1, -0.05), None)}, 'spine': [('U', 0.45)], 'head': [('U', -0.3)]}),
    (0.3, {'arms': {'L': GUARD['L'], 'R': (D(0.95, 0.05, 0.05), D(0.9, 0.3, -0.1), None)}, 'spine': [('U', 0.25)], 'head': [('U', -0.15)]}),
    (0.5, {'arms': GUARD})])

clip('kick', [
    (0.0, {'arms': GUARD}),
    (0.2, {'arms': GUARD, 'legs': {'R': (D(1, 0.1, 0.05), D(0.1, -1, 0), D(0.6, -0.8, 0))}, 'hipRot': [('R', 0.08)]}),
    (0.36, {'arms': {'L': (D(0.2, -0.3, -0.9), D(0.4, 0.2, -0.9), None), 'R': (D(-0.3, -0.6, 0.7), D(-0.2, -0.3, 0.9), None)},
            'legs': {'R': (D(1, 0.38, 0.04), D(1, 0.3, 0.03), D(0.55, 0.8, 0))}, 'hipRot': [('R', 0.32)], 'head': [('R', -0.25)]}),
    (0.55, {'arms': GUARD, 'legs': {'R': (D(1, 0.1, 0.05), D(0.1, -1, 0), D(0.6, -0.8, 0))}, 'hipRot': [('R', 0.08)]}),
    (0.8, {'arms': GUARD})])

clip('push', [
    (0.0, {'arms': {'L': (D(0.25, -0.9, -0.35), D(0.6, 0.6, 0.45), None), 'R': (D(0.25, -0.9, 0.35), D(0.6, 0.6, -0.45), None)}}),
    (0.2, {'arms': {'L': (D(1, 0.12, -0.2), D(1, 0.15, -0.05), D(0.4, 0.9, 0)), 'R': (D(1, 0.12, 0.2), D(1, 0.15, 0.05), D(0.4, 0.9, 0))}, 'spine': [('R', -0.25)]}),
    (0.55, {'arms': RELAX})])

W1 = (D(0.15, 0.55, 0.82), D(0.05, 1, 0.3), None)
W2 = (D(0.15, 0.55, 0.82), D(0.05, 0.92, -0.38), None)
clip('wave', [(0.0, {'arms': {'R': W1}, 'head': [('U', -0.15)]}), (0.3, {'arms': {'R': W2}}), (0.6, {'arms': {'R': W1}}), (0.9, {'arms': {'R': W2}}), (1.2, {'arms': {'R': W1}, 'head': [('U', -0.15)]})])

H_L = (D(0.12, 0.42, -0.9), D(0.12, 1, -0.08), None)
clip('handsup', [(0.0, {'arms': {'L': H_L, 'R': (M(H_L[0]), M(H_L[1]), None)}}),
                 (1.0, {'arms': {'L': (D(0.12, 0.47, -0.88), D(0.1, 1, -0.12), None), 'R': (M(D(0.12, 0.47, -0.88)), M(D(0.1, 1, -0.12)), None)}, 'head': [('U', 0.2)]}),
                 (2.0, {'arms': {'L': H_L, 'R': (M(H_L[0]), M(H_L[1]), None)}})])

th, sh = crouch(18, -0.06); th2, sh2 = crouch(18, 0.06)
clip('jump', [
    (0.0, {'hip': (-4, -18, 0), 'legs': {'L': (th, sh, None), 'R': (th2, sh2, None)}, 'spine': [('R', -0.3)], 'arms': {'L': (D(-0.5, -0.85, -0.1), D(-0.3, -0.95, 0), None), 'R': (D(-0.5, -0.85, 0.1), D(-0.3, -0.95, 0), None)}}),
    (0.14, {'hip': (0, 4, 0), 'arms': {'L': (D(0.5, 0.85, -0.15), D(0.3, 0.95, -0.05), None), 'R': (D(0.5, 0.85, 0.15), D(0.3, 0.95, 0.05), None)},
            'legs': {'L': (D(0.0, -1, -0.05), D(-0.05, -1, 0), D(0.3, -0.95, 0)), 'R': (D(0.0, -1, 0.05), D(-0.05, -1, 0), D(0.3, -0.95, 0))}}),
    (0.4, {'arms': {'L': (D(0.3, 0.3, -0.9), D(0.5, 0.6, -0.6), None), 'R': (D(0.3, 0.3, 0.9), D(0.5, 0.6, 0.6), None)},
           'legs': {'L': (D(0.75, -0.65, -0.08), D(-0.4, -0.9, 0), None), 'R': (D(0.55, -0.83, 0.08), D(-0.6, -0.8, 0), None)}}),
    (0.7, {'arms': {'L': (D(0.2, 0.0, -1), D(0.4, 0.3, -0.85), None), 'R': (D(0.2, 0.0, 1), D(0.4, 0.3, 0.85), None)},
           'legs': {'L': (D(0.35, -0.94, -0.06), D(-0.2, -0.98, 0), None), 'R': (D(0.25, -0.97, 0.06), D(-0.3, -0.95, 0), None)}})])

FA = lambda k: {'arms': {'L': (D(0.2, 0.55 + 0.25 * k, -0.8), D(0.1, 0.9, -0.4 + 0.3 * k), None), 'R': (D(0.2, 0.8 - 0.25 * k, 0.6), D(0.1, 0.95, 0.1 + 0.3 * k), None)},
                'legs': {'L': (D(0.5 * k, -0.9, -0.12), D(-0.5 * k, -0.85, 0), None), 'R': (D(0.5 * (1 - k), -0.9, 0.12), D(-0.5 * (1 - k), -0.85, 0), None)}, 'head': [('R', -0.2)]}
clip('fall', [(0.0, FA(0)), (0.4, FA(1)), (0.8, FA(0))])

LIE = {'hip': (-28, -84, 0), 'hipRot': [('R', 1.5)], 'head': [('U', 0.6)],
       'arms': {'L': (D(-0.1, -0.15, -1), D(0.3, -0.15, -0.95), None), 'R': (D(0.15, -0.15, 1), D(0.5, -0.15, 0.85), None)},
       'legs': {'L': (D(1, -0.06, -0.18), D(1, -0.08, -0.1), D(0.3, 0.95, -0.2)), 'R': (D(1, -0.06, 0.12), D(0.95, -0.1, 0.3), D(0.2, 0.95, 0.25))}}
SIT = {'hip': (-10, -76, 0), 'hipRot': [('R', 0.15)],
       'arms': {'L': (D(-0.5, -0.8, -0.3), D(-0.3, -0.95, -0.1), None), 'R': (D(-0.5, -0.8, 0.3), D(-0.3, -0.95, 0.1), None)},
       'legs': {'L': (D(1, -0.02, -0.12), D(0.9, -0.4, -0.05), None), 'R': (D(0.8, 0.5, 0.12), D(0.2, -1, 0.05), None)}}
thk, shk = crouch(45, 0.1)
KNEEL = {'hip': (6, -45, 0), 'spine': [('L', 0.5)], 'head': [('L', -0.3)],
         'arms': {'L': (D(0.5, -0.85, -0.15), D(0.3, -0.95, 0), None), 'R': (D(0.6, -0.75, 0.25), D(0.2, -0.95, 0), None)},
         'legs': {'L': (D(0.2, -0.98, -0.1), D(-1, -0.15, -0.05), D(-0.6, -0.8, 0)), 'R': (thk, shk, None)}}
clip('knockout', [
    (0.0, {'spine': [('R', 0.35)], 'head': [('R', 0.4)], 'arms': {'L': (D(0.3, 0.3, -0.9), D(0.3, 0.6, -0.75), None), 'R': (D(0.3, 0.3, 0.9), D(0.3, 0.6, 0.75), None)}}),
    (0.35, {'hip': (-14, -40, 0), 'hipRot': [('R', 0.6)], 'head': [('R', 0.3)], 'arms': {'L': (D(0.2, 0.4, -0.9), D(0.4, 0.5, -0.75), None), 'R': (D(0.2, 0.4, 0.9), D(0.4, 0.5, 0.75), None)},
            'legs': {'L': (D(0.75, -0.65, -0.12), D(-0.2, -0.98, 0), None), 'R': (D(0.6, -0.8, 0.12), D(-0.1, -1, 0), None)}}),
    (0.7, dict(LIE, head=[('U', 0.2), ('R', -0.2)])),
    (0.85, LIE)])
clip('getup', [(0.0, LIE), (0.45, SIT), (0.95, KNEEL), (1.45, {})])

clip('stagger', [
    (0.0, {}),
    (0.12, {'hip': (-6, -3, 0), 'spine': [('R', 0.35)], 'head': [('R', 0.35), ('U', 0.3)], 'arms': {'L': (D(0.3, 0.1, -0.95), D(0.5, 0.5, -0.7), None), 'R': (D(0.3, 0.1, 0.95), D(0.5, 0.5, 0.7), None)},
             'legs': {'L': (D(0.25, -0.97, -0.08), D(-0.1, -1, 0), None)}}),
    (0.5, {})])

SW = [
    {'spine': [('U', -0.75)], 'head': [('U', 0.55)], 'arms': {'R': (D(-0.15, -0.55, 0.82), D(0.3, 0.9, -0.3), None), 'L': (D(0.75, -0.35, 0.55), D(-0.1, 0.55, 0.83), None)}},
    {'spine': [('U', 0.3)], 'head': [('U', -0.2)], 'arms': {'R': (D(0.9, -0.3, 0.3), D(0.97, -0.15, 0.15), None), 'L': (D(0.9, -0.35, 0.1), D(0.95, -0.15, 0.3), None)}},
    {'spine': [('U', 0.85)], 'head': [('U', -0.6)], 'arms': {'R': (D(0.6, 0.1, -0.75), D(0.3, 0.4, -0.86), None), 'L': (D(0.3, -0.25, -0.9), D(-0.2, 0.5, -0.84), None)}}]
clip('swing', [(0.0, SW[0]), (0.22, SW[0]), (0.32, SW[1]), (0.46, SW[2]), (0.62, {'spine': [('U', 0.3)], 'arms': GUARD})])

clip('reload', [
    (0.0, {'arms': HOLD, 'head': [('L', 0.25)]}),
    (0.35, {'arms': {'R': HOLD['R'], 'L': (D(0.1, -1, -0.25), D(0.45, -0.88, 0.1), None)}, 'head': [('L', 0.3), ('U', 0.15)]}),
    (0.75, {'arms': {'R': HOLD['R'], 'L': (D(0.5, -0.82, -0.12), D(0.75, 0.5, 0.42), None)}, 'head': [('L', 0.3)]}),
    (1.0, {'arms': {'R': HOLD['R'], 'L': (D(0.35, -0.85, -0.2), D(0.45, 0.55, 0.7), None)}, 'head': [('L', 0.2)]}),
    (1.3, {'arms': HOLD, 'head': [('L', 0.15)]})])

bpy.ops.object.mode_set(mode='OBJECT')
print('ANIMS_OK', sorted(a.name for a in bpy.data.actions if a.name != 'rest'), OUT)

# optional: render one frame of each clip to check the poses   ... -- josh.glb models/anim previews/
if len(args) > 2:
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT'
    sc.render.resolution_x, sc.render.resolution_y = 360, 420
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.75, 0.8, 0.86, 1)
    bpy.ops.object.light_add(type='SUN', rotation=(0.7, 0.2, 0.9)); bpy.context.object.data.energy = 4
    bpy.ops.mesh.primitive_plane_add(size=600)
    bpy.ops.object.camera_add(location=(-260, -330, 150)); cam = bpy.context.object
    cam.rotation_euler = (Vector((0, 0, 85)) - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 40; sc.camera = cam
    shots = {'punch': 0.16, 'kick': 0.36, 'push': 0.2, 'wave': 0.3, 'handsup': 1.0, 'jump': 0.4, 'fall': 0.4, 'knockout': 0.85, 'getup': 0.95, 'stagger': 0.12, 'swing': 0.22, 'reload': 0.35}
    for n, t in shots.items():
        arm.animation_data.action = bpy.data.actions[n]
        sc.frame_set(round(t * FPS)); sc.render.filepath = os.path.join(os.path.abspath(args[2]), n + '.png')
        bpy.ops.render.render(write_still=True)
    print('PREVIEWS_OK')
