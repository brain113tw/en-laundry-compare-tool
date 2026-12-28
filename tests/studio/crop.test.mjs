// The crop: as large as both photos allow, never showing an empty corner.
import assert from 'node:assert/strict';
import test from 'node:test';
import { aim, extent, frameFor } from '../../studio/src/compose.js';
import { apply, invert, largestRect, multiply, overlap, similarity, slide, translation } from '../../studio/src/matrix.js';

const dice = seed => () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
const W = 1200, H = 900, corners = r => [[r.x, r.y], [r.x + r.w, r.y], [r.x + r.w, r.y + r.h], [r.x, r.y + r.h]];
const place = r => { const s = .8 + r() * .5, a = (r() - .5) * .5; return multiply(translation(W / 2 + (r() - .5) * 200, H / 2 + (r() - .5) * 200), multiply(similarity(s, a, 0, 0), translation(-W / 2, -H / 2))); };

test('both photos cover the whole crop, and nothing larger would fit', () => {
  const r = dice(4);
  for (let round = 0; round < 40; round++) {
    const m = place(r), back = invert(m), poly = overlap(W, H, [[0, 0], [W, 0], [W, H], [0, H]].map(p => apply(m, p))), aspect = [9 / 16, 4 / 5, 1, 16 / 9][round % 4], c = largestRect(poly, aspect, [W / 2, H / 2]);
    assert.ok(c, 'found one'); assert.ok(Math.abs(c.w / c.h - aspect) < 1e-6);
    for (const p of corners(c)) { assert.ok(p[0] > -.01 && p[0] < W + .01 && p[1] > -.01 && p[1] < H + .01, 'inside the After photo'); const q = apply(back, p); assert.ok(q[0] > -.01 && q[0] < W + .01 && q[1] > -.01 && q[1] < H + .01, 'inside the Before photo'); }
    // Throwing 400 random, slightly larger rectangles at it never finds one that fits.
    const h = c.h * 1.02, w = h * aspect; for (let i = 0; i < 400; i++) { const o = { x: r() * W - w / 2, y: r() * H - h / 2, w, h }, ok = corners(o).every(p => { const q = apply(back, p); return p[0] >= 0 && p[0] <= W && p[1] >= 0 && p[1] <= H && q[0] >= 0 && q[0] <= W && q[1] >= 0 && q[1] <= H; }); assert.ok(!ok, 'a larger one fits'); }
  }
});

test('dragging the crop stops at the edge and slides along it', () => {
  const c = largestRect([[0, 0], [W, 0], [W, H], [0, H]], 1, [W / 2, H / 2]), h = c.h / 2, [x, y] = slide(c.rows, [W / 2, H / 2], [W * 3, H / 2 + 100], h); assert.ok(Math.abs(x - (W - h / 2)) < 1e-3); assert.ok(Math.abs(y - (H / 2 + 100)) < 1);
});

const map = (cols, rows, f) => ({ cols, rows, d: Float32Array.from({ length: cols * rows }, (_, i) => f((i % cols + .5) / cols, (Math.floor(i / cols) + .5) / rows)) });

test('finds the box around what changed and ignores a change of light everywhere', () => {
  const e = extent(map(24, 24, (x, y) => x > .5 && x < .9 && y > .25 && y < .75 ? 1 : .12 + .03 * Math.sin(x * 40 + y * 31)));
  for (const [got, want] of [[e.left, .5], [e.right, .9], [e.top, .25], [e.bottom, .75]]) assert.ok(Math.abs(got - want) < .05, JSON.stringify(e));
  assert.deepEqual(extent(map(24, 24, () => .4)), { left: 0, right: 1, top: 0, bottom: 1 });
});

test('the crop goes where something changed, keeps its upper end in view, and what a person asked for wins', () => {
  const photo = { w: 4000, h: 3000 }, tall = { w: 3000, h: 4000 }, one = [1, 0, 0, 0, 1, 0, 0, 0, 1], at = (p, more) => frameFor({ before: p, after: p, matrix: one, ...more }), sofa = { left: 2400, right: 3600, top: 1200, bottom: 2400 };
  assert.ok(Math.abs(at(photo, { aspect: .8, subject: sofa }).x + 1200 - 2800) < 1, 'a sofa on the right pulls the crop as far right as the photo goes'); assert.ok(Math.abs(at(photo, { aspect: .8 }).x + 1200 - 2000) < 1, 'nothing known: the middle');
  const c = at(tall, { aspect: 16 / 9, subject: { left: 500, right: 2500, top: 400, bottom: 3700 } }); assert.ok(c.y > 250 && c.y < 400, 'the head stays in the picture: ' + c.y); const mid = at(tall, { aspect: 16 / 9, subject: { left: 500, right: 2500, top: 1500, bottom: 2500 } }); assert.ok(Math.abs(mid.y + mid.h / 2 - 2000) < 1);
  const asked = at(tall, { aspect: 16 / 9, view: { zoom: 1, x: 0, y: .2 }, subject: { left: 0, right: 100, top: 0, bottom: 100 } }); assert.ok(Math.abs(asked.y + asked.h / 2 - 2800) < 1); assert.deepEqual(aim({ left: 0, right: 10, top: 0, bottom: 10 }, 20), [5, 5]);
});

test('a turned photo does not nail the crop to one place', () => {
  const p = { w: 960, h: 1280 }, turn = multiply(translation(480, 640), multiply(similarity(1.04, .044, 0, 0), translation(-480, -640))), at = view => frameFor({ before: p, after: p, matrix: turn, aspect: 16 / 9, view }), middle = at({ zoom: 1, x: null, y: null }), up = at({ zoom: 1, x: 0, y: -.12 });
  assert.ok(Math.abs(middle.y + middle.h / 2 - 640) < 6, 'the middle is reached'); assert.ok(Math.abs(up.y + up.h / 2 - 640 + .12 * 1280) < 6, 'and so is a wish further up'); assert.ok(up.w > 960 * .93, 'for little size: ' + up.w);
  for (const c of [middle, up]) for (const q of corners(c)) { const o = apply(invert(turn), q); assert.ok(o[0] > -.5 && o[0] < 960.5 && o[1] > -.5 && o[1] < 1280.5 && q[0] > -.5 && q[0] < 960.5, 'no empty corner'); }
  // Straight photos: dragging against the edge must not shrink anything.
  const flat = view => frameFor({ before: p, after: p, matrix: [1, 0, 0, 0, 1, 0, 0, 0, 1], aspect: 16 / 9, view }); assert.ok(Math.abs(flat({ zoom: 1, x: .1, y: .05 }).w - 960) < .01);
});

test('no overlap means no crop', () => { assert.equal(largestRect(overlap(W, H, [[W + 10, 0], [2 * W, 0], [2 * W, H], [W + 10, H]]), 1, [0, 0]), null); });
