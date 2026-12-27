// Lines up two photographs of the same thing that were taken by hand from slightly different places.
//
//   const found = align(grey(before), grey(after))
//   found.ok      false when the photos could not be matched with confidence; nothing should be moved then
//   found.matrix  3 x 3 matrix that carries a point of the first picture to the same point of the second
//   found.points  the places that were recognised in both, as [x1, y1, x2, y2]
//
// How it works, in the order the code runs:
//   1. corners at several zoom levels, spread evenly over the picture
//   2. a 256-bit fingerprint of each corner's surroundings, turned upright first (the idea of BRIEF / ORB)
//   3. fingerprints that agree in both directions become candidate pairs
//   4. random pairs of candidates propose "turn, zoom and shift"; the proposal most others agree with wins (RANSAC)
//   5. with that rough answer, every corner is looked for again near where it should be, to a fraction of a pixel
//   6. the final matrix is fitted to those, with perspective if that explains them clearly better
//
// What changed between the photos (the stain, the dirt) simply finds no partner. What did not change does the work.
// When too little stayed the same, outline.js has a second way: it compares where the edges run instead of how things look.

import { apply, invert, multiply } from './matrix.js';
import { addPerspective, alignOutlines, outlineScore } from './outline.js';

const PATCH = 15, BITS = 256, TURNS = 90;

function random(seed) {                              // mulberry32: the same photos always give the same answer
  return () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}

export function grey(rgba, w, h) {
  const d = new Float32Array(w * h);
  for (let i = 0, j = 0; i < d.length; i++, j += 4) d[i] = .299 * rgba[j] + .587 * rgba[j + 1] + .114 * rgba[j + 2];
  return { w, h, d };
}

function blur({ w, h, d }) {                         // 1 4 6 4 1 in both directions
  const t = new Float32Array(d.length), o = new Float32Array(d.length);
  for (let y = 0; y < h; y++) for (let x = 0, r = y * w; x < w; x++) {
    const a = r + Math.max(0, x - 2), b = r + Math.max(0, x - 1), c = r + Math.min(w - 1, x + 1), e = r + Math.min(w - 1, x + 2);
    t[r + x] = (d[a] + d[e] + 4 * (d[b] + d[c]) + 6 * d[r + x]) / 16;
  }
  for (let y = 0; y < h; y++) {
    const a = Math.max(0, y - 2) * w, b = Math.max(0, y - 1) * w, m = y * w, c = Math.min(h - 1, y + 1) * w, e = Math.min(h - 1, y + 2) * w;
    for (let x = 0; x < w; x++) o[m + x] = (t[a + x] + t[e + x] + 4 * (t[b + x] + t[c + x]) + 6 * t[m + x]) / 16;
  }
  return { w, h, d: o };
}

function sample({ w, h, d }, x, y) {
  x = x < 0 ? 0 : x > w - 1.001 ? w - 1.001 : x; y = y < 0 ? 0 : y > h - 1.001 ? h - 1.001 : y;
  const i = x | 0, j = y | 0, u = x - i, v = y - j, p = j * w + i;
  return (d[p] * (1 - u) + d[p + 1] * u) * (1 - v) + (d[p + w] * (1 - u) + d[p + w + 1] * u) * v;
}

function shrink(img, k) {
  const w = Math.round(img.w / k), h = Math.round(img.h / k), d = new Float32Array(w * h), src = k > 1.3 ? blur(img) : img;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) d[y * w + x] = sample(src, (x + .5) * k - .5, (y + .5) * k - .5);
  return { w, h, d };
}

// Corners: places where the picture changes in every direction (the smaller eigenvalue of the structure tensor).
function corners(img, border, cell, limit) {
  const { w, h, d } = img, xx = new Float32Array(w * h), yy = new Float32Array(w * h), xy = new Float32Array(w * h);
  for (let y = 1; y < h - 1; y++) for (let x = 1, p = y * w + 1; x < w - 1; x++, p++) {
    const gx = d[p + 1] - d[p - 1], gy = d[p + w] - d[p - w]; xx[p] = gx * gx; yy[p] = gy * gy; xy[p] = gx * gy;
  }
  const A = blur({ w, h, d: xx }).d, B = blur({ w, h, d: yy }).d, C = blur({ w, h, d: xy }).d, r = new Float32Array(w * h);
  for (let i = 0; i < r.length; i++) r[i] = (A[i] + B[i]) / 2 - Math.sqrt(((A[i] - B[i]) / 2) ** 2 + C[i] * C[i]);
  // The strongest one or two of every cell, so that one busy area cannot take all the places.
  const cols = Math.ceil(w / cell), cells = new Map();
  for (let y = border; y < h - border; y++) for (let x = border, p = y * w + border; x < w - border; x++, p++) {
    const v = r[p];
    if (v < 2 || v < r[p - 1] || v <= r[p + 1] || v < r[p - w] || v <= r[p + w] || v < r[p - w - 1] || v < r[p - w + 1] || v <= r[p + w - 1] || v <= r[p + w + 1]) continue;
    const key = (y / cell | 0) * cols + (x / cell | 0), list = cells.get(key);
    if (!list) cells.set(key, [[v, x, y]]); else if (list.length < 2) list.push([v, x, y]); else { const weak = list[0][0] < list[1][0] ? 0 : 1; if (v > list[weak][0]) list[weak] = [v, x, y]; }
  }
  return [...cells.values()].flat().sort((a, b) => b[0] - a[0]).slice(0, limit);
}

// 256 pairs of points around a corner; "is the first brighter than the second?" gives one bit each. One copy of the pattern per direction.
let patterns = null;
function pattern() {
  if (patterns) return patterns;
  const rnd = random(20240229), normal = () => Math.sqrt(-2 * Math.log(1 - rnd())) * Math.cos(2 * Math.PI * rnd()), base = [];
  while (base.length < BITS * 2) { const x = normal() * PATCH / 2.4, y = normal() * PATCH / 2.4; if (x * x + y * y < (PATCH - 1) ** 2) base.push([x, y]); }
  patterns = [];
  for (let t = 0; t < TURNS; t++) {
    const c = Math.cos(t / TURNS * 2 * Math.PI), s = Math.sin(t / TURNS * 2 * Math.PI), o = new Int8Array(BITS * 4);
    base.forEach(([x, y], i) => { o[i * 2] = Math.round(c * x - s * y); o[i * 2 + 1] = Math.round(s * x + c * y); });
    patterns.push(o);
  }
  return patterns;
}

function features(img, count) {
  const LEVELS = 6, STEP = 1.25, list = [], turned = pattern();
  let share = 0; for (let l = 0; l < LEVELS; l++) share += STEP ** (-2 * l);
  for (let l = 0; l < LEVELS; l++) {
    const k = STEP ** l, level = l ? shrink(img, k) : img;
    if (Math.min(level.w, level.h) < PATCH * 3 + 4) break;
    const once = blur(level), smooth = blur(once), { w, d } = smooth;
    for (const [, x, y] of corners(once, PATCH + 2, 9, Math.ceil(count * STEP ** (-2 * l) / share))) {
      // The direction from the corner to the centre of brightness around it says which way is "up".
      let mx = 0, my = 0;
      for (let v = -PATCH; v <= PATCH; v++) { const reach = Math.sqrt(PATCH * PATCH - v * v) | 0, row = (y + v) * w + x; for (let u = -reach; u <= reach; u++) { const g = d[row + u]; mx += u * g; my += v * g; } }
      const angle = Math.atan2(my, mx), o = turned[((Math.round(angle / (2 * Math.PI) * TURNS) % TURNS) + TURNS) % TURNS], bits = new Uint32Array(BITS / 32), at = y * w + x;
      for (let i = 0; i < BITS; i++) if (d[at + o[i * 4 + 1] * w + o[i * 4]] < d[at + o[i * 4 + 3] * w + o[i * 4 + 2]]) bits[i >> 5] |= 1 << (i & 31);
      list.push({ x: (x + .5) * k - .5, y: (y + .5) * k - .5, k, angle, bits });
    }
  }
  return list;
}

function distance(a, b) {
  let n = 0;
  for (let i = 0; i < 8; i++) { let v = a[i] ^ b[i]; v -= v >>> 1 & 0x55555555; v = (v & 0x33333333) + (v >>> 2 & 0x33333333); n += Math.imul(v + (v >>> 4) & 0x0F0F0F0F, 0x01010101) >>> 24; }
  return n;
}

function pairUp(a, b) {
  const best = a.map(() => [-1, 999, 999]), back = b.map(() => [-1, 999]);
  a.forEach((p, i) => { const m = best[i]; for (let j = 0; j < b.length; j++) { const n = distance(p.bits, b[j].bits); if (n < m[1]) { m[2] = m[1]; m[1] = n; m[0] = j; } else if (n < m[2]) m[2] = n; if (n < back[j][1]) { back[j][1] = n; back[j][0] = i; } } });
  const out = [];
  best.forEach(([j, first, second], i) => { if (j >= 0 && first < 78 && first < second * .9 && back[j][0] === i) out.push({ a: a[i], b: b[j], p: [a[i].x, a[i].y], q: [b[j].x, b[j].y] }); });
  return out;
}

const miss = (m, { p, q }) => { const [x, y] = apply(m, p); return Math.hypot(x - q[0], y - q[1]); };

// Turn, zoom and shift that fits the pairs best (least squares, closed form).
function fitSimilarity(pairs, weight = () => 1) {
  let n = 0, px = 0, py = 0, qx = 0, qy = 0;
  for (const m of pairs) { const w = weight(m); n += w; px += w * m.p[0]; py += w * m.p[1]; qx += w * m.q[0]; qy += w * m.q[1]; }
  if (!(n > 0)) return null;
  px /= n; py /= n; qx /= n; qy /= n;
  let a = 0, b = 0, s = 0;
  for (const m of pairs) { const w = weight(m), x = m.p[0] - px, y = m.p[1] - py, u = m.q[0] - qx, v = m.q[1] - qy; a += w * (x * u + y * v); b += w * (x * v - y * u); s += w * (x * x + y * y); }
  if (!(s > 1e-9)) return null;
  a /= s; b /= s;
  return [a, -b, qx - a * px + b * py, b, a, qy - b * px - a * py, 0, 0, 1];
}

// The same with perspective: eight unknowns, normal equations on centred and scaled coordinates.
function fitPerspective(pairs, weight = () => 1) {
  const centre = key => { let x = 0, y = 0, n = 0; for (const m of pairs) { x += m[key][0]; y += m[key][1]; n++; } x /= n; y /= n; let r = 0; for (const m of pairs) r += Math.hypot(m[key][0] - x, m[key][1] - y); const k = Math.SQRT2 * n / (r || 1); return [k, 0, -k * x, 0, k, -k * y, 0, 0, 1]; };
  const Tp = centre('p'), Tq = centre('q'), M = Array.from({ length: 8 }, () => new Float64Array(9));
  for (const m of pairs) {
    const w = weight(m), [x, y] = apply(Tp, m.p), [u, v] = apply(Tq, m.q);
    for (const row of [[x, y, 1, 0, 0, 0, -u * x, -u * y, u], [0, 0, 0, x, y, 1, -v * x, -v * y, v]]) for (let i = 0; i < 8; i++) if (row[i]) for (let j = 0; j < 9; j++) M[i][j] += w * row[i] * row[j];
  }
  for (let c = 0; c < 8; c++) {
    let best = c; for (let r = c + 1; r < 8; r++) if (Math.abs(M[r][c]) > Math.abs(M[best][c])) best = r;
    if (Math.abs(M[best][c]) < 1e-10) return null;
    [M[c], M[best]] = [M[best], M[c]];
    for (let r = 0; r < 8; r++) if (r !== c) { const f = M[r][c] / M[c][c]; if (f) for (let j = c; j < 9; j++) M[r][j] -= f * M[c][j]; }
  }
  const back = invert(Tq); if (!back) return null;
  const out = multiply(multiply(back, [...M.map((r, i) => r[8] / r[i]), 1]), Tp);
  return out.map(v => v / out[8]);
}

function roughly(pairs, size, rnd) {
  const near = size * .012; let best = null, most = 0;
  const count = m => { let n = 0; for (const c of pairs) { const e = miss(m, c); if (e < near) n += 1 - (e / near) ** 2 * .5; } return n; };
  for (let i = 0; i < 1500 && pairs.length > 3; i++) {
    const s = pairs[rnd() * pairs.length | 0], t = pairs[rnd() * pairs.length | 0], x = t.p[0] - s.p[0], y = t.p[1] - s.p[1], d = x * x + y * y;
    if (d < (size * .06) ** 2) continue;
    const u = t.q[0] - s.q[0], v = t.q[1] - s.q[1], a = (x * u + y * v) / d, b = (x * v - y * u) / d, k = Math.hypot(a, b);
    if (k < .4 || k > 2.5) continue;
    // Each corner also saw its own turn and zoom. A proposal that contradicts them is not worth counting.
    const turn = Math.atan2(b, a), off = m => { const e = m.b.angle - m.a.angle - turn; return Math.abs(Math.atan2(Math.sin(e), Math.cos(e))); };
    if (off(s) > .6 || off(t) > .6 || Math.abs(Math.log(s.b.k / s.a.k / k)) > .65) continue;
    const m = [a, -b, s.q[0] - a * s.p[0] + b * s.p[1], b, a, s.q[1] - b * s.p[0] - a * s.p[1], 0, 0, 1], n = count(m);
    if (n > most) { most = n; best = m; }
  }
  for (let round = 0; best && round < 5; round++) { const m = fitSimilarity(pairs.filter(c => miss(best, c) < near)); if (!m || count(m) < most) break; most = count(m); best = m; }
  return best && { matrix: best, votes: pairs.filter(c => miss(best, c) < near).length };
}

// Looks for each corner of `a` near where `guess` says it should be in `b`, by comparing small patches, and returns the sharpest hits.
function lookAgain(a, b, spots, guess, reach) {
  const R = 6, SIDE = 2 * R + 1, N = SIDE * SIDE, out = [], patch = new Float32Array(N), W = 2 * reach + SIDE, area = new Float32Array(W * W), score = new Float32Array((2 * reach + 1) ** 2);
  const back = invert(guess); if (!back) return out;
  for (const [, x, y] of spots) {
    const [u, v] = apply(guess, [x, y]); if (u < R + 1 || v < R + 1 || u > b.w - R - 2 || v > b.h - R - 2) continue;
    const cu = Math.round(u), cv = Math.round(v); let mean = 0, power = 0;
    // The patch of `a`, already turned and zoomed the way it should look in `b`.
    for (let j = -R, i = 0; j <= R; j++) for (let k = -R; k <= R; k++, i++) { const [sx, sy] = apply(back, [cu + k, cv + j]); mean += patch[i] = sample(a, sx, sy); }
    mean /= N; for (let i = 0; i < N; i++) { patch[i] -= mean; power += patch[i] * patch[i]; }
    if (power < N * 9) continue;
    for (let j = 0, i = 0; j < W; j++) for (let k = 0; k < W; k++, i++) { const px = cu + k - reach - R, py = cv + j - reach - R; area[i] = b.d[Math.max(0, Math.min(b.h - 1, py)) * b.w + Math.max(0, Math.min(b.w - 1, px))]; }
    const S = 2 * reach + 1; let top = -1, tj = 0, tk = 0;
    for (let j = 0; j < S; j++) for (let k = 0; k < S; k++) {
      let s = 0, ss = 0, c = 0; for (let r = 0, i = 0; r < SIDE; r++) for (let q = 0, p = (j + r) * W + k; q < SIDE; q++, p++, i++) { const g = area[p]; s += g; ss += g * g; c += g * patch[i]; }
      const v2 = ss - s * s / N, z = v2 > N * 4 ? c / Math.sqrt(v2 * power) : 0; score[j * S + k] = z; if (z > top) { top = z; tj = j; tk = k; }
    }
    if (top < .78 || tj < 1 || tk < 1 || tj > S - 2 || tk > S - 2) continue;
    const at = tj * S + tk, l = score[at - 1], r = score[at + 1], t = score[at - S], d = score[at + S], fx = (l - r) / (2 * (l + r - 2 * top) || 1), fy = (t - d) / (2 * (t + d - 2 * top) || 1);
    out.push({ p: apply(back, [cu, cv]), q: [cu + tk - reach + Math.max(-.5, Math.min(.5, fx)), cv + tj - reach + Math.max(-.5, Math.min(.5, fy))], score: top });
  }
  return out;
}

// Fits by weighing down whatever disagrees, over and over (Tukey's biweight).
function settle(fit, pairs, start, reach) {
  let m = start;
  for (const c of [3, 2.2, 1.6, 1.2, 1, 1, 1]) { const far = reach * c, next = fit(pairs, k => { const e = miss(m, k) / far; return e < 1 ? (1 - e * e) ** 2 : 0; }); if (!next) return m; m = next; }
  return m;
}

const agree = (m, pairs, reach) => pairs.filter(k => miss(m, k) < reach);

// How much of the picture the points cover, on an 8 x 8 board: a hundred points on one button prove little about the rest.
function spread(points, w, h) { return new Set(points.map(({ q }) => (q[1] / h * 8 | 0) * 8 + (q[0] / w * 8 | 0))).size; }

// Step 5 and 6: from a rough matrix to an exact one, with the evidence for it.
function sharpen(before, after, rough, size) {
  const A = blur(before), B = blur(after), spots = corners(A, 8, 10, 900);
  let matrix = rough, hits = [];
  for (const reach of [9, 5]) { hits = lookAgain(A, B, spots, matrix, reach); if (hits.length < 12) return null; matrix = settle(fitSimilarity, hits, matrix, size * .006); }
  const tight = size * .0028; let kept = agree(matrix, hits, tight), perspective = false;
  // Perspective only if it wins clearly and stays gentle: a hand moved a little, not a different room.
  const tilted = hits.length >= 24 && settle(fitPerspective, agree(matrix, hits, size * .02), matrix, size * .006);
  if (tilted) {
    const more = agree(tilted, hits, tight), corner = [[0, 0], [before.w, 0], [before.w, before.h], [0, before.h]], gentle = corner.every(p => { const s = apply(matrix, p), t = apply(tilted, p); return tilted[6] * p[0] + tilted[7] * p[1] + tilted[8] > .55 && Math.hypot(s[0] - t[0], s[1] - t[1]) < size * .14; });
    if (gentle && more.length > kept.length * 1.12 + 6 && spread(more, after.w, after.h) >= 9) { matrix = tilted; kept = more; perspective = true; }
  }
  return { matrix, perspective, share: kept.length / hits.length, cover: spread(kept, after.w, after.h), points: kept.map(({ p, q }) => [p[0], p[1], q[0], q[1]]) };
}

const distance2 = (m, n, w, h) => Math.max(...[[.2, .2], [.8, .2], [.8, .8], [.2, .8]].map(([x, y]) => { const s = apply(m, [x * w, y * h]), t = apply(n, [x * w, y * h]); return Math.hypot(s[0] - t[0], s[1] - t[1]); }));

export function align(before, after) {
  const size = Math.max(after.w, after.h), a = features(before, 1100), b = features(after, 1100), pairs = a.length < 8 || b.length < 8 ? [] : pairUp(a, b), rough = roughly(pairs, size, random(7)), exact = rough && rough.votes >= 9 ? sharpen(before, after, rough.matrix, size) : null;
  // Plenty of points, most of them in agreement, all over the picture: nothing else needs to be asked.
  if (exact && exact.points.length >= 60 && exact.share >= .35 && exact.cover >= 12) return { ok: true, by: 'points', ...exact };

  // Otherwise the outlines get a say. A handful of points can all sit on one flower pot while the floor behind it is wrong.
  const outline = alignOutlines(before, after), none = { by: 'outline', clear: outline.clear, points: [], share: 0, cover: 0, perspective: false }; let best = { matrix: outline.matrix, score: outline.score, by: 'outline' };
  if (exact && exact.points.length >= 16 && exact.share >= .3 && exact.cover >= 5) { const score = outlineScore(before, after, exact.matrix); if (score > best.score) best = { matrix: exact.matrix, score, by: 'points' }; }
  if (best.score >= .10 && outline.clear >= 6) {
    const tilted = addPerspective(before, after, best.matrix); if (tilted.score > best.score * 1.15 && tilted.moved < .16) best = { ...best, matrix: tilted.matrix, score: tilted.score, perspective: true };
  }
  const found = { ...none, ...best };
  // Pictures that have nothing to do with each other stay well below this; see "says no instead of guessing" in tests/studio/align.test.mjs.
  if (best.score < .17 || outline.clear < 6) return { ...found, ok: false, why: a.length < 40 || b.length < 40 ? 'plain' : 'different' };
  // Use whatever surface did stay the same to sharpen the answer, unless that would pull the outlines apart again.
  const fine = sharpen(before, after, best.matrix, size);
  if (fine && fine.points.length >= 24 && fine.share >= .3 && distance2(fine.matrix, best.matrix, before.w, before.h) < size * (fine.points.length >= 80 && fine.share >= .45 ? .05 : .012) && outlineScore(before, after, fine.matrix) > best.score * .97) return { ...found, ...fine, ok: true };
  return { ...found, ok: true };
}
