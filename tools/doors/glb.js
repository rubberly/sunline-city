// Tiny GLB reader: returns world-space triangle lists per named node (identity parents assumed except node TRS on the node itself)
const fs = require('fs');
function readGLB(file) {
  const b = fs.readFileSync(file);
  const jl = b.readUInt32LE(12), j = JSON.parse(b.slice(20, 20 + jl).toString());
  const binStart = 20 + jl + 8, bin = b.slice(binStart);
  const acc = i => {
    const a = j.accessors[i], v = j.bufferViews[a.bufferView], n = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[a.type];
    const off = (v.byteOffset || 0) + (a.byteOffset || 0), stride = v.byteStride || 0, out = [];
    const C = { 5126: ['readFloatLE', 4], 5125: ['readUInt32LE', 4], 5123: ['readUInt16LE', 2], 5121: ['readUInt8', 1] }[a.componentType];
    for (let k = 0; k < a.count; k++) {
      const base = off + k * (stride || n * C[1]);
      const e = []; for (let c = 0; c < n; c++) e.push(bin[C[0]](base + c * C[1]));
      out.push(n === 1 ? e[0] : e);
    }
    return out;
  };
  const nodes = {};
  for (const nd of j.nodes) {
    if (nd.mesh == null) continue;
    const t = nd.translation || [0, 0, 0];
    const tris = [];
    for (const p of j.meshes[nd.mesh].primitives) {
      const P = acc(p.attributes.POSITION), I = p.indices != null ? acc(p.indices) : P.map((_, i) => i);
      const mat = p.material != null ? (j.materials[p.material].name || 'm' + p.material) : 'none';
      for (let k = 0; k < I.length; k += 3) tris.push({ mat, v: [P[I[k]], P[I[k + 1]], P[I[k + 2]]].map(q => [q[0] + t[0], q[1] + t[1], q[2] + t[2]]) });
    }
    nodes[nd.name] = { tris, t };
  }
  return nodes;
}
module.exports = { readGLB };
