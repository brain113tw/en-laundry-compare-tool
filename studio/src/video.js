// Turns "paint frame number i" into a video file, using the encoder that is built into the browser.

import { canvas } from './sprites.js';
import { writeMp4 } from './mp4.js';

const wait = () => new Promise(r => setTimeout(r, 0));

// H.264 first, because every phone and every social network plays it. VP9 is the spare tyre for browsers without it.
export async function videoSupport(w, h, fps = 30, bitrate = 8e6) {
  if (typeof VideoEncoder !== 'function') return null;
  for (const codec of ['avc1.640028', 'avc1.4d0028', 'avc1.42e028', 'avc1.640033', 'avc1.42e033', 'vp09.00.41.08', 'vp09.00.51.08']) {
    const config = { codec, width: w, height: h, bitrate, framerate: fps, latencyMode: 'quality', ...(codec.startsWith('avc1') ? { avc: { format: 'avc' } } : {}) };
    try { if ((await VideoEncoder.isConfigSupported(config)).supported) return config; } catch (_) { /* try the next one */ }
  }
  return null;
}

// RGB to the numbers televisions and phones expect: BT.709, limited range, colour at half resolution. Left to themselves browsers
// choose differently, and some players and social networks then show the video washed out.
export function toI420(rgba, w, h, out = new Uint8Array(w * h * 3 / 2)) {
  const u = w * h, v = u + u / 4, half = w >> 1;
  for (let y = 0; y < h; y += 2) for (let x = 0, p = y * w * 4, q = p + w * 4, a = y * w, b = a + w, c = (y >> 1) * half; x < w; x += 2, p += 8, q += 8, a += 2, b += 2, c++) {
    const r0 = rgba[p], g0 = rgba[p + 1], b0 = rgba[p + 2], r1 = rgba[p + 4], g1 = rgba[p + 5], b1 = rgba[p + 6], r2 = rgba[q], g2 = rgba[q + 1], b2 = rgba[q + 2], r3 = rgba[q + 4], g3 = rgba[q + 5], b3 = rgba[q + 6];
    out[a] = 16.5 + .182586 * r0 + .614231 * g0 + .062007 * b0; out[a + 1] = 16.5 + .182586 * r1 + .614231 * g1 + .062007 * b1; out[b] = 16.5 + .182586 * r2 + .614231 * g2 + .062007 * b2; out[b + 1] = 16.5 + .182586 * r3 + .614231 * g3 + .062007 * b3;
    const R = (r0 + r1 + r2 + r3) / 4, G = (g0 + g1 + g2 + g3) / 4, B = (b0 + b1 + b2 + b3) / 4; out[u + c] = 128.5 - .100644 * R - .338572 * G + .439216 * B; out[v + c] = 128.5 + .439216 * R - .398942 * G - .040274 * B;
  }
  return out;
}
const BT709 = { primaries: 'bt709', transfer: 'bt709', matrix: 'bt709', fullRange: false };

export async function makeVideo({ paint, seconds, w, h, fps = 30, onProgress, cancelled = () => false }) {
  const total = Math.max(2, Math.round(seconds * fps)), pixels = w * h, bitrate = Math.round(Math.min(14e6, Math.max(3e6, pixels * fps * .16))), config = await videoSupport(w, h, fps, bitrate);
  if (!config) throw Object.assign(Error('no encoder'), { code: 'no-encoder' });
  const c = canvas(w, h), g = c.getContext('2d', { alpha: false, willReadFrequently: true }), planes = new Uint8Array(w * h * 3 / 2), chunks = []; let failure = null, description = null, colour = BT709;
  const encoder = new VideoEncoder({
    output(chunk, meta) { if (meta?.decoderConfig?.description) description = new Uint8Array(meta.decoderConfig.description instanceof ArrayBuffer ? meta.decoderConfig.description : meta.decoderConfig.description.buffer.slice(meta.decoderConfig.description.byteOffset, meta.decoderConfig.description.byteOffset + meta.decoderConfig.description.byteLength)); if (meta?.decoderConfig?.colorSpace) colour = meta.decoderConfig.colorSpace; const data = new Uint8Array(chunk.byteLength); chunk.copyTo(data); chunks.push({ data, key: chunk.type === 'key', time: chunk.timestamp }); },
    error(e) { failure = e; },
  });
  try {
    encoder.configure(config);
    for (let i = 0; i < total; i++) {
      if (failure) throw failure; if (cancelled()) throw Object.assign(Error('cancelled'), { code: 'cancelled' });
      paint(g, i / fps); const frame = new VideoFrame(toI420(g.getImageData(0, 0, w, h).data, w, h, planes), { format: 'I420', codedWidth: w, codedHeight: h, timestamp: Math.round(i * 1e6 / fps), duration: Math.round(1e6 / fps), colorSpace: BT709 }); encoder.encode(frame, { keyFrame: i % (fps * 2) === 0 }); frame.close();
      onProgress?.((i + 1) / total); if (encoder.encodeQueueSize > 6 || i % 4 === 3) do await wait(); while (encoder.encodeQueueSize > 6 && !failure);
    }
    await encoder.flush(); if (failure) throw failure;
  } finally { if (encoder.state !== 'closed') encoder.close(); }
  const codec = config.codec; if (codec.startsWith('avc1') && !description) throw Error('encoder gave no description');
  return new Blob([writeMp4({ width: w, height: h, fps, codec, description, colour: colour && { primaries: colour.primaries, transfer: colour.transfer, matrix: colour.matrix, fullRange: colour.fullRange }, chunks })], { type: 'video/mp4' });
}
