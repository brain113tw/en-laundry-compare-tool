// iPhone photos (HEIC) in browsers that cannot show them. The decoder is a separate page that runs in a locked-down frame:
// it is handed one file, answers with pixels, and can reach neither this page nor the network. docs/SECURITY_REVIEW.md has the details.

const LIMIT = 60e6;                                    // pixels
const BRANDS = ['heic', 'heix', 'hevc', 'hevx', 'heim', 'heis', 'hevm', 'hevs'];

export async function isHeic(file) {
  const b = new Uint8Array(await file.slice(0, 64).arrayBuffer()), text = (o, n) => String.fromCharCode(...b.subarray(o, o + n)); if (b.length < 16 || text(4, 4) !== 'ftyp') return false;
  const end = Math.min(b.length, Math.max(16, (b[0] << 24 | b[1] << 16 | b[2] << 8 | b[3]) >>> 0)), found = [text(8, 4)]; for (let o = 16; o + 4 <= end; o += 4) found.push(text(o, 4)); return found.some(x => BRANDS.includes(x));
}

export function decodeHeic(file) {
  const src = new URL('vendor/heic-decoder.html', document.baseURI); if (!/^(https?|file):$/.test(src.protocol)) return Promise.reject(Object.assign(Error('no decoder here'), { code: 'no-decoder' }));
  return new Promise((resolve, reject) => {
    const frame = document.createElement('iframe'); let timer = 0, ready = false;
    const stop = (error, value) => { clearTimeout(timer); removeEventListener('message', hear); frame.remove(); error ? reject(error) : resolve(value); }, allow = (ms, code) => { clearTimeout(timer); timer = setTimeout(() => stop(Object.assign(Error(code), { code })), ms); };
    const hear = async e => {
      if (e.source !== frame.contentWindow || !e.data || typeof e.data !== 'object') return; const m = e.data;
      if (m.type === 'ready' && !ready) { ready = true; allow(180000, 'heic-slow'); const buffer = await file.arrayBuffer(); frame.contentWindow?.postMessage({ type: 'decode', id: 1, buffer, maxPixels: LIMIT, maxCoded: LIMIT }, '*', [buffer]); }
      else if (m.type === 'fatal') stop(Object.assign(Error('decoder stopped'), { code: ready ? 'heic-broken' : 'no-decoder' }));
      else if (m.type === 'result' && m.id === 1) {
        const { width: w, height: h, buffer } = m; if (m.ok !== true || !Number.isInteger(w) || !Number.isInteger(h) || w < 1 || h < 1 || w * h > LIMIT || !(buffer instanceof ArrayBuffer) || buffer.byteLength !== w * h * 4) return stop(Object.assign(Error('not decoded'), { code: 'heic-broken' }));
        const c = document.createElement('canvas'); c.width = w; c.height = h; c.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(buffer), w, h), 0, 0); stop(null, c);
      }
    };
    frame.setAttribute('sandbox', 'allow-scripts'); frame.setAttribute('aria-hidden', 'true'); frame.tabIndex = -1; frame.title = 'HEIC decoder'; frame.className = 'decoder';
    addEventListener('message', hear); allow(src.protocol === 'file:' ? 15000 : 60000, 'no-decoder'); frame.addEventListener('load', () => { if (!ready) allow(8000, 'no-decoder'); }); frame.src = src.href; document.body.append(frame);
  });
}
