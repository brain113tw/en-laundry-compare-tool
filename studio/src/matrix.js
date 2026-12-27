// Small matrices and polygons. A matrix is an array of 9 numbers, row by row; points are [x, y].

export const IDENTITY = [1, 0, 0, 0, 1, 0, 0, 0, 1];

export function multiply(a, b) {
  const m = new Array(9);
  for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) m[r * 3 + c] = a[r * 3] * b[c] + a[r * 3 + 1] * b[c + 3] + a[r * 3 + 2] * b[c + 6];
  return m;
}

export function invert(m) {
  const [a, b, c, d, e, f, g, h, i] = m;
  const A = e * i - f * h, B = f * g - d * i, C = d * h - e * g, det = a * A + b * B + c * C;
  if (!Number.isFinite(det) || Math.abs(det) < 1e-12) return null;
  return [A, c * h - b * i, b * f - c * e, B, a * i - c * g, c * d - a * f, C, b * g - a * h, a * e - b * d].map(v => v / det);
}

export function apply(m, [x, y]) {
  const w = m[6] * x + m[7] * y + m[8];
  return [(m[0] * x + m[1] * y + m[2]) / w, (m[3] * x + m[4] * y + m[5]) / w];
}

export const scaling = (sx, sy = sx) => [sx, 0, 0, 0, sy, 0, 0, 0, 1];
export const translation = (x, y) => [1, 0, x, 0, 1, y, 0, 0, 1];

// Scale and rotation about the origin, then a shift.
export function similarity(scale, angle, x, y) {
  const c = scale * Math.cos(angle), s = scale * Math.sin(angle);
  return [c, -s, x, s, c, y, 0, 0, 1];
}

// How much a matrix turns, enlarges and shifts the middle of a w x h picture: the numbers a person can make sense of.
export function describe(m, w, h) {
  const at = (x, y) => apply(m, [x, y]), [cx, cy] = at(w / 2, h / 2), d = Math.min(w, h) * .05;
  const [ax, ay] = at(w / 2 + d, h / 2), [bx, by] = at(w / 2, h / 2 + d);
  const ux = (ax - cx) / d, uy = (ay - cy) / d, vx = (bx - cx) / d, vy = (by - cy) / d;
  return { angle: Math.atan2(uy - vx, ux + vy), scale: Math.sqrt(Math.abs(ux * vy - uy * vx)), x: cx - w / 2, y: cy - h / 2 };
}

// The part of the w x h rectangle that is also covered by the quadrilateral `quad`: a convex polygon, or [] when they do not overlap.
export function overlap(w, h, quad) {
  let poly = quad;
  const cut = (inside, cross) => {
    const out = [];
    for (let i = 0; i < poly.length; i++) {
      const p = poly[i], q = poly[(i + 1) % poly.length], a = inside(p), b = inside(q);
      if (a) out.push(p);
      if (a !== b) out.push(cross(p, q));
    }
    poly = out;
  };
  const atX = x => (p, q) => { const t = (x - p[0]) / (q[0] - p[0]); return [x, p[1] + t * (q[1] - p[1])]; };
  const atY = y => (p, q) => { const t = (y - p[1]) / (q[1] - p[1]); return [p[0] + t * (q[0] - p[0]), y]; };
  cut(p => p[0] >= 0, atX(0)); cut(p => p[0] <= w, atX(w)); cut(p => p[1] >= 0, atY(0)); cut(p => p[1] <= h, atY(h));
  return poly;
}

// The largest upright rectangle of the given proportions (width / height) inside a convex polygon.
// `toward` breaks ties: when several positions allow the same size, the one closest to that point wins.
export function largestRect(poly, aspect, toward) {
  if (poly.length < 3) return null;
  // Every edge gives one condition on the centre (x, y) and the height s:  n . centre + reach * s <= d
  let area = 0;
  for (let i = 0; i < poly.length; i++) { const p = poly[i], q = poly[(i + 1) % poly.length]; area += p[0] * q[1] - q[0] * p[1]; }
  const turn = area > 0 ? 1 : -1, rows = [];
  for (let i = 0; i < poly.length; i++) {
    const p = poly[i], q = poly[(i + 1) % poly.length], dx = q[0] - p[0], dy = q[1] - p[1], len = Math.hypot(dx, dy);
    if (len < 1e-9) continue;
    const nx = turn * dy / len, ny = -turn * dx / len;
    rows.push([nx, ny, (Math.abs(nx) * aspect + Math.abs(ny)) / 2, nx * p[0] + ny * p[1]]);
  }
  // The best height sits where three conditions meet. With at most eight edges, trying every triple is instant.
  let best = 0, spot = null;
  const fits = (x, y, s) => rows.every(r => r[0] * x + r[1] * y + r[2] * s <= r[3] + 1e-6 * (1 + Math.abs(r[3])));
  for (let i = 0; i < rows.length; i++) for (let j = i + 1; j < rows.length; j++) for (let k = j + 1; k < rows.length; k++) {
    const a = rows[i], b = rows[j], c = rows[k], inv = invert([a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]]);
    if (!inv) continue;
    const x = inv[0] * a[3] + inv[1] * b[3] + inv[2] * c[3], y = inv[3] * a[3] + inv[4] * b[3] + inv[5] * c[3], s = inv[6] * a[3] + inv[7] * b[3] + inv[8] * c[3];
    if (s > best + 1e-9 && fits(x, y, s)) { best = s; spot = [x, y]; }
  }
  if (!spot) return null;
  // Slide towards `toward` as far as the size allows.
  if (toward) spot = slide(rows, spot, toward, best);
  return { x: spot[0] - best * aspect / 2, y: spot[1] - best / 2, w: best * aspect, h: best, rows };
}

// Where a rectangle of height s ends up when its centre is pulled from a position that fits towards another one.
export function slide(rows, from, to, s) {
  let [x, y] = from, tx = to[0], ty = to[1];
  for (let round = 0; round < 8; round++) {
    let t = 1, hit = null;
    for (const r of rows) {
      const speed = r[0] * (tx - x) + r[1] * (ty - y), room = r[3] - r[2] * s - r[0] * x - r[1] * y;
      if (speed > 1e-9 && room / speed < t) { t = Math.max(0, room / speed); hit = r; }
    }
    x += (tx - x) * t; y += (ty - y) * t;
    if (!hit) break;
    // Blocked by an edge: keep the part of the wish that runs along it.
    const along = -(tx - x) * hit[1] + (ty - y) * hit[0];
    tx = x - along * hit[1]; ty = y + along * hit[0];
    if (Math.abs(along) < 1e-6) break;
  }
  return [x, y];
}
