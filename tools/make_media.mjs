/** Makes the moving pictures in docs/media from the finished page itself: it is opened in a browser, scrubbed with a mouse, and
 * photographed frame by frame while a clock we control ticks. The GIFs are written by studio/src/gif.js, the same code the page uses.
 *
 *   node tools/make_media.mjs [hero] [hero.zh-Hant] [effects] [page] [page.zh-Hant] [lineup] [social]   (all without a name)
 *
 * Needs Playwright with Chromium. Only for maintainers; the page needs none of this.
 */
import { createRequire } from 'node:module';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { GifWriter, makePalette } from '../studio/src/gif.js';

const root = new URL('../', import.meta.url), load = createRequire(import.meta.url), { chromium } = (() => { for (const p of ['playwright', '/opt/node22/lib/node_modules/playwright']) try { return load(p); } catch (_) { /* next */ } throw Error('Playwright is not installed'); })();
const wanted = process.argv.slice(2).length ? process.argv.slice(2) : ['hero', 'hero.zh-Hant', 'effects', 'page', 'page.zh-Hant', 'lineup', 'social'], browser = await chromium.launch(process.env.CHROMIUM_EXECUTABLE ? { executablePath: process.env.CHROMIUM_EXECUTABLE } : {}); await mkdir(new URL('docs/media/', root), { recursive: true });

// A page whose clock only moves when we say so.
async function studio(width, height, { lang = 'en', scale = 1 } = {}) {
  const page = await (await browser.newContext({ viewport: { width, height }, locale: 'en-US', deviceScaleFactor: scale })).newPage(); page.on('pageerror', e => { throw e; });
  await page.addInitScript(() => { let now = 0, held = false; const real = performance.now.bind(performance), raf = window.requestAnimationFrame.bind(window), queue = []; performance.now = () => held ? now : real(); window.requestAnimationFrame = f => held ? queue.push(f) : raf(f); window.__hold = () => { now = real(); held = true; }; window.__step = ms => { now += ms; for (const f of queue.splice(0)) f(now); }; });
  await page.goto(new URL('studio.html', root).href + '#' + lang); await page.waitForFunction(() => document.getElementById('matchNote').textContent.length > 0, null, { polling: 100 }).catch(() => page.waitForTimeout(1500)); await page.waitForTimeout(1900); return page;
}
// Pictures come back from the browser as PNG; let another blank page turn them into plain pixels.
const reader = await (await browser.newContext()).newPage();
const pixels = async png => { const r = await reader.evaluate(async b64 => { const i = new Image(); i.src = 'data:image/png;base64,' + b64; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(i, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data; let s = ''; for (let k = 0; k < d.length; k += 32768) s += String.fromCharCode(...d.subarray(k, k + 32768)); return { w: c.width, h: c.height, d: btoa(s) }; }, png.toString('base64')); return { w: r.w, h: r.h, d: new Uint8Array(Buffer.from(r.d, 'base64')) }; };
const webp = async (name, png, quality = .88) => { const b = Buffer.from(await reader.evaluate(async ([b64, q]) => { const i = new Image(); i.src = 'data:image/png;base64,' + b64; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; c.getContext('2d').drawImage(i, 0, 0); return c.toDataURL('image/webp', q).split(',')[1]; }, [png.toString('base64'), quality]), 'base64'); await writeFile(new URL('docs/media/' + name, root), b); console.log(name, `${(b.length / 1e3).toFixed(0)} KB`); };
async function write(name, frames, delays, dither = 12) { const pick = [0, .2, .4, .6, .8, .97].map(k => frames[Math.floor(k * (frames.length - 1))].d), g = new GifWriter(frames[0].w, frames[0].h, makePalette(pick), { dither }); frames.forEach((f, i) => g.add(f.d, delays[i])); const b = g.finish(); await writeFile(new URL('docs/media/' + name, root), b); console.log(name, `${frames[0].w} x ${frames[0].h}, ${frames.length} frames, ${(delays.reduce((a, b) => a + b, 0) / 1000).toFixed(1)} s, ${(b.length / 1e6).toFixed(1)} MB`); }

for (const name of ['hero', 'hero.zh-Hant']) if (wanted.includes(name)) {
  const W = 880, H = 660, FPS = 14, page = await studio(W, H, { lang: name.split('.')[1] }), box = await page.locator('#stage').boundingBox(), at = (x, y) => [box.x + box.width * x, box.y + box.height * y], shot = async () => pixels(await page.screenshot({ clip: { x: 0, y: 0, width: W, height: Math.min(H, Math.round(box.y + box.height + 34)) } })), frames = [], delays = [], step = async (n = 1, keep = true) => { for (let i = 0; i < n; i++) { await page.evaluate(ms => window.__step(ms), 1000 / FPS); if (keep) { frames.push(await shot()); delays.push(1000 / FPS); } } };
  await page.evaluate(() => window.__hold()); await page.mouse.move(...at(.86, .80)); await page.mouse.down(); await page.mouse.up(); await page.evaluate(() => window.__step(1)); await step(1, false); await page.evaluate(() => { for (let i = 0; i < 60; i++) window.__step(50); });
  // The hand: in from the lower right, then down over the bear in loose rows.
  const way = []; for (let i = 0; i <= 6; i++) way.push([.86 - .60 * i / 6, .80 - .66 * i / 6, false]); const ROWS = 7.2, N = 60; for (let i = 0; i <= N; i++) { const u = i / N, r = u * ROWS, s = r % 2 < 1 ? r % 1 : 1 - r % 1; way.push([.20 + .62 * (s * s * (3 - 2 * s)), .14 + .76 * u + .02 * Math.sin(u * 50), true]); }
  let down = false; for (const [x, y, press] of way) { await page.mouse.move(...at(x, y), { steps: press ? 3 : 1 }); if (press && !down) { await page.mouse.down(); down = true; } await step(); if (!await page.locator('#print.scrub').count()) break; }
  for (let i = 0; i < 26 && await page.locator('#print.scrub').count(); i++) await step(); await page.mouse.up(); while (frames.length > 1 && !await page.locator('#print.scrub').count()) { frames.pop(); delays.pop(); break; } delays[delays.length - 1] = 1500; delays[0] = 500; await write(name + '.gif', frames, delays); await page.context().close();
}

const seek = (page, seconds) => page.evaluate(s => { const e = document.getElementById('seek'), whole = +e.dataset.seconds; e.value = s / whole * 1000; e.dispatchEvent(new Event('input')); return new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(document.getElementById('stage').toDataURL('image/png'))))); }, seconds);

if (wanted.includes('effects')) {
  // The five reveals next to each other. All start and finish together, whatever their own length.
  const page = await studio(1440, 900), LENGTH = { foam: 2.4, scrub: 4.1, wipe: 1.7, iris: 1.5, fade: 1.1 }, FPS = 14, MOVE = 42, strips = [];
  for (const [name, length] of Object.entries(LENGTH)) { await page.locator(`[name=effect][value=${name}]`).check({ force: true }); await page.locator('#stage').evaluate(() => {}); await page.locator(`[name=effect][value=${name}]`).click({ force: true }); await page.waitForTimeout(250); const list = []; for (let i = 0; i < MOVE; i++) list.push(await seek(page, .75 + (length + .75) * i / (MOVE - 1))); strips.push(list); }
  const frames = []; for (let i = 0; i < MOVE; i++) { const png = await reader.evaluate(async list => { const o = document.createElement('canvas'), gap = 12, w = 164, h = 205; o.width = list.length * w + (list.length - 1) * gap; o.height = h; const g = o.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, o.width, h); g.imageSmoothingQuality = 'high'; for (const [k, src] of list.entries()) { const im = new Image(); im.src = src; await im.decode(); g.drawImage(im, k * (w + gap), 0, w, h); } return o.toDataURL('image/png').split(',')[1]; }, strips.map(s => s[i])); frames.push(await pixels(Buffer.from(png, 'base64'))); }
  await write('effects.gif', frames, frames.map((_, i) => i === 0 ? 900 : i === MOVE - 1 ? 1500 : 1000 / FPS)); await page.context().close();
}

// Still pictures in the clothes-line look of the page.
const data = async (path, type) => `data:${type};base64,` + (await readFile(new URL(path, root))).toString('base64');
async function poster(name, width, height, body, css) {
  const small = name.endsWith('.png'), page = await (await browser.newContext({ viewport: { width, height }, deviceScaleFactor: small ? 1 : 2 })).newPage(), peg = (await readFile(new URL('studio/src/template.html', root), 'utf8')).match(/<svg class="gone"[\s\S]*?<\/svg>/)[0];
  await page.setContent(`<!doctype html><meta charset="utf-8"><style>@font-face{font-family:L;src:url(${await data('studio/assets/label.woff2', 'font/woff2')});font-weight:500 900}*{box-sizing:border-box;margin:0}body{width:${width}px;height:${height}px;overflow:hidden;position:relative;background:linear-gradient(#3044d8,#2536c4 50%,#1b2899);color:#fff;font-family:L,system-ui}.gone{position:absolute;width:0;height:0}.rope{position:absolute;inset:0;width:100%;height:100%}.rope path{fill:none;stroke:#f4f6ff;stroke-width:3.5}.print{position:absolute;background:#fff;padding:10px;border-radius:3px;box-shadow:0 18px 40px #0a104066,0 2px 6px #0a104055;transform-origin:50% -10px}.print img{display:block;width:100%;height:100%;object-fit:cover}.peg{position:absolute;top:-35px;width:24px;height:66px;filter:drop-shadow(0 3px 3px #0a104055)}.peg.l{left:14%}.peg.r{right:14%}${css}</style>${peg}${body}`); await page.evaluate(() => document.fonts.ready); await page.waitForTimeout(150); const png = await page.screenshot(); if (small) { await writeFile(new URL('docs/media/' + name, root), png); console.log(name, `${(png.length / 1e3).toFixed(0)} KB`); } else await webp(name, png); await page.context().close();
}
const print = (src, style, more = '') => `<div class="print" style="${style}"><img src="${src}">${more}<svg class="peg l"><use href="#peg"/></svg><svg class="peg r"><use href="#peg"/></svg></div>`;

for (const name of ['page', 'page.zh-Hant']) if (wanted.includes(name)) {
  const lang = name.split('.')[1], page = await studio(1440, 900, { scale: 2, lang }); await page.locator('[name=effect][value=scrub]').click({ force: true }); await page.waitForTimeout(400); await seek(page, 2.6); await webp(lang ? `studio.${lang}.webp` : 'studio.webp', await page.screenshot(), .85); await page.context().close();
}
if (wanted.includes('lineup')) {
  // The same cut down the middle, once as the photos were taken and once lined up.
  const page = await studio(1440, 900); await page.locator('[data-sample=patio]').click(); await page.waitForTimeout(500); await page.locator('#word1').fill(''); await page.locator('#word2').fill(''); await page.locator('[name=effect][value=wipe]').check({ force: true }); await page.waitForTimeout(500); const on = await seek(page, .8 + 1.7 * .5); await page.locator('#auto').uncheck({ force: true }); await page.waitForTimeout(500); const off = await seek(page, .8 + 1.7 * .5); await page.context().close();
  await poster('lineup.webp', 880, 560, `<svg class="rope"><path d="M-20 26Q60 44 142 38Q440 46 738 38Q820 40 900 22"/></svg>${print(off, 'left:66px;top:60px;width:352px;height:440px')}${print(on, 'left:462px;top:60px;width:352px;height:440px')}<p style="left:66px">As taken</p><p style="left:462px">Lined up</p>`, 'p{position:absolute;top:511px;width:352px;text-align:center;font-size:27px;font-weight:700}');
}
if (wanted.includes('social')) {
  const page = await studio(1440, 900); await page.locator('#word1').fill(''); await page.locator('#word2').fill(''); await page.locator('[name=effect][value=wipe]').check({ force: true }); await page.locator('[name=effect][value=foam]').check({ force: true }); await page.waitForTimeout(500); const a = await seek(page, .1), b = await seek(page, .8 + 2.4 * .47), c = await seek(page, .8 + 2.4 + 1.55); await page.context().close();
  await poster('social-preview.png', 1280, 640, `<svg class="rope"><path d="M-20 62Q300 92 640 74Q960 96 1300 58"/></svg>${print(a, 'left:560px;top:112px;width:232px;height:290px;rotate:-5deg')}${print(c, 'left:1008px;top:108px;width:232px;height:290px;rotate:4deg')}${print(b, 'left:712px;top:110px;width:376px;height:470px')}<h1>Go on,<br>scrub<br>the bear.</h1><p>Two photos in.<br>A before and after video out.</p><footer>Before/After Studio<span>Free, open source, nothing is uploaded</span></footer>`, 'h1{position:absolute;left:62px;top:120px;font-size:100px;line-height:.96;font-weight:800}p{position:absolute;left:66px;top:432px;font-size:31px;line-height:1.25;font-weight:600;color:#e2e7ff}footer{position:absolute;left:66px;bottom:40px;font-size:24px;font-weight:700;color:#ffc93c}footer span{display:block;font-size:20px;font-weight:600;color:#cfd6ff;margin-top:3px}');
}
await browser.close();
