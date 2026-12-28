// A before/after slider as one HTML file that needs nothing else: no library, no server. It says who made it only where visitors do not see it.
// Both photos are inside it. Works with a mouse, a finger and the arrow keys.

export const SLIDER_CODE = `const box=document.querySelector('.ba'),range=box.querySelector('input'),set=v=>{v=Math.max(0,Math.min(100,v));range.value=v;box.style.setProperty('--p',v+'%')};
let held=false,still=matchMedia('(prefers-reduced-motion: reduce)').matches;
const at=e=>{const r=box.getBoundingClientRect();set((e.clientX-r.left)/r.width*100)};
box.addEventListener('pointerdown',e=>{held=still=true;box.setPointerCapture(e.pointerId);at(e);range.focus({preventScroll:true})});
box.addEventListener('pointermove',e=>held&&at(e));
for(const n of ['pointerup','pointercancel'])box.addEventListener(n,()=>held=false);
box.addEventListener('mousedown',e=>e.preventDefault());
range.addEventListener('input',()=>{still=true;set(+range.value)});
const t0=performance.now();(function hello(t){const u=(t-t0)/2600;if(still||u>1)return;if(u>0)set(50+22*Math.sin(u*Math.PI*2)*(1-u));requestAnimationFrame(hello)})(t0);`;

const safe = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

export function sliderPage({ before, after, w, h, words, title, lang, codeHash }) {
  for (const src of [before, after]) if (!/^data:image\/(jpeg|webp|png);base64,[A-Za-z0-9+/=]+$/.test(src)) throw Error('slider: photos must be data URLs');
  const ratio = `${Math.round(w)}/${Math.round(h)}`, name = [words.before, words.after].filter(Boolean).join(' / ') || title;
  return `<!doctype html>
<html lang="${safe(lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src '${codeHash}'; base-uri 'none'; form-action 'none'">
<meta name="generator" content="Before/After Studio, https://github.com/brain113tw/en-laundry-compare-tool">
<title>${safe(title)}</title>
<!--
  To put this on your own website, upload this file next to your pages and add:
  <iframe src="THIS-FILE.html" title="${safe(title)}" loading="lazy" style="width:100%;aspect-ratio:${ratio};border:0"></iframe>
-->
<style>
html,body{margin:0;height:100%;background:#f3f4f8}
body{display:grid;place-items:center}
.ba{--p:50%;position:relative;width:min(100vw,calc(100vh*${ratio}));aspect-ratio:${ratio};overflow:hidden;cursor:ew-resize;touch-action:pan-y;user-select:none;-webkit-user-select:none}
.ba img{position:absolute;inset:0;width:100%;height:100%;display:block;pointer-events:none}
.ba .first{clip-path:inset(0 calc(100% - var(--p)) 0 0)}
.ba b{position:absolute;top:4%;padding:.45em .95em;border-radius:99px;font:700 clamp(12px,2.6vw,17px)/1 system-ui,sans-serif;pointer-events:none}
.ba .one{left:4%;background:#161c3d;color:#fff}.ba .two{right:4%;background:#fff;color:#161c3d}
.ba p{position:absolute;left:4%;right:4%;bottom:4%;margin:0;color:#fff;font:600 clamp(11px,2.2vw,15px)/1.1 system-ui,sans-serif;text-shadow:0 0 .6em #000a,0 0 .15em #000a;pointer-events:none}
.ba i{position:absolute;top:0;bottom:0;left:var(--p);width:3px;margin-left:-1.5px;background:#fff;box-shadow:0 0 10px #0006;pointer-events:none}
.ba i::after{content:"";position:absolute;top:50%;left:50%;width:44px;height:44px;margin:-22px;border-radius:50%;background:#fff url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 44 44' fill='none' stroke='%23161c3d' stroke-width='3' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M17 15l-7 7 7 7M27 15l7 7-7 7'/%3E%3C/svg%3E") center/100%;box-shadow:0 2px 10px #0005}
.ba input{position:absolute;inset:auto 0 0 0;width:100%;height:1px;margin:0;opacity:0;pointer-events:none}
.ba:has(input:focus-visible) i::after{outline:3px solid #4d74f2;outline-offset:3px}
</style>
</head>
<body>
<div class="ba">
<img src="${after}" alt="${safe(words.after || 'After')}">
<img class="first" src="${before}" alt="${safe(words.before || 'Before')}">
${words.before ? `<b class="one">${safe(words.before)}</b>` : ''}${words.after ? `<b class="two">${safe(words.after)}</b>` : ''}${words.by ? `<p>${safe(words.by)}</p>` : ''}<i></i>
<input type="range" min="0" max="100" step="0.5" value="50" aria-label="${safe(name)}">
</div>
<script>${SLIDER_CODE}</script>
</body>
</html>
`;
}
