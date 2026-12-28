"""The same pages in browsers other than Chromium: real Firefox, and WebKitGTK, which shares its engine with Safari but is not Safari.

    python tests/check_browsers.py firefox
    xvfb-run python tests/check_browsers.py webkit        (WebKitGTK needs a display)

Needs Python, Selenium, Pillow and numpy, plus Firefox with geckodriver (paths in FIREFOX_BIN and GECKODRIVER when they are not on PATH)
or, on Ubuntu, the package webkit2gtk-driver. Works on a temporary copy of the pages; only photos made up or rendered by us are used.
"""
from pathlib import Path
from PIL import Image
from selenium import webdriver
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
import numpy as np
import base64, functools, hashlib, http.server, io, json, os, re, shutil, sys, tempfile, threading, time, zipfile

root = Path(__file__).resolve().parents[1]; which = sys.argv[1] if len(sys.argv) > 1 else 'firefox'
work = Path(tempfile.mkdtemp(prefix='en-browser-tests-')); print('Temporary test artifacts:', work); results = []
site = work / 'site'; shutil.copytree(root / 'vendor', site / 'vendor')
for f in ('studio.html', 'sw.js'): shutil.copy(root / f, site / f)
# WebDriver cannot see the page's own variables, so the copy of the editor gets one door to them, and new script hashes to go with it.
page = (root / 'index.html').read_text(encoding='utf-8'); door = 'core:{outputGeometry,renderDoc,'; assert page.count(door) == 1
page = page.replace(door, 'photos:()=>S.items,busy:()=>S.importing||S.busy,' + door); hashes = ["'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'" for s in re.findall(r'<script>(.*?)</script>', page, re.S)]
(site / 'index.html').write_text(re.sub(r"script-src (?:'sha256-[^']+'\s*)+", lambda _: 'script-src ' + ' '.join(hashes), page, count=1), encoding='utf-8')
photos = {s: str(root / 'studio' / 'assets' / f'{s}.webp') for s in ('bear-before', 'bear-after', 'patio-before', 'patio-after')}; heic = str(root / 'tests' / 'fixtures' / 'sample.heic')


def record(name, ok, detail=''):
    results.append({'test': name, 'passed': bool(ok), 'detail': str(detail)}); print(('PASS ' if ok else 'FAIL ') + name, str(detail)[:240], flush=True)


def start():
    if which == 'webkit':
        o = webdriver.WebKitGTKOptions(); o.binary_location = os.environ.get('WEBKIT_BIN', '/usr/lib/x86_64-linux-gnu/webkit2gtk-4.1/MiniBrowser'); o.add_argument('--automation')
        return webdriver.WebKitGTK(options=o, service=webdriver.WebKitGTKService(os.environ.get('WEBKIT_DRIVER') or shutil.which('WebKitWebDriver')))
    o = webdriver.FirefoxOptions(); o.add_argument('-headless'); o.binary_location = os.environ.get('FIREFOX_BIN') or shutil.which('firefox')
    for key, value in {'services.settings.server': 'data:,', 'toolkit.telemetry.enabled': False, 'app.normandy.enabled': False, 'network.captive-portal-service.enabled': False, 'network.connectivity-service.enabled': False}.items(): o.set_preference(key, value)
    return webdriver.Firefox(options=o, service=webdriver.FirefoxService(os.environ.get('GECKODRIVER') or shutil.which('geckodriver')))


# Saved files are caught inside the page instead of being looked for in a download folder.
CATCH = """window.bad = []; addEventListener('error', e => bad.push(e.message)); addEventListener('unhandledrejection', e => bad.push('promise: ' + e.reason)); window.blobs = []; window.saved = [];
const real = URL.createObjectURL; URL.createObjectURL = b => { blobs.push(b); return real.call(URL, b); }; const click = HTMLAnchorElement.prototype.click; HTMLAnchorElement.prototype.click = function () { if (this.download) saved.push([this.download, blobs.length - 1]); else click.call(this); };"""
js = lambda code, *a: d.execute_script(code, *a)
one = lambda selector: d.find_element(By.CSS_SELECTOR, selector)
cfg = lambda: js('return EnToolbox.getState().doc.cfg')


def until(what, seconds=30):
    end = time.time() + seconds
    while time.time() < end:
        if js('return ' + what): return True
        time.sleep(.1)
    return False


def visit(url): d.get(url); js(CATCH)


def add(selector, *files):
    if which == 'firefox': one(selector).send_keys('\n'.join(files)); return
    for n, f in enumerate(files): one(selector).send_keys(f); until(f'!EnToolbox.busy() && EnToolbox.photos().length > {n}') if selector == '#fileInput' else time.sleep(1.5)  # WebKitGTK takes one file at a time


def saved(press, seconds=120):
    """What the page hands to the browser for saving: name and content. An empty content means that it gave up, the name then says why."""
    n = js('return saved.length'); press(); end = time.time() + seconds
    while time.time() < end:
        if js('return saved.length') > n: return js('return saved.at(-1)[0]'), base64.b64decode(d.execute_async_script("const done = arguments[0], r = new FileReader(); r.onload = () => done(r.result.split(',')[1]); r.readAsDataURL(blobs[saved.at(-1)[1]]);"))
        trouble = js("return document.getElementById('trouble')?.textContent || ''")
        if trouble: return trouble, b''
        time.sleep(.2)
    return 'nothing was saved', b''


def draw(over, edge=0): return np.asarray(Image.open(io.BytesIO(base64.b64decode(js("const s = EnToolbox.getState(), doc = JSON.parse(JSON.stringify(s.doc)); Object.assign(doc.cfg, { sizeMode: 'original' }, arguments[0]); return EnToolbox.core.renderDoc(EnToolbox.photos()[0], doc, null, arguments[1]).cv.toDataURL('image/png').split(',')[1];", over, edge)))).convert('RGB')).astype(int)


def shrunk(a, like): return np.asarray(Image.fromarray(a.astype('uint8')).resize((like.shape[1], like.shape[0]), Image.BOX)).astype(int)


def drag(x0, y0, x1, y1):
    a = ActionChains(d, duration=80); a.w3c_actions.pointer_action.move_to_location(int(x0), int(y0)).pointer_down().move_to_location(int((x0 + x1) / 2), int((y0 + y1) / 2)).move_to_location(int(x1), int(y1)).pointer_up(); a.perform(); time.sleep(.4)


def toolbox():
    visit((site / 'index.html').as_uri()); add('#fileInput', photos['bear-after'], photos['patio-after']); record('Editor: photos open', until('!EnToolbox.busy() && EnToolbox.photos().length === 2'))
    one('#toolboxOpen').click(); one('[data-tb-tab="mark"]').click(); time.sleep(.3); W, H = 960, 1280; clean = draw({'textOn': False}); marked = lambda over: np.abs(draw({'textOn': True, **over}) - clean).sum(axis=2) >= 12
    ys, xs = np.where(marked({'textStyle': 'bar', 'barOpacity': 100})); record('Watermark bar: full width, at the bottom', xs.min() == 0 and xs.max() == W - 1 and ys.max() == H - 1 and .04 < (H - ys.min()) / H < .14, int(ys.min()))
    m = marked({'textStyle': 'tile'}); cells = [float(m[y * H // 4:(y + 1) * H // 4, x * W // 4:(x + 1) * W // 4].mean()) for y in range(4) for x in range(4)]; record('Watermark tiles: all over the picture', min(cells) > .35 * max(cells) > .01, [round(c, 2) for c in cells])
    ink = np.abs(draw({'textOn': True, 'textStyle': 'stamp', 'stampSize': 60, 'stampX': 50, 'stampY': 50, 'stampOpacity': 100}) - 255).sum(axis=2) < 30; yy, xx = np.mgrid[0:H, 0:W]; far = np.hypot(xx - W / 2 + .5, yy - H / 2 + .5) / (W * .3); part = lambda a, z: float(ink[(far >= a) & (far < z)].mean())
    record('Watermark stamp: round, words in the ring and in the middle', part(.95, .985) > .97 and part(1.005, 9) < .0005 and .08 < part(.63, .85) < .6 and part(0, .5) > .12, [round(part(*q), 3) for q in ((.95, .985), (.63, .85), (0, .5))])
    record('Every typeface draws something', all(marked({'textStyle': 'bar', 'barOpacity': 0, 'textFont': f}).any() for f in ('hei', 'yuan', 'ming', 'kai')), js("return [document.getElementById('tbFontNote').textContent]"))
    off = {}
    for s in ('plain', 'bar', 'tile', 'stamp'): a, none = draw({'textOn': True, 'textStyle': s, 'textSize': 70}, 500), draw({'textOn': False}, 500); b = draw({'textOn': True, 'textStyle': s, 'textSize': 70}); off[s] = round(float(np.abs((a - none) - (shrunk(b, a) - shrunk(clean, a))).mean()), 2)
    record('The preview shows what is saved, in all four styles', max(off.values()) < 3, off)
    one('[data-tb-pick="textStyle:stamp"]').click(); time.sleep(.4); r = js("const v = document.getElementById('tbOverlay').getBoundingClientRect(), c = EnToolbox.getState().doc.cfg, w = v.width * c.stampSize / 100; return { x: v.x + (v.width - w) * c.stampX / 100, y: v.y + (v.height - w) * c.stampY / 100, w, vw: v.width, vh: v.height };")
    drag(r['x'] + r['w'] / 2, r['y'] + r['w'] / 2, r['x'] + r['w'] / 2 - 80, r['y'] + r['w'] / 2 - 60); c = cfg(); record('The stamp follows the mouse', abs(c['stampX'] - (96 - 8000 / (r['vw'] - r['w']))) < 1.5 and abs(c['stampY'] - (96 - 6000 / (r['vh'] - r['w']))) < 1.5, (c['stampX'], c['stampY']))
    one('#tbUndo').click(); time.sleep(.3); drag(r['x'], r['y'], r['x'] - 50, r['y'] - 50); record('Undo puts it back, and the small square makes it larger', cfg()['stampX'] == 96 and cfg()['stampSize'] > 38, cfg()['stampSize'])
    name, data = saved(lambda: one('#tbExport').click()); im = Image.open(io.BytesIO(data)); record('Saves one picture', im.size == (W, H), (name, im.format))
    one('[data-tb-tab="batch"]').click(); one('#tbSelectAll').click(); one('#tbApplyChecked').click(); time.sleep(.5); d.switch_to.alert.accept(); time.sleep(.3); name, data = saved(lambda: one('#tbBatchExport').click()); z = zipfile.ZipFile(io.BytesIO(data)); record('Saves a batch', z.testzip() is None and len(z.namelist()) == 3, z.namelist())
    _, data = saved(lambda: one('#tbSaveProject').click()); (work / 'job.enproj').write_bytes(data); was = cfg(); visit((site / 'index.html').as_uri()); one('#projectInput').send_keys(str(work / 'job.enproj')); until('!EnToolbox.busy() && EnToolbox.photos().length === 2'); one('#toolboxOpen').click(); time.sleep(.4); record('A project file opens again with every setting', cfg() == was)
    record('Editor: no script errors', js('return bad') == [], js('return bad'))
    d.set_window_size(500, 860); time.sleep(.5); one('[data-tb-tab="mark"]').click(); js("document.querySelector('.tb-picks').scrollIntoView({ block: 'center' })"); small = until("!document.getElementById('tbPeek').classList.contains('hidden')", 5); record('Narrow window: the small copy of the picture shows, nothing is too wide', small and js("return document.getElementById('tbApp').scrollWidth <= innerWidth + 1"), js('return innerWidth'))
    one('#tbPeek').click(); time.sleep(1.5); q = js("const box = s => document.querySelector(s).getBoundingClientRect(); return [box('.tb-rail').bottom, box('#tbStage').top, box('#tbStage').bottom, box('.tb-footer').top];"); record('A click on it leads back to the whole picture', q[0] <= q[1] + 1 and q[2] <= q[3] + 1, [round(v) for v in q]); d.set_window_size(1440, 960)


def studio(base):
    note = lambda: js("return document.getElementById('matchNote').textContent"); done = lambda: until("(n => n && !/Comparing|正在比對/.test(n))(document.getElementById('matchNote').textContent)", 60)
    visit(base + 'studio.html'); record('Studio: opens with the sample lined up', done() and ('ined up' in note() or '對' in note()), note())
    js("document.getElementById('matchNote').textContent = ''"); add('#pickBefore', *([photos['patio-before'], photos['patio-after']] if which == 'firefox' else [photos['patio-before']])); which == 'webkit' and add('#pickAfter', photos['patio-after']); time.sleep(.5); record('Studio: lines up two photos of the visitor', done() and ('ined up' in note() or '對' in note()), note())
    kind = lambda k: (js('document.querySelector(`[name=kind][value=${arguments[0]}]`).click()', k), time.sleep(.3), saved(lambda: one('#save').click()))[2]
    name, data = kind('picture'); record('Studio: saves a picture', data and Image.open(io.BytesIO(data)).size == (1080, 1350), name); name, data = kind('page'); record('Studio: saves a web slider', data.count(b'data:image/') >= 2, name)
    name, data = kind('gif'); im = Image.open(io.BytesIO(data)) if data else None; record('Studio: saves a GIF', im and im.n_frames > 40, (name, im and im.n_frames)); name, data = kind('video'); record('Studio: saves a video, or says that this browser cannot', data[4:8] == b'ftyp' or not data, (name, len(data) // 1024, 'KB')); record('Studio: no script errors', js('return bad') == [], js('return bad'))


def iphone(base, where):
    visit(base + 'index.html'); add('#fileInput', heic); ok = until('!EnToolbox.busy() && EnToolbox.photos().length === 1', 40); visit(base + 'studio.html'); time.sleep(1.5); js("document.getElementById('matchNote').textContent = ''"); one('#pickBefore').send_keys(heic); time.sleep(4); one('#pickAfter').send_keys(heic)
    record('iPhone photos (HEIC) open in the editor and in the studio, ' + where, ok and until("document.getElementById('matchNote').textContent.includes('points match')", 30), js("return document.getElementById('matchNote').textContent"))


d = start(); d.set_window_size(1440, 960); d.set_script_timeout(90); print(d.capabilities['browserName'], d.capabilities['browserVersion'])
try:
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(type('Quiet', (http.server.SimpleHTTPRequestHandler,), {'log_message': lambda *a: None}), directory=str(site))); threading.Thread(target=server.serve_forever, daemon=True).start()
    toolbox(); studio(site.as_uri() + '/'); iphone(site.as_uri() + '/', 'from the disk'); iphone(f'http://127.0.0.1:{server.server_address[1]}/', 'from a web server')
finally: d.quit()
print('TOTAL', len(results), 'PASS', sum(r['passed'] for r in results), flush=True); sys.exit(any(not r['passed'] for r in results))
