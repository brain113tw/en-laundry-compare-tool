// Second way to line up two photos, for when too little of the surface looks the same: compare outlines.
//
// Dirt changes colour, brightness and texture. It does not change where the edges run. So each picture is reduced to
// "how strong is the edge here, and which way does it run", and one is turned, zoomed and shifted until the edges fall
// on each other. Directions are doubled (45 and 225 degrees count as the same), which makes a dark bear on a light wall
// and a light bear on a dark wall look alike. A last step also allows perspective, for floors and walls seen from another angle.

import { apply, invert, multiply, scaling, similarity, translation } from './matrix.js';

const N = 128;                                         // the search runs on tiny pictures, padded to this power of two

// In-place FFT of N x N complex numbers. dir = 1 forward, -1 back (without dividing by N x N).
const roots = [1, -1].map(dir => Array.from({ length: N / 2 }, (_, i) => [Math.cos(2 * Math.PI * i / N), -dir * Math.sin(2 * Math.PI * i / N)]));
const swapped = Uint8Array.from({ length: N }, (_, i) => { let r = 0; for (let b = 1; b < N; b <<= 1) { r = r << 1 | i & 1; i >>= 1; } return r; });
function fft(re, im, dir) {
  const w = roots[dir === 1 ? 0 : 1], line = (start, step) => {
    for (let i = 0; i < N; i++) { const j = swapped[i]; if (j > i) { const a = start + i * step, b = start + j * step; let t = re[a]; re[a] = re[b]; re[b] = t; t = im[a]; im[a] = im[b]; im[b] = t; } }
    for (let size = 2; size <= N; size <<= 1) for (let i = 0; i < N; i += size) for (let k = 0, half = size / 2, hop = N / size; k < half; k++) {
      const a = start + (i + k) * step, b = a + half * step, [c, s] = w[k * hop], x = re[b] * c - im[b] * s, y = re[b] * s + im[b] * c;
      re[b] = re[a] - x; im[b] = im[a] - y; re[a] += x; im[a] += y;
    }
  };
  for (let y = 0; y < N; y++) line(y * N, 1);
  for (let x = 0; x < N; x++) line(x, N);
}

function smaller(img, side) {                          // area average, so that fine texture disappears and outlines stay
  const k = Math.max(img.w, img.h) / side, w = Math.max(8, Math.round(img.w / k)), h = Math.max(8, Math.round(img.h / k)), d = new Float32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const x0 = Math.floor(x * img.w / w), x1 = Math.max(x0 + 1, Math.floor((x + 1) * img.w / w)), y0 = Math.floor(y * img.h / h), y1 = Math.max(y0 + 1, Math.floor((y + 1) * img.h / h));
    let s = 0; for (let v = y0; v < y1; v++) for (let u = x0; u < x1; u++) s += img.d[v * img.w + u];
    d[y * w + x] = s / ((x1 - x0) * (y1 - y0));
  }
  return { w, h, d, k: img.w / w };
}

// Edge strength and doubled direction as one complex number per pixel. Strength levels off, so one hard edge does not decide everything.
function edges({ w, h, d }) {
  const re = new Float32Array(w * h), im = new Float32Array(w * h), all = [];
  for (let y = 1; y < h - 1; y++) for (let x = 1, p = y * w + 1; x < w - 1; x++, p++) {
    const gx = (d[p + 1] - d[p - 1]) * 2 + d[p - w + 1] - d[p - w - 1] + d[p + w + 1] - d[p + w - 1], gy = (d[p + w] - d[p - w]) * 2 + d[p + w - 1] - d[p - w - 1] + d[p + w + 1] - d[p - w + 1];
    const m = Math.hypot(gx, gy); if (m > 1e-6) { re[p] = (gx * gx - gy * gy) / m; im[p] = 2 * gx * gy / m; all.push(m); }
  }
  const level = all.sort((a, b) => a - b)[Math.floor(all.length * .7)] || 1; let power = 0;
  for (let i = 0; i < re.length; i++) { const m = Math.hypot(re[i], im[i]), k = m > 0 ? 1 / (m + level * 1.5) : 0; re[i] *= k; im[i] *= k; power += re[i] * re[i] + im[i] * im[i]; }
  return { w, h, re, im, power };
}

function moved(img, matrix, w, h) {                    // the picture after the move, on a w x h canvas; outside is the nearest edge value
  const back = invert(matrix), d = new Float32Array(w * h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    let [u, v] = apply(back, [x, y]); u = u < 0 ? 0 : u > img.w - 1.001 ? img.w - 1.001 : u; v = v < 0 ? 0 : v > img.h - 1.001 ? img.h - 1.001 : v;
    const i = u | 0, j = v | 0, a = u - i, b = v - j, p = j * img.w + i; d[y * w + x] = (img.d[p] * (1 - a) + img.d[p + 1] * a) * (1 - b) + (img.d[p + img.w] * (1 - a) + img.d[p + img.w + 1] * a) * b;
  }
  return { w, h, d };
}

const about = (scale, angle, w, h, W, H) => multiply(translation((W - 1) / 2, (H - 1) / 2), multiply(similarity(scale, angle, 0, 0), translation(-(w - 1) / 2, -(h - 1) / 2)));

// Agreement of the edges for one particular move, between -1 and 1. The move may include perspective, so directions are turned tile by tile.
function agreement(small, target, matrix) {
  const m = invert(matrix); if (!m) return -1; const { w, h, re, im } = small, T = 24; let sum = 0, pa = 0, pb = 0;
  for (let ty = 1; ty < target.h - 1; ty += T) for (let tx = 1; tx < target.w - 1; tx += T) {
    const ex = Math.min(target.w - 1, tx + T), ey = Math.min(target.h - 1, ty + T), mid = [(tx + ex) / 2, (ty + ey) / 2], p0 = apply(m, mid), p1 = apply(m, [mid[0] + 1, mid[1]]), p2 = apply(m, [mid[0], mid[1] + 1]), turn = -2 * Math.atan2(p1[1] - p0[1] - (p2[0] - p0[0]), p1[0] - p0[0] + p2[1] - p0[1]), c = Math.cos(turn), s = Math.sin(turn);
    for (let y = ty; y < ey; y++) for (let x = tx, p = y * target.w + tx; x < ex; x++, p++) {
      const d = m[6] * x + m[7] * y + m[8], u = (m[0] * x + m[1] * y + m[2]) / d, v = (m[3] * x + m[4] * y + m[5]) / d; if (!(u >= 1 && v >= 1 && u <= w - 2.001 && v <= h - 2.001)) continue;
      const i = u | 0, j = v | 0, a = u - i, b = v - j, q = j * w + i, k0 = (1 - a) * (1 - b), k1 = a * (1 - b), k2 = (1 - a) * b, k3 = a * b, zr = re[q] * k0 + re[q + 1] * k1 + re[q + w] * k2 + re[q + w + 1] * k3, zi = im[q] * k0 + im[q + 1] * k1 + im[q + w] * k2 + im[q + w + 1] * k3, tr = target.re[p], ti = target.im[p];
      sum += (zr * c - zi * s) * tr + (zr * s + zi * c) * ti; pa += zr * zr + zi * zi; pb += tr * tr + ti * ti;
    }
  }
  // Compared with everything there is, not only with what overlaps: a sliver that happens to agree must not win.
  return sum / Math.sqrt(Math.max(pa, small.power * .5) * Math.max(pb, target.power * .5) || 1);
}

// The matrix that carries the corners of a w x h picture to four given points.
function fromCorners(w, h, [[x0, y0], [x1, y1], [x2, y2], [x3, y3]]) {
  const ax = x1 - x2, ay = y1 - y2, bx = x3 - x2, by = y3 - y2, sx = x0 - x1 + x2 - x3, sy = y0 - y1 + y2 - y3, det = ax * by - bx * ay, g = (sx * by - bx * sy) / det, k = (ax * sy - sx * ay) / det;
  return [(x1 - x0 + g * x1) / w, (x3 - x0 + k * x3) / h, x0, (y1 - y0 + g * y1) / w, (y3 - y0 + k * y3) / h, y0, g / w, k / h, 1];
}

// Nudges one number after the other, up or down, in ever smaller steps, for as long as `rate` says it gets better.
function climb(state, step, rate, rounds, tries) {
  let score = rate(state);
  for (let round = 0; round < rounds; round++) {
    for (let improved = true, guard = 0; improved && guard < tries; guard++) { improved = false; for (let i = 0; i < state.length; i++) for (const dir of [1, -1]) { const next = state.slice(); next[i] += dir * step[i]; const r = rate(next); if (r > score + 1e-5) { score = r; state = next; improved = true; break; } } }
    step = step.map(v => v / 2);
  }
  return { state, score };
}

const atSize = (before, after, side) => { const p = smaller(before, side), q = smaller(after, side); return { p, q, ep: edges(p), eq: edges(q), up: scaling(after.w / q.w, after.h / q.h), down: scaling(p.w / before.w, p.h / before.h) }; };

// How well a finished answer lets the outlines fall on each other. This is what two different answers are compared by.
export function outlineScore(before, after, matrix) { const { ep, eq, up, down } = atSize(before, after, 300); return agreement(ep, eq, multiply(invert(up), multiply(matrix, invert(down)))); }

export function alignOutlines(before, after) {
  const SIDE = 92, a = smaller(before, SIDE), b = smaller(after, SIDE), eb = edges(b), W = N * N;
  const Br = new Float32Array(W), Bi = new Float32Array(W);
  for (let y = 0; y < b.h; y++) for (let x = 0; x < b.w; x++) { Br[y * N + x] = eb.re[y * b.w + x]; Bi[y * N + x] = eb.im[y * b.w + x]; }
  fft(Br, Bi, 1);
  const found = [];
  for (let si = -4; si <= 4; si++) for (let ai = -5; ai <= 5; ai++) {
    const scale = 1.07 ** si, angle = ai * 3 * Math.PI / 180, start = about(scale, angle, a.w, a.h, b.w, b.h), ea = edges(moved(a, start, b.w, b.h));
    const re = new Float32Array(W), im = new Float32Array(W);
    for (let y = 0; y < b.h; y++) for (let x = 0; x < b.w; x++) { re[y * N + x] = ea.re[y * b.w + x]; im[y * N + x] = ea.im[y * b.w + x]; }
    fft(re, im, 1);
    for (let i = 0; i < W; i++) { const r = re[i], m = im[i]; re[i] = r * Br[i] + m * Bi[i]; im[i] = r * Bi[i] - m * Br[i]; }
    fft(re, im, -1);
    // The best shift for this turn and zoom, among shifts a hand-held photo can have.
    const reach = Math.min(N - Math.max(b.w, b.h), 30), unit = 1 / (W * Math.sqrt(ea.power * eb.power) || 1); let top = -1, tx = 0, ty = 0, sum = 0, sq = 0, n = 0;
    for (let y = -reach; y <= reach; y++) for (let x = -reach; x <= reach; x++) { const v = re[(y + N) % N * N + (x + N) % N] * unit; sum += v; sq += v * v; n++; if (v > top) { top = v; tx = x; ty = y; } }
    const mean = sum / n; found.push({ score: top, clear: (top - mean) / Math.sqrt(sq / n - mean * mean || 1), scale, angle, x: tx, y: ty });
  }
  found.sort((p, q) => q.score - p.score);
  const best = found[0], rival = found.find(f => Math.abs(f.angle - best.angle) > .12 || Math.abs(Math.log(f.scale / best.scale)) > .16 || Math.hypot(f.x - best.x, f.y - best.y) > 9);
  // Sharpen the answer on larger pictures: nudge turn, zoom and shift in ever smaller steps while the agreement grows.
  let state = [Math.log(best.scale), best.angle, best.x / b.w, best.y / b.h], score = 0, matrix = null;
  for (const side of [150, 300]) {
    const { p, q, ep, eq, up, down } = atSize(before, after, side), move = s => multiply(translation(s[2] * q.w, s[3] * q.h), about(Math.exp(s[0]), s[1], p.w, p.h, q.w, q.h));
    ({ state, score } = climb(state, side === 150 ? [.03, .024, .010, .010] : [.010, .008, .0035, .0035], s => agreement(ep, eq, move(s)), 5, 4)); matrix = multiply(up, multiply(move(state), down));
  }
  return { matrix, score, clear: best.clear, lead: rival ? best.score / rival.score : 9 };
}

// Lets the four corners move on their own from a roughly right start, and starts over from the result for as long as that helps.
export function addPerspective(before, after, start) {
  const matrix = c => fromCorners(before.w, before.h, [0, 2, 4, 6].map(i => [c[i] * after.w, c[i + 1] * after.h])), first = [[0, 0], [before.w, 0], [before.w, before.h], [0, before.h]].map(p => apply(start, p)).flatMap(([x, y]) => [x / after.w, y / after.h]), sizes = [150, 300].map(side => ({ side, ...atSize(before, after, side) })), plain = outlineScore(before, after, start);
  let corners = first, score = plain;
  for (let round = 0; round < 4; round++) {
    let state = corners, reached = 0; for (const { side, ep, eq, up, down } of sizes) { const into = invert(up), out = invert(down); ({ state, score: reached } = climb(state, new Array(8).fill(side === 150 ? .022 : .007), c => agreement(ep, eq, multiply(into, multiply(matrix(c), out))), side === 150 ? 5 : 4, side === 150 ? 8 : 4)); }
    const better = reached > score * 1.03; if (reached > score) { score = reached; corners = state; } if (!better) break;
  }
  return { matrix: matrix(corners), score, plain, moved: Math.max(...corners.map((v, i) => Math.abs(v - first[i]))) };
}
