// The crop: as large as both photos allow, never showing an empty corner.
import assert from 'node:assert/strict';
import test from 'node:test';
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

test('no overlap means no crop', () => { assert.equal(largestRect(overlap(W, H, [[W + 10, 0], [2 * W, 0], [2 * W, H], [W + 10, H]]), 1, [0, 0]), null); });
