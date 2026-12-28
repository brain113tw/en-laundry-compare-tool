/** Turns docs/USER_GUIDE.md into the printable docs/USER_GUIDE.html, so that both always say the same.
 *
 *   node tools/build_guide.mjs            writes docs/USER_GUIDE.html
 *   node tools/build_guide.mjs --pdf      and docs/USER_GUIDE.pdf (needs Playwright with Chromium)
 *   node tools/build_guide.mjs --check    fails if the committed HTML is out of date
 *
 * Understands just the Markdown the guide uses: headings, paragraphs, lists, tables, pictures with a caption, `code`, **bold**, links.
 */
import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';

const docs = new URL('../docs/', import.meta.url), lines = readFileSync(new URL('USER_GUIDE.md', docs), 'utf8').replace(/\r\n?/g, '\n').split('\n');
const safe = s => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const inline = s => safe(s).split(/(`[^`]+`)/).map(p => p.startsWith('`') && p.length > 1 ? `<code>${p.slice(1, -1)}</code>` : p.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>').replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, '<a href="$2">$1</a>')).join('');

const out = []; let i = 0, title = '';
const take = test => { const got = []; while (i < lines.length && test(lines[i])) got.push(lines[i++]); return got; }, cells = l => l.replace(/^\||\|\s*$/g, '').split('|').map(c => inline(c.trim()));
while (i < lines.length) {
  const l = lines[i]; let m;
  if (!l.trim()) i++;
  else if ((m = l.match(/^(#{1,3}) (.+)$/))) { out.push(`<h${m[1].length}>${inline(m[2])}</h${m[1].length}>`); if (!title) title = m[2]; i++; }
  else if (/^---+$/.test(l)) { out.push('<hr>'); i++; }
  else if ((m = l.match(/^!\[([^\]]*)\]\(([^)\s]+)(?: "([^"]*)")?\)$/))) { out.push(`<figure><img src="${safe(m[2])}" alt="${safe(m[1])}">${m[3] ? `<figcaption class="cap">${inline(m[3])}</figcaption>` : ''}</figure>`); i++; }
  else if (/^- /.test(l)) out.push(`<ul>${take(x => /^- /.test(x)).map(x => `<li>${inline(x.slice(2))}</li>`).join('')}</ul>`);
  else if (/^\d+\. /.test(l)) out.push(`<ol>${take(x => /^\d+\. /.test(x)).map(x => `<li>${inline(x.replace(/^\d+\. /, ''))}</li>`).join('')}</ol>`);
  else if (/^\|/.test(l)) { const [head, , ...rows] = take(x => /^\|/.test(x)); out.push(`<table><thead><tr>${cells(head).map(c => `<th>${c}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${cells(r).map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`); }
  else if (/^(#|>|```|\s)/.test(l)) throw Error(`Line ${i + 1} uses Markdown this script does not know: ${l}`);
  else out.push(`<p>${inline(take(x => x.trim() && !/^(#|- |\d+\. |\||!\[|---)/.test(x)).join(''))}</p>`);
}
const css = 'body{max-width:980px;margin:32px auto;padding:0 24px;font:15px/1.85 "Segoe UI","Microsoft JhengHei","PingFang TC","Noto Sans TC",sans-serif;color:#243c33;background:#f5f8f6}main{padding:32px 42px;background:white;border:1px solid #dbe7df;border-radius:14px}h1{font-size:28px;border-bottom:3px solid #17634c;padding-bottom:16px;color:#164d3c}h2{font-size:20px;margin-top:32px;color:#17634c}h3{font-size:17px}table{width:100%;border-collapse:collapse;font-size:13px}th,td{border:1px solid #dbe4de;padding:9px;text-align:left}th{background:#ecf5ef}figure{margin:18px 0}img{max-width:100%;box-sizing:border-box;border:1px solid #dce4df;border-radius:9px}code{background:#eff4f1;padding:2px 5px;font-size:13px}a{color:#17664c}hr{border:0;border-top:1px solid #dbe7df;margin:28px 0}.no-print{font-size:13px;margin:12px 0}.cap{font-size:12px;color:#718779}@media(max-width:600px){body{padding:0 10px}main{padding:20px 18px}table{display:block;overflow-x:auto}}@media print{@page{size:A4;margin:17mm}body{background:white;margin:0;padding:0;font-size:11pt;line-height:1.7}main{padding:0;border:0}h1{font-size:23pt}h2{font-size:16pt;break-after:avoid}table,img,figure{break-inside:avoid}a{color:inherit}.no-print{display:none}}';
const html = `<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'none'; style-src 'unsafe-inline'; img-src 'self'; base-uri 'none'; form-action 'none'"><meta name="referrer" content="no-referrer"><title>${safe(title)}</title><style>${css}</style></head><body><p class="no-print"><a href="../index.html">← 回工具</a>　使用瀏覽器列印（Ctrl+P）可列印本說明。</p><main>${out.join('\n')}</main></body></html>\n`;

const page = new URL('USER_GUIDE.html', docs);
if (process.argv.includes('--check')) { if (readFileSync(page, 'utf8') !== html) { console.error('docs/USER_GUIDE.html is out of date: run node tools/build_guide.mjs --pdf'); process.exit(1); } console.log('docs/USER_GUIDE.html matches docs/USER_GUIDE.md.'); }
else {
  writeFileSync(page, html); console.log('docs/USER_GUIDE.html written.');
  if (process.argv.includes('--pdf')) { const load = createRequire(import.meta.url), { chromium } = (() => { for (const p of ['playwright', '/opt/node22/lib/node_modules/playwright']) try { return load(p); } catch (_) { /* next */ } throw Error('Playwright is not installed'); })(), b = await chromium.launch(process.env.CHROMIUM_EXECUTABLE ? { executablePath: process.env.CHROMIUM_EXECUTABLE } : {}), p = await b.newPage(); await p.goto(page.href); await p.pdf({ path: new URL('USER_GUIDE.pdf', docs).pathname, format: 'A4', printBackground: true, preferCSSPageSize: true }); await b.close(); console.log('docs/USER_GUIDE.pdf written.'); }
}
