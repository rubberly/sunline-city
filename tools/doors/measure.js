// Measure each car body so the Onshape doors follow its real shape.
// Prints bbox, door bbox (Blender cars), side cross-sections x(y) at a few z, and the roof/side-rail height along z.
const { readGLB } = require('./glb');
const path = require('path');
const R = path.join(__dirname, '../../models/');
const cars = readGLB(R + 'cars.glb');
const HI = ['sedan', 'pickup', 'super', 'proto', 'gt'];
const kinds = ['sedan', 'hatch', 'suv', 'pickup', 'van', 'coupe', 'super', 'proto', 'gt'];
const out = {};
// outer x on the +x side where plane z=z0 cuts the mesh, per y bin
function section(tris, z0, dy) {
  const bins = {};
  for (const t of tris) {
    const v = t.v;
    for (let e = 0; e < 3; e++) {
      const a = v[e], b = v[(e + 1) % 3];
      if ((a[2] - z0) * (b[2] - z0) > 0 || a[2] === b[2]) continue;
      const s = (z0 - a[2]) / (b[2] - a[2]), x = a[0] + (b[0] - a[0]) * s, y = a[1] + (b[1] - a[1]) * s;
      if (x < 0) continue;
      const k = Math.round(y / dy);
      if (bins[k] == null || x > bins[k]) bins[k] = x;
    }
  }
  return Object.keys(bins).map(Number).sort((a, b) => a - b).map(k => [+(k * dy).toFixed(3), +bins[k].toFixed(3)]);
}
// highest point near the +x side (x > xs) per z bin: roof rail / glass top / hood line
function topLine(tris, xs, dz) {
  const bins = {};
  for (const t of tris) for (const p of t.v) { if (p[0] < xs) continue; const k = Math.round(p[2] / dz); if (bins[k] == null || p[1] > bins[k]) bins[k] = p[1]; }
  return Object.keys(bins).map(Number).sort((a, b) => a - b).map(k => [+(k * dz).toFixed(2), +bins[k].toFixed(3)]);
}
for (const k of kinds) {
  let tris, door = null, wheels = null;
  if (HI.includes(k)) {
    const h = readGLB(R + 'hi/' + k + '.glb');
    tris = h[k + '_body'].tris;
    wheels = Object.keys(h).filter(n => /_w_/.test(n)).map(n => [n.slice(-2), h[n].t.map(v => +v.toFixed(3))]);
  } else {
    tris = cars[k].tris;
    const d = cars[k + '_door'];
    const bb = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9];
    for (const t of d.tris) for (const p of t.v) for (let c = 0; c < 3; c++) { bb[c] = Math.min(bb[c], p[c]); bb[c + 3] = Math.max(bb[c + 3], p[c]); }
    door = { hinge: d.t, bb: bb.map(v => +v.toFixed(3)), mats: [...new Set(d.tris.map(t => t.mat))] };
  }
  const bb = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9];
  for (const t of tris) for (const p of t.v) for (let c = 0; c < 3; c++) { bb[c] = Math.min(bb[c], p[c]); bb[c + 3] = Math.max(bb[c + 3], p[c]); }
  const zs = [];
  for (let z = -1.2; z <= 1.2; z += 0.3) zs.push(+z.toFixed(2));
  out[k] = { bb: bb.map(v => +v.toFixed(3)), door, wheels, tris: tris.length, mats: [...new Set(tris.map(t => t.mat))].slice(0, 12),
    sec: Object.fromEntries(zs.map(z => [z, section(tris, z, 0.05)])), top: topLine(tris, bb[3] - 0.35, 0.1) };
}
require('fs').writeFileSync(path.join(__dirname, 'measure.json'), JSON.stringify(out));
for (const k in out) {
  const o = out[k];
  console.log('==', k, 'bb', o.bb.join(' '), 'tris', o.tris, o.door ? 'door ' + JSON.stringify(o.door) : 'wheels ' + JSON.stringify(o.wheels));
  console.log('  top', o.top.filter(p => p[0] > -1.6 && p[0] < 2).map(p => p.join(':')).join(' '));
  for (const z of [0.6, 0, -0.6]) console.log('  sec z' + z, (o.sec[z] || []).filter(p => p[0] > 0.2).map(p => p[0].toFixed(2) + ':' + p[1].toFixed(2)).join(' '));
}
