// Lines up every pair that make_pairs.py made and compares the answers with the truth. See there for how to run it.
import { spawn } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { availableParallelism } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { align, grey } from '../../../studio/src/align.js';
import { apply, describe } from '../../../studio/src/matrix.js';

const [folder, part, parts] = process.argv.slice(2), manifest = JSON.parse(readFileSync(join(folder, 'manifest.json')));
const read = name => { const b = readFileSync(join(folder, name)), w = b.readUInt32LE(0), h = b.readUInt32LE(4); return grey(b.subarray(8), w, h); };

// How far the middle and the corners of the picture end up from where they belong, on average, in pixels of a 640 pixel picture.
function distance(found, truth, a, b) { let sum = 0, n = 0; for (let y = .1; y < 1; y += .1) for (let x = .1; x < 1; x += .1) { const p = [x * a.w, y * a.h], q = apply(truth, p); if (q[0] < 0 || q[1] < 0 || q[0] > b.w || q[1] > b.h) continue; const z = apply(found, p); sum += Math.hypot(z[0] - q[0], z[1] - q[1]); n++; } return sum / n; }

if (part !== undefined) {
  for (const m of manifest.filter((_, i) => i % parts == part)) { const a = read(m.a), b = read(m.b), t = performance.now(), r = align(a, b), ms = performance.now() - t, d = r.matrix && describe(r.matrix, a.w, a.h); console.log(JSON.stringify({ name: m.name, kind: m.kind, ok: r.ok, by: r.by, why: r.why, perspective: r.perspective, points: r.points.length, off: m.truth && r.matrix ? distance(r.matrix, m.truth, a, b) : null, turn: d && d.angle * 180 / Math.PI, zoom: d && d.scale, ms })); }
} else {
  const lanes = Math.min(4, availableParallelism()), texts = await Promise.all(Array.from({ length: lanes }, (_, i) => new Promise((ok, no) => { const p = spawn(process.execPath, [fileURLToPath(import.meta.url), folder, i, lanes], { stdio: ['ignore', 'pipe', 'inherit'] }); let s = ''; p.stdout.on('data', d => { s += d; }); p.on('close', c => c ? no(Error('part ' + i + ' failed')) : ok(s)); })));
  const all = texts.join('').trim().split('\n').map(l => JSON.parse(l)), of = kind => all.filter(r => r.kind === kind), middle = list => { const s = [...list].sort((x, y) => x - y); return s.length ? s[s.length >> 1] : NaN; }, known = of('known'), right = known.filter(r => r.ok && r.off < 4), wrong = known.filter(r => r.ok && !(r.off < 4)), refused = known.filter(r => !r.ok), fooled = of('unrelated').filter(r => r.ok);
  console.log(`known answer    ${right.length} of ${known.length} right, usually off by ${middle(right.map(r => r.off)).toFixed(2)} px, at worst ${Math.max(...right.map(r => r.off)).toFixed(2)} px; ${wrong.length} wrong, ${refused.length} refused${refused.length ? ' (' + refused.map(r => r.name).join(', ') + ')' : ''}`);
  console.log(`unrelated       ${fooled.length} of ${of('unrelated').length} wrongly accepted${fooled.length ? ' (' + fooled.map(r => r.name).join(', ') + ')' : ''}`);
  for (const r of of('real')) console.log(`${r.name.padEnd(15)} ${r.ok ? `lined up by ${r.by}: turned ${r.turn.toFixed(1)} degrees, size ${(r.zoom * 100).toFixed(1)} %${r.perspective ? ', with perspective' : ''}` : 'refused: ' + r.why}`);
  console.log(`time per pair   ${Math.round(middle(all.map(r => r.ms)))} ms (${lanes} at a time)`); if (wrong.length || fooled.length) process.exitCode = 1;
}
