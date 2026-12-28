// The moment itself: how the first picture turns into the second.
//
//   const reveal = new Reveal({ w, h, before, after, effect, path, focus, soap })
//   reveal.draw(ctx, t)       paints the picture at t seconds; reveal.seconds is the length
//
// The same t always gives the same picture, so the preview, the video and the GIF cannot differ.

import { canvas, dice, foamPuff, glint, soapBubble, sponge } from './sprites.js';

export const EFFECTS = ['foam', 'scrub', 'wipe', 'iris', 'fade'];
const LENGTH = { foam: 2.4, wipe: 1.7, iris: 1.5, fade: 1.1 };

const clamp = (v, a = 0, b = 1) => v < a ? a : v > b ? b : v;
const smooth = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
const glide = t => t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2;

// The way a sponge would go over the picture if nobody had shown it one: down in rows, never quite straight.
export function defaultPath() {
  const rnd = dice(99), out = [], ROWS = 6, SECONDS = 3.6;
  for (let i = 0; i <= 170; i++) { const u = i / 170, row = u * ROWS, side = row % 2 < 1 ? row % 1 : 1 - row % 1; out.push([.10 + .80 * smooth(0, 1, side) + (rnd() - .5) * .012, .10 + .80 * u + .035 * Math.sin(u * 40), u * SECONDS]); }
  return out;
}

// What somebody actually did with the mouse or a finger, made watchable: pauses cut, never longer than seven seconds.
export function tidyPath(points) {
  if (points.length < 4) return defaultPath();
  const out = []; let t = 0, last = null;
  for (const p of points) { if (last) t += p[3] ? .12 : clamp(p[2] - last[2], 0, .09); out.push([p[0], p[1], t, p[3] ? 1 : 0]); last = p; }
  const squeeze = t > 7 ? 7 / t : t < 1.2 ? 1.2 / Math.max(t, .05) : 1;
  return out.map(([x, y, s, jump]) => [x, y, s * squeeze, jump]);
}

export class Reveal {
  constructor({ w, h, before, after, tags = null, sign = null, effect = 'foam', path = null, focus = [.5, .5], soap = true, pace = 1, loop = true, sparkles = null }) {
    Object.assign(this, { w, h, before, after, tags, sign, effect, focus, soap, loop });
    this.path = path && path.length ? path : defaultPath();
    this.unit = Math.min(w, h); this.pause = .8 * pace; this.length = (effect === 'scrub' ? this.path[this.path.length - 1][2] + .5 : LENGTH[effect]) * pace; this.pace = pace;
    this.rest = 1.7 * pace; this.back = loop ? (effect === 'wipe' ? 1.0 : .55) * pace : 0; this.seconds = this.pause + this.length + this.rest + this.back;
    const rnd = dice(17);
    if (effect === 'foam' || effect === 'scrub') {
      this.puffs = [1, 2, 3, 4].map(s => foamPuff(s)); this.bubbles = [5, 6, 7].map(s => soapBubble(s));
      this.band = Array.from({ length: 190 }, (_, i) => ({ y: -.06 + 1.12 * ((i * .618034) % 1), x: (rnd() + rnd() + rnd() - 1.5) * .115 - .05, r: .034 + rnd() ** 1.8 * .062, s: i % 4, a: rnd() * 6.283, v: .5 + rnd() }));
      this.band.sort((a, b) => b.r - a.r);
      this.floating = Array.from({ length: 44 }, () => ({ y: rnd() * 1.1, x: -.04 - rnd() * .30, r: .010 + rnd() ** 2 * .036, s: rnd() * 3 | 0, a: rnd() * 6.283, up: .05 + rnd() * .16, life: .10 + rnd() * .22 }));
    }
    if (effect === 'scrub') {
      this.tool = sponge(); this.radius = .125; this.mask = canvas(w / 2, h / 2); this.layer = canvas(w, h); this.done = 0; this.stamp = this.softStamp();
      this.trail = []; this.since = 0; this.rnd = rnd; this.path.forEach((p, i) => this.lather(p, this.path[i - 1]));
    }
    this.glints = (sparkles || [[.30, .30], [.68, .22], [.50, .46], [.24, .62], [.76, .58], [.56, .78]]).map(([x, y], i) => ({ x, y, r: .045 + rnd() * .035, at: i * .11, turn: rnd() * .5 }));
  }

  softStamp() { const r = Math.max(8, Math.round(this.radius * this.unit / 2)), c = canvas(r * 2, r * 2), g = c.getContext('2d'), f = g.createRadialGradient(r, r, r * .55, r, r, r); f.addColorStop(0, 'rgba(0,0,0,1)'); f.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = f; g.fillRect(0, 0, r * 2, r * 2); return c; }

  // Leaves foam where the sponge has just been.
  lather(p, last) {
    if (last && !p[3]) this.since += Math.hypot((p[0] - last[0]) * this.w, (p[1] - last[1]) * this.h) / this.unit; if (this.since < .022) return; const { rnd, unit, w, h } = this; this.since = 0;
    for (let k = 0; k < 2; k++) this.trail.push({ x: p[0] + (rnd() - .5) * .19 * unit / w, y: p[1] + (rnd() - .5) * .17 * unit / h, t: p[2], r: .026 + rnd() ** 1.7 * .045, s: rnd() * 4 | 0, life: .55 + rnd() * .75, a: rnd() * 6.283 });
  }

  // The words, for reveals where they change over instead of being wiped with the photo. k = 0 Before, 1 After.
  label(g, k) { if (!this.tags) return; const a = 1 - smooth(.25, .5, k), b = smooth(.5, .75, k); if (a > 0) { g.globalAlpha = a; g.drawImage(this.tags[0], 0, 0, this.w, this.h); } if (b > 0) { g.globalAlpha = b; g.drawImage(this.tags[1], 0, 0, this.w, this.h); } g.globalAlpha = 1; }

  first(g) { g.drawImage(this.before, 0, 0, this.w, this.h); }
  second(g) { g.drawImage(this.after, 0, 0, this.w, this.h); }

  // How far along the reveal is at t: 0 = all before, 1 = all after.
  progress(t) { return clamp((t - this.pause) / this.length); }

  draw(g, t) {
    const { w, h } = this, end = this.pause + this.length, out = end + this.rest;
    g.save(); g.globalAlpha = 1; g.globalCompositeOperation = 'source-over';
    if (t < this.pause) { this.first(g); this.label(g, 0); }
    else if (t < end) this[this.effect](g, this.progress(t), t - this.pause);
    else if (t < out || !this.back) { const soapy = this.soap && (this.effect === 'foam' || this.effect === 'scrub'); this.second(g); if (soapy) this.shine(g, (t - end) / this.pace); this.label(g, 1); if (soapy) this.leftovers(g, t - end); }  // no sparkle in front of the words
    else if (this.effect === 'wipe') this.wipe(g, 1 - clamp((t - out) / this.back));
    else this.fade(g, 1 - clamp((t - out) / this.back));
    if (this.sign) g.drawImage(this.sign, 0, 0, w, h);
    g.restore();
  }

  fade(g, p) { this.first(g); g.globalAlpha = smooth(0, 1, p); this.second(g); g.globalAlpha = 1; this.label(g, p); }

  wipe(g, p) {
    const { w, h, unit } = this, x = glide(p) * w; this.first(g); if (this.tags) g.drawImage(this.tags[0], 0, 0, w, h);
    if (x > 0) { g.save(); g.beginPath(); g.rect(0, 0, x, h); g.clip(); this.second(g); if (this.tags) g.drawImage(this.tags[1], 0, 0, w, h); g.restore(); }
    const shown = smooth(0, .03, p) * smooth(1, .97, p); if (!shown) return;
    const line = Math.max(2, unit * .0055), r = unit * .042; g.globalAlpha = shown; g.shadowColor = 'rgba(0,0,0,.45)'; g.shadowBlur = unit * .02; g.fillStyle = '#fff'; g.fillRect(x - line / 2, 0, line, h);
    g.beginPath(); g.arc(x, h / 2, r, 0, Math.PI * 2); g.fill(); g.shadowColor = 'transparent'; g.strokeStyle = '#1a2150'; g.lineWidth = Math.max(1.5, unit * .006); g.lineCap = g.lineJoin = 'round';
    for (const s of [-1, 1]) { g.beginPath(); g.moveTo(x + s * r * .28, h / 2 - r * .30); g.lineTo(x + s * r * .58, h / 2); g.lineTo(x + s * r * .28, h / 2 + r * .30); g.stroke(); }
    g.globalAlpha = 1;
  }

  iris(g, p) {
    const { w, h, unit, focus } = this, x = focus[0] * w, y = focus[1] * h, far = Math.max(...[[0, 0], [w, 0], [0, h], [w, h]].map(c => Math.hypot(c[0] - x, c[1] - y))), r = glide(p) * far * 1.02;
    this.first(g); g.save(); g.beginPath(); g.arc(x, y, Math.max(.1, r), 0, Math.PI * 2); g.clip(); this.second(g); g.restore(); this.label(g, p);
    g.globalAlpha = smooth(0, .06, p) * smooth(1, .85, p); g.strokeStyle = '#fff'; g.lineWidth = Math.max(2, unit * .008); g.shadowColor = 'rgba(0,0,0,.4)'; g.shadowBlur = unit * .02; g.beginPath(); g.arc(x, y, Math.max(.1, r), 0, Math.PI * 2); g.stroke(); g.globalAlpha = 1; g.shadowColor = 'transparent';
  }

  puff(g, sprite, x, y, r) { g.drawImage(sprite, x - r, y - r, r * 2, r * 2); }

  foam(g, p, s) {
    const { w, h, unit } = this, front = (-.24 + 1.50 * (p * .55 + smooth(0, 1, p) * .45)) * w, wave = y => (Math.sin(y * 7.1 + s * 1.7) * .020 + Math.sin(y * 15.3 - s * 2.3) * .011) * w;
    this.first(g); if (this.tags) g.drawImage(this.tags[0], 0, 0, w, h);
    g.save(); g.beginPath(); g.moveTo(-2, -2); for (let i = 0; i <= 24; i++) { const y = i / 24; g.lineTo(front - .055 * w + wave(y), y * h); } g.lineTo(-2, h + 2); g.closePath(); g.clip(); this.second(g); if (this.tags) g.drawImage(this.tags[1], 0, 0, w, h);
    const wet = g.createLinearGradient(front - .34 * w, 0, front - .04 * w, 0); wet.addColorStop(0, 'rgba(255,255,255,0)'); wet.addColorStop(.75, 'rgba(255,255,255,.16)'); wet.addColorStop(1, 'rgba(255,255,255,.30)'); g.fillStyle = wet; g.fillRect(front - .34 * w, 0, .34 * w, h); g.restore();
    if (!this.soap) return;
    g.shadowColor = 'rgba(30,50,110,.20)'; g.shadowBlur = unit * .012; g.shadowOffsetX = unit * .006;
    for (const b of this.band) { const swell = 1 + .10 * Math.sin(s * 5 * b.v + b.a); this.puff(g, this.puffs[b.s], front + b.x * w + wave(b.y) + Math.cos(s * 3 * b.v + b.a) * unit * .008, b.y * h + Math.sin(s * 3.4 * b.v + b.a) * unit * .010, b.r * unit * swell); }
    g.shadowColor = 'transparent'; g.shadowOffsetX = 0;
    for (const b of this.floating) { const x = front + b.x * w, since = clamp((front - .06 * w - x) / w + b.life * .2, 0, 1), show = smooth(0, .03, since) * (1 - smooth(b.life, b.life + .03, since)); if (show <= 0) continue; const pop = 1 + smooth(b.life, b.life + .03, since) * .5; g.globalAlpha = show; this.puff(g, this.bubbles[b.s], x + Math.sin(s * 2 + b.a) * unit * .012, (b.y - b.up * since * 2.2) * h, b.r * unit * pop); }
    g.globalAlpha = 1;
  }

  scrubMask(s) {
    const { mask, w, h, path } = this, g = mask.getContext('2d');
    if (s < this.maskTime) { g.clearRect(0, 0, mask.width, mask.height); this.done = 0; }
    this.maskTime = s; const r = this.stamp.width / 2, gap = r * .32;
    for (; this.done < path.length && path[this.done][2] <= s; this.done++) {
      const p = path[this.done], q = this.done && !p[3] ? path[this.done - 1] : p, dx = (p[0] - q[0]) * w / 2, dy = (p[1] - q[1]) * h / 2, n = Math.max(1, Math.ceil(Math.hypot(dx, dy) / gap));
      for (let k = 1; k <= n; k++) g.drawImage(this.stamp, q[0] * w / 2 + dx * k / n - r, q[1] * h / 2 + dy * k / n - r);
    }
    return mask;
  }

  at(s) { const { path } = this; let i = 0; while (i < path.length - 1 && path[i + 1][2] <= s) i++; const a = path[i], b = path[Math.min(path.length - 1, i + 1)], u = b[2] > a[2] && !b[3] ? clamp((s - a[2]) / (b[2] - a[2])) : 0; return [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, b[0] - a[0], b[1] - a[1]]; }

  scrub(g, p, real) {
    const s = real / this.pace, last = this.path[this.path.length - 1][2]; this.scrubbed(g, s, smooth(last - .05, last + .45, s), s < last + .02 ? this.at(s) : null, clamp((last + .30 - s) / .30));
  }

  // One moment of scrubbing. The live version in the app calls this too, with the hand that is really there.
  scrubbed(g, s, finish, hand, handShown = 1) {
    const { w, h, layer, unit } = this, l = layer.getContext('2d'), mask = this.scrubMask(s);
    this.first(g);
    l.globalCompositeOperation = 'source-over'; l.clearRect(0, 0, w, h); l.drawImage(mask, 0, 0, w, h); if (finish > 0) { l.globalAlpha = finish; l.fillRect(0, 0, w, h); l.globalAlpha = 1; }
    l.globalCompositeOperation = 'source-in'; l.drawImage(this.after, 0, 0, w, h); g.drawImage(layer, 0, 0); this.label(g, finish);
    if (!this.soap) return;
    for (const b of this.trail) {
      const age = s - b.t; if (age < 0 || age > b.life) continue;
      const grow = smooth(0, .14, age), gone = smooth(b.life * .55, b.life, age); g.globalAlpha = 1 - gone; this.puff(g, this.puffs[b.s], b.x * w + Math.sin(age * 5 + b.a) * unit * .005, b.y * h + age * unit * .012, b.r * unit * grow * (1 - .35 * gone));
      if (b.r > .055 && gone > 0) { g.globalAlpha = smooth(0, .3, gone) * (1 - smooth(.7, 1, gone)) * .9; this.puff(g, this.bubbles[b.s % 3], b.x * w, (b.y - gone * .05) * h, b.r * unit * .5); }
    }
    g.globalAlpha = 1;
    if (hand && handShown > 0) this.hand(g, hand[0], hand[1], handShown);
  }

  hand(g, x, y, shown = 1) { const size = .27 * this.unit, high = size * this.tool.height / this.tool.width; g.save(); g.globalAlpha = shown; g.drawImage(this.tool, x * this.w - size / 2, y * this.h - high / 2, size, high); g.restore(); }

  leftovers(g, s) {                                     // a few last bubbles, so the soap does not vanish between two frames
    if (this.effect !== 'foam') return; const { w, h, unit } = this;
    for (const b of this.floating) { const life = .25 + b.life * 2.2, show = 1 - smooth(life - .12, life, s); if (b.r < .016 || show <= 0) continue; g.globalAlpha = show; this.puff(g, this.bubbles[b.s], (.98 + b.x * .95) * w + Math.sin(s * 2 + b.a) * unit * .012, (b.y - b.up * s * .9) * h, b.r * unit * (1 + (1 - show) * .5)); }
    g.globalAlpha = 1;
  }

  shine(g, s) { const { w, h, unit } = this; for (const k of this.glints) { const u = (s - .08 - k.at) / .75; if (u <= 0 || u >= 1) continue; glint(g, k.x * w, k.y * h, k.r * unit * Math.sin(u * Math.PI) ** .7, k.turn + u * .7, Math.min(1, Math.sin(u * Math.PI) * 1.6)); } }
}

// The same thing while it happens: somebody is holding the sponge right now.
export class LiveScrub extends Reveal {
  constructor(options, map) { super({ ...options, effect: 'scrub', path: [[-9, -9, 0, 1]] }); this.path = []; this.map = map; this.seen = new Uint8Array(map.d.length); this.total = map.d.reduce((s, v) => s + v * v, 0) || 1; this.clean = 0; this.holding = false; this.finished = null; }

  press(x, y, s) { this.holding = true; this.add([x, y, s, 1]); }
  drag(x, y, s) { if (this.holding && this.finished === null) this.add([x, y, s, 0]); }
  release() { this.holding = false; }

  add(p) {
    if (this.finished !== null) return; const last = this.path[this.path.length - 1]; if (last && !p[3] && Math.hypot(p[0] - last[0], p[1] - last[1]) < .004) return;
    this.path.push(p); this.lather(p, last); const { cols, rows, d } = this.map, rx = this.radius * this.unit / this.w, ry = this.radius * this.unit / this.h, steps = last && !p[3] ? Math.ceil(Math.hypot((p[0] - last[0]) / rx, (p[1] - last[1]) / ry) * 2) || 1 : 1;
    for (let k = 1; k <= steps; k++) { const x = p[3] || !last ? p[0] : last[0] + (p[0] - last[0]) * k / steps, y = p[3] || !last ? p[1] : last[1] + (p[1] - last[1]) * k / steps; for (let j = Math.max(0, Math.floor((y - ry) * rows)); j < Math.min(rows, (y + ry) * rows); j++) for (let i = Math.max(0, Math.floor((x - rx) * cols)); i < Math.min(cols, (x + rx) * cols); i++) { const c = j * cols + i; if (!this.seen[c] && (((i + .5) / cols - x) / rx) ** 2 + (((j + .5) / rows - y) / ry) ** 2 < .9) { this.seen[c] = 1; this.clean += d[c] * d[c] / this.total; } } }
  }

  // Paints this very moment and says whether everything that was dirty is gone. Nobody has to hunt for the last speck.
  now(g, s, hand) {
    if (this.finished === null && this.clean > .88) { this.finished = s; this.holding = false; } const over = this.finished === null ? -1 : s - this.finished;
    g.save(); if (over < .6) { this.trail = this.trail.filter(b => s - b.t < b.life); this.scrubbed(g, s, over < 0 ? 0 : smooth(0, .5, over), hand, over < 0 ? 1 : 1 - clamp(over / .3)); } else { this.second(g); this.label(g, 1); }
    if (over >= 0) this.shine(g, over - .25); if (this.sign) g.drawImage(this.sign, 0, 0, this.w, this.h); g.restore(); return over;
  }
}
