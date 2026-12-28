/** Works out once how the sample photos line up, so that the page does not have to. Run it after changing a sample or the aligner:
 *
 *   node tools/match_samples.mjs           write studio/assets/samples.json
 *   node tools/match_samples.mjs --check   fail if the stored answers are no longer what the aligner says
 *
 * Needs Playwright with Chromium, because the photos have to be decoded the way a browser does it.
 */
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { readFile, readdir, writeFile } from 'node:fs/promises';

const root = new URL('../', import.meta.url), load = createRequire(import.meta.url), { chromium } = (() => { for (const p of ['playwright', '/opt/node22/lib/node_modules/playwright']) try { return load(p); } catch (_) { /* next */ } throw Error('Playwright is not installed'); })();
const names = [...new Set((await readdir(new URL('studio/assets/', root))).map(f => f.match(/^(\w+)-before\.webp$/)?.[1]).filter(Boolean))].sort();
const server = createServer(async (q, r) => { const p = new URL(q.url, 'http://x').pathname; try { if (p === '/') { r.writeHead(200, { 'content-type': 'text/html' }); return r.end('<!doctype html>'); } const b = await readFile(new URL('.' + p, root)); r.writeHead(200, { 'content-type': p.endsWith('.js') ? 'text/javascript' : 'image/webp' }); r.end(b); } catch (_) { r.writeHead(404); r.end(); } });
await new Promise(ok => server.listen(0, '127.0.0.1', ok)); const browser = await chromium.launch(process.env.CHROMIUM_EXECUTABLE ? { executablePath: process.env.CHROMIUM_EXECUTABLE } : {}), page = await browser.newPage(); await page.goto(`http://127.0.0.1:${server.address().port}/`);
const found = {};
for (const name of names) found[name] = await page.evaluate(async name => {
  const { align, grey } = await import('/studio/src/align.js'), { multiply, scaling } = await import('/studio/src/matrix.js'), open = async src => { const i = new Image(); i.src = src; await i.decode(); return i; };
  // The same two steps as asPhoto() in app.js: at most 2600 pixels, then a small copy of at most 640.
  const small = i => { const k = Math.min(1, 640 / Math.max(i.naturalWidth, i.naturalHeight)), c = document.createElement('canvas'); c.width = Math.round(i.naturalWidth * k); c.height = Math.round(i.naturalHeight * k); const g = c.getContext('2d', { willReadFrequently: true }); g.imageSmoothingQuality = 'high'; g.drawImage(i, 0, 0, c.width, c.height); return grey(g.getImageData(0, 0, c.width, c.height).data, c.width, c.height); };
  const [a, b] = await Promise.all(['before', 'after'].map(k => open(`/studio/assets/${name}-${k}.webp`))), sa = small(a), sb = small(b), r = align(sa, sb); if (!r.ok) throw Error(name + ' does not line up: ' + r.why);
  return { by: r.by, perspective: r.perspective, points: r.points.length, matrix: multiply(scaling(b.naturalWidth / sb.w, b.naturalHeight / sb.h), multiply(r.matrix, scaling(sa.w / a.naturalWidth, sa.h / a.naturalHeight))).map(v => +v.toPrecision(9)) };
}, name);
await browser.close(); server.close(); const file = new URL('studio/assets/samples.json', root);
if (process.argv.includes('--check')) { const stored = JSON.parse(await readFile(file, 'utf8')); for (const n of names) { const off = Math.max(...stored[n].matrix.map((v, i) => Math.abs(v - found[n].matrix[i]) / (i === 2 || i === 5 ? 1000 : 1))); if (stored[n].by !== found[n].by || off > .004) { console.error(`${n}: stored answer differs by ${off}. Run: node tools/match_samples.mjs`); process.exit(1); } } console.log('Stored matches are up to date:', names.join(', ')); }
else { await writeFile(file, JSON.stringify(found, null, 1) + '\n'); for (const n of names) console.log(n, found[n].by, found[n].points, 'points'); }
