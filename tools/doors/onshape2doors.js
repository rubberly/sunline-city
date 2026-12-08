// Onshape tessellation (tools/doors/onshape/doors.txt) -> models/doors/doors.json for the game.
// Input lines: "kind|cat|X,Y,Z,... (mm, Onshape)|NX,NY,NZ,... (x1000)". Output per kind: hinge-relative game coords in mm, normals x127.
const fs = require('fs'), path = require('path');
const specs = JSON.parse(fs.readFileSync(path.join(__dirname, 'specs.json'), 'utf8')).kinds;
const src = fs.readFileSync(path.join(__dirname, 'onshape/doors.txt'), 'utf8').split('\n').filter(l => l.includes('|'));
const out = { kinds: {} };
let tris = 0;
for (const line of src) {
  const [kind, cat, ps, ns] = line.split('|');
  const S = specs[kind];
  if (!S) { console.log('skip', kind); continue; }
  const off = S.idx * 3.6, [hx, hz] = S.hinge;
  const P = ps.split(',').map(Number), N = ns ? ns.split(',').map(Number) : null;
  const K = out.kinds[kind] || (out.kinds[kind] = { mode: S.mode, hinge: S.hinge, sill: S.sill, belt: S.belt, top: S.top, zF: S.zF, zR: S.zR, xo: S.xo, cut: S.cut, parts: {} });
  const D = K.parts[cat] || (K.parts[cat] = { p: [], n: [] });
  for (let i = 0; i < P.length; i += 3) {
    const X = P[i] / 1000, Y = P[i + 1] / 1000, Z = P[i + 2] / 1000;
    D.p.push(Math.round((X - hx) * 1000), Math.round(Z * 1000), Math.round((off - Y - hz) * 1000));
    if (N) D.n.push(Math.round(N[i] / 1000 * 127), Math.round(N[i + 2] / 1000 * 127), Math.round(-N[i + 1] / 1000 * 127));
  }
  tris += P.length / 9;
}
fs.mkdirSync(path.join(__dirname, '../../models/doors'), { recursive: true });
const f = path.join(__dirname, '../../models/doors/doors.json');
fs.writeFileSync(f, JSON.stringify(out));
for (const k in out.kinds) console.log(k.padEnd(7), Object.entries(out.kinds[k].parts).map(([c, d]) => c + ':' + d.p.length / 9).join(' '));
console.log('tris', tris, 'bytes', fs.statSync(f).size);
