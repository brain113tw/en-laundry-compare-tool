/** Puts studio.html together from studio/src and studio/assets. No packages needed.
 *
 *   node tools/build_studio.mjs            write studio.html
 *   node tools/build_studio.mjs --check    fail if studio.html is not exactly what the sources give
 *
 * Every module keeps its own scope: `import { a } from './b.js'` becomes `const { a } = b`. Nothing is minified, so that
 * "view source" on the finished page shows the same code as this repository.
 */
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import vm from 'node:vm';

const at = p => new URL('../' + p, import.meta.url), text = p => readFileSync(at(p), 'utf8').replace(/\r\n/g, '\n'), base64 = p => readFileSync(at(p)).toString('base64');
const hash = s => `sha256-${createHash('sha256').update(s, 'utf8').digest('base64')}`, name = file => file.replace(/\.js$/, '').replace(/\W/g, '_') + '_js';

function moduleCode(file) {
  const source = text('studio/src/' + file), names = [...source.matchAll(/^export (?:async )?(?:function|class|const|let) ([\w$]+)/gm)].map(m => m[1]);
  const body = source.replace(/^import \{([^}]*)\} from '\.\/([\w.-]+)';\n/gm, (_, list, from) => `const {${list.replace(/ as /g, ': ')}} = ${name(from)};\n`).replace(/^export /gm, '');
  if (/^import /m.test(body)) throw Error(`${file}: only "import { ... } from './file.js';" on one line is understood`);
  return `// ==== ${file}\nconst ${name(file)} = (() => {\n${body.trimEnd()}\nreturn { ${names.join(', ')} };\n})();\n`;
}

// The three alignment modules go into one function whose text can also be handed to a worker.
const LINE_UP = ['matrix.js', 'outline.js', 'align.js'], REST = ['sprites.js', 'reveal.js', 'compose.js', 'gif.js', 'mp4.js', 'video.js', 'embed.js', 'heic.js', 'i18n.js', 'app.js'];
const { SLIDER_CODE } = await import(at('studio/src/embed.js'));
let script = `'use strict';\n(() => {\nconst lineUpTools = () => {\n'use strict';\n${LINE_UP.map(moduleCode).join('\n')}return { ${LINE_UP.map(name).join(', ')} };\n};\nconst { ${LINE_UP.map(name).join(', ')} } = lineUpTools();\n\n${REST.map(moduleCode).join('\n')}})();\n`;
script = script.replace('SLIDER_HASH_HERE', hash(SLIDER_CODE));
// Text that would end or change the way a browser reads an inline script.
script = script.replace(/<\/(script)/gi, '<\\/$1').replace(/<(script)/gi, '<\\$1').replace(/<!--/g, '<\\!--');
new vm.Script(script, { filename: 'studio.html' });

const SAMPLES = ['bear', 'patio'].filter(s => existsSync(at(`studio/assets/${s}-before.webp`))), known = JSON.parse(text('studio/assets/samples.json')), samples = JSON.stringify(Object.fromEntries(SAMPLES.map(s => [s, { ...Object.fromEntries(['before', 'after'].map(k => [k, 'data:image/webp;base64,' + base64(`studio/assets/${s}-${k}.webp`)])), found: known[s] }])));
const style = text('studio/src/style.css').replace('{{font}}', () => 'data:font/woff2;base64,' + base64('studio/assets/label.woff2')).trimEnd();
const icon = 'data:image/svg+xml,' + encodeURIComponent(text('studio/assets/icon.svg').replace(/\n\s*/g, ' ').trim()).replace(/%20/g, ' ').replace(/%3D/g, '=').replace(/%3A/g, ':').replace(/%2F/g, '/').replace(/%2C/g, ',');
const policy = ["default-src 'none'", `script-src '${hash(script)}'`, `style-src '${hash(style)}'`, 'img-src data: blob:', 'font-src data:', "worker-src 'self' blob:", "frame-src 'self'", "connect-src 'none'", "base-uri 'none'", "form-action 'none'"].join('; ');
const parts = { policy, icon, style, samples, script }, page = text('studio/src/template.html').replace(/\{\{(\w+)\}\}/g, (all, key) => { if (!(key in parts)) throw Error('template: unknown part ' + all); return parts[key]; });

if (process.argv.includes('--check')) {
  if (!existsSync(at('studio.html')) || text('studio.html') !== page) { console.error('studio.html is not what studio/src gives. Run: node tools/build_studio.mjs'); process.exit(1); }
  console.log(`studio.html matches its sources (${(page.length / 1024).toFixed(0)} KB, script ${(script.length / 1024).toFixed(0)} KB).`);
} else { writeFileSync(at('studio.html'), page); console.log(`studio.html written: ${(page.length / 1024).toFixed(0)} KB, of which script ${(script.length / 1024).toFixed(0)} KB and samples ${(samples.length / 1024).toFixed(0)} KB.`); }
