# Keyframes Sunline City's character animations on the Mixamo rig and writes one three.js AnimationClip .json per clip.
#   blender --background --factory-startup --python tools/blender/anims.py -- models/kate.glb models/anim/kate  [previews/]
# (one run per crew member: josh, sophie, remy, kate, leonard; each has their own style in STYLES)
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
upd_ = bpy.context.view_layer.update; upd_()
HS = PB['Hips'].head.z / 100.9  # rig scale vs Josh (Remy's rig is ~2x); hip moves below are written for Josh
# each crew member moves their own way (same 12 moves, different style and speed)
WHO = os.path.splitext(os.path.basename(args[0]))[0]
STYLES = {
    'josh':    {'t': 1.0,  'punch': 'jab',   'kick': 'front', 'wave': 'arm',   'hands': 'normal', 'jump': 'normal', 'swing': 'side'},
    'sophie':  {'t': 0.95, 'punch': 'palm',  'kick': 'snap',  'wave': 'small', 'hands': 'normal', 'jump': 'normal', 'swing': 'side'},
    'remy':    {'t': 1.2,  'punch': 'hook',  'kick': 'stomp', 'wave': 'big',   'hands': 'normal', 'jump': 'low',    'swing': 'chop'},
    'kate':    {'t': 0.85, 'punch': 'combo', 'kick': 'high',  'wave': 'two',   'hands': 'normal', 'jump': 'tuck',   'swing': 'side'},
    'leonard': {'t': 1.1,  'punch': 'jab',   'kick': 'front', 'wave': 'two',   'hands': 'wide',   'jump': 'normal', 'swing': 'side'}}
ST = STYLES.get(WHO, STYLES['josh'])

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
        if (THIGH + SHIN) - h < drop * HS: lo = a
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
        df, du, dr = (v * HS for v in p['hip'])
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
        pose(p); key(round(t * ST['t'] * FPS))
    # sample every frame and write the clip in the game's bone frames
    last = round(keys[-1][0] * ST['t'] * FPS)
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

JAB_R = (D(1, 0.12, -0.04), D(1, 0.1, -0.05), None)
if ST['punch'] == 'hook':  # Remy: a big looping hook
    clip('punch', [
        (0.0, {'arms': GUARD}),
        (0.14, {'arms': {'L': GUARD['L'], 'R': (D(0.1, -0.35, 0.93), D(0.55, 0.45, 0.7), None)}, 'spine': [('U', -0.35)]}),
        (0.3, {'arms': {'L': GUARD['L'], 'R': (D(0.75, 0.1, 0.62), D(0.55, 0.12, -0.83), None)}, 'spine': [('U', 0.65)], 'head': [('U', -0.35)]}),
        (0.6, {'arms': GUARD})])
elif ST['punch'] == 'combo':  # Kate: quick left jab, right cross
    clip('punch', [
        (0.0, {'arms': GUARD}),
        (0.1, {'arms': {'L': (M(JAB_R[0]), M(JAB_R[1]), None), 'R': GUARD['R']}, 'spine': [('U', -0.25)]}),
        (0.2, {'arms': GUARD}),
        (0.3, {'arms': {'L': GUARD['L'], 'R': JAB_R}, 'spine': [('U', 0.5)], 'head': [('U', -0.3)]}),
        (0.5, {'arms': GUARD})])
else:  # jab (Josh, Leonard) or Sophie's palm strike
    hand = D(0.35, 0.92, 0) if ST['punch'] == 'palm' else None
    clip('punch', [
        (0.0, {'arms': GUARD}),
        (0.16, {'arms': {'L': GUARD['L'], 'R': (JAB_R[0], JAB_R[1], hand)}, 'spine': [('U', 0.45), ('R', -0.12 if WHO == 'leonard' else 0)], 'head': [('U', -0.3)]}),
        (0.3, {'arms': {'L': GUARD['L'], 'R': (D(0.95, 0.05, 0.05), D(0.9, 0.3, -0.1), hand)}, 'spine': [('U', 0.25)], 'head': [('U', -0.15)]}),
        (0.5, {'arms': GUARD})])

KICK = {  # chamber (knee up) and full extension for each style: (thigh, shin, foot, lean back)
    'front': ((D(1, 0.1, 0.05), D(0.1, -1, 0), D(0.6, -0.8, 0)), (D(1, 0.38, 0.04), D(1, 0.3, 0.03), D(0.55, 0.8, 0)), 0.32),
    'snap':  ((D(1, -0.15, 0.05), D(0.05, -1, 0), D(0.7, -0.7, 0)), (D(1, 0.02, 0.04), D(1, -0.05, 0.03), D(0.9, 0.4, 0)), 0.18),
    'high':  ((D(0.85, 0.45, 0.05), D(-0.1, -1, 0), D(0.6, -0.8, 0)), (D(0.75, 0.66, 0.04), D(0.7, 0.71, 0.03), D(0.3, 0.95, 0)), 0.5)}
if ST['kick'] == 'stomp':  # Remy: knee up high, then a heavy forward stomp
    th_s, sh_s = crouch(12, 0.08)
    clip('kick', [
        (0.0, {'arms': GUARD}),
        (0.25, {'arms': GUARD, 'legs': {'R': (D(0.8, 0.55, 0.08), D(0.15, -1, 0), D(0.8, -0.6, 0))}, 'hipRot': [('R', 0.12)]}),
        (0.4, {'hip': (6, -12, 0), 'arms': {'L': (D(0.3, -0.5, -0.8), D(0.5, 0.1, -0.85), None), 'R': (D(0.3, -0.5, 0.8), D(0.5, 0.1, 0.85), None)},
               'legs': {'R': (D(0.75, -0.66, 0.08), D(0.2, -0.98, 0), D(0.9, -0.4, 0)), 'L': (th_s, sh_s, None)}, 'spine': [('L', 0.25)]}),
        (0.8, {'arms': GUARD})])
else:
    ch, ex, lean = KICK[ST['kick']]
    clip('kick', [
        (0.0, {'arms': GUARD}),
        (0.2, {'arms': GUARD, 'legs': {'R': ch}, 'hipRot': [('R', 0.08)]}),
        (0.36, {'arms': {'L': (D(0.2, -0.3, -0.9), D(0.4, 0.2, -0.9), None), 'R': (D(-0.3, -0.6, 0.7), D(-0.2, -0.3, 0.9), None)},
                'legs': {'R': ex}, 'hipRot': [('R', lean)], 'head': [('R', -0.25)]}),
        (0.55, {'arms': GUARD, 'legs': {'R': ch}, 'hipRot': [('R', 0.08)]}),
        (0.8, {'arms': GUARD})])

clip('push', [
    (0.0, {'arms': {'L': (D(0.25, -0.9, -0.35), D(0.6, 0.6, 0.45), None), 'R': (D(0.25, -0.9, 0.35), D(0.6, 0.6, -0.45), None)}}),
    (0.2, {'arms': {'L': (D(1, 0.12, -0.2), D(1, 0.15, -0.05), D(0.4, 0.9, 0)), 'R': (D(1, 0.12, 0.2), D(1, 0.15, 0.05), D(0.4, 0.9, 0))}, 'spine': [('R', -0.25)]}),
    (0.55, {'arms': RELAX})])

WAVE = {  # upper arm, forearm one way, forearm the other way
    'arm':   (D(0.15, 0.55, 0.82), D(0.05, 1, 0.3), D(0.05, 0.92, -0.38)),
    'small': (D(0.3, -0.45, 0.84), D(0.12, 1, 0.22), D(0.12, 0.95, -0.3)),
    'big':   (D(0.1, 0.9, 0.42), D(0.0, 1, 0.55), D(0.0, 1, -0.35)),
    'two':   (D(0.15, 0.6, 0.78), D(0.05, 1, 0.35), D(0.05, 0.92, -0.4))}
ua, f1, f2 = WAVE[ST['wave']]
def wv(fa):
    a = {'R': (ua, fa, None)}
    if ST['wave'] == 'two':  # both hands, mirrored and out of step
        a['L'] = (M(ua), M(f2 if fa is f1 else f1), None)
    return {'arms': a, 'head': [('U', -0.15 if ST['wave'] != 'two' else 0)]}
clip('wave', [(0.0, wv(f1)), (0.3, wv(f2)), (0.6, wv(f1)), (0.9, wv(f2)), (1.2, wv(f1))])

H_L = (D(0.12, 0.42, -0.9), D(0.12, 1, -0.08), None) if ST['hands'] == 'normal' else (D(0.15, 0.68, -0.72), D(0.05, 1, -0.25), None)
H_L2 = (D(0.12, 0.47, -0.88), D(0.1, 1, -0.12), None) if ST['hands'] == 'normal' else (D(0.15, 0.75, -0.65), D(0.05, 1, -0.3), None)
clip('handsup', [(0.0, {'arms': {'L': H_L, 'R': (M(H_L[0]), M(H_L[1]), None)}}),
                 (1.0, {'arms': {'L': H_L2, 'R': (M(H_L2[0]), M(H_L2[1]), None)}, 'head': [('U', 0.2)]}),
                 (2.0, {'arms': {'L': H_L, 'R': (M(H_L[0]), M(H_L[1]), None)}})])

dip = {'low': 10, 'tuck': 24}.get(ST['jump'], 18)
th, sh = crouch(dip, -0.06); th2, sh2 = crouch(dip, 0.06)
AIR = ({'L': (D(0.85, 0.5, -0.1), D(-0.75, -0.65, 0), None), 'R': (D(0.85, 0.5, 0.1), D(-0.75, -0.65, 0), None)} if ST['jump'] == 'tuck'
       else {'L': (D(0.75, -0.65, -0.08), D(-0.4, -0.9, 0), None), 'R': (D(0.55, -0.83, 0.08), D(-0.6, -0.8, 0), None)})
clip('jump', [
    (0.0, {'hip': (-4, -dip, 0), 'legs': {'L': (th, sh, None), 'R': (th2, sh2, None)}, 'spine': [('R', -0.3)], 'arms': {'L': (D(-0.5, -0.85, -0.1), D(-0.3, -0.95, 0), None), 'R': (D(-0.5, -0.85, 0.1), D(-0.3, -0.95, 0), None)}}),
    (0.14, {'hip': (0, 4, 0), 'arms': {'L': (D(0.5, 0.85, -0.15), D(0.3, 0.95, -0.05), None), 'R': (D(0.5, 0.85, 0.15), D(0.3, 0.95, 0.05), None)},
            'legs': {'L': (D(0.0, -1, -0.05), D(-0.05, -1, 0), D(0.3, -0.95, 0)), 'R': (D(0.0, -1, 0.05), D(-0.05, -1, 0), D(0.3, -0.95, 0))}}),
    (0.4, {'hip': (0, 12 if ST['jump'] == 'tuck' else 0, 0), 'arms': {'L': (D(0.3, 0.3, -0.9), D(0.5, 0.6, -0.6), None), 'R': (D(0.3, 0.3, 0.9), D(0.5, 0.6, 0.6), None)},
           'legs': AIR}),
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
if ST['swing'] == 'chop':  # Remy: bat raised overhead, chopped straight down
    SW = [
        {'spine': [('R', 0.15)], 'arms': {'R': (D(0.15, 0.85, 0.35), D(-0.35, 0.92, 0.1), None), 'L': (D(0.25, 0.8, 0.1), D(-0.3, 0.9, 0.3), None)}},
        {'spine': [('L', 0.35)], 'head': [('L', 0.2)], 'arms': {'R': (D(0.95, -0.2, 0.15), D(0.85, -0.5, 0.05), None), 'L': (D(0.95, -0.25, 0.0), D(0.85, -0.5, 0.15), None)}},
        {'spine': [('L', 0.45)], 'arms': {'R': (D(0.45, -0.88, 0.15), D(0.3, -0.95, 0.0), None), 'L': (D(0.45, -0.88, 0.0), D(0.3, -0.95, 0.1), None)}}]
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
    bpy.ops.mesh.primitive_plane_add(size=600 * HS)
    bpy.ops.object.camera_add(location=(-260 * HS, -330 * HS, 150 * HS)); cam = bpy.context.object
    cam.rotation_euler = (Vector((0, 0, 85 * HS)) - cam.location).to_track_quat('-Z', 'Y').to_euler(); cam.data.lens = 40; sc.camera = cam
    cam.data.clip_end = 5000 * HS
    shots = {'punch': 0.3 if ST['punch'] in ('hook', 'combo') else 0.16, 'kick': 0.36, 'push': 0.2, 'wave': 0.3, 'handsup': 1.0, 'jump': 0.4, 'fall': 0.4, 'knockout': 0.85, 'getup': 0.95, 'stagger': 0.12, 'swing': 0.22, 'reload': 0.35}
    for n, t in shots.items():
        arm.animation_data.action = bpy.data.actions[n]
        sc.frame_set(round(t * ST['t'] * FPS)); sc.render.filepath = os.path.join(os.path.abspath(args[2]), n + '.png')
        bpy.ops.render.render(write_still=True)
    print('PREVIEWS_OK')
