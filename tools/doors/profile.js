// Per-z side profile: sill (lowest y where the side is near full width), belt (where the glass starts to lean in), top (window top), side x
const { readGLB } = require('./glb');
const path = require('path');
const R = path.join(__dirname, '../../models/');
const cars = readGLB(R + 'cars.glb');
const HI = ['sedan', 'pickup', 'super', 'proto', 'gt'];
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
  return Object.keys(bins).map(Number).sort((a, b) => a - b).map(k => [k * dy, bins[k]]);
}
function prof(tris, z) {
  const s = section(tris, z, 0.025);
  if (!s.length) return null;
  const mid = s.filter(p => p[0] > 0.45 && p[0] < 1.0);
  const side = Math.max(...mid.map(p => p[1]));
  const sill = (s.find(p => p[1] > side - 0.06) || [0])[0];
  let belt = null;
  for (const p of s) if (p[0] > sill + 0.25 && p[1] < side - 0.08) { belt = p[0]; break; }
  const top = Math.max(...s.filter(p => p[1] > 0.45).map(p => p[0]));
  return { z: +z.toFixed(2), sill: +sill.toFixed(2), belt: belt && +belt.toFixed(2), top: +top.toFixed(2), side: +side.toFixed(3), xTop: +(s.filter(p => p[1] > 0.45).slice(-1)[0] || [0, 0])[1].toFixed(2) };
}
const which = process.argv[2] ? [process.argv[2]] : ['sedan', 'pickup', 'super', 'proto', 'gt', 'hatch', 'suv', 'van', 'coupe'];
for (const k of which) {
  const tris = HI.includes(k) ? readGLB(R + 'hi/' + k + '.glb')[k + '_body'].tris : cars[k + '_door'].tris;
  console.log('==', k);
  const rows = [];
  for (let z = -1.5; z <= 1.6; z += 0.1) { const p = prof(tris, z); if (p) rows.push(p); }
  for (const r of rows) console.log(`  z ${r.z.toFixed(1)} sill ${r.sill} belt ${r.belt} top ${r.top} side ${r.side} xTop ${r.xTop}`);
}
