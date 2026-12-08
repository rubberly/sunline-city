FeatureScript 3132;
import(path : "onshape/std/common.fs", version : "3132.0");

// Sunline City car doors. Generated data lives at the bottom of SunDoor.fs (tools/doors/doors.js).
// Game coords (x across, +x = driver side; y up; z forward) map to Onshape X = x, Y = off - z, Z = y.
// Each door sits at its own Y offset ("off") so they line up side by side in the part studio.

function G(x, y, z, off) returns Vector
{
    return vector(x, off - z, y) * meter;
}

function nameIt(context is Context, q is Query, s is string)
{
    setProperty(context, { "entities" : q, "propertyType" : PropertyType.NAME, "value" : s });
    const cols = { "paint" : [0.72, 0.1, 0.1], "glass" : [0.55, 0.7, 0.8], "trim" : [0.07, 0.07, 0.08], "frame" : [0.07, 0.07, 0.08], "chrome" : [0.85, 0.86, 0.88], "ichrome" : [0.85, 0.86, 0.88],
        "mirror" : [0.8, 0.85, 0.9], "amber" : [1, 0.55, 0.1], "interior" : [0.18, 0.18, 0.2], "interior2" : [0.42, 0.37, 0.32], "itrim" : [0.08, 0.08, 0.09],
        "cab_seat" : [0.25, 0.21, 0.19], "cab_carpet" : [0.12, 0.12, 0.13], "cab_dash" : [0.16, 0.16, 0.18], "cab_trim" : [0.07, 0.07, 0.08] };
    const parts = splitIntoCharacters(s);
    var cat = "";
    var bar = false;
    for (var ch in parts)
    {
        if (bar)
            cat = cat ~ ch;
        if (ch == "|")
            bar = true;
    }
    if (cols[cat] != undefined)
    {
        const c = cols[cat];
        setProperty(context, { "entities" : q, "propertyType" : PropertyType.APPEARANCE, "value" : color(c[0], c[1], c[2], cat == "glass" ? 0.45 : 1) });
    }
}

// prism across the car (along x) from a side outline given as [z, y] points
function prismX(context is Context, id is Id, pts is array, x0 is number, x1 is number, off is number) returns Query
{
    const sid = id + "sk";
    const sk = newSketchOnPlane(context, sid, { "sketchPlane" : plane(vector(x0, 0, 0) * meter, vector(1, 0, 0), vector(0, 1, 0)) });
    var q = [];
    for (var p in pts)
        q = append(q, vector(off - p[0], p[1]) * meter);
    q = append(q, q[0]);
    skPolyline(sk, "poly", { "points" : q });
    skSolve(sk);
    opExtrude(context, id + "ex", { "entities" : qSketchRegion(sid), "direction" : vector(1, 0, 0), "endBound" : BoundingType.BLIND, "endDepth" : (x1 - x0) * meter });
    opDeleteBodies(context, id + "del", { "entities" : qCreatedBy(sid, EntityType.BODY) });
    return qCreatedBy(id + "ex", EntityType.BODY);
}

// prism along x of the ring between two side outlines (window frame)
function ringX(context is Context, id is Id, outer is array, inner is array, x0 is number, x1 is number, off is number) returns Query
{
    const o = prismX(context, id + "o", outer, x0, x1, off);
    const i = prismX(context, id + "i", inner, x0 - 0.05, x1 + 0.05, off);
    scut(context, id + "c", o, i);
    return o;
}

// prism along the car (z) from a cross-section given as [x, y] points
function prismZ(context is Context, id is Id, pts is array, zA is number, zB is number, off is number) returns Query
{
    const sid = id + "sk";
    const sk = newSketchOnPlane(context, sid, { "sketchPlane" : plane(vector(0, off - zA, 0) * meter, vector(0, -1, 0), vector(1, 0, 0)) });
    var q = [];
    for (var p in pts)
        q = append(q, vector(p[0], p[1]) * meter);
    q = append(q, q[0]);
    skPolyline(sk, "poly", { "points" : q });
    skSolve(sk);
    opExtrude(context, id + "ex", { "entities" : qSketchRegion(sid), "direction" : vector(0, 1, 0), "endBound" : BoundingType.BLIND, "endDepth" : (zA - zB) * meter });
    opDeleteBodies(context, id + "del", { "entities" : qCreatedBy(sid, EntityType.BODY) });
    return qCreatedBy(id + "ex", EntityType.BODY);
}

function isect(context is Context, id is Id, a is Query, b is Query) returns Query
{
    opBoolean(context, id, { "tools" : qUnion([a, b]), "operationType" : BooleanOperationType.INTERSECTION });
    return qUnion([a, b, qCreatedBy(id, EntityType.BODY)]);
}

function scut(context is Context, id is Id, target is Query, tool is Query)
{
    opBoolean(context, id, { "tools" : tool, "targets" : target, "operationType" : BooleanOperationType.SUBTRACTION });
}

function sbox(context is Context, id is Id, x0, y0, z0, x1, y1, z1, off, r) returns Query
{
    fCuboid(context, id, { "corner1" : G(x0, y0, z0, off), "corner2" : G(x1, y1, z1, off) });
    const q = qCreatedBy(id, EntityType.BODY);
    if (r > 0)
    {
        try silent
        {
            opFillet(context, id + "f", { "entities" : qOwnedByBody(q, EntityType.EDGE), "radius" : r * meter });
        }
    }
    return q;
}

function cyl(context is Context, id is Id, a is array, b is array, r is number, off is number) returns Query
{
    fCylinder(context, id, { "topCenter" : G(a[0], a[1], a[2], off), "bottomCenter" : G(b[0], b[1], b[2], off), "radius" : r * meter });
    return qCreatedBy(id, EntityType.BODY);
}

function xAt(lower is array, y is number) returns number
{
    var best = lower[0][0];
    var bd = 1e9;
    for (var p in lower)
    {
        if (abs(p[1] - y) < bd)
        {
            bd = abs(p[1] - y);
            best = p[0];
        }
    }
    return best;
}

function sunDoor(context is Context, id is Id, d is map)
{
    const off = d.off;
    const k = d.kind;
    const th = 0.055;
    const L = d.lower;
    var xin = 9.0;
    for (var p in L)
        xin = min(xin, p[0] - th);

    // ---- outer skin: the body's own cross-section swept along the door, trimmed to the door outline
    var sec = [];
    for (var p in L)
        sec = append(sec, [p[0] + 0.003, p[1]]);
    for (var i = size(L) - 1; i >= 0; i -= 1)
        sec = append(sec, [L[i][0] - th, L[i][1]]);
    const pa = prismZ(context, id + "pa", sec, d.zF + 0.2, d.zR - 0.2, off);
    const pb = prismX(context, id + "pb", d.panel, d.xo - 0.6, d.xo + 0.2, off);
    const npa = size(evaluateQuery(context, pa));
    const npb = size(evaluateQuery(context, pb));
    const panel = isect(context, id + "pi", pa, pb);
    if (size(evaluateQuery(context, panel)) == 0)
        throw regenError("DOORDBG pa " ~ npa ~ " pb " ~ npb ~ " after " ~ size(evaluateQuery(context, qEverything(EntityType.BODY))) ~ " byid " ~ size(evaluateQuery(context, qCreatedBy(id + "pi", EntityType.BODY))) ~ " pa " ~ size(evaluateQuery(context, pa)) ~ " pb " ~ size(evaluateQuery(context, pb)) ~ " ex " ~ size(evaluateQuery(context, qCreatedBy(id + "pa", EntityType.BODY))) ~ " solid " ~ size(evaluateQuery(context, qBodyType(qEverything(EntityType.BODY), BodyType.SOLID))));
    try silent
    {
        opFillet(context, id + "pf", { "entities" : qOwnedByBody(panel, EntityType.EDGE), "radius" : 0.009 * meter });
    }
    // shoulder crease just under the window line
    const yc = d.belt - 0.06;
    const xc = xAt(L, yc);
    try silent
    {
        scut(context, id + "crc", panel, cyl(context, id + "cr", [xc + 0.0115, yc, d.zF + 0.1], [xc + 0.0115, yc, d.zR - 0.1], 0.0135, off));
    }
    // handle: scooped pocket with a chrome pull and a keyhole (supercars: flush black strip)
    const yh = d.belt - 0.13;
    const xh = xAt(L, yh);
    const hz = d.zR + 0.2;
    if (d.handle == "flush")
    {
        nameIt(context, sbox(context, id + "hf", xh - 0.002, yh - 0.011, hz - 0.075, xh + 0.0045, yh + 0.011, hz + 0.075, off, 0.004), k ~ "|trim");
    }
    else
    {
        try silent
        {
            scut(context, id + "hpc", panel, cyl(context, id + "hp", [xh + 0.019, yh, hz + 0.08], [xh + 0.019, yh, hz - 0.08], 0.03, off));
        }
        nameIt(context, sbox(context, id + "hb", xh - 0.004, yh - 0.012, hz - 0.088, xh + 0.021, yh + 0.012, hz + 0.088, off, 0.008), k ~ "|" ~ d.handle);
        nameIt(context, cyl(context, id + "key", [xh + 0.009, yh, hz + 0.125], [xh - 0.004, yh, hz + 0.125], 0.0095, off), k ~ "|chrome");
    }
    nameIt(context, panel, k ~ "|paint");

    // black lower cladding on trucks / SUVs / vans
    if (d.clad)
    {
        var cs = [];
        for (var p in L)
            if (p[1] <= d.sill + 0.15)
                cs = append(cs, [p[0] + 0.013, p[1]]);
        for (var i = size(L) - 1; i >= 0; i -= 1)
            if (L[i][1] <= d.sill + 0.15)
                cs = append(cs, [L[i][0] - 0.01, L[i][1]]);
        if (size(cs) >= 6)
        {
            try silent
            {
                const ca = prismZ(context, id + "ca", cs, d.zF + 0.2, d.zR - 0.2, off);
                const cb = prismX(context, id + "cb", d.panelC, d.xo - 0.6, d.xo + 0.2, off);
                nameIt(context, isect(context, id + "ci", ca, cb), k ~ "|trim");
            }
        }
    }

    // ---- window: blacked-out frame and the glass, leaning in along the greenhouse
    const dx = d.xt - d.xb;
    const dy = d.top - d.belt;
    const ln = sqrt(dx * dx + dy * dy);
    const ux = dx / ln;
    const uy = dy / ln;
    const nx = -uy;
    const ny = ux;
    const p0 = [d.xb - ux * 0.04, d.belt - uy * 0.04];
    const p1 = [d.xt + ux * 0.05, d.top + uy * 0.05];
    if (!d.frameless)
    {
        const fa = prismZ(context, id + "fa", [p0, p1, [p1[0] + nx * 0.032, p1[1] + ny * 0.032], [p0[0] + nx * 0.032, p0[1] + ny * 0.032]], d.zF + 0.2, d.zR - 0.2, off);
        const fb = ringX(context, id + "fb", d.winO, d.winI, d.xo - 0.7, d.xo + 0.2, off);
        nameIt(context, isect(context, id + "fi", fa, fb), k ~ "|frame");
    }
    const ga = prismZ(context, id + "ga", [[p0[0] + nx * 0.011, p0[1] + ny * 0.011], [p1[0] + nx * 0.011, p1[1] + ny * 0.011],
                [p1[0] + nx * 0.017, p1[1] + ny * 0.017], [p0[0] + nx * 0.017, p0[1] + ny * 0.017]], d.zF + 0.2, d.zR - 0.2, off);
    const gb = prismX(context, id + "gb", d.frameless ? d.winO : d.winI, d.xo - 0.7, d.xo + 0.2, off);
    nameIt(context, isect(context, id + "gi", ga, gb), k ~ "|glass");
    if (d.handle == "chrome")
        nameIt(context, sbox(context, id + "bm", d.xb - 0.006, d.belt - 0.004, d.zR + 0.02, d.xb + 0.007, d.belt + 0.011, d.zA - 0.03, off, 0.003), k ~ "|chrome");

    // ---- side mirror on a black sail at the front of the window
    const zA = d.zA;
    const xb = d.xb;
    const mh = d.sport ? 0.1 : 0.14;
    const mw = d.sport ? 0.15 : 0.18;
    nameIt(context, sbox(context, id + "ms", xb - 0.012, d.belt - 0.02, zA - 0.02, xb + 0.035, d.belt + 0.09, zA - 0.17, off, 0.01), k ~ "|trim");
    nameIt(context, sbox(context, id + "ma", xb + 0.03, d.belt + 0.03, zA - 0.07, xb + 0.1, d.belt + 0.06, zA - 0.12, off, 0.008), k ~ "|trim");
    nameIt(context, sbox(context, id + "mh", xb + 0.08, d.belt - 0.005, zA - 0.04, xb + 0.08 + mw, d.belt + mh, zA - 0.165, off, 0.035), k ~ "|paint");
    nameIt(context, sbox(context, id + "mg", xb + 0.095, d.belt + 0.01, zA - 0.164, xb + 0.065 + mw, d.belt + mh - 0.015, zA - 0.17, off, 0.0), k ~ "|mirror");
    nameIt(context, sbox(context, id + "mt", xb + 0.04 + mw, d.belt + 0.02, zA - 0.06, xb + 0.083 + mw, d.belt + 0.05, zA - 0.14, off, 0.006), k ~ "|amber");

    // ---- inside of the door: trim panel, armrest, pull, speaker, map pocket, window switches
    nameIt(context, prismX(context, id + "ip", d.panelI, xin - 0.03, xin + 0.001, off), k ~ "|interior");
    nameIt(context, sbox(context, id + "ib", xin - 0.055, d.belt - 0.04, d.zR + 0.03, xin + 0.004, d.belt, d.zF - 0.03, off, 0.012), k ~ "|interior2");
    const len = d.zF - d.zR;
    const arL = min(0.46, len - 0.35);
    nameIt(context, sbox(context, id + "ar", xin - 0.125, d.belt - 0.34, d.zR + 0.1, xin - 0.02, d.belt - 0.275, d.zR + 0.1 + arL, off, 0.02), k ~ "|interior2");
    nameIt(context, sbox(context, id + "ws", xin - 0.1, d.belt - 0.277, d.zR + 0.1 + arL - 0.16, xin - 0.04, d.belt - 0.262, d.zR + 0.1 + arL - 0.04, off, 0.004), k ~ "|itrim");
    nameIt(context, sbox(context, id + "pr", xin - 0.033, d.belt - 0.15, d.zF - 0.45, xin - 0.026, d.belt - 0.08, d.zF - 0.3, off, 0.0), k ~ "|itrim");
    nameIt(context, sbox(context, id + "pu", xin - 0.047, d.belt - 0.132, d.zF - 0.43, xin - 0.03, d.belt - 0.1, d.zF - 0.33, off, 0.006), k ~ "|ichrome");
    nameIt(context, cyl(context, id + "sp", [xin - 0.026, d.sill + 0.21, d.zF - 0.3], [xin - 0.04, d.sill + 0.21, d.zF - 0.3], 0.078, off), k ~ "|itrim");
    nameIt(context, cyl(context, id + "sc", [xin - 0.038, d.sill + 0.21, d.zF - 0.3], [xin - 0.046, d.sill + 0.21, d.zF - 0.3], 0.03, off), k ~ "|ichrome");
    nameIt(context, sbox(context, id + "pk", xin - 0.075, d.sill + 0.07, d.zR + 0.08, xin - 0.028, d.sill + 0.17, d.zF - 0.43, off, 0.01), k ~ "|itrim");

    // ---- cabin seen through the open door (Hitem3D cars are a closed shell)
    if (d.cabin)
    {
        const y0 = d.sport ? d.sill - 0.02 : d.sill + 0.04;
        const zr = d.zR;
        const w = d.xo - 0.1;
        const rec = d.sport ? -24 : -12;
        nameIt(context, sbox(context, id + "fl", -w, y0 - 0.03, zr - 0.6, w, y0, d.zF + 0.25, off, 0.0), k ~ "|cab_carpet");
        for (var s in [1, -1])
        {
            const sx = s;
            const sid = id + ("seat" ~ (s > 0 ? "L" : "R"));
            nameIt(context, sbox(context, sid + "c", sx * 0.17, y0 + 0.16, zr - 0.12, sx * 0.67, y0 + 0.31, zr + 0.4, off, 0.05), k ~ "|cab_seat");
            const bk = sbox(context, sid + "b", sx * 0.19, y0 + 0.28, zr - 0.22, sx * 0.65, y0 + 0.92, zr - 0.07, off, 0.05);
            const hr = sbox(context, sid + "h", sx * 0.31, y0 + 0.95, zr - 0.2, sx * 0.53, y0 + 1.14, zr - 0.1, off, 0.04);
            opTransform(context, sid + "t", { "bodies" : qUnion([bk, hr]), "transform" : rotationAround(line(G(0, y0 + 0.3, zr - 0.14, off), vector(1, 0, 0)), rec * degree) });
            nameIt(context, qUnion([bk, hr]), k ~ "|cab_seat");
        }
        nameIt(context, sbox(context, id + "cc", -0.13, y0, zr - 0.15, 0.13, y0 + 0.36, zr + 0.85, off, 0.03), k ~ "|cab_dash");
        // dashboard and steering wheel
        const zd = zr + 0.95;
        const yd = d.belt - 0.03;
        nameIt(context, sbox(context, id + "da", -w, yd - 0.28, zd, w, yd + 0.05, zd + 0.42, off, 0.04), k ~ "|cab_dash");
        const ang = 24 * degree;
        const cy = yd - 0.02;
        const cz = zd - 0.17;
        const ax = [0, sin(ang), cos(ang)];
        const ring = cyl(context, id + "sw", [0.4, cy + ax[1] * 0.016, cz + ax[2] * 0.016], [0.4, cy - ax[1] * 0.016, cz - ax[2] * 0.016], 0.185, off);
        scut(context, id + "swc", ring, cyl(context, id + "swi", [0.4, cy + ax[1] * 0.03, cz + ax[2] * 0.03], [0.4, cy - ax[1] * 0.03, cz - ax[2] * 0.03], 0.155, off));
        nameIt(context, ring, k ~ "|cab_trim");
        nameIt(context, cyl(context, id + "hub", [0.4, cy + ax[1] * 0.03, cz + ax[2] * 0.03], [0.4, cy - ax[1] * 0.02, cz - ax[2] * 0.02], 0.065, off), k ~ "|cab_trim");
        nameIt(context, sbox(context, id + "spk", 0.24, cy - 0.014, cz - 0.01, 0.56, cy + 0.014, cz + 0.01, off, 0.0), k ~ "|cab_trim");
        nameIt(context, cyl(context, id + "col", [0.4, cy, cz], [0.4, cy + ax[1] * 0.3, cz + ax[2] * 0.3], 0.035, off), k ~ "|cab_trim");
    }
}
