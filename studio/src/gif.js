// Writes animated GIFs (GIF89a) without any library.
//
//   const gif = new GifWriter(width, height, palette)
//   gif.add(rgba, milliseconds)            once per frame, in order
//   const bytes = gif.finish()             Uint8Array, ready for a Blob
//
// makePalette() picks the 255 colours. All frames share them, so nothing flickers between frames.
// Every frame only stores what changed since the last one; everything else is left transparent.

// Counts colours on a 32 x 32 x 32 grid, splits the busiest boxes at their middle, then lets the centres settle.
export function makePalette(samples, size = 255) {
  const count = new Float64Array(32768), sum = [0, 1, 2].map(() => new Float64Array(32768));
  for (const rgba of samples) for (let i = 0; i < rgba.length; i += 4) {
    const k = (rgba[i] >> 3) << 10 | (rgba[i + 1] >> 3) << 5 | rgba[i + 2] >> 3; count[k]++; sum[0][k] += rgba[i]; sum[1][k] += rgba[i + 1]; sum[2][k] += rgba[i + 2];
  }
  const cells = []; for (let k = 0; k < 32768; k++) if (count[k]) cells.push({ n: Math.sqrt(count[k]), c: [sum[0][k] / count[k], sum[1][k] / count[k], sum[2][k] / count[k]] });
  const WEIGHT = [.55, .75, .4], box = list => {
    let n = 0; const mean = [0, 0, 0], spread = [0, 0, 0];
    for (const { n: w, c } of list) { n += w; for (let i = 0; i < 3; i++) mean[i] += w * c[i]; }
    for (let i = 0; i < 3; i++) mean[i] /= n;
    for (const { n: w, c } of list) for (let i = 0; i < 3; i++) spread[i] += w * (c[i] - mean[i]) ** 2 * WEIGHT[i];
    const axis = spread.indexOf(Math.max(...spread)); return { list, mean, axis, error: list.length > 1 ? spread[axis] : 0 };
  };
  const boxes = [box(cells.length ? cells : [{ n: 1, c: [0, 0, 0] }])];
  while (boxes.length < size) {
    let worst = 0; for (let i = 1; i < boxes.length; i++) if (boxes[i].error > boxes[worst].error) worst = i;
    const b = boxes[worst]; if (!(b.error > 0)) break;
    const left = b.list.filter(e => e.c[b.axis] <= b.mean[b.axis]), right = b.list.filter(e => e.c[b.axis] > b.mean[b.axis]); if (!left.length || !right.length) { b.error = 0; continue; }
    boxes.splice(worst, 1, box(left), box(right));
  }
  let colours = boxes.map(b => b.mean);
  for (let round = 0; round < 4; round++) {
    const acc = colours.map(() => [0, 0, 0, 0]);
    for (const { n, c } of cells) { const a = acc[nearest(colours, c[0], c[1], c[2])]; a[0] += n * c[0]; a[1] += n * c[1]; a[2] += n * c[2]; a[3] += n; }
    colours = colours.map((c, i) => acc[i][3] ? [acc[i][0] / acc[i][3], acc[i][1] / acc[i][3], acc[i][2] / acc[i][3]] : c);
  }
  return colours.map(c => c.map(v => Math.max(0, Math.min(255, Math.round(v)))));
}

function nearest(colours, r, g, b) {
  let best = 0, far = Infinity;
  for (let i = 0; i < colours.length; i++) { const c = colours[i], x = c[0] - r, y = c[1] - g, z = c[2] - b, d = x * x * .55 + y * y * .75 + z * z * .4; if (d < far) { far = d; best = i; } }
  return best;
}

// An 8 x 8 pattern of thresholds. Unlike error diffusion it stands still from frame to frame, which keeps the file small and the picture calm.
const DITHER = (() => { let m = [[0]]; while (m.length < 8) { const n = m.length, o = Array.from({ length: n * 2 }, () => new Array(n * 2)); for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const v = m[y][x] * 4; o[y][x] = v; o[y][x + n] = v + 2; o[y + n][x] = v + 3; o[y + n][x + n] = v + 1; } m = o; } return m.map(r => r.map(v => v / 64 - .4921875)); })();

export class GifWriter {
  constructor(width, height, palette, { loop = true, dither = 14 } = {}) {
    this.w = width; this.h = height; this.palette = palette.slice(0, 255); this.dither = dither; this.shown = null; this.frames = 0; this.late = 0;
    this.lookup = new Int16Array(262144).fill(-1);      // 64 x 64 x 64 colours, filled in as they turn up
    this.out = new Uint8Array(1 << 16); this.n = 0;
    this.text('GIF89a'); this.word(width); this.word(height); this.byte(0xF7); this.byte(0); this.byte(0);
    for (let i = 0; i < 256; i++) for (let k = 0; k < 3; k++) this.byte(this.palette[i] ? this.palette[i][k] : 0);
    if (loop) { this.byte(0x21); this.byte(0xFF); this.byte(11); this.text('NETSCAPE2.0'); this.byte(3); this.byte(1); this.word(0); this.byte(0); }
  }
  byte(v) { if (this.n === this.out.length) { const o = new Uint8Array(this.out.length * 2); o.set(this.out); this.out = o; } this.out[this.n++] = v; }
  word(v) { this.byte(v & 255); this.byte(v >> 8 & 255); }
  text(s) { for (let i = 0; i < s.length; i++) this.byte(s.charCodeAt(i)); }

  add(rgba, ms) {
    const { w, h, lookup, palette } = this, index = new Uint8Array(w * h), CLEAR = 255, amount = this.dither, old = this.shown;
    let x0 = w, y0 = h, x1 = -1, y1 = -1;
    for (let y = 0, p = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, p++, i += 4) {
      const t = DITHER[y & 7][x & 7] * amount, r = Math.max(0, Math.min(255, rgba[i] + t)), g = Math.max(0, Math.min(255, rgba[i + 1] + t)), b = Math.max(0, Math.min(255, rgba[i + 2] + t)), k = (r >> 2) << 12 | (g >> 2) << 6 | b >> 2;
      let c = lookup[k]; if (c < 0) c = lookup[k] = nearest(palette, (r & 252) + 2, (g & 252) + 2, (b & 252) + 2);
      if (old && old[p] === c) index[p] = CLEAR; else { index[p] = c; if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    }
    if (x1 < 0) { x0 = y0 = x1 = y1 = 0; }                // nothing moved: one transparent dot keeps the timing
    if (old) { for (let p = 0; p < index.length; p++) if (index[p] !== CLEAR) old[p] = index[p]; } else this.shown = index.slice();
    // GIF counts in hundredths of a second; carry the rounding along so that the length stays right.
    const exact = ms / 10 + this.late, delay = Math.max(2, Math.round(exact)); this.late = exact - delay;
    this.byte(0x21); this.byte(0xF9); this.byte(4); this.byte(old ? 0x05 : 0x04); this.word(delay); this.byte(CLEAR); this.byte(0);
    this.byte(0x2C); this.word(x0); this.word(y0); this.word(x1 - x0 + 1); this.word(y1 - y0 + 1); this.byte(0);
    this.pack(index, x0, y0, x1, y1); this.frames++;
  }

  // LZW: strings seen before are written as one code of 9 to 12 bits.
  pack(index, x0, y0, x1, y1) {
    const w = this.w, CLEAR = 256, END = 257, table = this.table || (this.table = new Int32Array(1 << 20)), stamp = this.stamp || (this.stamp = new Uint32Array(1 << 20));
    let round = this.round = (this.round || 0) + 1, next = 258, size = 9, hold = 0, bits = 0, block = this.n, prefix = -1;
    this.byte(8); block = this.n; this.byte(0);
    const put = code => { hold |= code << bits; bits += size; while (bits >= 8) { this.byte(hold & 255); hold >>>= 8; bits -= 8; if (this.n - block === 256) { this.out[block] = 255; block = this.n; this.byte(0); } } };
    put(CLEAR);
    for (let y = y0; y <= y1; y++) for (let x = x0, p = y * w + x0; x <= x1; x++, p++) {
      const c = index[p]; if (prefix < 0) { prefix = c; continue; }
      const key = prefix << 8 | c;
      if (stamp[key] === round) { prefix = table[key]; continue; }
      put(prefix);
      if (next < 4096) { stamp[key] = round; table[key] = next++; if (next - 1 === 1 << size && size < 12) size++; }
      else { put(CLEAR); round = this.round = this.round + 1; next = 258; size = 9; }
      prefix = c;
    }
    put(prefix); put(END); if (bits > 0) { this.byte(hold & 255); if (this.n - block === 256) { this.out[block] = 255; block = this.n; this.byte(0); } }
    this.out[block] = this.n - block - 1; if (this.out[block]) this.byte(0);
  }

  finish() { this.byte(0x3B); return this.out.slice(0, this.n); }
}
