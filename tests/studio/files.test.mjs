// The files that come out: GIF, MP4, web slider. Read back by code that shares nothing with the code that wrote them.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { SLIDER_CODE, sliderPage } from '../../studio/src/embed.js';
import { GifWriter, makePalette } from '../../studio/src/gif.js';
import { writeMp4 } from '../../studio/src/mp4.js';
import { toI420 } from '../../studio/src/video.js';

// A plain GIF reader: blocks, LZW, transparency, delays.
function readGif(b) {
  let p = 0; const u8 = () => b[p++], u16 = () => u8() | u8() << 8, text = n => String.fromCharCode(...b.subarray(p, p += n)); assert.equal(text(6), 'GIF89a');
  const w = u16(), h = u16(), flags = u8(); p += 2; const colours = 2 << (flags & 7), table = b.subarray(p, p += colours * 3), screen = new Uint8Array(w * h * 3), frames = []; let delay = 0, clear = -1, loops = null;
  for (;;) {
    const kind = u8(); if (kind === 0x3B) break;
    if (kind === 0x21) { const label = u8(); if (label === 0xF9) { u8(); const f = u8(); delay = u16(); const t = u8(); clear = f & 1 ? t : -1; u8(); } else { let n, name = ''; while ((n = u8())) { const s = text(n); if (name === 'NETSCAPE2.0') loops = s.charCodeAt(1) | s.charCodeAt(2) << 8; name = name || s; } } continue; }
    assert.equal(kind, 0x2C); const x0 = u16(), y0 = u16(), fw = u16(), fh = u16(); assert.equal(u8(), 0); const min = u8(), data = []; let n; while ((n = u8())) for (let i = 0; i < n; i++) data.push(u8());
    const out = [], CLEAR = 1 << min, END = CLEAR + 1; let dict = [], size = min + 1, bit = 0, last = null; const reset = () => { dict = []; for (let i = 0; i < CLEAR; i++) dict[i] = [i]; dict[CLEAR] = dict[END] = null; size = min + 1; last = null; }; reset();
    for (;;) { let code = 0; for (let i = 0; i < size; i++, bit++) code |= (data[bit >> 3] >> (bit & 7) & 1) << i; if (code === CLEAR) { reset(); continue; } if (code === END) break; let s; if (dict[code]) s = dict[code]; else { assert.ok(last && code === dict.length, 'valid code'); s = [...last, last[0]]; } for (const v of s) out.push(v); if (last && dict.length < 4096) { dict.push([...last, s[0]]); if (dict.length === 1 << size && size < 12) size++; } last = s; }
    assert.equal(out.length, fw * fh, 'every pixel is there'); for (let i = 0; i < out.length; i++) if (out[i] !== clear) { const q = ((y0 + (i / fw | 0)) * w + x0 + i % fw) * 3; screen.set(table.subarray(out[i] * 3, out[i] * 3 + 3), q); } frames.push({ delay, box: [x0, y0, fw, fh], rgb: screen.slice() });
  }
  assert.equal(p, b.length, 'nothing after the end'); return { w, h, frames, loops };
}

test('GIF: every frame comes back as it went in, and the length is right', () => {
  const w = 97, h = 61, N = 23, frames = Array.from({ length: N }, (_, f) => { const d = new Uint8ClampedArray(w * h * 4); for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i += 4) { const in_ = (x - 10 - f * 3) ** 2 + (y - 30) ** 2 < 200; d[i] = in_ ? 230 : x * 2; d[i + 1] = in_ ? 40 : y * 3; d[i + 2] = in_ ? 60 : 140; d[i + 3] = 255; } return d; });
  const g = new GifWriter(w, h, makePalette([frames[0], frames[11], frames[22]]), { dither: 0 }); for (const f of frames) g.add(f, 1000 / 15); const r = readGif(g.finish());
  assert.deepEqual([r.w, r.h, r.frames.length, r.loops], [w, h, N, 0]); assert.ok(Math.abs(r.frames.reduce((s, f) => s + f.delay, 0) * 10 - N * 1000 / 15) <= 10, 'rounding of delays does not add up');
  r.frames.forEach((f, k) => { let e = 0; for (let i = 0, j = 0; j < f.rgb.length; i += 4, j += 3) e += Math.abs(f.rgb[j] - frames[k][i]) + Math.abs(f.rgb[j + 1] - frames[k][i + 1]) + Math.abs(f.rgb[j + 2] - frames[k][i + 2]); assert.ok(e / f.rgb.length < 5, `frame ${k}: mean error ${(e / f.rgb.length).toFixed(1)}`); });
  assert.ok(r.frames.slice(1).every(f => f.box[2] < 60), 'later frames only hold what moved');
});

test('GIF: noisy pictures (long dictionaries, many resets) and a frame where nothing moves', () => {
  let s = 1; const rnd = () => (s = s * 48271 % 2147483647) / 2147483647, w = 160, h = 120, d = new Uint8ClampedArray(w * h * 4).map((_, i) => i % 4 === 3 ? 255 : rnd() * 256), g = new GifWriter(w, h, makePalette([d]), { dither: 0 }); g.add(d, 100); g.add(d, 250); const r = readGif(g.finish());
  assert.deepEqual(r.frames[0].rgb, r.frames[1].rgb); assert.deepEqual(r.frames[1].box, [0, 0, 1, 1]); assert.deepEqual(r.frames.map(f => f.delay), [10, 25]);
});

function boxes(b, from = 0, to = b.length) { const v = new DataView(b.buffer, b.byteOffset), out = []; for (let p = from; p < to;) { const n = v.getUint32(p), type = String.fromCharCode(...b.subarray(p + 4, p + 8)); assert.ok(n >= 8 && p + n <= to, type + ' fits'); out.push({ type, from: p + 8, to: p + n }); p += n; } return out; }
const inside = (b, path) => path.split('/').reduce((at, type) => { const hit = boxes(b, at.from, at.to).find(x => x.type === type); assert.ok(hit, 'has ' + type); return hit; }, { from: 0, to: b.length });

test('MP4: the index points at the pictures, and pictures shown out of order get their right time', () => {
  const chunks = [[7, 0, true], [300, 100000, false], [20, 33333, false], [21, 66667, false], [9, 133333, false]].map(([n, time, key], i) => ({ data: new Uint8Array(n).fill(i + 1), time, key })), b = writeMp4({ width: 1080, height: 1350, fps: 30, codec: 'avc1.640028', description: Uint8Array.of(1, 100, 0, 40, 255, 225), colour: { primaries: 'bt709', transfer: 'bt709', matrix: 'bt709', fullRange: false }, chunks });
  assert.deepEqual(boxes(b).map(x => x.type), ['ftyp', 'moov', 'mdat'], 'index before pictures'); const v = new DataView(b.buffer), stbl = inside(b, 'moov/trak/mdia/minf/stbl'), get = type => boxes(b, stbl.from, stbl.to).find(x => x.type === type).from + 4, at = v.getUint32(get('stco') + 4);
  assert.equal(at, inside(b, 'mdat').from); let p = at; chunks.forEach((c, i) => { assert.equal(v.getUint32(get('stsz') + 8 + i * 4), c.data.length); assert.deepEqual(b.slice(p, p + c.data.length), c.data); p += c.data.length; }); assert.equal(p, b.length);
  const runs = o => Array.from({ length: v.getUint32(o) }, (_, i) => [v.getUint32(o + 4 + i * 8), v.getUint32(o + 8 + i * 8)]), step = runs(get('stts')), late = runs(get('ctts')).flatMap(([n, d]) => Array(n).fill(d)), edit = v.getUint32(inside(b, 'moov/trak/edts/elst').from + 12);
  assert.deepEqual(step, [[5, 3000]]); assert.deepEqual(late.map((d, i) => Math.round((i * 3000 + d - edit) / 3000 * 1e5) / 1e5), [0, 3, 1, 2, 4], 'shown in this order'); assert.deepEqual([v.getUint32(get('stss')), v.getUint32(get('stss') + 4)], [1, 1]);
  assert.throws(() => writeMp4({ width: 2, height: 2, fps: 30, codec: 'hvc1', chunks }));
});

test('video colours: black, white and the primaries land where BT.709 wants them', () => {
  for (const [rgb, yuv] of [[[0, 0, 0], [16, 128, 128]], [[255, 255, 255], [235, 128, 128]], [[255, 0, 0], [63, 102, 240]], [[0, 255, 0], [173, 42, 26]], [[0, 0, 255], [32, 240, 118]], [[128, 128, 128], [126, 128, 128]]]) { const d = Uint8Array.from({ length: 64 }, (_, i) => i % 4 === 3 ? 255 : rgb[i % 4]), o = toI420(d, 4, 4); assert.ok(Math.abs(o[5] - yuv[0]) <= 1 && Math.abs(o[17] - yuv[1]) <= 1 && Math.abs(o[21] - yuv[2]) <= 1, `${rgb}: ${o[5]},${o[17]},${o[21]}`); }
});

test('web slider: words cannot break out, photos must be photos, nothing is loaded from elsewhere', () => {
  const photo = 'data:image/jpeg;base64,AAAA', evil = '"><script>alert(1)</script>&', codeHash = 'sha256-' + createHash('sha256').update(SLIDER_CODE).digest('base64'), page = sliderPage({ before: photo, after: photo, w: 800, h: 1000, words: { before: evil, after: "it's" }, title: evil, lang: 'en', codeHash });
  assert.equal((page.match(/<script/g) || []).length, 1); assert.ok(!page.includes('<script>alert')); assert.ok(page.includes(codeHash)); assert.equal(page.match(/<script>([\s\S]*?)<\/script>/)[1], SLIDER_CODE); assert.ok(!/(src|href)="(?!data:|THIS-FILE)/.test(page));
  assert.throws(() => sliderPage({ before: 'https://example.com/a.jpg', after: photo, w: 1, h: 1, words: {}, title: '', lang: 'en', codeHash })); assert.throws(() => sliderPage({ before: photo + '" onload="x', after: photo, w: 1, h: 1, words: {}, title: '', lang: 'en', codeHash }));
});

test('the built page: one policy, no network, only its own code', () => {
  const page = readFileSync(new URL('../../studio.html', import.meta.url), 'utf8'), policy = page.match(/Content-Security-Policy" content="([^"]*)"/)[1], hash = s => 'sha256-' + createHash('sha256').update(s, 'utf8').digest('base64'), script = page.match(/<script>([\s\S]*?)<\/script>/)[1], style = page.match(/<style>([\s\S]*?)<\/style>/)[1];
  assert.ok(policy.includes("default-src 'none'") && policy.includes("connect-src 'none'")); assert.ok(policy.includes(`script-src '${hash(script)}';`)); assert.ok(policy.includes(`style-src '${hash(style)}';`)); assert.ok(!/unsafe/.test(policy));
  assert.ok(!/<(?:script|link|img|iframe)[^>]+(?:src|href)="https?:/i.test(page)); assert.ok(script.includes(hash(SLIDER_CODE)), 'the slider it exports is pinned too'); assert.ok(!/\bfetch\(|XMLHttpRequest|sendBeacon|WebSocket|EventSource/.test(script));
});
