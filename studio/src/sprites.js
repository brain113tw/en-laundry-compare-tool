// Everything soapy, drawn with code: foam, bubbles, a sponge and a sparkle. Each function returns a small canvas that is stamped many times.

export function dice(seed) {                          // repeatable random numbers, so a video looks the same as its preview
  return () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
}

export function canvas(w, h) { const c = document.createElement('canvas'); c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h)); return c; }

function disc(size, paint) { const c = canvas(size, size), g = c.getContext('2d'); g.translate(size / 2, size / 2); g.scale(size / 2, size / 2); paint(g); return c; }
const circle = (g, x, y, r) => { g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); };

export function foamPuff(seed, size = 220) {
  const rnd = dice(seed);
  return disc(size, g => {
    const base = g.createRadialGradient(-.28, -.34, .05, 0, 0, .99);
    base.addColorStop(0, '#ffffff'); base.addColorStop(.62, '#f3f8ff'); base.addColorStop(.88, 'rgba(205,223,246,.96)'); base.addColorStop(.97, 'rgba(184,207,238,.72)'); base.addColorStop(1, 'rgba(184,207,238,0)');
    g.fillStyle = base; circle(g, 0, 0, .99); g.fill();
    for (let i = 0; i < 120; i++) {
      const a = rnd() * Math.PI * 2, d = Math.sqrt(rnd()) * .86, r = .025 + rnd() ** 2.4 * .13, x = Math.cos(a) * d, y = Math.sin(a) * d;
      if (d + r > .95) continue;
      const in_ = g.createRadialGradient(x - r * .3, y - r * .3, r * .1, x, y, r); in_.addColorStop(0, 'rgba(255,255,255,.55)'); in_.addColorStop(.75, 'rgba(212,228,248,.30)'); in_.addColorStop(1, 'rgba(150,182,226,.55)');
      g.fillStyle = in_; circle(g, x, y, r); g.fill(); g.strokeStyle = 'rgba(255,255,255,.9)'; g.lineWidth = .010; g.stroke();
      if (r > .05) { g.fillStyle = 'rgba(255,255,255,.95)'; circle(g, x - r * .38, y - r * .42, r * .16); g.fill(); }
    }
  });
}

export function soapBubble(seed, size = 200) {
  const rnd = dice(seed), turn = rnd() * Math.PI * 2;
  return disc(size, g => {
    const film = g.createRadialGradient(0, 0, .5, 0, 0, .97); film.addColorStop(0, 'rgba(255,255,255,.02)'); film.addColorStop(.72, 'rgba(235,245,255,.12)'); film.addColorStop(.93, 'rgba(255,255,255,.42)'); film.addColorStop(.985, 'rgba(255,255,255,.92)'); film.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = film; circle(g, 0, 0, .98); g.fill();
    g.lineCap = 'round';
    for (const [from, length, tone, width] of [[0, 1.5, 'rgba(255,140,205,.55)', .085], [1.6, 1.3, 'rgba(120,225,255,.60)', .095], [3.0, 1.0, 'rgba(255,240,140,.50)', .075], [4.2, 1.5, 'rgba(150,170,255,.50)', .085]]) { g.strokeStyle = tone; g.lineWidth = width; g.beginPath(); g.arc(0, 0, .86, turn + from, turn + from + length); g.stroke(); }
    g.fillStyle = 'rgba(255,255,255,.95)'; g.save(); g.rotate(-.75); g.beginPath(); g.ellipse(0, -.62, .24, .085, 0, 0, Math.PI * 2); g.fill(); g.restore(); circle(g, .46, .50, .055); g.fill();
  });
}

export function sponge(size = 420) {
  const c = canvas(size, size * .78), g = c.getContext('2d'), rnd = dice(41); g.scale(size, size);
  const block = (x, y, w, h, r) => { g.beginPath(); g.roundRect ? g.roundRect(x, y, w, h, r) : g.rect(x, y, w, h); };
  g.shadowColor = 'rgba(20,26,60,.35)'; g.shadowBlur = size * .05; g.shadowOffsetY = size * .035;
  g.translate(.5, .39); g.rotate(-.16); g.translate(-.5, -.39);
  const body = g.createLinearGradient(0, .12, 0, .66); body.addColorStop(0, '#ffe07a'); body.addColorStop(.55, '#ffcb3d'); body.addColorStop(1, '#eaa51c'); g.fillStyle = body; block(.09, .12, .82, .52, .10); g.fill();
  g.shadowColor = 'transparent'; g.save(); block(.09, .12, .82, .52, .10); g.clip();
  const pad = g.createLinearGradient(0, .12, 0, .27); pad.addColorStop(0, '#4d74f2'); pad.addColorStop(1, '#2444c4'); g.fillStyle = pad; g.fillRect(.09, .10, .82, .155);
  for (let i = 0; i < 230; i++) { g.fillStyle = rnd() < .5 ? 'rgba(255,255,255,.17)' : 'rgba(10,20,90,.20)'; g.fillRect(.09 + rnd() * .82, .10 + rnd() * .15, .004 + rnd() * .012, .004); }
  for (let i = 0; i < 46; i++) { const x = .11 + rnd() * .78, y = .30 + rnd() * .32, r = .010 + rnd() ** 2 * .034; g.fillStyle = 'rgba(190,120,8,.50)'; g.beginPath(); g.ellipse(x, y, r * 1.25, r, rnd() * 3, 0, Math.PI * 2); g.fill(); g.strokeStyle = 'rgba(255,240,180,.75)'; g.lineWidth = .005; g.beginPath(); g.ellipse(x, y + r * .18, r * 1.2, r * .95, 0, .25, Math.PI - .25); g.stroke(); }
  const light = g.createLinearGradient(.09, 0, .91, 0); light.addColorStop(0, 'rgba(255,255,255,.32)'); light.addColorStop(.35, 'rgba(255,255,255,0)'); light.addColorStop(1, 'rgba(120,60,0,.20)'); g.fillStyle = light; g.fillRect(0, 0, 1, 1); g.restore();
  return c;
}

// A four-pointed glint, one unit in radius, painted straight onto the frame.
export function glint(g, x, y, r, turn, strength) {
  g.save(); g.translate(x, y); g.rotate(turn); g.globalAlpha *= strength;
  const halo = g.createRadialGradient(0, 0, 0, 0, 0, r * .9); halo.addColorStop(0, 'rgba(255,255,255,.75)'); halo.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = halo; circle(g, 0, 0, r * .9); g.fill();
  g.fillStyle = '#fff'; g.beginPath(); for (let i = 0; i < 4; i++) { const a = i * Math.PI / 2, b = a + Math.PI / 4; g[i ? 'lineTo' : 'moveTo'](Math.cos(a) * r, Math.sin(a) * r); g.quadraticCurveTo(0, 0, Math.cos(b + Math.PI / 4) * r, Math.sin(b + Math.PI / 4) * r); } g.closePath(); g.fill(); g.restore();
}
