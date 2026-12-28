// Lining up photos, checked against answers that are known because the second picture was made from the first.
//   node --test "tests/studio/*.test.mjs"
import assert from 'node:assert/strict';
import test from 'node:test';
import { align } from '../../studio/src/align.js';
import { apply, describe, invert, multiply, similarity, translation } from '../../studio/src/matrix.js';
import { addPerspective, alignOutlines, outlineScore } from '../../studio/src/outline.js';

const W = 480, H = 400;
const dice = seed => () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };

// A made-up scene: a few hundred soft-edged shapes. As a function of position, so that it can be photographed from anywhere.
function scene(seed, count = 260) {
  const r = dice(seed), shapes = Array.from({ length: count }, () => ({ x: (r() * 1.4 - .2) * W, y: (r() * 1.4 - .2) * H, a: 8 + r() ** 2 * 60, b: 8 + r() ** 2 * 45, t: r() * Math.PI, v: 25 + r() * 205, square: r() < .5 }));
  return (x, y) => { let v = 120 + 30 * Math.sin(x / 90) + 25 * Math.cos(y / 70); for (const s of shapes) { const dx = x - s.x, dy = y - s.y; if (Math.abs(dx) > 80 || Math.abs(dy) > 80) continue; const u = (dx * Math.cos(s.t) + dy * Math.sin(s.t)) / s.a, w = (dy * Math.cos(s.t) - dx * Math.sin(s.t)) / s.b, d = s.square ? Math.max(Math.abs(u), Math.abs(w)) : Math.hypot(u, w), k = Math.max(0, Math.min(1, (1 - d) * 8)); v += (s.v - v) * k; } return v; };
}
function photo(look, move = null, change = null, noise = 2, seed = 5) {
  const d = new Float32Array(W * H), back = move ? invert(move) : null, r = dice(seed);
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const [u, v] = back ? apply(back, [x, y]) : [x, y]; let g = look(u, v); if (change) g = change(g, u, v); d[y * W + x] = Math.max(0, Math.min(255, g + (r() - .5) * noise * 2)); }
  return { w: W, h: H, d };
}
const about = (scale, degrees, x, y) => multiply(translation(W / 2 + x, H / 2 + y), multiply(similarity(scale, degrees * Math.PI / 180, 0, 0), translation(-W / 2, -H / 2)));
function error(found, truth) { let s = 0, n = 0; for (let y = 40; y < H; y += 40) for (let x = 40; x < W; x += 40) { const q = apply(truth, [x, y]); if (q[0] < 0 || q[1] < 0 || q[0] > W || q[1] > H) continue; const p = apply(found, [x, y]); s += Math.hypot(p[0] - q[0], p[1] - q[1]); n++; } return s / n; }
const inside = (u, v, rx = .30, ry = .32) => ((u / W - .5) / rx) ** 2 + ((v / H - .5) / ry) ** 2 < 1;

test('finds turn, zoom and shift to a fraction of a pixel, whatever the light', () => {
  for (const [i, [scale, turn, x, y]] of [[1.08, 3.2, 12, -9], [.88, -7, -25, 14], [1.18, 10, 5, 22]].entries()) {
    const look = scene(11 + i), truth = about(scale, turn, x, y), dim = g => 255 * (g / 255) ** 1.3 * .8 + 6, r = align(photo(look), photo(look, truth, dim, 3, 9));
    assert.ok(r.ok, `case ${i}: ${r.why}`); assert.ok(error(r.matrix, truth) < .5, `case ${i}: off by ${error(r.matrix, truth).toFixed(2)} px`);
  }
});

test('still finds it when the thing in the middle looks completely different', () => {
  const look = scene(31), other = scene(77), truth = about(1.06, -4, 10, 8), r = align(photo(look), photo(look, truth, (g, u, v) => inside(u, v) ? other(u, v) : g, 3, 3));
  assert.ok(r.ok, r.why); assert.ok(error(r.matrix, truth) < 1, `off by ${error(r.matrix, truth).toFixed(2)} px`);
});

test('uses perspective when the camera was tilted, and only then', () => {
  const look = scene(41), tilt = multiply(translation(W / 2, H / 2), multiply([1, 0, 0, 0, 1, 0, .00022, -.00016, 1], translation(-W / 2, -H / 2))), r = align(photo(look), photo(look, multiply(about(1.03, 2, 4, 3), tilt)));
  assert.ok(r.ok); assert.equal(r.perspective, true); assert.ok(error(r.matrix, multiply(about(1.03, 2, 4, 3), tilt)) < .6);
  const flat = align(photo(look), photo(look, about(1.03, 2, 4, 3))); assert.ok(flat.ok); assert.ok(error(flat.matrix, about(1.03, 2, 4, 3)) < .5);
});

test('outlines alone are enough when dark turned light and every texture changed', () => {
  // Same silhouettes, inverted brightness, new surface: hardly a patch looks the same any more.
  const look = scene(51, 60), grain = scene(52, 900), truth = about(1.07, 3, 12, 6), r = alignOutlines(photo(look), photo(look, truth, (g, u, v) => 235 - g * .75 + (grain(u * 1.7, v * 1.7) - 120) * .10, 3));
  assert.ok(r.score > .17, 'score ' + r.score); assert.ok(error(r.matrix, truth) < 6, `off by ${error(r.matrix, truth).toFixed(1)} px`);
});

test('outlines find perspective too, and tell a wrong answer from a right one', () => {
  const look = scene(55, 60), grain = scene(56, 900), tilt = multiply(translation(W / 2, H / 2), multiply([1, 0, 0, 0, 1, 0, .00030, -.00034, 1], translation(-W / 2, -H / 2))), truth = multiply(about(1.05, 3, 10, 5), tilt), a = photo(look), b = photo(look, truth, (g, u, v) => 235 - g * .75 + (grain(u * 1.7, v * 1.7) - 120) * .10, 3), flat = alignOutlines(a, b), r = addPerspective(a, b, flat.matrix);
  assert.ok(error(r.matrix, truth) < 1.5, `off by ${error(r.matrix, truth).toFixed(1)} px, was ${error(flat.matrix, truth).toFixed(1)}`); assert.ok(outlineScore(a, b, truth) > outlineScore(a, b, about(1.05, 3, 26, 5)) * 2, 'a shift of 16 pixels shows in the score');
  const whole = align(a, b); assert.ok(whole.ok && whole.perspective && error(whole.matrix, truth) < 1.5, 'the whole way: ' + error(whole.matrix, truth).toFixed(1));
});

test('says no instead of guessing', () => {
  for (const [a, b] of [[61, 62], [63, 64], [65, 66], [67, 68]]) assert.equal(align(photo(scene(a)), photo(scene(b))).ok, false, `scenes ${a} and ${b} have nothing in common`);
  const blank = { w: W, h: H, d: new Float32Array(W * H).fill(128) }, r = align(blank, blank); assert.equal(r.ok, false); assert.equal(r.why, 'plain');
  assert.equal(align({ w: 12, h: 12, d: new Float32Array(144) }, photo(scene(70))).ok, false);
});

test('gives the same answer every time', () => {
  const look = scene(81), a = photo(look), b = photo(look, about(1.05, 4, 8, 8)); assert.deepEqual(align(a, b).matrix, align(a, b).matrix);
});

test('describe() puts a matrix into words a person understands', () => {
  const d = describe(about(1.08, 3.2, 12, -9), W, H); assert.ok(Math.abs(d.angle * 180 / Math.PI - 3.2) < 1e-6); assert.ok(Math.abs(d.scale - 1.08) < 1e-6); assert.ok(Math.abs(d.x - 12) < 1e-6 && Math.abs(d.y + 9) < 1e-6);
});
