// Puts encoded video into an MP4 file without any library.
//
//   const bytes = writeMp4({ width, height, fps, codec, description, colour, chunks })
//
// `chunks` come straight from WebCodecs' VideoEncoder: { data: Uint8Array, key: boolean, time: microseconds }, in the order it
// produced them. The index is written before the pictures, so the file starts playing while it is still being loaded.

const text = s => Uint8Array.from(s, c => c.charCodeAt(0));
const u8 = (...v) => Uint8Array.from(v);
const u16 = (...v) => { const b = new Uint8Array(v.length * 2), d = new DataView(b.buffer); v.forEach((x, i) => d.setUint16(i * 2, x)); return b; };
const u32 = (...v) => { const b = new Uint8Array(v.length * 4), d = new DataView(b.buffer); v.forEach((x, i) => d.setUint32(i * 4, x >>> 0)); return b; };
const MATRIX = u32(0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000);

function join(parts) { let n = 0; for (const p of parts) n += p.length; const out = new Uint8Array(n); n = 0; for (const p of parts) { out.set(p, n); n += p.length; } return out; }
function box(type, ...parts) { const body = join(parts); return join([u32(body.length + 8), text(type), body]); }
const full = (type, version, flags, ...parts) => box(type, u32(version << 24 | flags), ...parts);

// Runs of equal numbers, the way sample tables want them.
function runs(values) { const out = []; for (const v of values) if (out.length && out[out.length - 1][1] === v) out[out.length - 1][0]++; else out.push([1, v]); return out; }

const PRIMARIES = { bt709: 1, bt470bg: 5, smpte170m: 6, bt2020: 9, smpte432: 12 }, TRANSFER = { bt709: 1, smpte170m: 6, 'iec61966-2-1': 13, linear: 8, pq: 16, hlg: 18 }, MATRICES = { rgb: 0, bt709: 1, bt470bg: 5, smpte170m: 6, 'bt2020-ncl': 9 };

export function writeMp4({ width, height, fps, codec, description, colour, chunks }) {
  // Times are kept in units of 1/90000 s, which every common frame rate divides evenly.
  const SCALE = 90000, step = SCALE / fps, n = chunks.length, shown = chunks.map(c => Math.round(c.time * SCALE / 1e6));
  const decode = chunks.map((_, i) => Math.round(i * step)), first = Math.min(...shown), offsets = shown.map((t, i) => t - first - decode[i]), late = Math.max(0, -Math.min(...offsets)), delays = offsets.map(o => o + late);
  const total = Math.round(n * step), reordered = delays.some(d => d !== 0);
  const entry = (type, config) => box(type, u8(0, 0, 0, 0, 0, 0), u16(1), new Uint8Array(16), u16(width, height), u32(0x480000, 0x480000, 0), u16(1), new Uint8Array(32), u16(24, 0xFFFF), config,
    ...(colour ? [box('colr', text('nclx'), u16(PRIMARIES[colour.primaries] || 1, TRANSFER[colour.transfer] || 1, MATRICES[colour.matrix] ?? 1), u8(colour.fullRange ? 0x80 : 0))] : []), box('pasp', u32(1, 1)));
  let sample;
  if (codec.startsWith('avc1')) sample = entry('avc1', box('avcC', new Uint8Array(description)));
  else if (codec.startsWith('vp09')) {
    const [, profile, level, depth] = codec.split('.').map(Number);
    sample = entry('vp09', full('vpcC', 1, 0, u8(profile, level, depth << 4 | 1 << 1 | (colour && colour.fullRange ? 1 : 0), PRIMARIES[colour?.primaries] || 1, TRANSFER[colour?.transfer] || 1, MATRICES[colour?.matrix] ?? 1), u16(0)));
  } else throw Error('mp4: unsupported codec ' + codec);
  const times = runs(chunks.map((_, i) => (i + 1 < n ? decode[i + 1] : total) - decode[i])), keys = chunks.flatMap((c, i) => c.key ? [i + 1] : []);
  const moov = start => box('moov',
    full('mvhd', 0, 0, u32(0, 0, SCALE, total), u32(0x10000), u16(0x100, 0), u32(0, 0), MATRIX, new Uint8Array(24), u32(2)),
    box('trak',
      full('tkhd', 0, 3, u32(0, 0, 1, 0, total), u32(0, 0), u16(0, 0, 0, 0), MATRIX, u32(width << 16, height << 16)),
      ...(late ? [box('edts', full('elst', 0, 0, u32(1, total, late, 0x10000)))] : []),
      box('mdia',
        full('mdhd', 0, 0, u32(0, 0, SCALE, total), u16(0x55C4, 0)),
        full('hdlr', 0, 0, u32(0), text('vide'), u32(0, 0, 0), text('video\0')),
        box('minf', full('vmhd', 0, 1, u16(0, 0, 0, 0)), box('dinf', full('dref', 0, 0, u32(1), full('url ', 0, 1))),
          box('stbl',
            full('stsd', 0, 0, u32(1), sample),
            full('stts', 0, 0, u32(times.length, ...times.flat())),
            ...(reordered ? [(r => full('ctts', 0, 0, u32(r.length, ...r.flat())))(runs(delays))] : []),
            full('stss', 0, 0, u32(keys.length, ...keys)),
            full('stsc', 0, 0, u32(1, 1, n, 1)),
            full('stsz', 0, 0, u32(0, n, ...chunks.map(c => c.data.length))),
            full('stco', 0, 0, u32(1, start)))))));
  const ftyp = box('ftyp', text('isom'), u32(0x200), text('isomiso2'), text(codec.startsWith('avc1') ? 'avc1' : 'vp09'), text('mp41'));
  // The index holds the position of the pictures, and its own length decides that position. Its length does not depend on the number, so ask twice.
  const start = ftyp.length + moov(0).length + 8, bytes = chunks.reduce((s, c) => s + c.data.length, 0);
  return join([ftyp, moov(start), u32(bytes + 8), text('mdat'), ...chunks.map(c => c.data)]);
}
