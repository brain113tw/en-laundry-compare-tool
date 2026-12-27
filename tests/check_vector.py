"""Developer regression checks for v6.5 panel 09: raster to vector (PNG/JPG -> SVG).
Needs Python, Playwright and Pillow; Chromium via CHROMIUM_EXECUTABLE or on PATH. Set VECTOR_ENGINE=webkit to run the same checks in Playwright WebKit
(VECTOR_MOBILE=1 adds an iPhone-like viewport with touch). Fixtures are synthetic shapes, never customer photos."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw
import io, os, re, json, shutil, tempfile, threading, http.server, functools, base64, hashlib
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
work = Path(tempfile.mkdtemp(prefix='en-vector-tests-'))
ENGINE = os.environ.get('VECTOR_ENGINE', 'chromium')
MOBILE = os.environ.get('VECTOR_MOBILE') == '1'
exe = os.environ.get('CHROMIUM_EXECUTABLE') or shutil.which('chromium') or shutil.which('google-chrome')

def logo(bg=(255, 255, 255, 255)):
    im = Image.new('RGBA', (600, 600), bg); d = ImageDraw.Draw(im)
    d.ellipse((60, 60, 540, 540), fill=(18, 103, 80, 255))
    d.rounded_rectangle((190, 170, 410, 430), radius=40, fill=(255, 255, 255, 255))
    d.ellipse((240, 250, 360, 370), outline=(18, 103, 80, 255), width=22)
    d.rectangle((285, 200, 315, 260), fill=(18, 103, 80, 255))
    return im
logo().convert('RGB').save(work / 'logo.png')
logo().convert('RGB').save(work / 'logo.jpg', quality=90)
multi = logo().convert('RGB'); dm = ImageDraw.Draw(multi)
dm.rectangle((215, 380, 385, 415), fill=(220, 60, 40)); dm.rectangle((215, 180, 385, 195), fill=(240, 190, 40)); multi.save(work / 'multi.png')
logo((0, 0, 0, 0)).save(work / 'logo_alpha.png')
# noisy "photo-like" image: random noise, compresses badly
import random
rnd = random.Random(7)
nz = Image.new('RGB', (900, 900)); nz.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(900 * 900)])
nz.save(work / 'noise.png')
big = logo().convert('RGB').resize((3000, 2000)); big.save(work / 'big.png')
# > 5 MB file (incompressible PNG noise)
huge = Image.new('RGB', (1500, 1500)); huge.putdata([(rnd.randrange(256), rnd.randrange(256), rnd.randrange(256)) for _ in range(1500 * 1500)])
huge.save(work / 'over5mb.png')
assert (work / 'over5mb.png').stat().st_size > 5 * 1024 * 1024
Image.new('RGB', (50, 50), (10, 20, 30)).save(work / 'pic.webp', 'WEBP')
(work / 'fake.png').write_bytes(b'GIF89a' + b'\0' * 100)
(work / 'note.txt').write_text('hello', encoding='utf-8')

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(root)))
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{server.server_port}/index.html'

results = []
def record(name, ok, detail=''):
    results.append({'test': name, 'passed': bool(ok), 'detail': str(detail)})
    print(('PASS ' if ok else 'FAIL ') + name, detail, flush=True)

def wait_done(page, timeout=90):
    for _ in range(timeout * 5):
        st = page.evaluate('enVector.state()')
        if st['hasImage'] and not st['busy']: return st
        page.wait_for_timeout(200)
    return page.evaluate('enVector.state()')

def load(page, name):
    page.set_input_files('#vecInput', str(work / name))
    page.wait_for_timeout(150)
    # wait until the new image is decoded and its tracing has started, then finished
    for _ in range(100):
        if page.evaluate("enVector.state().busy"): break
        page.wait_for_timeout(50)
    wait_done(page)
    page.wait_for_timeout(100)
    return wait_done(page)

def svg_of(page): return page.evaluate('enVector.state().svg')

def render_svg(page, svg, w=300, h=300, bg=None):
    """Render an SVG string with the browser and return a Pillow RGBA image."""
    b64 = page.evaluate("""async ([svg,w,h]) => { const url = URL.createObjectURL(new Blob([svg], {type:'image/svg+xml'}));
        const im = new Image(); im.src = url; await im.decode(); const c = document.createElement('canvas'); c.width = w; c.height = h;
        c.getContext('2d').drawImage(im, 0, 0, w, h); URL.revokeObjectURL(url); return c.toDataURL('image/png').split(',')[1]; }""", [svg, w, h])
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert('RGBA')

def drop_file(page, selector, path, mime):
    data = base64.b64encode(Path(path).read_bytes()).decode()
    page.evaluate("""([sel, data, name, mime]) => { const bin = atob(data); const arr = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
        const dt = new DataTransfer(); dt.items.add(new File([arr], name, {type: mime})); const el = document.querySelector(sel);
        for (const type of ['dragenter', 'dragover', 'drop']) el.dispatchEvent(new DragEvent(type, {bubbles: true, cancelable: true, dataTransfer: dt})); }""",
        [selector, data, Path(path).name, mime])

def paste_file(page, path, mime, focus):
    data = base64.b64encode(Path(path).read_bytes()).decode()
    page.evaluate("""([data, name, mime, focus]) => { const bin = atob(data); const arr = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
        const dt = new DataTransfer(); dt.items.add(new File([arr], name, {type: mime})); const el = document.querySelector(focus); el.focus();
        el.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: dt})); }""",
        [data, Path(path).name, mime, focus])

def photo_count(page): return page.evaluate("document.querySelectorAll('#files .file').length")

with sync_playwright() as p:
    if ENGINE == 'webkit':
        browser = p.webkit.launch()
    else:
        browser = p.chromium.launch(executable_path=exe, headless=True)
    if MOBILE:
        ctx = browser.new_context(**p.devices['iPhone 13'], accept_downloads=True)
    else:
        ctx = browser.new_context(viewport={'width': 1280, 'height': 900}, accept_downloads=True)
    page = ctx.new_page(); errors = []; reqs = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('console', lambda m: errors.append('console: ' + m.text) if m.type == 'error' else None)
    page.on('request', lambda r: reqs.append(r.url))
    page.on('dialog', lambda d: d.accept())
    tag = ENGINE + (' mobile' if MOBILE else '')
    page.goto(URL); page.wait_for_timeout(600)

    # panel and labels
    record(f'[{tag}] Panel 09 exists with Traditional Chinese title', page.locator('#vecPanel > summary').inner_text().startswith('09\u3000點陣圖轉向量圖'), page.locator('#vecPanel > summary').inner_text())
    txt = page.locator('#vecPanel').inner_text()
    record(f'[{tag}] Help text says what suits and what does not', '適合' in txt and 'Logo' in txt and '不適合' in txt and '照片' in txt)
    record(f'[{tag}] Settings controls exist: colours, detail, smoothing, transparent background', all(page.locator(s).count() == 1 for s in ['#vecColors', '#vecDetail', '#vecSmooth', '#vecTransparent']))
    record(f'[{tag}] Download disabled before any conversion', page.locator('#vecDownload').is_disabled())
    record(f'[{tag}] Version label shows v7.0', 'v7.0' in page.locator('.brand').inner_text())

    # size limit
    load_before = photo_count(page)
    page.set_input_files('#vecInput', str(work / 'over5mb.png')); page.wait_for_timeout(800)
    m = page.locator('#vecMsg').inner_text()
    record(f'[{tag}] File over 5 MB is rejected with a Chinese message', '5 MB' in m and '超過' in m and not page.evaluate('enVector.state().hasImage'), m)
    # wrong types
    for nm, label in [('pic.webp', 'WEBP'), ('note.txt', 'TXT'), ('fake.png', 'GIF renamed to .png')]:
        page.set_input_files('#vecInput', str(work / nm)); page.wait_for_timeout(600)
        m = page.locator('#vecMsg').inner_text()
        record(f'[{tag}] Wrong type rejected with a Chinese message: {label}', '只支援 PNG 或 JPG' in m and not page.evaluate('enVector.state().hasImage'), m)

    # conversion PNG
    st = load(page, 'logo.png')
    svg = svg_of(page)
    ok_xml = False
    try:
        r = ET.fromstring(svg); ok_xml = r.tag == '{http://www.w3.org/2000/svg}svg'
    except Exception as e:
        r = None
    record(f'[{tag}] PNG converts to well-formed SVG', ok_xml and svg.count('<path') >= 2, f'paths={svg.count("<path")} bytes={st["bytes"]}')
    record(f'[{tag}] Tracing ran in a Web Worker', st['mode'] == 'worker', st['mode'])
    record(f'[{tag}] SVG has no script, no external references', '<script' not in svg.lower() and 'href' not in svg.lower() and 'javascript:' not in svg.lower())
    bad = [t for t in re.findall(r'<([a-zA-Z]+)', svg) if t not in ('svg', 'path')]
    record(f'[{tag}] SVG only contains svg and path elements', not bad, bad[:5])
    info = page.locator('#vecInfo').inner_text()
    record(f'[{tag}] SVG file size is shown', 'SVG 檔案大小' in info and ('KB' in info or 'B' in info), info)
    record(f'[{tag}] Download enabled after conversion', page.locator('#vecDownload').is_enabled())
    record(f'[{tag}] Both previews show an image', page.locator('#vecOrigBox img').count() == 1 and page.locator('#vecSvgBox img').count() == 1)
    im = render_svg(page, svg)
    c = im.getpixel((150, 40)); inside = im.getpixel((150, 150))
    record(f'[{tag}] Rendered SVG matches the source colours (green ring, white inner square)', abs(c[1] - 103) < 30 and c[3] == 255 and min(inside[:3]) > 225, (c, inside))
    with page.expect_download() as dl:
        page.click('#vecDownload')
    d = dl.value; path = work / 'dl.svg'; d.save_as(str(path))
    record(f'[{tag}] Download saves a .svg file with the SVG content', d.suggested_filename.endswith('.svg') and path.read_text(encoding='utf-8') == svg, d.suggested_filename)

    # JPG
    st = load(page, 'logo.jpg'); svg_jpg = svg_of(page)
    record(f'[{tag}] JPG converts to SVG', svg_jpg.startswith('<svg') and svg_jpg.count('<path') >= 2, svg_jpg.count('<path'))

    # settings change the result
    st = load(page, 'multi.png'); svg_jpg = svg_of(page)
    page.fill('#vecColors', '2'); page.dispatch_event('#vecColors', 'input'); page.wait_for_timeout(400); st = wait_done(page)
    svg2 = svg_of(page)
    cols = lambda s: len(set(re.findall(r'fill="(rgb\([^)]*\))"', s)))
    record(f'[{tag}] Colour count setting changes the palette', cols(svg2) <= 2 and cols(svg_jpg) > 2, (cols(svg_jpg), cols(svg2)))
    page.fill('#vecColors', '8'); page.dispatch_event('#vecColors', 'input'); page.wait_for_timeout(400); wait_done(page)
    st = load(page, 'noise.png')
    base_paths = svg_of(page).count('<path')
    page.fill('#vecDetail', '1'); page.dispatch_event('#vecDetail', 'input'); page.wait_for_timeout(400); wait_done(page)
    low_detail = svg_of(page)
    page.fill('#vecDetail', '10'); page.dispatch_event('#vecDetail', 'input'); page.wait_for_timeout(400); wait_done(page)
    high_detail = svg_of(page)
    record(f'[{tag}] Detail setting changes the result', low_detail != high_detail, (low_detail.count('<path'), high_detail.count('<path')))
    page.fill('#vecDetail', '5'); page.dispatch_event('#vecDetail', 'input')
    page.fill('#vecSmooth', '0'); page.dispatch_event('#vecSmooth', 'input'); page.wait_for_timeout(400); wait_done(page)
    s0 = svg_of(page)
    page.fill('#vecSmooth', '5'); page.dispatch_event('#vecSmooth', 'input'); page.wait_for_timeout(400); wait_done(page)
    s5 = svg_of(page)
    record(f'[{tag}] Smoothing setting changes the result', s0 != s5)
    page.fill('#vecSmooth', '1'); page.dispatch_event('#vecSmooth', 'input'); page.wait_for_timeout(400); wait_done(page)

    # transparency: white background JPG -> transparent
    st = load(page, 'logo.jpg')
    page.uncheck('#vecTransparent'); page.wait_for_timeout(400); wait_done(page)
    opaque = render_svg(page, svg_of(page))
    page.check('#vecTransparent'); page.wait_for_timeout(400); st = wait_done(page)
    svg_t = svg_of(page); trans = render_svg(page, svg_t)
    record(f'[{tag}] Without the option the white background stays opaque', opaque.getpixel((5, 5))[3] == 255, opaque.getpixel((5, 5)))
    record(f'[{tag}] Transparent background option makes the JPG background transparent', trans.getpixel((5, 5))[3] == 0 and trans.getpixel((294, 294))[3] == 0, (trans.getpixel((5, 5)), trans.getpixel((294, 294))))
    record(f'[{tag}] Transparent background keeps the shape and enclosed white areas', trans.getpixel((150, 40))[3] == 255 and trans.getpixel((150, 110))[3] == 255, (trans.getpixel((150, 40)), trans.getpixel((150, 110))))
    record(f'[{tag}] Transparent SVG has no fully transparent paths left', 'opacity="0"' not in svg_t)
    # PNG that already has transparency
    st = load(page, 'logo_alpha.png'); page.wait_for_timeout(300)
    ta = render_svg(page, svg_of(page))
    record(f'[{tag}] PNG with transparency keeps its transparent background when the option is on', ta.getpixel((5, 5))[3] == 0, ta.getpixel((5, 5)))
    page.uncheck('#vecTransparent'); page.wait_for_timeout(400); wait_done(page)

    # large image is downscaled before tracing
    st = load(page, 'big.png')
    info = page.locator('#vecInfo').inner_text()
    record(f'[{tag}] Large image (3000x2000) is downscaled to at most 1024 px before tracing', st['traceW'] <= 1024 and st['traceH'] <= 1024 and st['traceW'] == 1024 and '已縮小' in info, (st['traceW'], st['traceH']))
    svg_big = svg_of(page)
    record(f'[{tag}] Downscaled result keeps the aspect ratio in viewBox', 'viewBox="0 0 1024 683"' in svg_big or 'viewBox="0 0 1024 682"' in svg_big, svg_big[:120])

    # noisy image -> huge SVG warning
    st = load(page, 'noise.png')
    m = page.locator('#vecMsg').inner_text()
    record(f'[{tag}] Very large SVG shows a warning', st['bytes'] > 1024 * 1024 and '很大' in m and 'warn' in (page.get_attribute('#vecMsg', 'class') or ''), (st['bytes'], m))

    # drag and drop onto the panel does not add to compare photos
    page.click('#vecClear'); page.wait_for_timeout(200)
    n0 = photo_count(page)
    drop_file(page, '#vecDrop', work / 'logo.png', 'image/png'); st = wait_done(page)
    record(f'[{tag}] Drag and drop onto the panel converts the image', st['hasImage'] and svg_of(page).startswith('<svg'))
    record(f'[{tag}] Drop onto the panel does not add the file to the compare photo list', photo_count(page) == n0, (n0, photo_count(page)))
    drop_file(page, '#vecDrop', work / 'pic.webp', 'image/webp'); page.wait_for_timeout(500)
    record(f'[{tag}] Drop of a WEBP is rejected with a Chinese message', '只支援 PNG 或 JPG' in page.locator('#vecMsg').inner_text())

    # paste while focus is in the panel
    page.click('#vecClear'); page.wait_for_timeout(200)
    paste_file(page, work / 'logo.jpg', 'image/jpeg', '#vecDrop'); st = wait_done(page)
    record(f'[{tag}] Paste while focus is in the panel converts the image', st['hasImage'] and svg_of(page).startswith('<svg'))
    record(f'[{tag}] Paste into the panel does not add the file to the compare photo list', photo_count(page) == n0, (n0, photo_count(page)))
    # paste elsewhere still goes to compare photos
    page.evaluate("document.activeElement && document.activeElement.blur()")
    paste_file(page, work / 'logo.png', 'image/png', 'body'); page.wait_for_timeout(1500)
    record(f'[{tag}] Paste outside the panel still adds to the compare photo list', photo_count(page) == n0 + 1, (n0, photo_count(page)))

    # settings persistence in its own key
    page.fill('#vecColors', '5'); page.dispatch_event('#vecColors', 'input')
    page.fill('#vecSmooth', '3'); page.dispatch_event('#vecSmooth', 'input')
    page.check('#vecTransparent'); page.wait_for_timeout(600); wait_done(page)
    keys = page.evaluate("Object.keys(localStorage).sort()")
    saved = page.evaluate("localStorage.getItem('en_compare_vec_v1')")
    record(f'[{tag}] Vector settings stored under their own key en_compare_vec_v1', saved is not None and json.loads(saved).get('colors') == 5 and json.loads(saved).get('transparent') is True, saved)
    page.reload(); page.wait_for_timeout(700)
    vals = page.evaluate("[vecColors.value, vecSmooth.value, vecTransparent.checked]")
    record(f'[{tag}] Vector settings are restored after reload', vals == ['5', '3', True], vals)
    page.evaluate("localStorage.setItem('en_compare_vec_v1', '{bad json')")
    page.reload(); page.wait_for_timeout(700)
    vals = page.evaluate("[vecColors.value, vecDetail.value, vecSmooth.value, vecTransparent.checked]")
    record(f'[{tag}] Corrupt saved vector settings fall back to defaults', vals == ['8', '5', '1', False], vals)
    page.evaluate("localStorage.setItem('en_compare_vec_v1', JSON.stringify({type:'en-compare-vector',colors:999,detail:-4,smooth:'x',transparent:'yes'}))")
    page.reload(); page.wait_for_timeout(700)
    vals = page.evaluate("[vecColors.value, vecDetail.value, vecSmooth.value, vecTransparent.checked]")
    record(f'[{tag}] Out-of-range saved vector settings are clamped', vals == ['32', '1', '1', False], vals)
    page.evaluate("localStorage.removeItem('en_compare_vec_v1')")

    # clear
    load(page, 'logo.png'); page.click('#vecClear'); page.wait_for_timeout(300)
    record(f'[{tag}] Clear removes image and result', not page.evaluate('enVector.state().hasImage') and page.locator('#vecDownload').is_disabled())

    # file:// fallback (worker cannot start from file:// in Chromium)
    if ENGINE == 'chromium' and not MOBILE:
        fp = ctx.new_page(); ferrs = []
        fp.on('pageerror', lambda e: ferrs.append(str(e)))
        fp.goto((root / 'index.html').as_uri()); fp.wait_for_timeout(500)
        fp.set_input_files('#vecInput', str(work / 'logo.png')); st = wait_done(fp)
        record('[chromium] file:// open: conversion still works (main-thread fallback)', svg_of(fp).startswith('<svg') and not ferrs, (st['mode'], ferrs))
        fp.close()

    # no external network, no banned words in the panel
    ext = [u for u in reqs if u.startswith(('http://', 'https://')) and not u.startswith(f'http://127.0.0.1:{server.server_port}/')]
    record(f'[{tag}] No external network requests', not ext, ext[:3])
    vend = [u for u in reqs if 'vector-worker' in u]
    record(f'[{tag}] Worker file loaded from the same site', len(vend) >= 1, len(vend))
    ptxt = page.locator('#vecPanel').inner_text()
    banned = [w for w in ['最', '第一', '唯一', '保證', '永久', 'best', 'No.1', 'guarantee', 'permanent'] if w.lower() in ptxt.lower()]
    record(f'[{tag}] No banned words in the new panel', not banned, banned)
    if MOBILE:
        record(f'[{tag}] Mobile: no horizontal scrolling', page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'))
    record(f'[{tag}] No JS errors', not errors, errors[:5])
    browser.close()

out = root / 'tests' / ('results_vector.json' if ENGINE == 'chromium' and not MOBILE else f'results_vector_{ENGINE}{"_mobile" if MOBILE else ""}.json')
out.write_text(json.dumps({'total': len(results), 'passed': sum(r['passed'] for r in results), 'results': results}, ensure_ascii=False, indent=1), encoding='utf-8')
print('TOTAL', len(results), 'PASS', sum(r['passed'] for r in results))
server.shutdown()
