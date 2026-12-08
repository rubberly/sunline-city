// Sunline City car doors: fits a driver's door to every car body, then writes an Onshape FeatureScript (SunDoor.fs)
// that models it properly (curved skin following the body's cross-section, window frame + glass, shoulder crease,
// pull handle in a scooped pocket, keyhole, side mirror, and the inside: trim panel, armrest, pull, speaker, pocket).
// Hitem3D cars also get a cabin (seats, wheel, dash) to see through the open door.
// Game coords: x = across (+x is the driver side), y = up, z = forward. Onshape: X = x, Y = -z, Z = y.
const fs = require('fs'), path = require('path');
const { readGLB } = require('./glb');
const R = path.join(__dirname, '../../models/');
const cars = readGLB(R + 'cars.glb');

// door outlines read off the measured bodies (tools/doors/profile.js): front/rear edge z, sill, belt, window top line
const SPECS = {
  sedan:  { src: 'hi', zF: 0.84, zR: -0.26, sill: 0.33, belt: 1.17, secZ: 0.3, mode: 'swing', handle: 'chrome',
    win: [[-0.26, 1.68], [0.0, 1.69], [0.2, 1.66], [0.4, 1.6], [0.55, 1.5], [0.7, 1.37], [0.82, 1.2]] },
  pickup: { src: 'hi', zF: 1.27, zR: 0.02, sill: 0.42, belt: 1.37, secZ: 0.65, mode: 'swing', handle: 'chrome', clad: true,
    win: [[0.02, 2.12], [0.4, 2.12], [0.7, 2.07], [0.9, 1.95], [1.05, 1.8], [1.2, 1.53], [1.26, 1.4]] },
  super:  { src: 'hi', zF: 0.72, zR: -0.85, sill: 0.3, belt: 0.76, secZ: -0.2, mode: 'up', handle: 'flush', sport: true,
    win: [[-0.85, 0.8], [-0.8, 0.99], [-0.5, 1.1], [-0.25, 1.13], [0.0, 1.1], [0.2, 1.02], [0.4, 0.93], [0.6, 0.82], [0.7, 0.77]] },
  proto:  { src: 'hi', zF: 0.85, zR: -0.62, sill: 0.28, belt: 0.76, secZ: 0.0, mode: 'up', handle: 'flush', sport: true,
    win: [[-0.6, 0.86], [-0.3, 0.91], [0.0, 0.94], [0.25, 0.97], [0.45, 0.9], [0.65, 0.84], [0.82, 0.78]] },
  gt:     { src: 'hi', zF: 0.72, zR: -0.78, sill: 0.3, belt: 0.93, secZ: -0.2, mode: 'swing', handle: 'flush', sport: true,
    win: [[-0.78, 1.16], [-0.5, 1.23], [-0.2, 1.25], [0.1, 1.24], [0.3, 1.19], [0.5, 1.1], [0.68, 0.97]] },
  sedanB: { src: 'sedan', zF: 0.826, zR: -0.226, sill: 0.37, belt: 0.99, mode: 'swing', handle: 'chrome',
    win: [[-0.22, 1.42], [0.2, 1.43], [0.4, 1.3], [0.6, 1.17], [0.8, 1.02]] },
  hatch:  { src: 'hatch', zF: 0.566, zR: -0.596, sill: 0.37, belt: 1.0, mode: 'swing', handle: 'chrome',
    win: [[-0.59, 1.46], [-0.1, 1.47], [0.1, 1.36], [0.3, 1.22], [0.5, 1.08], [0.55, 1.03]] },
  suv:    { src: 'suv', zF: 0.946, zR: -0.556, sill: 0.5, belt: 1.16, mode: 'swing', handle: 'chrome', clad: true,
    win: [[-0.55, 1.74], [0.42, 1.75], [0.6, 1.6], [0.8, 1.38], [0.93, 1.2]] },
  van:    { src: 'van', zF: 1.546, zR: -0.336, sill: 0.46, belt: 1.16, mode: 'swing', handle: 'paint', clad: true,
    win: [[-0.33, 2.03], [0.95, 2.04], [1.15, 1.8], [1.35, 1.52], [1.53, 1.22]] },
  coupe:  { src: 'coupe', zF: 0.646, zR: -0.973, sill: 0.33, belt: 0.91, mode: 'swing', handle: 'chrome', frameless: true,
    win: [[-0.97, 1.06], [-0.55, 1.24], [0.05, 1.26], [0.3, 1.13], [0.5, 1.0], [0.63, 0.93]] },
};
const KINDS = Object.keys(SPECS);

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
  return bins;
}
const r3 = v => Math.round(v * 1000) / 1000;
// smooth "outer x at height y" for the door's lower panel, from several slices through the door
function xProfile(tris, zs, y0, y1, clampIn) {
  const dy = 0.02, S = zs.map(z => section(tris, z, dy));
  const ys = [], xs = [];
  for (let y = y0; y <= y1 + 1e-6; y += dy) {
    const k = Math.round(y / dy), vals = S.map(s => s[k]).filter(v => v != null).sort((a, b) => a - b);
    ys.push(y); xs.push(vals.length ? vals[vals.length >> 1] : null);
  }
  // fill gaps, median filter, then light smoothing
  for (let i = 0; i < xs.length; i++) if (xs[i] == null) { let j = i; while (j < xs.length && xs[j] == null) j++; xs[i] = xs[j] != null ? xs[j] : xs[i - 1]; }
  const med = xs.map((_, i) => { const w = xs.slice(Math.max(0, i - 3), i + 4).sort((a, b) => a - b); return w[w.length >> 1]; });
  const sm = med.map((_, i) => { const w = med.slice(Math.max(0, i - 2), i + 3); return w.reduce((a, b) => a + b, 0) / w.length; });
  const mm = sm.slice().sort((a, b) => a - b)[sm.length >> 1];
  const top = Math.max(...sm.map(v => Math.min(v, mm + 0.05)));
  return ys.map((y, i) => [r3(Math.max(Math.min(sm[i], mm + 0.05), clampIn ? top - 0.07 : -9)), r3(y)]);
}
function chaikin(pts, n) { // round the window's top line
  let p = pts;
  for (let it = 0; it < n; it++) { const q = [p[0]]; for (let i = 0; i < p.length - 1; i++) { const a = p[i], b = p[i + 1]; q.push([a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25], [a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75]); } q.push(p[p.length - 1]); p = q; }
  return p;
}
function area(p) { let a = 0; for (let i = 0; i < p.length; i++) { const q = p[i], r = p[(i + 1) % p.length]; a += q[0] * r[1] - r[0] * q[1]; } return a / 2; }
function inset(poly, d) { // miter offset toward the inside of a simple polygon
  const s = area(poly) > 0 ? 1 : -1, n = poly.length, out = [];
  for (let i = 0; i < n; i++) {
    const a = poly[(i + n - 1) % n], b = poly[i], c = poly[(i + 1) % n];
    const e1 = norm([b[0] - a[0], b[1] - a[1]]), e2 = norm([c[0] - b[0], c[1] - b[1]]);
    const n1 = [-e1[1] * s, e1[0] * s], n2 = [-e2[1] * s, e2[0] * s];
    let m = norm([n1[0] + n2[0], n1[1] + n2[1]]); const cos = m[0] * n1[0] + m[1] * n1[1];
    const L = d / Math.max(0.35, cos);
    out.push([b[0] + m[0] * L, b[1] + m[1] * L]);
  }
  return out;
}
function dedupe(p, d) { const o = []; for (const q of p) { const l = o[o.length - 1]; if (!l || Math.hypot(q[0] - l[0], q[1] - l[1]) > d) o.push(q); } const f = o[0], l = o[o.length - 1]; if (Math.hypot(f[0] - l[0], f[1] - l[1]) < d) o.pop(); return o; }
function segX(a, b, c, d) { const o = (p, q, r) => Math.sign((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])); return o(a, b, c) * o(a, b, d) < 0 && o(c, d, a) * o(c, d, b) < 0; }
function untangle(p) { // drop vertices until no two edges cross
  for (let guard = 0; guard < 400; guard++) { const n = p.length; let hit = -1;
    for (let i = 0; i < n && hit < 0; i++) for (let j = i + 2; j < n; j++) { if (i === 0 && j === n - 1) continue; if (segX(p[i], p[(i + 1) % n], p[j], p[(j + 1) % n])) { hit = (i + 1) % n; break; } }
    if (hit < 0) return p; p = p.filter((_, k) => k !== hit); }
  return p; }
function norm(v) { const l = Math.hypot(v[0], v[1]) || 1; return [v[0] / l, v[1] / l]; }
function roundRect(z0, z1, y0, y1, rb) { // door panel outline with rounded bottom corners
  const p = [];
  for (let i = 0; i <= 4; i++) { const a = Math.PI * 1.5 - i * Math.PI / 8; p.push([z1 - rb + Math.cos(a) * rb * -1, y0 + rb + Math.sin(a) * rb]); }
  p.length = 0;
  const arc = (cz, cy, a0, a1) => { for (let i = 0; i <= 5; i++) { const a = a0 + (a1 - a0) * i / 5; p.push([cz + Math.cos(a) * rb, cy + Math.sin(a) * rb]); } };
  p.push([z0, y1]);
  arc(z0 + rb, y0 + rb, Math.PI, Math.PI * 1.5);
  arc(z1 - rb, y0 + rb, Math.PI * 1.5, Math.PI * 2);
  p.push([z1, y1]);
  return p;
}
const out = { kinds: {} };
let fsBody = '';
const num = v => (Math.round(v * 10000) / 10000).toString();
const arr = a => '[' + a.map(p => '[' + p.map(num).join(', ') + ']').join(', ') + ']';
KINDS.forEach((k, idx) => {
  const S = SPECS[k];
  const tris = S.src === 'hi' ? readGLB(R + 'hi/' + k + '.glb')[k + '_body'].tris : cars[S.src + '_door'].tris;
  const zs = [];
  for (let i = 1; i <= 5; i++) zs.push(S.zR + (S.zF - S.zR) * i / 6);
  const top = Math.max(...S.win.map(p => p[1]));
  const lower = xProfile(tris, zs, S.sill - 0.04, S.belt + 0.02, true);
  const upper = xProfile(tris, zs, S.belt, top + 0.02);
  let xb = lower[lower.length - 2][0], xt = upper[upper.length - 1][0];
  const xo = Math.max(...lower.map(p => p[0]));
  if (S.src !== "hi") { xb = xo - 0.05; xt = xb - (top - S.belt) * 0.2; } // Blender cars have no side glass to measure
  // window outline: rear-bottom, up the B-pillar, along the (rounded) top, down the A-pillar, back along the belt
  const topLine = chaikin(S.win, 3);
  const zA = S.win[S.win.length - 1][0];
  const winO = dedupe([[S.win[0][0], S.belt], ...topLine, [zA, S.belt]], 0.012);
  const winI = untangle(dedupe(inset(winO, S.frameless ? 0.0 : 0.045).map(p => [Math.max(p[0], S.win[0][0] + (S.frameless ? 0 : 0.045)), Math.max(p[1], S.belt + 0.012)]), 0.012));
  for (let it = 0; it < 50; it++) { const n = winI.length; let bad = -1; for (let i = 0; i < n; i++) { const a = winI[(i + n - 1) % n], b = winI[i], c = winI[(i + 1) % n]; const u = norm([b[0] - a[0], b[1] - a[1]]), v = norm([c[0] - b[0], c[1] - b[1]]); if (u[0] * v[0] + u[1] * v[1] < -0.96) { bad = i; break; } } if (bad < 0) break; winI.splice(bad, 1); }
  const panel = roundRect(S.zR, S.zF, S.sill, S.belt, 0.06);
  const hx = xo + 0.004, hz = S.zF; // hinge line at the door's front edge
  const D = { idx, top, mode: S.mode, hinge: [r3(hx), r3(hz)], src: S.src, sill: S.sill, belt: S.belt, zF: S.zF, zR: S.zR, xo: r3(xo),
    cut: [...panel.slice(0, -1), ...winO.slice(1).reverse().slice(1).reverse()].map(p => p.map(r3)) };
  // cut polygon = panel up to belt, then the window outline above it
  D.cut = [[S.zR, S.sill], [S.zF, S.sill], [S.zF, S.belt], [zA, S.belt], ...topLine.slice().reverse(), [S.win[0][0], S.belt], [S.zR, S.belt]].map(p => p.map(r3));
  out.kinds[k] = D;
  const name = 'sunDoor' + k[0].toUpperCase() + k.slice(1);
  fsBody += `
annotation { "Feature Type Name" : "Sunline door ${k}" }
export const ${name} = defineFeature(function(context is Context, id is Id, definition is map)
    precondition {}
    {
        sunDoor(context, id, {
            "kind" : "${k}", "off" : ${idx * 3.6},
            "zF" : ${S.zF}, "zR" : ${S.zR}, "sill" : ${S.sill}, "belt" : ${S.belt}, "top" : ${top},
            "xo" : ${r3(xo)}, "xb" : ${r3(xb)}, "xt" : ${r3(xt)}, "zA" : ${zA},
            "lower" : ${arr(lower)},
            "panel" : ${arr(panel)}, "panelC" : ${arr(panel)}, "panelI" : ${arr(inset(panel, 0.035))},
            "winO" : ${arr(winO)},
            "winI" : ${arr(winI)},
            "frameless" : ${!!S.frameless}, "sport" : ${!!S.sport}, "clad" : ${!!S.clad}, "handle" : "${S.handle}", "cabin" : ${S.src === 'hi'}
        });
    });
`;
  console.log(k.padEnd(7), 'xo', xo.toFixed(3), 'xb', xb.toFixed(3), 'xt', xt.toFixed(3), 'lower', lower.length, 'win', winO.length);
});

const lib = fs.readFileSync(path.join(__dirname, 'SunDoorLib.fs'), 'utf8');
fs.writeFileSync(path.join(__dirname, 'SunDoor.fs'), lib + fsBody);
fs.writeFileSync(path.join(__dirname, 'specs.json'), JSON.stringify(out));
console.log('wrote SunDoor.fs', (lib + fsBody).length, 'chars');
