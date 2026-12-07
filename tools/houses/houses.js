// Sunline City house designs -> (1) FeatureScript for Onshape, which builds the actual 3D parts, and
// (2) models/houses/houses.json (walls/floors/stairs as data) so the game can add collisions, upper floors and doors.
//   node tools/houses/houses.js        -> tools/houses/SunHouse.fs + models/houses/houses.json
// Game space: x = width (right = -x? no: just x), y = up, z = depth with the front door on +z. Origin = centre of the
// footprint at ground level. Onshape space is Z-up: onshape (X, Y, Z) = game (x, -z, y).
const fs = require('fs'), path = require('path');
const T = 0.22;            // wall thickness
const FL = 3.0;            // storey height
const SLAB = 0.25;         // floor slab thickness
const B = [];              // [cat, house, x0, y0, z0, x1, y1, z1]
const ROOF = [];           // [house, cat, profile [[u,v]...] in the x-y plane, z0, z1]
const META = {};

// a floor slab with a stairwell cut out of it (o = stairs() result), so the stairs climb through an open well
function slabHole(h, x0, y0, z0, x1, y1, z1, o) { const hx0 = o.x0 - 0.05, hx1 = o.x1 + 0.05, hz0 = o.z0, hz1 = o.z1;
  box(h, 'slab', x0, y0, z0, x1, y1, hz0); box(h, 'slab', x0, y0, hz1, x1, y1, z1);
  if (hx0 > x0 + 0.01) box(h, 'slab', x0, y0, hz0, hx0, y1, hz1); if (hx1 < x1 - 0.01) box(h, 'slab', hx1, y0, hz0, x1, y1, hz1); }
function box(h, cat, x0, y0, z0, x1, y1, z1) { B.push([cat, h, Math.min(x0, x1), Math.min(y0, y1), Math.min(z0, z1), Math.max(x0, x1), Math.max(y0, y1), Math.max(z0, z1)]); }
// a straight wall from a to b (along x or z) between heights y0..y1, with openings [{at, w, y0, y1, glass}] measured along the wall
function wall(h, cat, ax, az, bx, bz, y0, y1, open = []) {
  const alongX = Math.abs(bz - az) < 1e-6, L = alongX ? Math.abs(bx - ax) : Math.abs(bz - az), s0 = alongX ? Math.min(ax, bx) : Math.min(az, bz), c = alongX ? az : ax;
  const piece = (u0, u1, v0, v1, k = cat) => { if (u1 - u0 < 0.01 || v1 - v0 < 0.01) return; if (alongX) box(h, k, s0 + u0, v0, c - T / 2, s0 + u1, v1, c + T / 2); else box(h, k, c - T / 2, v0, s0 + u0, c + T / 2, v1, s0 + u1); };
  // openings can stack (a door with a window above it), so cut the wall into u-strips at every opening edge and, in each
  // strip, leave solid only the heights no opening covers
  const cuts = [0, L]; for (const o of open) cuts.push(Math.max(0, o.at - o.w / 2), Math.min(L, o.at + o.w / 2));
  const us = [...new Set(cuts.map(v => +v.toFixed(4)))].sort((p, q) => p - q);
  for (let k = 0; k + 1 < us.length; k++) {
    const u0 = us[k], u1 = us[k + 1], mid = (u0 + u1) / 2;
    const holes = open.filter(o => Math.abs(mid - o.at) < o.w / 2).map(o => [o.y0, o.y1]).sort((p, q) => p[0] - q[0]);
    let v = y0; for (const [h0, h1] of holes) { piece(u0, u1, v, Math.max(v, h0)); v = Math.max(v, h1); } piece(u0, u1, v, y1);
  }
  for (const o of open) {
    const a = o.at - o.w / 2, b = o.at + o.w / 2;
    if (o.glass) { if (alongX) box(h, 'glass', s0 + a, o.y0, c - 0.02, s0 + b, o.y1, c + 0.02); else box(h, 'glass', c - 0.02, o.y0, s0 + a, c + 0.02, o.y1, s0 + b);
      piece(a, b, o.y0 - 0.06, o.y0, 'trim'); }   // window sill
    if (o.door) { if (alongX) box(h, 'door', s0 + a + 0.02, y0, c - 0.03, s0 + b - 0.02, o.y1 - 0.02, c + 0.03); else box(h, 'door', c - 0.03, y0, s0 + a + 0.02, c + 0.03, o.y1 - 0.02, s0 + b - 0.02); }
  }
}
const win = (at, w = 1.4) => ({ at, w, y0: 0.95, y1: 2.25, glass: true });
const winU = (at, w = 1.4) => ({ at, w, y0: FL + 0.95, y1: FL + 2.25, glass: true });
const door = (at, w = 1.0) => ({ at, w, y0: 0, y1: 2.2, door: true });
const gap = (at, w = 0.9, base = 0) => ({ at, w, y0: base, y1: base + 2.1 });

// furniture helpers (all boxes; cat 'furn_<color>')
function sofa(h, x, z, rot, col = 'furn_blue', y = 0) { const w = 2.1, d = 0.9; const R = (dx, dz) => rot ? [x + dz, z + dx] : [x + dx, z + dz];
  const P = (a, b, c, d2, y0, y1) => { const [x0, z0] = R(a, b), [x1, z1] = R(c, d2); box(h, col, x0, y0, z0, x1, y1, z1); };
  P(-w / 2, -d / 2, w / 2, d / 2, y + 0.15, y + 0.45); P(-w / 2, -d / 2, w / 2, -d / 2 + 0.22, y + 0.45, y + 0.9); P(-w / 2, -d / 2, -w / 2 + 0.2, d / 2, y + 0.45, y + 0.65); P(w / 2 - 0.2, -d / 2, w / 2, d / 2, y + 0.45, y + 0.65); }
function table(h, x, z, w, d, y = 0.75, col = 'furn_wood') { box(h, col, x - w / 2, y - 0.05, z - d / 2, x + w / 2, y, z + d / 2);
  for (const [sx, sz] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) box(h, col, x + sx * (w / 2 - 0.08) - 0.03, 0, z + sz * (d / 2 - 0.08) - 0.03, x + sx * (w / 2 - 0.08) + 0.03, y - 0.05, z + sz * (d / 2 - 0.08) + 0.03); }
function bed(h, x, y, z, rot) { const [w, d] = rot ? [2.1, 1.6] : [1.6, 2.1]; box(h, 'furn_wood', x - w / 2, y, z - d / 2, x + w / 2, y + 0.35, z + d / 2); box(h, 'furn_white', x - w / 2 + 0.05, y + 0.35, z - d / 2 + 0.05, x + w / 2 - 0.05, y + 0.55, z + d / 2 - 0.05);
  if (rot) box(h, 'furn_wood', x - w / 2, y, z - d / 2, x - w / 2 + 0.08, y + 1.1, z + d / 2); else box(h, 'furn_wood', x - w / 2, y, z - d / 2, x + w / 2, y + 1.1, z - d / 2 + 0.08); }
function kitchen(h, x0, z0, x1, z1) { box(h, 'furn_white', x0, 0.15, z0, x1, 0.9, z1); box(h, 'furn_stone', x0 - 0.02, 0.9, z0 - 0.02, x1 + 0.02, 0.94, z1 + 0.02); }
function stairs(h, x0, z0, x1, z1, dir, y0, y1) {   // dir = +1: climbs toward +z
  const n = 15, rise = (y1 - y0) / n, run = (z1 - z0) / n; for (let i = 0; i < n; i++) { const za = dir > 0 ? z0 + i * run : z1 - (i + 1) * run; box(h, 'stairs', x0, y0, za, x1, y0 + (i + 1) * rise, za + run); }
  return { x0, z0, x1, z1, dir, y0, y1 }; }
function gable(h, W, D, yb, pitch = 0.62, over = 0.45, cat = 'roof') {   // ridge along x
  const hd = D / 2 + over, rise = (D / 2) * Math.tan(pitch), th = 0.18;
  ROOF.push([h, cat, [[-hd, yb - over * Math.tan(pitch)], [0, yb + rise], [hd, yb - over * Math.tan(pitch)], [hd, yb - over * Math.tan(pitch) + th], [0, yb + rise + th / Math.cos(pitch)], [-hd, yb - over * Math.tan(pitch) + th]], -W / 2 - over, W / 2 + over]);
  // gable end walls (triangles) at x = +-W/2
  for (const sx of [-1, 1]) ROOF.push([h, 'wall', [[-D / 2, yb], [0, yb + rise - 0.02], [D / 2, yb]], sx * W / 2 - T / 2, sx * W / 2 + T / 2]);
  return rise; }

// ---------------- House A: two-storey family house, gable roof (10 x 8)
{ const h = 'A', W = 10, D = 8, x0 = -W / 2, x1 = W / 2, z0 = -D / 2, z1 = D / 2;
  box(h, 'slab', x0 - 0.3, 0, z0 - 0.3, x1 + 0.3, 0.15, z1 + 0.3);
  wall(h, 'wall', x0, z1, x1, z1, 0.15, FL * 2, [win(1.6), door(5.0), win(8.3), winU(1.6), winU(5), winU(8.3)]);
  wall(h, 'wall', x0, z0, x1, z0, 0.15, FL * 2, [win(2.0), win(5.5, 2.4), win(8.5, 1), winU(2), winU(5.5), winU(8.3)]);
  wall(h, 'wall', x0, z0, x0, z1, 0.15, FL * 2, [win(4), winU(4)]);
  wall(h, 'wall', x1, z0, x1, z1, 0.15, FL * 2, [win(2.5), winU(2.5), winU(5.5)]);
  // ground floor: living (front-left), kitchen/dining (back), hall + stairs (right)
  wall(h, 'iwall', 1.5, z0, 1.5, z1, 0.15, FL, [gap(2.0), gap(6.2)]);
  wall(h, 'iwall', x0, 0.4, 1.5, 0.4, 0.15, FL, [gap(3.2, 1.6)]);
  const st = stairs(h, 3.4, -3.6, 4.6, 0.6, 1, 0.15, FL);
  slabHole(h, x0, FL - SLAB, z0, x1, FL, z1, st);   // first floor with the stairwell open
  // upstairs: two bedrooms + landing + bath
  wall(h, 'iwall', 1.5, z0, 1.5, z1, FL, FL * 2, [gap(5.6)]);
  wall(h, 'iwall', x0, 0, 1.5, 0, FL, FL * 2, [gap(5.6)]);
  wall(h, 'iwall', 1.5, 1.2, x1, 1.2, FL, FL * 2, [gap(1.6)]);
  box(h, 'slab', x0, FL * 2 - 0.1, z0, x1, FL * 2, z1);   // ceiling
  gable(h, W, D, FL * 2);
  sofa(h, -2.2, 3.0, false); table(h, -2.2, 1.9, 1.2, 0.6, 0.45); box(h, 'furn_dark', -3.4, 0.15, z1 - 0.45 - 4.6, -1.0, 0.65, z1 - 4.6 + 0.0 + 0.0);
  kitchen(h, x0 + 0.3, z0 + 0.3, x0 + 3.5, z0 + 0.95); table(h, -1.2, -2.0, 1.8, 0.9); box(h, 'furn_stone', -3.8, 0.15, -1.6, -2.2, 0.95, -0.8);
  bed(h, -2.4, FL, -2.0, false); box(h, 'furn_wood', x0 + 0.3, FL, 1.5, x0 + 0.9, FL + 2.0, 3.3); bed(h, -2.2, FL, 2.6, true); bed(h, 3.5, FL, 2.6, true);
  META[h] = { W, D, floors: 2, stairs: [st], door: { x: 0, z: z1, w: 1.0 } }; }

// ---------------- House B: single-storey ranch with attached garage (14 x 9)
{ const h = 'B', W = 14, D = 9, x0 = -W / 2, x1 = W / 2, z0 = -D / 2, z1 = D / 2, gx = 2.0;   // garage x from gx..x1
  box(h, 'slab', x0 - 0.3, 0, z0 - 0.3, x1 + 0.3, 0.15, z1 + 0.3);
  box(h, 'drive', gx + 0.2, 0, z1, x1 - 0.2, 0.05, z1 + 8);
  wall(h, 'wall', x0, z1, x1, z1, 0.15, FL, [win(1.8, 1.8), door(4.6), win(7.4, 1.2), { at: 11.5, w: 4.2, y0: 0, y1: 2.4, door: true }]);
  wall(h, 'wall', x0, z0, x1, z0, 0.15, FL, [win(1.6), win(4.5, 2.6), win(7.6, 1), win(11.5, 0.8)]);
  wall(h, 'wall', x0, z0, x0, z1, 0.15, FL, [win(3), win(6.5)]);
  wall(h, 'wall', x1, z0, x1, z1, 0.15, FL, [gap(2.0)]);
  wall(h, 'iwall', gx, z0, gx, z1, 0.15, FL, [gap(2.0)]);
  wall(h, 'iwall', x0, 0.2, gx, 0.2, 0.15, FL, [gap(2.0), gap(6.6)]);
  wall(h, 'iwall', -1.8, 0.2, -1.8, z1, 0.15, FL, [gap(2.6)]);
  box(h, 'slab', x0, FL - 0.1, z0, x1, FL, z1);
  gable(h, W, D, FL, 0.42, 0.6);
  sofa(h, -4.8, 2.4, true, 'furn_red'); table(h, -3.8, 2.4, 0.6, 1.1, 0.45); box(h, 'furn_dark', -2.2, 0.15, 1.2, -2.0, 1.2, 3.6);
  kitchen(h, x0 + 0.3, z0 + 0.3, x0 + 0.95, z0 + 3.5); kitchen(h, x0 + 0.3, z0 + 0.3, x0 + 4.0, z0 + 0.95); table(h, -3.0, -2.2, 1.6, 0.9);
  bed(h, 0.0, 0.15, 2.2, false); box(h, 'furn_wood', -1.5, 0.15, z1 - 0.7, -0.6, 2.0, z1 - 0.15);
  box(h, 'car', 3.6, 0.15, -2.6, 5.6, 1.45, 2.2); box(h, 'furn_dark', x1 - 0.7, 0.15, z0 + 0.3, x1 - 0.2, 1.8, z0 + 3.5);
  META[h] = { W, D, floors: 1, stairs: [], door: { x: -2.4, z: z1, w: 1.0 } }; }

// ---------------- House C: modern two-storey box, flat roof, big glass (9 x 10)
{ const h = 'C', W = 9, D = 10, x0 = -W / 2, x1 = W / 2, z0 = -D / 2, z1 = D / 2;
  box(h, 'slab', x0 - 0.3, 0, z0 - 0.3, x1 + 0.3, 0.15, z1 + 0.3);
  box(h, 'deck', x0, 0, z1, x1, 0.2, z1 + 2.5);
  wall(h, 'wall2', x0, z1, x1, z1, 0.15, FL * 2, [door(1.6), { at: 5.6, w: 5.0, y0: 0.3, y1: 2.6, glass: true }, { at: 4.5, w: 7.0, y0: FL + 0.6, y1: FL + 2.6, glass: true }]);
  wall(h, 'wall2', x0, z0, x1, z0, 0.15, FL * 2, [win(2.2, 2.4), win(6.6, 2.4), winU(2.2, 2.4), winU(6.6, 2.4)]);
  wall(h, 'wall2', x0, z0, x0, z1, 0.15, FL * 2, [win(3, 0.8), win(6, 0.8), { at: 5, w: 6, y0: FL + 1.6, y1: FL + 2.4, glass: true }]);
  wall(h, 'wall2', x1, z0, x1, z1, 0.15, FL * 2, [{ at: 6.5, w: 4, y0: 0.3, y1: 2.6, glass: true }, winU(3.5, 2)]);
  wall(h, 'iwall', x0, -1.0, x1, -1.0, 0.15, FL, [gap(2.0), gap(6.0, 2.0)]);
  const st = stairs(h, -4.3, -0.8, -3.2, 4.0, 1, 0.15, FL);
  slabHole(h, x0, FL - SLAB, z0, x1, FL, z1, st);
  wall(h, 'iwall', x0, -0.5, x1, -0.5, FL, FL * 2, [gap(2.4), gap(6.6)]);
  wall(h, 'iwall', 0.3, z0, 0.3, -0.5, FL, FL * 2, []);
  box(h, 'roofflat', x0 - 0.5, FL * 2, z0 - 0.5, x1 + 0.5, FL * 2 + 0.3, z1 + 0.5);
  box(h, 'trim', x0 - 0.55, FL * 2 + 0.3, z0 - 0.55, x1 + 0.55, FL * 2 + 0.5, z0 - 0.4); box(h, 'trim', x0 - 0.55, FL * 2 + 0.3, z1 + 0.4, x1 + 0.55, FL * 2 + 0.5, z1 + 0.55);
  sofa(h, 1.2, 1.2, false, 'furn_grey'); table(h, 1.2, 2.4, 1.0, 1.0, 0.4); box(h, 'furn_dark', -0.2, 0.15, z1 - 0.5, 2.6, 0.55, z1 - 0.15);
  kitchen(h, x0 + 0.4, z0 + 0.3, x1 - 0.4, z0 + 0.95); box(h, 'furn_stone', -1.4, 0.15, -2.8, 1.6, 0.95, -2.0); table(h, 2.6, -2.4, 0.8, 1.6);
  bed(h, -2.0, FL, -3.0, false); bed(h, 2.4, FL, -3.0, false); sofa(h, 1.5, 2.5, false, 'furn_blue', FL - 0.15);
  META[h] = { W, D, floors: 2, stairs: [st], door: { x: -2.9, z: z1, w: 1.0 } }; }

// ---- outputs
const r = n => +n.toFixed(3);
const out = {};
for (const h of Object.keys(META)) out[h] = { ...META[h], boxes: B.filter(b => b[1] === h).map(b => [b[0], ...b.slice(2).map(r)]), roof: ROOF.filter(q => q[0] === h).map(q => [q[1], q[2].map(p => p.map(r)), r(q[3]), r(q[4])]) };
fs.mkdirSync(path.join(__dirname, '../../models/houses'), { recursive: true });
fs.writeFileSync(path.join(__dirname, '../../models/houses/houses.json'), JSON.stringify(out));
// FeatureScript: one feature per house. Boxes are fCuboid (game -> onshape: X=x, Y=-z, Z=y); roof profiles are sketched on a
// plane normal to X and extruded along X. Every body is named "<cat>_<n>" so the game can give each part its material.
let F = 'FeatureScript 3132;\nimport(path : "onshape/std/common.fs", version : "3132.0");\n\n';
F += `function sunBoxes(context is Context, id is Id, B is array)
{
    for (var i = 0; i < size(B); i += 1)
    {
        const b = B[i];
        const bid = id + ("b" ~ i);
        fCuboid(context, bid, { "corner1" : vector(b[1], -b[6], b[2]) * meter, "corner2" : vector(b[4], -b[3], b[5]) * meter });
        setProperty(context, { "entities" : qCreatedBy(bid, EntityType.BODY), "propertyType" : PropertyType.NAME, "value" : b[0] ~ "_" ~ i });
    }
}
function sunPrisms(context is Context, id is Id, P is array)
{
    for (var i = 0; i < size(P); i += 1)
    {
        const p = P[i];
        const sid = id + ("s" ~ i);
        // sketch plane at X = x0, normal +X; sketch u = world +Y (= -game z, profiles are symmetric), v = world Z (game y)
        const sk = newSketchOnPlane(context, sid, { "sketchPlane" : plane(vector(p[2], 0, 0) * meter, vector(1, 0, 0), vector(0, 1, 0)) });
        var pts = [];
        for (var k = 0; k < size(p[1]); k += 1)
            pts = append(pts, vector(p[1][k][0], p[1][k][1]) * meter);
        pts = append(pts, pts[0]);
        skPolyline(sk, "poly", { "points" : pts });
        skSolve(sk);
        const eid = id + ("e" ~ i);
        opExtrude(context, eid, { "entities" : qSketchRegion(sid), "direction" : vector(1, 0, 0), "endBound" : BoundingType.BLIND, "endDepth" : (p[3] - p[2]) * meter });
        setProperty(context, { "entities" : qCreatedBy(eid, EntityType.BODY), "propertyType" : PropertyType.NAME, "value" : p[0] ~ "_p" ~ i });
        opDeleteBodies(context, id + ("d" ~ i), { "entities" : qCreatedBy(sid, EntityType.BODY) });
    }
}
`;
for (const h of Object.keys(out)) {
  const bx = out[h].boxes.map(b => `["${b[0]}", ${b.slice(1).join(', ')}]`).join(',\n            ');
  const pr = out[h].roof.map(q => `["${q[0]}", [${q[1].map(p => `[${p[0]}, ${p[1]}]`).join(', ')}], ${q[2]}, ${q[3]}]`).join(',\n            ');
  F += `
annotation { "Feature Type Name" : "Sunline House ${h}" }
export const sunHouse${h} = defineFeature(function(context is Context, id is Id, definition is map)
    precondition {}
    {
        sunBoxes(context, id + "box", [
            ${bx}
        ]);
        sunPrisms(context, id + "roof", [
            ${pr}
        ]);
    });
`;
}
fs.writeFileSync(path.join(__dirname, 'SunHouse.fs'), F);
console.log('houses', Object.keys(out).map(h => h + ':' + out[h].boxes.length + ' boxes ' + out[h].roof.length + ' prisms').join(' '), 'fs bytes', F.length);
