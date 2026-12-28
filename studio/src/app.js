// The page itself: photos in, controls, preview, files out. The hard parts live in the other modules.

import { LANGUAGES, WORDS, fill, pickLanguage } from './i18n.js';
import { align, grey } from './align.js';
import { apply, describe, multiply, scaling, similarity, translation } from './matrix.js';
import { SHAPES, centred, compose, differences, frameFor, halves, place, sideBySide, subjectOf } from './compose.js';
import { EFFECTS, LiveScrub, Reveal, tidyPath } from './reveal.js';
import { GifWriter, makePalette } from './gif.js';
import { makeVideo, videoSupport } from './video.js';
import { sliderPage } from './embed.js';
import { decodeHeic, isHeic } from './heic.js';
import { canvas } from './sprites.js';

const $ = id => document.getElementById(id), stage = $('stage'), still = matchMedia('(prefers-reduced-motion: reduce)');
const SAMPLES = JSON.parse($('samples').textContent), SLIDER_HASH = 'SLIDER_HASH_HERE';   // both filled in by tools/build_studio.mjs
const KINDS = ['video', 'gif', 'page', 'picture'], SPEEDS = { slow: 1.45, normal: 1, fast: .68 }, STORE = 'before-after-studio';

const PLAIN = { zoom: 1, x: null, y: null };              // no wish about the crop: it goes where something changed
const S = { lang: 'en', sample: null, before: null, after: null, found: null, auto: true, hand: null, view: { ...PLAIN }, effect: 'foam', speed: 'normal', shape: 'post', kind: 'video', words: { before: '', after: '', by: '' }, path: null, mode: 'play', playing: true, t: 0, job: null, file: null };
const speaks = l => Object.keys(WORDS).includes(l);
const t = (key, values) => fill(WORDS[S.lang][key] ?? WORDS.en[key] ?? key, values);

// ------------------------------------------------------------------ remembered choices (never photos)
const remember = () => { try { const { lang, effect, speed, shape, kind, words } = S; localStorage.setItem(STORE, JSON.stringify({ lang, effect, speed, shape, kind, by: words.by })); } catch (_) { /* private window */ } };
function recall() {
  let m = {}; try { m = JSON.parse(localStorage.getItem(STORE)) || {}; } catch (_) { /* nothing stored */ } const wish = location.hash.slice(1).split('&'); S.chose = speaks(m.lang) || wish.some(speaks); S.first = wish.find(w => Object.keys(SAMPLES).includes(w)) || 'bear';   // studio.html#ja&patio
  const one = (v, list, other) => list.includes(v) ? v : other; S.lang = wish.find(speaks) || one(m.lang, Object.keys(WORDS), pickLanguage(navigator.languages || [navigator.language]));
  S.effect = one(m.effect, EFFECTS, 'foam'); S.speed = one(m.speed, Object.keys(SPEEDS), 'normal'); S.shape = one(m.shape, Object.keys(SHAPES), 'post'); S.kind = one(m.kind, KINDS, 'video'); if (typeof m.by === 'string') S.words.by = m.by.slice(0, 48);
}

// ------------------------------------------------------------------ language
function speak(lang) {
  const usual = l => [WORDS[l].before, WORDS[l].after], [a, b] = usual(S.lang), fresh = !S.words.before && !S.words.after && !S.spoken; S.lang = lang; S.spoken = true;
  if (fresh || S.words.before === a) S.words.before = WORDS[lang].before; if (fresh || S.words.after === b) S.words.after = WORDS[lang].after;
  document.documentElement.lang = lang; document.title = t('title'); for (const e of document.querySelectorAll('[data-t]')) e.textContent = t(e.dataset.t); $('language').value = lang; stage.setAttribute('aria-label', t('stage'));
  $('word1').value = S.words.before; $('word2').value = S.words.after; $('wordBy').value = S.words.by; $('wordBy').placeholder = t('byHint');
  for (const e of document.querySelectorAll('[data-pick]')) e.querySelector('[data-name]').textContent = t(e.dataset.pick), e.querySelector('small') && (e.querySelector('small').textContent = t(e.dataset.pick + (e.querySelector('input').disabled ? 'Not' : 'For')));
  headline(); slots(); matchNote(); saveWord(); playButton(); hint(); hop();
}
function headline() { const own = !S.sample && (S.before || S.after); $('hello').hidden = !!own; if (!own) $('headline').textContent = t(S.sample === 'patio' ? 'hello2' : 'hello'); $('sampleNote').hidden = !S.sample; for (const b of document.querySelectorAll('[data-sample]')) b.setAttribute('aria-pressed', b.dataset.sample === S.sample); const lack = S.sample || (S.before && S.after) ? '' : S.before ? 'after' : 'before'; $('mine').hidden = !S.sample && !lack; $('mine').textContent = S.sample || !lack ? t('mine') : t('other', { which: t(lack) }); }

// ------------------------------------------------------------------ photos
class Trouble extends Error { constructor(key, values) { super(key); this.key = key; this.values = values; } }

function asPhoto(source, w, h, name) {
  const k = Math.min(1, 2600 / Math.max(w, h)), c = canvas(w * k, h * k), g = c.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(source, 0, 0, c.width, c.height);
  const f = Math.min(1, 640 / Math.max(c.width, c.height)), s = canvas(c.width * f, c.height * f), sg = s.getContext('2d', { willReadFrequently: true }); sg.imageSmoothingQuality = 'high'; sg.drawImage(c, 0, 0, s.width, s.height);
  return { source: c, w: c.width, h: c.height, name, small: grey(sg.getImageData(0, 0, s.width, s.height).data, s.width, s.height) };
}
const loadImage = src => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => no(Error('image')); i.src = src; });

async function openPhoto(file, name) {
  const url = URL.createObjectURL(file);
  try {
    if (/svg/i.test(file.type) || /\.svgz?$/i.test(name)) throw new Trouble('noPhoto', { name });
    let source, w, h; try { source = await loadImage(url); w = source.naturalWidth; h = source.naturalHeight; } catch (_) {
      if (!await isHeic(file)) throw new Trouble('noPhoto', { name });
      hint(t('opening', { name })); try { source = await decodeHeic(file); } catch (e) { throw new Trouble(e.code === 'no-decoder' ? 'noDecoder' : 'noPhoto', { name }); } w = source.width; h = source.height;
    }
    if (!w || !h) throw new Trouble('noPhoto', { name }); if (w * h > 60e6) throw new Trouble('tooBig', { name });
    return asPhoto(source, w, h, name);
  } finally { URL.revokeObjectURL(url); }
}

// Two files at once: names like "sofa_before" decide, otherwise the older photo is the Before.
function inOrder(files) {
  const first = /before|洗前|前|ビフォー|\bb\b/i, second = /after|洗後|後|アフター|\ba\b/i, rate = f => /^[ab]\.\w+$/i.test(f.name) ? 0 : (first.test(f.name) ? -1 : 0) + (second.test(f.name) ? 1 : 0), [a, b] = files, d = rate(a) - rate(b);
  return d < 0 ? [a, b] : d > 0 ? [b, a] : a.lastModified && b.lastModified && a.lastModified !== b.lastModified ? (a.lastModified < b.lastModified ? [a, b] : [b, a]) : [a, b];
}

// Photos are opened one after the other: while a large iPhone photo is still opening, somebody may already have chosen the second one.
// Two photos at once, a sample, or a pair from the editor make everything chosen before pointless; `latest` counts those.
let latest = 0, queue = Promise.resolve();
function take(files, side) { files = [...files].filter(f => f.size); if (!files.length) return queue; trouble(''); if (S.job) S.job.stop = true; if (files.length > 1) latest++; const mine = latest; return queue = queue.then(() => mine === latest && open(files, side, () => mine === latest)).catch(e => trouble(t('failed', { why: e.message }))); }
async function open(files, side, wanted) {
  const extra = files.length > 2; if (files.length >= 2) files = inOrder(files.slice(0, 2)); else side = side || (S.sample || !S.before ? 'before' : !S.after ? 'after' : 'before');
  try {
    const got = []; for (const f of files) got.push(await openPhoto(f, f.name || 'photo')); if (!wanted()) return;
    if (S.sample) { S.sample = null; S.before = S.after = null; }
    if (got.length === 2) [S.before, S.after] = got; else S[side] = got[0];
    changed(); if (S.before && S.after && !wide.matches && far()) go(false); if (extra) trouble(t('three'));
  } catch (e) { hint(); trouble(e instanceof Trouble ? t(e.key, e.values) : t('failed', { why: e.message })); }
}

async function useSample(name) {
  const mine = ++latest, s = SAMPLES[name]; trouble(''); const [a, b] = await Promise.all([loadImage(s.before), loadImage(s.after)]); if (mine !== latest) return;
  S.sample = name; S.before = asPhoto(a, a.naturalWidth, a.naturalHeight, name); S.after = asPhoto(b, b.naturalWidth, b.naturalHeight, name); changed(s.found);
}

// `known` is the answer for our own samples, worked out beforehand by the same code (tests/studio checks that it still is).
function changed(known) { if (S.job) S.job.stop = true; S.said = null; S.found = null; S.hand = null; S.path = null; S.view = { ...PLAIN }; S.file = null; $('result').hidden = true; headline(); slots(); wave(); if (known) { S.found = { ok: true, by: known.by, perspective: known.perspective, full: known.matrix, points: { length: known.points } }; matchNote(); setMode('scrub', true); rebuild(); } else if (S.before && S.after) lineUp(); else { matchNote(); setMode('play'); rebuild(); } }

function slots() {
  for (const [id, photo, key] of [['slotBefore', S.before, 'before'], ['slotAfter', S.after, 'after']]) {
    const b = $(id), c = b.querySelector('canvas'), g = c.getContext('2d'); b.classList.toggle('empty', !photo); b.querySelector('i').textContent = t(key); b.setAttribute('aria-label', photo ? t('replace', { which: t(key) }) : `${t(key)}: ${t('choose')}`); g.clearRect(0, 0, c.width, c.height);
    if (photo) { const k = Math.max(c.width / photo.w, c.height / photo.h); g.imageSmoothingQuality = 'high'; g.drawImage(photo.source, (c.width - photo.w * k) / 2, (c.height - photo.h * k) / 2, photo.w * k, photo.h * k); }
  }
  $('swap').disabled = !S.before && !S.after;
}

// ------------------------------------------------------------------ lining up, in the background where the browser allows it
// In the built page the alignment modules are one function called lineUpTools, so that its text can also be handed to a worker.
const WORKER = typeof lineUpTools === 'function' ? `const{align}=(${lineUpTools})().align_js;onmessage=e=>postMessage({id:e.data.id,found:align(e.data.a,e.data.b)})` : null; // eslint-disable-line no-undef
let worker = null, asked = 0;
function compare(a, b) {
  const here = () => new Promise((ok, no) => setTimeout(() => { try { ok(align(a, b)); } catch (e) { no(e); } }, 40)); if (!WORKER || worker === false) return here();
  try { worker = worker || new Worker(URL.createObjectURL(new Blob([WORKER], { type: 'text/javascript' }))); } catch (_) { worker = false; return here(); }
  return new Promise((ok, no) => { const id = ++asked, w = worker, end = () => { clearTimeout(late); w.removeEventListener('message', hear); w.removeEventListener('error', broken); }, hear = e => { if (e.data.id === id) { end(); ok(e.data.found); } }, broken = () => { end(); w.terminate(); worker = false; here().then(ok, no); }, late = setTimeout(broken, 20000); w.addEventListener('message', hear); w.addEventListener('error', broken); w.postMessage({ id, a, b }); });
}

async function lineUp() {
  const { before, after } = S; S.found = { working: true }; matchNote(); setMode('play'); rebuild();
  let found; try { found = await compare(before.small, after.small); } catch (_) { found = { ok: false, why: 'different', points: [] }; } if (S.before !== before || S.after !== after) return;
  const up = scaling(after.w / after.small.w, after.h / after.small.h), down = scaling(before.small.w / before.w, before.small.h / before.h); if (found.ok) found.full = multiply(up, multiply(found.matrix, down));
  S.found = found; matchNote(); rebuild();
}

let seen = {};
function subject(m) { const key = m.join(); if (seen.key !== key || seen.before !== S.before || seen.after !== S.after) seen = { key, before: S.before, after: S.after, box: subjectOf({ before: S.before, after: S.after, matrix: m }) }; return seen.box; }

const base = () => S.auto && S.found?.ok ? S.found.full : centred(S.before, S.after);
function matrix() { const h = S.hand, a = S.after; return h ? multiply(translation(a.w / 2 + h.x * a.w, a.h / 2 + h.y * a.h), multiply(similarity(h.zoom, h.turn * Math.PI / 180, 0, 0), multiply(translation(-a.w / 2, -a.h / 2), base()))) : base(); }

const comparing = () => S.auto && !!S.found?.working;     // saving now would save the photos as they are not going to be
const moved = h => !!h && (h.x !== 0 || h.y !== 0 || h.turn !== 0 || h.zoom !== 1);
function matchNote() {
  const e = $('matchNote'), f = S.found; let words = '', tone = ''; $('byHand').disabled = !(S.before && S.after) || comparing(); $('auto').checked = S.auto;
  if (S.before && S.after) {
    if (moved(S.hand)) { words = t('manual'); tone = 'good'; } else if (!S.auto) words = t('off'); else if (f?.working) words = t('working'); else if (f?.ok) {
      const d = describe(f.full, S.before.w, S.before.h), usual = centred(S.before, S.after)[0], turn = Math.abs(d.angle * 180 / Math.PI), zoom = (d.scale / usual - 1) * 100, what = f.perspective ? [t('tilted')] : []; if (!f.perspective && turn >= .15) what.push(t('turned', { a: turn.toFixed(1) })); if (!f.perspective && Math.abs(zoom) >= .7) what.push(t(zoom > 0 ? 'larger' : 'smaller', { z: Math.abs(zoom).toFixed(zoom > -10 && zoom < 10 ? 1 : 0) })); if (!what.length && Math.hypot(d.x, d.y) > S.after.w * .008) what.push(t('moved'));
      words = (what.length ? t('matched', { what: what.join(S.lang === 'en' ? ' and ' : '、') }) : t('fits')) + (f.points.length >= 40 ? (S.lang === 'en' ? ' ' : '') + t('matchedBy', { n: f.points.length }) : ''); tone = 'good';
    } else if (f) { words = t(f.why === 'plain' ? 'plain' : 'different'); tone = 'poor'; }
  }
  e.textContent = words; e.className = 'note ' + tone;
}

// ------------------------------------------------------------------ preview
let layers = null, picture = null, reel = null, live = null, ghost = null, spots = null, map = null, crop = null, started = 0, repaint = true, pending = false, thumbs = [], hovered = -1;
// Width by height of what will be saved. "As taken" for a picture means both photos whole, next to each other or stacked.
const own = () => { const p = S.after || S.before; return p ? Math.max(.5, Math.min(2, p.w / p.h)) : .8; }, aspect = () => { const s = SHAPES[S.shape]; return s ? s[0] / s[1] : S.kind !== 'picture' ? own() : own() > 1.15 ? own() / 2 : own() * 2; };

// Next to each other on a wide window. On a phone the settings are below, and everything needed to play fits on the first screen:
// headline, picture, hint, buttons, and the bar with Save, which stays at the bottom.
const wide = matchMedia('(min-width:1021px)'), seen0 = { w: 0, h: 0 };
// A phone's browser changes the height of the window while the page scrolls or a keyboard is open. The picture keeps its size through that.
function tall() { if (seen0.w !== innerWidth) { seen0.w = innerWidth; seen0.h = innerHeight; } else if (innerHeight < seen0.h && !/^(text|)$/.test(document.activeElement?.type ?? '-')) seen0.h = innerHeight; return seen0.h; }
const below = () => 26 + (S.sample ? 58 : 99) + 58 + parseFloat(getComputedStyle($('go')).paddingBottom);                    // hint, buttons, bar

// "Move the crop" for a picture shows one half of it, because that is what can be moved.
const half = () => S.mode === 'frame' && S.kind === 'picture' && S.before && S.after ? halves({ before: S.before, after: S.after, matrix: matrix(), aspect: aspect() }) : null, shown = () => half()?.aspect ?? aspect();

function layout() {
  const yard = $('yard'), box = yard.getBoundingClientRect(), a = shown(), room = [box.width - 44, wide.matches ? box.height - 47 : Math.max(200, Math.min(tall() - box.top - scrollY - 27 - 6 - below(), 640))], w = Math.max(120, Math.min(room[0] - 18, (room[1] - 18) * a)), h = w / a;
  stage.style.width = w + 'px'; stage.style.height = h + 'px'; yard.style.height = wide.matches ? '' : h + 18 + 27 + 6 + 'px';
  const k = Math.min(devicePixelRatio || 1, 2, 1100 / Math.max(w, h)), W = Math.round(w * k), H = Math.round(h * k); if (stage.width !== W || stage.height !== H) { stage.width = W; stage.height = H; }
  const mid = box.width / 2, left = mid - (w + 18) * .35 + 11, right = mid + (w + 18) * .35 - 11, sag = (x1, y1, x2, y2, d) => `M${x1} ${y1}Q${(x1 + x2) / 2} ${(y1 + y2) / 2 + d} ${x2} ${y2}`; $('rope').querySelector('path').setAttribute('d', sag(-20, 2, left, 13, 16) + sag(left, 13, right, 13, 3) + sag(right, 13, box.width + 20, -2, 16));
  const line = $('line').getBoundingClientRect(), q = line.width / 4; $('line').querySelector('path').setAttribute('d', sag(-30, 4, q, 11, 7) + sag(q, 11, q * 3, 11, 9) + sag(q * 3, 11, line.width + 30, 2, 7));
}

function rebuild() { if (!pending) { pending = true; requestAnimationFrame(() => { pending = false; build(); }); } }
function build() {
  layout(); repaint = true; const w = stage.width, h = stage.height;
  if (!S.before || !S.after) { layers = picture = reel = live = ghost = null; const p = S.before || S.after, g = stage.getContext('2d'); g.fillStyle = '#cfd6ea'; g.fillRect(0, 0, w, h); if (p) { const one = { before: p, after: p, matrix: [1, 0, 0, 0, 1, 0, 0, 0, 1], aspect: aspect() }, c = frameFor(one), l = compose({ ...one, crop: c, w, h, words: S.words }); g.drawImage(l.A, 0, 0); g.drawImage(S.before ? l.tagA : l.tagB, 0, 0); } hint(); controls(); return; }
  const m = matrix(), all = { before: S.before, after: S.after, matrix: m, aspect: shown(), view: S.view, subject: subject(m) }; crop = frameFor(all); if (!crop) { crop = frameFor({ ...all, matrix: centred(S.before, S.after) }); trouble(t('noRoom')); }
  const part = half(), whole = part && (part.stacked ? [w, w / aspect()] : [h * aspect(), h]);                               // words as large, and where, they will be in the whole picture
  layers = compose({ ...all, crop, w, h, words: part ? { ...S.words, by: '' } : S.words, look: part ? { unit: Math.min(...whole, Math.min(w, h) * 1.7), tall: whole[1] / whole[0] > 1.6 } : {} }); map = differences(layers.A, layers.B); spots = brightSpots(map); picture = S.kind === 'picture' && S.mode !== 'frame' ? sideBySide({ ...all, w, h, words: S.words }) : null; reel = makeReel(layers, w, h); S.t = Math.min(S.t, reel.seconds - .01); if (S.mode === 'scrub') startScrub(); draftThumbs(); hint(); controls(); paint(0);
}
const makeReel = (l, w, h, more = {}) => new Reveal({ w, h, before: l.A, after: l.B, tags: [l.tagA, l.tagB], sign: l.sign, effect: S.effect, path: S.path, focus: spots.focus, sparkles: spots.glints, pace: SPEEDS[S.speed], ...more });

// The middle of what changed (for the circle and the first scrub), and six places for a sparkle.
function brightSpots({ cols, rows, d }) {
  let n = 0, x = 0, y = 0; const list = []; for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) { const v = d[j * cols + i] ** 2; n += v; x += v * (i + .5); y += v * (j + .5); list.push([d[j * cols + i], (i + .5) / cols, (j + .5) / rows]); }
  const glints = []; for (const [, u, v] of list.sort((a, b) => b[0] - a[0])) { if (u > .08 && u < .92 && v > .08 && v < .92 && glints.every(p => Math.hypot(p[0] - u, p[1] - v) > .17)) glints.push([u, v]); if (glints.length === 6) break; } return { focus: n ? [x / n / cols, y / n / rows] : [.5, .5], glints: glints.length ? glints : null };
}

function draftThumbs() {
  const small = c => { const o = canvas(104, 130), k = Math.max(o.width / c.width, o.height / c.height), g = o.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(c, (o.width - c.width * k) / 2, (o.height - c.height * k) / 2, c.width * k, c.height * k); return o; }, A = small(layers.A), B = small(layers.B);
  thumbs = EFFECTS.map((effect, i) => { const c = $('effects').querySelectorAll('canvas')[i], r = new Reveal({ w: c.width, h: c.height, before: A, after: B, effect, path: effect === 'scrub' ? S.path : null, focus: spots.focus, loop: false }); r.draw(c.getContext('2d'), r.pause + r.length * (effect === 'scrub' ? .52 : .55)); return { c, r, t: 0 }; });
}

function startScrub() {
  const w = stage.width, h = stage.height, options = { w, h, before: layers.A, after: layers.B, tags: [layers.tagA, layers.tagB], sign: layers.sign, sparkles: spots.glints }, old = live?.touched ? live : null; live = new LiveScrub(options, map); live.touched = !!old;
  // The picture was rebuilt under somebody's hands (new size, better match): carry on where they were.
  if (old) { for (const p of old.path) live.add(p); live.holding = old.holding && live.finished === null; if (old.finished !== null) live.finished = old.finished; return; }
  started = performance.now() / 1000;
  // Until somebody takes the sponge, show in a loop what it does.
  ghost = still.matches ? null : { make: () => new LiveScrub(options, { cols: 1, rows: 1, d: new Float32Array(1) }), run: null, from: 0, fed: 0 };
}
function demonstrate(g, now) {
  if (!ghost.run || now - ghost.from > 4) { ghost.run = ghost.make(); ghost.from = now; ghost.fed = .5; } const s = now - ghost.from, [cx, cy] = spots.focus, r = ghost.run, glide = (a, b, u) => a + (b - a) * (1 - (1 - Math.min(1, Math.max(0, u))) ** 3);
  const scrubbing = v => [cx + .17 * Math.sin((v - .5) * 9.5) * (stage.height > stage.width ? 1 : .6), cy - .12 + .15 * (v - .5)]; for (; ghost.fed < Math.min(s, 2.2); ghost.fed += 1 / 60) { const p = scrubbing(ghost.fed); if (!r.holding) r.press(p[0], p[1], ghost.fed); else r.drag(p[0], p[1], ghost.fed); }
  const hand = s < .5 ? [glide(1.1, cx, s / .5), glide(cy + .3, cy - .12, s / .5)] : s < 2.2 ? scrubbing(s) : [glide(scrubbing(2.2)[0], 1.25, (s - 2.2) / .8), scrubbing(2.2)[1] + .1 * (s - 2.2)]; r.now(g, s, hand);
  if (s > 3.3) { g.globalAlpha = Math.min(1, (s - 3.3) / .5); r.first(g); r.label(g, 0); g.globalAlpha = 1; if (r.sign) g.drawImage(r.sign, 0, 0, stage.width, stage.height); }
}

function thirds(g, w, h) { g.save(); g.strokeStyle = 'rgba(255,255,255,.75)'; g.lineWidth = Math.max(1, w / 700); g.shadowColor = 'rgba(0,0,0,.5)'; g.shadowBlur = 3; g.beginPath(); for (const k of [1 / 3, 2 / 3]) { g.moveTo(w * k, 0); g.lineTo(w * k, h); g.moveTo(0, h * k); g.lineTo(w, h * k); } g.stroke(); g.restore(); }

let last = 0, pointer = null;
function tick(ms) {
  requestAnimationFrame(tick); const now = ms / 1000, dt = Math.min(.1, now - last); last = now; if (document.hidden || !layers || S.job?.heavy) return; paint(dt);
  if (hovered >= 0 && thumbs[hovered]) { const q = thumbs[hovered]; q.t = (q.t + dt) % q.r.seconds; q.r.draw(q.c.getContext('2d'), q.t); }
}
// Also called right after building, because a stage that got a new size is empty until something is drawn on it.
function paint(dt) {
  const g = stage.getContext('2d'), w = stage.width, h = stage.height;
  if (S.mode === 'play' && picture) { if (repaint) g.drawImage(picture, 0, 0); }
  else if (S.mode === 'play') { if (S.playing) S.t = (S.t + dt) % reel.seconds; if (S.playing || repaint) { reel.draw(g, S.t); $('seek').value = Math.round(S.t / reel.seconds * 1000); $('seek').dataset.seconds = reel.seconds; } }
  else if (S.mode === 'scrub') {
    const real = performance.now() / 1000; if (ghost) demonstrate(g, real); else { const over = live.now(g, real - started, pointer || (live.touched ? null : [spots.focus[0], spots.focus[1] - .1])); if (over > 1.5) scrubbed(); }
  } else if (repaint && S.mode === 'frame') { g.drawImage(layers.B, 0, 0); g.drawImage(layers.tagB, 0, 0); if (layers.sign) g.drawImage(layers.sign, 0, 0); thirds(g, w, h); }
  else if (repaint && S.mode === 'hand') { const c = handCrop(), f = [w / c.w, 0, -c.x * w / c.w, 0, h / c.h, -c.y * h / c.h, 0, 0, 1], o = canvas(w, h); g.fillStyle = '#cfd6ea'; g.fillRect(0, 0, w, h); place(g, S.after, f, w, h); place(o.getContext('2d'), S.before, multiply(f, matrix()), w, h); g.globalAlpha = .5; g.drawImage(o, 0, 0); g.globalAlpha = 1; }
  repaint = false;
}
const handCrop = () => frameFor({ before: S.after, after: S.after, matrix: [1, 0, 0, 0, 1, 0, 0, 0, 1], aspect: aspect() });

// ------------------------------------------------------------------ what the stage is for right now
function setMode(mode, quiet) { S.mode = mode; if (mode !== 'scrub') live = ghost = null; pointer = null; $('print').classList.toggle('scrub', mode === 'scrub'); $('print').classList.toggle('grab', mode === 'frame' || mode === 'hand'); if (mode === 'play') { S.t = 0; S.playing = !still.matches || !!quiet && S.playing; if (still.matches && reel) S.t = reel.pause + reel.length + .1; } if (mode === 'scrub' && layers && !quiet) startScrub(); repaint = true; controls(); hint(); }
function controls() {
  const ready = !!(S.before && S.after), edit = S.mode === 'frame' || S.mode === 'hand'; $('playTools').hidden = edit; $('editTools').hidden = !edit; $('handTools').hidden = S.mode !== 'hand'; $('go').classList.toggle('away', edit); for (const id of ['play', 'seek', 'scrubIt', 'frameIt', 'save']) $(id).disabled = !ready || (id === 'save' && (!!S.job || comparing())); $('scrubIt').hidden = !ready || S.mode === 'scrub'; $('scrubIt').textContent = t(S.said ? 'again' : 'scrubIt'); $('frameIt').hidden = !ready || !!S.sample; $('seek').hidden = !ready || S.mode === 'scrub' || S.kind === 'picture'; $('playTools').classList.toggle('sample', !!S.sample); $('play').hidden = !ready || (S.kind === 'picture' && S.mode === 'play'); playButton();
}
// On a phone: the button next to Save goes down to the settings, or back up to the picture.
const far = () => scrollY > $('panel').offsetTop * .45, go = down => scrollTo({ top: down ? $('panel').offsetTop - 8 : 0, behavior: still.matches ? 'auto' : 'smooth' });
function hop() { const b = $('hop'), up = far(), words = t(up ? 'toPicture' : 'settings'); b.classList.toggle('back', up); if (b.title !== words) { b.title = words; b.setAttribute('aria-label', words); } }
// Ends moving or cropping by hand, whichever way somebody leaves it: with Done, by saving, by choosing an effect.
function finish() { if (!moved(S.hand)) S.hand = null; matchNote(); setMode('play'); build(); }
function playButton() { const on = S.mode === 'play' && S.playing; $('play').classList.toggle('playing', on); $('play').setAttribute('aria-label', t(on ? 'pause' : 'play')); }
function hint(words) { $('hint').textContent = words ?? (S.mode === 'scrub' ? t('scrubHint') : S.mode === 'frame' ? t('frameHint') : S.mode === 'hand' ? t('handHint') : S.said ? t(S.said) : ''); }
function trouble(words) { $('trouble').textContent = words; }
function wave() { const p = $('print'); p.classList.remove('fresh'); void p.offsetWidth; p.classList.add('fresh'); }

function scrubbed() {                                   // the way it was scrubbed becomes the reveal
  S.path = tidyPath(live.path); S.effect = 'scrub'; $('effects').querySelector('[value=scrub]').checked = true; S.said = S.sample ? 'clean' : 'cleanOwn'; reel = makeReel(layers, stage.width, stage.height); setMode('play'); draftThumbs(); const b = $('save'); b.classList.remove('nudge'); void b.offsetWidth; b.classList.add('nudge'); remember();
}

const touches = new Map(); let grip = null;
const spot = e => { const r = stage.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; };
stage.addEventListener('pointerdown', e => {
  if (!layers || (e.button && e.pointerType === 'mouse')) return; const [x, y] = spot(e);
  if (S.mode === 'scrub') { stage.setPointerCapture(e.pointerId); if (ghost) { ghost = null; live.touched = true; started = performance.now() / 1000; } live.touched = true; pointer = [x, y]; live.press(x, y, performance.now() / 1000 - started); }
  else if (S.mode === 'frame' || S.mode === 'hand') { stage.setPointerCapture(e.pointerId); touches.set(e.pointerId, [x, y]); grab(); }
  else { S.playing = !S.playing; playButton(); }
});
stage.addEventListener('pointermove', e => {
  const [x, y] = spot(e);
  if (S.mode === 'scrub' && live) { if (e.pointerType === 'mouse' || live.holding) pointer = [x, y]; if (live.holding) for (const p of e.getCoalescedEvents?.() || [e]) { const q = spot(p); live.drag(q[0], q[1], performance.now() / 1000 - started); } }
  else if (touches.has(e.pointerId)) { touches.set(e.pointerId, [x, y]); pull(); }
});
for (const n of ['pointerup', 'pointercancel']) stage.addEventListener(n, e => { if (live) { live.release(); if (e.pointerType !== 'mouse') pointer = null; } if (touches.delete(e.pointerId) && touches.size) grab(); });
stage.addEventListener('pointerleave', () => { if (live && !live.holding) pointer = null; });
stage.addEventListener('wheel', e => { if (S.mode !== 'frame' && S.mode !== 'hand') return; e.preventDefault(); around(spot(e), Math.exp(-e.deltaY * (e.deltaMode ? .05 : .0016)) ** (S.mode === 'hand' ? .4 : 1)); }, { passive: false });
stage.addEventListener('keydown', e => {
  const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
  if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); if (S.mode === 'play') { S.playing = !S.playing; playButton(); } else if (S.mode === 'scrub') setMode('play'); else if (e.key === 'Enter') finish(); }
  else if (step && S.mode === 'frame') { e.preventDefault(); shift(-step[0] * .02, -step[1] * .02); } else if (step && S.mode === 'hand') { e.preventDefault(); shift(step[0] * .002, step[1] * .002); }
});
function grab() { const p = [...touches.values()]; grip = { x: p.reduce((s, q) => s + q[0], 0) / p.length, y: p.reduce((s, q) => s + q[1], 0) / p.length, d: p.length > 1 ? Math.hypot((p[0][0] - p[1][0]) * stage.width, (p[0][1] - p[1][1]) * stage.height) : 0, a: p.length > 1 ? Math.atan2((p[1][1] - p[0][1]) * stage.height, (p[1][0] - p[0][0]) * stage.width) : 0 }; }
function pull() { const was = grip; grab(); shift(grip.x - was.x, grip.y - was.y); if (was.d && grip.d) around([grip.x, grip.y], grip.d / was.d, Math.atan2(Math.sin(grip.a - was.a), Math.cos(grip.a - was.a))); }
function shift(dx, dy) {                                // in fractions of the picture on the stage
  if (S.mode === 'hand') { const c = handCrop(); S.hand.x += dx * c.w / S.after.w; S.hand.y += dy * c.h / S.after.h; repaint = true; return; }
  show(crop.x + crop.w * (.5 - dx), crop.y + crop.h * (.5 - dy), S.view.zoom);
}
// Enlarges and turns around the fingers or the mouse pointer: what is under them stays under them.
function around([x, y], k, turn = 0) {
  if (S.mode === 'hand') {
    const { x: hx, y: hy, zoom, turn: old } = S.hand, a = S.after, c = handCrop(), z = Math.max(.3, Math.min(3.5, zoom * k)) / zoom, u = c.x + c.w * x - a.w / 2, v = c.y + c.h * y - a.h / 2, p = hx * a.w - u, q = hy * a.h - v, cos = z * Math.cos(turn), sin = z * Math.sin(turn);
    S.hand = { x: (u + cos * p - sin * q) / a.w, y: (v + sin * p + cos * q) / a.h, turn: old + turn * 180 / Math.PI, zoom: zoom * z }; repaint = true; return;
  }
  const zoom = Math.max(1, Math.min(6, S.view.zoom * k)), f = 1 - S.view.zoom / zoom; show(crop.x + crop.w * (.5 + (x - .5) * f), crop.y + crop.h * (.5 + (y - .5) * f), zoom);
}
// The crop is worked out at once, the picture with the next frame: two fingers send two messages per frame, and each goes on from the other.
function show(x, y, zoom) { const a = S.after, m = matrix(); S.view = { x: x / a.w - .5, y: y / a.h - .5, zoom }; crop = frameFor({ before: S.before, after: a, matrix: m, aspect: shown(), view: S.view, subject: subject(m) }) || crop; rebuild(); }

// ------------------------------------------------------------------ files
function outputSize() {
  if (S.kind === 'gif') { const a = aspect(), long = 640, short = 480, k = Math.min(short / Math.min(a, 1), long / Math.max(a, 1)); return [Math.round(k * a / 2) * 2, Math.round(k / 2) * 2]; }
  const fixed = { story: [1080, 1920], post: [1080, 1350], square: [1080, 1080], wide: [1920, 1080] }[S.shape]; if (fixed) return fixed; const a = aspect(), h = a >= 1 ? Math.min(1080, 1920 / a) : Math.min(1920, 1080 / a); return [Math.round(h * a / 2) * 2, Math.round(h / 2) * 2];
}
const size = n => n >= 1e6 ? (n / 1e6).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1e3)) + ' KB', nap = () => new Promise(r => setTimeout(r, 0));
const encode = (c, type, q) => new Promise((ok, no) => c.toBlob(b => b ? ok(b) : no(Error(type)), type, q)), dataURL = b => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = () => no(r.error); r.readAsDataURL(b); });
const fileName = ext => (S.sample || (S.after.name || 'photo').replace(/\.[^.]*$/, '').replace(/[\\/:*?"<>|\u0000-\u001f]+/g, '_').slice(0, 60) || 'photo') + '-before-after.' + ext;

const makers = {
  async video(job) { const [w, h] = outputSize(), film = makeReel(compose({ before: S.before, after: S.after, matrix: matrix(), crop, w, h, words: S.words }), w, h); return [await makeVideo({ paint: (g, s) => film.draw(g, s), seconds: film.seconds, w, h, onProgress: job.progress, cancelled: () => job.stop }), fileName('mp4'), 'video/mp4']; },
  async gif(job) {
    const [w, h] = outputSize(), film = makeReel(compose({ before: S.before, after: S.after, matrix: matrix(), crop, w, h, words: S.words }), w, h), c = canvas(w, h), g = c.getContext('2d', { willReadFrequently: true }), FPS = 15, total = Math.round(film.seconds * FPS), looks = [];
    for (const s of [0, film.pause + film.length * .3, film.pause + film.length * .55, film.pause + film.length * .8, film.pause + film.length + .35 * film.pace]) { film.draw(g, s); const o = canvas(w / 3, h / 3), q = o.getContext('2d', { willReadFrequently: true }); q.drawImage(c, 0, 0, o.width, o.height); looks.push(q.getImageData(0, 0, o.width, o.height).data); }
    const out = new GifWriter(w, h, makePalette(looks)); for (let i = 0; i < total; i++) { if (job.stop) throw Object.assign(Error('cancelled'), { code: 'cancelled' }); film.draw(g, i / FPS); out.add(g.getImageData(0, 0, w, h).data, 1000 / FPS); job.progress((i + 1) / total); await nap(); } return [new Blob([out.finish()], { type: 'image/gif' }), fileName('gif'), 'image/gif'];
  },
  async page(job) {
    const a = aspect(), h = Math.min(crop.h, a >= 1 ? 1600 / a : 1600), w = h * a, l = compose({ before: S.before, after: S.after, matrix: matrix(), crop, w: Math.round(w), h: Math.round(h) }); job.progress(.4); const [b, c] = await Promise.all([l.A, l.B].map(async x => dataURL(await encode(x, 'image/jpeg', .86)))); job.progress(.9);
    return [new Blob([sliderPage({ before: b, after: c, w, h, words: S.words, title: [S.words.before, S.words.after].filter(Boolean).join(' / ') || t('title'), lang: S.lang, codeHash: SLIDER_HASH })], { type: 'text/html' }), fileName('html'), 'text/html'];
  },
  async picture(job) { const [w, h] = outputSize(), c = sideBySide({ before: S.before, after: S.after, matrix: matrix(), aspect: aspect(), w, h, words: S.words, view: S.view, subject: subject(matrix()) }); if (!c) throw new Trouble('noRoom'); job.progress(.6); return [await encode(c, 'image/jpeg', .93), fileName('jpg'), 'image/jpeg']; },
};

async function save() {
  if (S.job || !layers) return; const job = S.job = { stop: false, heavy: S.kind === 'video' || S.kind === 'gif', progress(p) { $('save').style.setProperty('--done', p); $('saveWord').textContent = t('making', { n: Math.round(p * 100) }); } }, kind = S.kind; trouble(''); if (S.mode !== 'play') finish(); $('result').hidden = true; $('stop').hidden = !job.heavy; job.progress(0); controls();
  try {
    if (document.fonts?.load) await document.fonts.load('700 40px "Studio Label"').catch(() => {}); await nap(); const [blob, name, type] = await makers[kind](job); if (job.stop) throw Object.assign(Error('cancelled'), { code: 'cancelled' });
    S.file = new File([blob], name, { type }); const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 120000);
    $('resultNote').textContent = t('saved', { name, size: size(blob.size) }); let can = false; try { can = kind !== 'page' && !!navigator.canShare?.({ files: [S.file] }); } catch (_) { /* no sharing here */ } $('share').hidden = !can; $('copyCode').hidden = kind !== 'page'; $('copyCode').textContent = t('copyCode'); $('result').hidden = false;
  } catch (e) { trouble(e.code === 'cancelled' ? t('stopped') : e.code === 'no-encoder' ? t('noVideo') : e instanceof Trouble ? t(e.key, e.values) : t('failed', { why: e.message })); }
  finally { S.job = null; $('stop').hidden = true; $('save').style.setProperty('--done', 0); saveWord(); controls(); }
}
function saveWord() { if (!S.job) $('saveWord').textContent = t({ video: 'saveVideo', gif: 'saveGif', page: 'savePage', picture: 'savePicture' }[S.kind]); }

// ------------------------------------------------------------------ building the controls
function choices(root, group, list, face, chosen, pick) { for (const key of list) { const l = document.createElement('label'), i = document.createElement('input'), f = document.createElement('span'); l.className = 'pick'; l.dataset.pick = key; i.type = 'radio'; i.name = group; i.value = key; i.checked = key === chosen; i.addEventListener('change', () => pick(key)); if (group === 'effect') i.addEventListener('click', () => { if (S.mode !== 'play' || !S.playing) pick(key); }); f.className = 'face'; f.append(...face(key)); l.append(i, f); root.append(l); } }
const word = (tag = 'span') => { const e = document.createElement(tag); e.dataset.name = ''; return e; };

function furnish() {
  recall(); for (const [k, v] of Object.entries(LANGUAGES)) { const o = document.createElement('option'); o.value = k; o.textContent = v; $('language').append(o); }
  choices($('effects'), 'effect', EFFECTS, () => { const c = canvas(104, 130); return [c, word()]; }, S.effect, key => { S.effect = key; S.said = null; if (key !== 'scrub') S.path = null; if (S.mode !== 'play') finish(); if (layers) { reel = makeReel(layers, stage.width, stage.height); S.t = Math.max(0, reel.pause - .35); S.playing = !still.matches; playButton(); hint(); } remember(); });
  choices($('speed'), 'speed', Object.keys(SPEEDS), () => [word()], S.speed, key => { S.speed = key; if (layers) { reel = makeReel(layers, stage.width, stage.height); S.t = 0; } remember(); });
  choices($('shapes'), 'shape', Object.keys(SHAPES), key => { const s = SHAPES[key] || [3, 4], k = 34 / Math.max(...s), i = document.createElement('i'); i.style.width = s[0] * k + 'px'; i.style.height = s[1] * k + 'px'; return [i, word()]; }, S.shape, key => { S.shape = key; S.view = { ...PLAIN }; wave(); rebuild(); remember(); });
  choices($('kinds'), 'kind', KINDS, () => [word('b'), document.createElement('small')], S.kind, key => { const flip = (S.kind === 'picture') !== (key === 'picture'); S.kind = key; saveWord(); trouble(''); $('result').hidden = true; if (flip) { if (key === 'picture' && S.mode === 'scrub') setMode('play'); rebuild(); } remember(); });
  videoSupport(1080, 1350).then(ok => { if (ok) return; const i = $('kinds').querySelector('[value=video]'); i.disabled = true; i.closest('label').querySelector('small').textContent = t('videoNot'); if (S.kind === 'video') { S.kind = 'gif'; $('kinds').querySelector('[value=gif]').checked = true; saveWord(); } });
  $('effects').querySelectorAll('.pick').forEach((l, i) => { l.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse' && !still.matches) hovered = i; }); l.addEventListener('pointerleave', () => { hovered = -1; const q = thumbs[i]; if (q) { q.t = 0; q.r.draw(q.c.getContext('2d'), q.r.pause + q.r.length * .55); } }); });
  $('language').addEventListener('change', e => { speak(e.target.value); rebuild(); remember(); }); $('swap').addEventListener('click', () => { [S.before, S.after] = [S.after, S.before]; changed(); });
  for (const b of document.querySelectorAll('[data-sample]')) b.addEventListener('click', () => useSample(b.dataset.sample));
  for (const [slot, pick, side] of [['slotBefore', 'pickBefore', 'before'], ['slotAfter', 'pickAfter', 'after']]) { $(slot).addEventListener('click', () => $(pick).click()); $(pick).addEventListener('change', e => { const f = [...e.target.files]; e.target.value = ''; take(f, side); }); }
  $('auto').addEventListener('change', e => { S.auto = e.target.checked; S.hand = S.mode === 'hand' ? { x: 0, y: 0, turn: 0, zoom: 1 } : null; matchNote(); rebuild(); }); $('byHand').addEventListener('click', () => { S.hand = S.hand || { x: 0, y: 0, turn: 0, zoom: 1 }; matchNote(); setMode('hand'); stage.focus({ preventScroll: true }); if (!wide.matches && far()) go(false); });
  for (const b of document.querySelectorAll('[data-hand]')) b.addEventListener('click', () => { if (S.mode !== 'hand') return; const [what, by] = b.dataset.hand.split(','); if (what === 'turn') S.hand.turn += +by; else S.hand.zoom *= +by; repaint = true; });
  $('editReset').addEventListener('click', () => { if (S.mode === 'hand') { S.hand = { x: 0, y: 0, turn: 0, zoom: 1 }; repaint = true; } else { S.view = { ...PLAIN }; rebuild(); } });
  $('editDone').addEventListener('click', () => { trouble(''); finish(); });
  $('play').addEventListener('click', () => { if (S.mode !== 'play') setMode('play'); else { S.playing = !S.playing; playButton(); } }); $('seek').step = 'any'; $('seek').addEventListener('input', e => { S.playing = false; S.t = Math.min(e.target.value / 1000 * reel.seconds, reel.seconds - .001); repaint = true; playButton(); });
  $('scrubIt').addEventListener('click', () => { S.said = null; live = null; setMode('scrub'); }); $('mine').addEventListener('click', () => $(S.sample || !S.before ? 'pickBefore' : 'pickAfter').click()); $('frameIt').addEventListener('click', () => { setMode('frame'); build(); stage.focus({ preventScroll: true }); });
  let typing = 0; for (const [id, key] of [['word1', 'before'], ['word2', 'after'], ['wordBy', 'by']]) $(id).addEventListener('input', e => { S.words[key] = e.target.value; clearTimeout(typing); typing = setTimeout(() => { rebuild(); remember(); }, 160); });
  $('save').addEventListener('click', save); $('stop').addEventListener('click', () => { if (S.job) S.job.stop = true; }); $('share').addEventListener('click', () => navigator.share({ files: [S.file] }).catch(() => {}));
  $('copyCode').addEventListener('click', async () => { const a = aspect(), code = `<iframe src="${encodeURIComponent(S.file.name)}" title="${[S.words.before, S.words.after].filter(Boolean).join(' / ').replace(/["&<>]/g, '')}" loading="lazy" style="width:100%;aspect-ratio:${a.toFixed(4)};border:0"></iframe>`; try { await navigator.clipboard.writeText(code); } catch (_) { const x = document.createElement('textarea'); x.value = code; document.body.append(x); x.select(); document.execCommand('copy'); x.remove(); } $('copyCode').textContent = t('copied'); });
  const has = e => [...(e.dataTransfer?.types || [])].includes('Files'), over = e => e.target.closest?.('.slot'); addEventListener('dragover', e => { if (!has(e)) return; e.preventDefault(); for (const s of document.querySelectorAll('.slot')) s.classList.toggle('over', s === over(e)); }); addEventListener('dragleave', e => { if (!e.relatedTarget) for (const s of document.querySelectorAll('.slot')) s.classList.remove('over'); });
  addEventListener('drop', e => { if (!has(e)) return; e.preventDefault(); for (const s of document.querySelectorAll('.slot')) s.classList.remove('over'); const s = over(e); take(e.dataTransfer.files, s ? (s.id === 'slotAfter' ? 'after' : 'before') : undefined); });
  addEventListener('paste', e => { const f = [...(e.clipboardData?.files || [])].filter(x => x.type.startsWith('image/')); if (f.length) { e.preventDefault(); take(f); } });
  let resizing = 0, size = ''; addEventListener('resize', () => { clearTimeout(resizing); resizing = setTimeout(() => { const now = innerWidth + ' ' + (wide.matches ? innerHeight : tall()); if (now !== size) { size = now; rebuild(); } hop(); }, 120); });
  if ('ResizeObserver' in window) new ResizeObserver(() => $('panel').style.setProperty('--bar', $('go').offsetHeight + 'px')).observe($('go'));      // the last lines can be scrolled above the bar
  addEventListener('scroll', hop, { passive: true }); $('hop').addEventListener('click', () => go(!far())); document.fonts?.load?.('700 40px "Studio Label"').then(rebuild, () => {});
  // The full editor opens this page in a frame and hands over the two photos it is showing.
  addEventListener('message', async e => {
    if (e.source !== parent || e.source === window || !e.data || e.data.type !== 'studio:open') return; const { before, after, words, names, lang } = e.data; $('editorLink').hidden = true; if (!S.chose && speaks(lang)) speak(lang); if (!(before instanceof Blob) || !(after instanceof Blob)) return; const mine = ++latest;
    try { const a = await openPhoto(before, String(names?.[0] || 'before')), b = await openPhoto(after, String(names?.[1] || 'after')); if (mine !== latest) return; S.sample = null; S.before = a; S.after = b; for (const k of ['before', 'after', 'by']) if (typeof words?.[k] === 'string') S.words[k] = words[k].slice(0, 48); speak(S.lang); changed(); } catch (x) { trouble(x instanceof Trouble ? t(x.key, x.values) : t('failed', { why: x.message })); }
  });
  const framed = parent !== window; if (framed) parent.postMessage({ type: 'studio:ready' }, '*');
  // Escape goes one step back: out of a text field, out of adjusting, and at last back to the editor. While Chinese or Japanese is being typed, Escape
  // belongs to the input method.
  addEventListener('keydown', e => {
    if (e.key !== 'Escape' || e.defaultPrevented || e.isComposing || e.keyCode === 229) return;
    if (/^text$/.test(e.target.type || '')) e.target.blur(); else if (S.mode === 'hand' || S.mode === 'frame' || (S.mode === 'scrub' && !S.sample)) finish(); else if (framed) parent.postMessage({ type: 'studio:close' }, '*');
  });
  if (location.protocol === 'https:' && 'serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
}

furnish(); speak(S.lang); layout(); useSample(S.first).catch(() => {}); requestAnimationFrame(tick);
