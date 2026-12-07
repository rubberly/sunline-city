// Onshape tessellation -> game data.
//   node tools/houses/onshape2game.js
// Reads tools/houses/onshape/house{A,B,C}.txt (exported from the "Sunline City Houses" Onshape document: one line per
// part, "<partName>|x,y,z,..." triangle corners in game-space centimetres) plus models/houses/houses.json (door, stairs),
// and writes models/houses/onshape.json:
//   { A: { W, D, floors, door, stairs, mesh: { <cat>: [cm ints, 9 per triangle] }, cols: [[x0,z0,x1,z1,y0,y1]], plates: [[x0,z0,x1,z1,y]] } }
// cols come from every wall / glass / car part's bounding box (y0 lets upstairs walls skip players downstairs);
// plates are the floors you can stand on (ground slab, porch deck, upstairs slabs).
const fs = require('fs'), path = require('path');
const meta = JSON.parse(fs.readFileSync(path.join(__dirname, '../../models/houses/houses.json'), 'utf8'));
const out = {};
for (const h of Object.keys(meta)) {
  const txt = fs.readFileSync(path.join(__dirname, 'onshape', 'house' + h + '.txt'), 'utf8').split('\n').filter(l => l.includes('|'));
  const M = meta[h], mesh = {}, cols = [], plates = [], FL = 3.0;
  for (const line of txt) {
    const [name, nums] = line.split('|'), a = nums.split(',').map(Number); let cat = name.replace(/_p?\d+$/, '');
    let x0 = 1e9, y0 = 1e9, z0 = 1e9, x1 = -1e9, y1 = -1e9, z1 = -1e9;
    for (let i = 0; i < a.length; i += 3) { x0 = Math.min(x0, a[i]); x1 = Math.max(x1, a[i]); y0 = Math.min(y0, a[i + 1]); y1 = Math.max(y1, a[i + 1]); z0 = Math.min(z0, a[i + 2]); z1 = Math.max(z1, a[i + 2]); }
    if (cat === 'door' && Math.max(x1 - x0, z1 - z0) > 200) cat = 'gdoor';   // garage door: stays shut, solid
    (mesh[cat] = mesh[cat] || []).push(...a);
    const b = [x0, z0, x1, z1].map(v => v / 100), Y0 = y0 / 100, Y1 = y1 / 100;
    if (/^(wall|wall2|iwall|glass|car|gdoor)$/.test(cat) && Y1 - Y0 > 0.05) cols.push([...b, Y0, Y1]);
    if (cat === 'slab' || cat === 'deck') {
      const top = Y1, ceiling = M.floors === 1 ? top > 1 : top > FL * M.floors - 0.3;
      if (!ceiling) plates.push([...b, top]);
    }
  }
  out[h] = { W: M.W, D: M.D, floors: M.floors, door: M.door, stairs: M.stairs, mesh, cols, plates };
  console.log(h, 'parts', txt.length, 'cats', Object.keys(mesh).length, 'cols', cols.length, 'plates', plates.length);
}
fs.writeFileSync(path.join(__dirname, '../../models/houses/onshape.json'), JSON.stringify(out));
console.log('bytes', fs.statSync(path.join(__dirname, '../../models/houses/onshape.json')).size);
