# Converts a big single-mesh GLB (Hitem3D export) to OBJ + MTL + texture, so Blender can load it with its fast C++ OBJ
# importer instead of the Python glTF importer (which runs out of memory on 1M+ vertex scans on this machine).
#   python tools/blender/glb2obj.py in.glb out_dir
import sys, os, json, struct
import numpy as np

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
b = open(src, 'rb').read()
jl = struct.unpack_from('<I', b, 12)[0]; J = json.loads(b[20:20 + jl])
bin0 = 20 + jl + 8
CT = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
def acc(i):
    a = J['accessors'][i]; bv = J['bufferViews'][a['bufferView']]
    off = bin0 + bv.get('byteOffset', 0) + a.get('byteOffset', 0); n = a['count'] * NC[a['type']]
    return np.frombuffer(b, CT[a['componentType']], n, off).reshape(a['count'], NC[a['type']])
pr = J['meshes'][0]['primitives'][0]
P = acc(pr['attributes']['POSITION']); UV = acc(pr['attributes']['TEXCOORD_0']); I = acc(pr['indices']).reshape(-1, 3).astype(np.int64) + 1
img = J['images'][0]; bv = J['bufferViews'][img['bufferView']]
ext = '.jpg' if 'jpeg' in img.get('mimeType', '') else '.png'
open(os.path.join(out, 'tex' + ext), 'wb').write(b[bin0 + bv.get('byteOffset', 0): bin0 + bv.get('byteOffset', 0) + bv['byteLength']])
with open(os.path.join(out, 'car.mtl'), 'w') as f:
    f.write('newmtl skin\nKd 1 1 1\nmap_Kd tex%s\n' % ext)
with open(os.path.join(out, 'car.obj'), 'w') as f:
    f.write('mtllib car.mtl\no car\n')
    # glTF is Y-up; the OBJ importer's default (forward -Z, up Y) turns that into Blender Z-up
    np.savetxt(f, P, fmt='v %.5f %.5f %.5f')
    np.savetxt(f, np.column_stack([UV[:, 0], 1.0 - UV[:, 1]]), fmt='vt %.5f %.5f')
    f.write('usemtl skin\n')
    np.savetxt(f, np.column_stack([I[:, 0], I[:, 0], I[:, 1], I[:, 1], I[:, 2], I[:, 2]]), fmt='f %d/%d %d/%d %d/%d')
print('OBJ_OK', len(P), 'verts', len(I), 'tris', ext)
