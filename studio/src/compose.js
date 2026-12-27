// From two photos to two finished pictures of exactly the same size: moved into place, cropped alike, with their words.
//
// A promise this file keeps: photos are moved, turned, resized and cropped. Never brightened, never sharpened, never retouched.
// A before-and-after picture is only worth something if nobody helped the After along.

import { canvas } from './sprites.js';
import { apply, invert, largestRect, multiply, overlap, scaling, slide } from './matrix.js';

export const SHAPES = { story: [9, 16], post: [4, 5], square: [1, 1], wide: [16, 9], photo: null };

// Without a match the best guess is: both photos show the thing in the middle, equally large.
export function centred(before, after) { const k = Math.max(after.w / before.w, after.h / before.h); return [k, 0, (after.w - before.w * k) / 2, 0, k, (after.h - before.h * k) / 2, 0, 0, 1]; }

// Which part of the After photo to show so that both photos fill the frame. `subject` is where something changed; `view` = { zoom, x, y } is what
// the person asked for, and wins.
export function frameFor({ before, after, matrix, aspect, view, subject }) {
  const quad = [[0, 0], [before.w, 0], [before.w, before.h], [0, before.h]].map(p => apply(matrix, p)), poly = overlap(after.w, after.h, quad), middle = [after.w / 2, after.h / 2], rect = largestRect(poly, aspect, middle);
  if (!rect || rect.h < after.h * .12) return null;
  const zoom = Math.max(1, Math.min(8, view?.zoom || 1)), start = [rect.x + rect.w / 2, rect.y + rect.h / 2], goal = h => view && view.x != null ? [middle[0] + view.x * after.w, middle[1] + view.y * after.h] : subject ? aim(subject, h) : middle; let best = null;
  // When a photo had to be turned, the largest crop fits in one single place. So give up a little size where that brings the crop much closer to
  // where it should be. At the straight edge of a photo it never does, and the crop simply stops there.
  for (let k = 1; k > .8; k -= .0025) { const h = rect.h / zoom * k, want = goal(h), [x, y] = slide(rect.rows, start, want, h), cost = Math.hypot(x - want[0], y - want[1]) / h + (1 - k) * 1.5; if (!best || cost < best.cost - 1e-9) best = { x, y, h, cost }; }
  const { x, y, h } = best; return { x: x - h * aspect / 2, y: y - h / 2, w: h * aspect, h };
}

// If all of what changed fits, it goes in the middle. If not, its upper end stays in view: that is where faces, collars and lamp shades are.
export function aim({ left, right, top, bottom }, h) { return [(left + right) / 2, bottom - top <= h ? (top + bottom) / 2 : top + h * .47]; }

// The box around nearly everything that changed, in fractions of the picture. What changed a little everywhere (the light) does not count.
export function extent({ cols, rows, d }) {
  const calm = Float32Array.from(d).sort()[d.length >> 2], across = new Float64Array(cols), down = new Float64Array(rows); let sum = 0; for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) { const v = Math.max(0, d[j * cols + i] - calm) ** 2; across[i] += v; down[j] += v; sum += v; }
  if (!sum) return { left: 0, right: 1, top: 0, bottom: 1 }; const at = (list, part) => { let s = 0; for (let i = 0; i < list.length; i++) { const v = list[i] / sum; if (s + v >= part) return (i + (part - s) / v) / list.length; s += v; } return 1; };
  return { left: at(across, .03), right: at(across, .97), top: at(down, .03), bottom: at(down, .97) };
}

// The same box in pixels of the After photo.
export function subjectOf({ before, after, matrix }) {
  const a = after.w / after.h, crop = frameFor({ before, after, matrix, aspect: a }); if (!crop) return null; const { A, B } = compose({ before, after, matrix, crop, w: Math.round(168 * Math.min(1, a)), h: Math.round(168 / Math.max(1, a)) }), e = extent(differences(A, B));
  return { left: crop.x + e.left * crop.w, right: crop.x + e.right * crop.w, top: crop.y + e.top * crop.h, bottom: crop.y + e.bottom * crop.h };
}

// ---- drawing a photo through a matrix. Turning, zooming and shifting is what a 2D canvas does anyway; perspective needs WebGL.
let gl = null;
function perspective(source, sw, sh, toFrame, w, h) {
  if (!gl) {
    const c = canvas(1, 1), g = c.getContext('webgl', { premultipliedAlpha: false, preserveDrawingBuffer: true, antialias: false }); if (!g) return null;
    const shader = (type, code) => { const s = g.createShader(type); g.shaderSource(s, code); g.compileShader(s); return s; }, prog = g.createProgram();
    g.attachShader(prog, shader(g.VERTEX_SHADER, 'attribute vec2 p; varying vec2 v; void main() { v = p; gl_Position = vec4(p.x * 2.0 - 1.0, 1.0 - p.y * 2.0, 0.0, 1.0); }'));
    g.attachShader(prog, shader(g.FRAGMENT_SHADER, 'precision highp float; varying vec2 v; uniform mat3 m; uniform sampler2D t; void main() { vec3 q = m * vec3(v, 1.0); vec2 u = q.xy / q.z; gl_FragColor = texture2D(t, clamp(u, 0.0, 1.0)); }'));
    g.linkProgram(prog); if (!g.getProgramParameter(prog, g.LINK_STATUS)) return null;
    g.useProgram(prog); g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array([0, 0, 1, 0, 0, 1, 1, 1]), g.STATIC_DRAW);
    const p = g.getAttribLocation(prog, 'p'); g.enableVertexAttribArray(p); g.vertexAttribPointer(p, 2, g.FLOAT, false, 0, 0); g.bindTexture(g.TEXTURE_2D, g.createTexture());
    for (const [k, v] of [[g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE], [g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR]]) g.texParameteri(g.TEXTURE_2D, k, v);
    gl = { c, g, m: g.getUniformLocation(prog, 'm') };
  }
  const { c, g, m } = gl, back = invert(toFrame); if (!back || g.isContextLost()) { gl = null; return null; }
  // Bring the photo close to its final size first; the graphics card only averages four neighbours.
  const k = Math.min(1, 1.25 * Math.max(w, h) / Math.max(sw, sh) * Math.max(1, Math.hypot(toFrame[0], toFrame[3]) * Math.max(sw, sh) / Math.max(w, h))), limit = g.getParameter(g.MAX_TEXTURE_SIZE), f = Math.min(k, limit / Math.max(sw, sh)), small = canvas(sw * f, sh * f), s = small.getContext('2d'); s.imageSmoothingQuality = 'high'; s.drawImage(source, 0, 0, small.width, small.height);
  c.width = Math.round(w); c.height = Math.round(h); g.viewport(0, 0, c.width, c.height); g.pixelStorei(g.UNPACK_FLIP_Y_WEBGL, false); g.texImage2D(g.TEXTURE_2D, 0, g.RGB, g.RGB, g.UNSIGNED_BYTE, small);
  const t = multiply(scaling(1 / sw, 1 / sh), multiply(back, scaling(w, h))); g.uniformMatrix3fv(m, false, new Float32Array([t[0], t[3], t[6], t[1], t[4], t[7], t[2], t[5], t[8]])); g.drawArrays(g.TRIANGLE_STRIP, 0, 4);
  return g.getError() ? null : c;
}

export function place(ctx, photo, toFrame, w, h) {
  const bent = Math.abs(toFrame[6]) > 1e-9 || Math.abs(toFrame[7]) > 1e-9, drawn = bent && perspective(photo.source, photo.w, photo.h, toFrame, w, h);
  if (drawn) { ctx.drawImage(drawn, 0, 0, w, h); return; }
  const [a, b, c, d, e, f] = toFrame; ctx.save(); ctx.imageSmoothingQuality = 'high'; ctx.transform(a, d, b, e, c, f); ctx.drawImage(photo.source, 0, 0, photo.w, photo.h); ctx.restore();
}

// ---- words
const FONT = '"Studio Label", system-ui, -apple-system, "Segoe UI", "PingFang TC", "Hiragino Sans", "Noto Sans TC", "Microsoft JhengHei", "Yu Gothic", sans-serif';
function fitted(g, words, weight, size, room) { let s = size; do { g.font = `${weight} ${s}px ${FONT}`; } while (g.measureText(words).width > room && (s *= .94) > 9); return s; }

// Where words may go. In a 9:16 story the app itself covers the top and the bottom, so keep clear of both.
export function safeArea(w, h, tall = h / w > 1.6) { return { left: w * .055, right: w * .945, top: h * (tall ? .14 : .05), bottom: h * (tall ? .79 : .95) }; }

function tag(g, words, dark, w, h, { unit = Math.min(w, h), tall } = {}) {
  if (!words) return; const area = safeArea(w, h, tall), size = fitted(g, words, 700, unit * .050, (area.right - area.left) * .8), pad = size * .62, tw = g.measureText(words).width, bw = tw + pad * 2, bh = size * 1.75, x = area.left, y = area.top;
  g.save(); g.shadowColor = 'rgba(0,0,0,.28)'; g.shadowBlur = unit * .016; g.shadowOffsetY = unit * .004; g.fillStyle = dark ? '#161c3d' : '#ffffff'; g.beginPath(); g.roundRect ? g.roundRect(x, y, bw, bh, bh / 2) : g.rect(x, y, bw, bh); g.fill(); g.restore();
  g.fillStyle = dark ? '#ffffff' : '#161c3d'; g.textBaseline = 'middle'; g.textAlign = 'left'; g.font = `700 ${size}px ${FONT}`; g.fillText(words, x + pad, y + bh * .53);
}

function signature(g, words, w, h) {
  if (!words) return; const unit = Math.min(w, h), area = safeArea(w, h), size = fitted(g, words, 600, unit * .040, area.right - area.left);
  g.save(); g.font = `600 ${size}px ${FONT}`; g.textAlign = 'left'; g.textBaseline = 'alphabetic'; g.shadowColor = 'rgba(0,0,0,.65)'; g.shadowBlur = size * .5; g.fillStyle = '#fff'; g.fillText(words, area.left, area.bottom); g.shadowBlur = size * .12; g.fillText(words, area.left, area.bottom); g.restore();
}

// Both pictures, ready to be shown one through the other. The words come on separate sheets, because not every reveal treats them alike.
export function compose({ before, after, matrix, crop, w, h, words = {}, look = {} }) {
  const sheet = paint => { const c = canvas(w, h); paint(c.getContext('2d')); return c; }, toFrame = [w / crop.w, 0, -crop.x * w / crop.w, 0, h / crop.h, -crop.y * h / crop.h, 0, 0, 1];
  const photo = (p, m) => sheet(g => { g.fillStyle = '#dfe4ee'; g.fillRect(0, 0, w, h); place(g, p, m, w, h); });
  return { A: photo(before, multiply(toFrame, matrix)), B: photo(after, toFrame), tagA: sheet(g => tag(g, words.before, true, w, h, look)), tagB: sheet(g => tag(g, words.after, false, w, h, look)), sign: words.by ? sheet(g => signature(g, words.by, w, h)) : null };
}

// Where the two pictures differ most: that is what somebody will want to scrub, and where the sparkle belongs.
export function differences(A, B, cols = 24, rows = 24) {
  const read = c => { const s = canvas(cols, rows), g = s.getContext('2d', { willReadFrequently: true }); g.imageSmoothingQuality = 'high'; g.drawImage(c, 0, 0, cols, rows); return g.getImageData(0, 0, cols, rows).data; }, a = read(A), b = read(B), d = new Float32Array(cols * rows);
  for (let i = 0; i < d.length; i++) d[i] = Math.abs(a[i * 4] - b[i * 4]) + Math.abs(a[i * 4 + 1] - b[i * 4 + 1]) + Math.abs(a[i * 4 + 2] - b[i * 4 + 2]);
  const top = Math.max(...d) || 1; return { cols, rows, d: d.map(v => v / top) };
}

// Before and After next to each other or on top of each other, whichever cuts away less: the plain picture.
export function sideBySide({ before, after, matrix, w, h, words = {}, view, subject }) {
  const gap = Math.max(2, Math.round(Math.min(w, h) * .008)), ways = [[Math.round((w - gap) / 2), h], [w, Math.round((h - gap) / 2)]].map(([pw, ph]) => ({ pw, ph, crop: frameFor({ before, after, matrix, aspect: pw / ph, view, subject }) })).filter(o => o.crop).sort((p, q) => q.crop.w * q.crop.h - p.crop.w * p.crop.h);
  if (!ways.length) return null; const { pw, ph, crop } = ways[0], x = w - pw, y = h - ph, c = canvas(w, h), g = c.getContext('2d'), { A, B, tagA, tagB } = compose({ before, after, matrix, crop, w: pw, h: ph, words: { before: words.before, after: words.after }, look: { unit: Math.min(Math.min(w, h), Math.min(pw, ph) * 1.7), tall: h / w > 1.6 } });
  g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); for (const [layer, u, v] of [[A, 0, 0], [tagA, 0, 0], [B, x, y], [tagB, x, y]]) g.drawImage(layer, u, v); signature(g, words.by, w, h); return c;
}
