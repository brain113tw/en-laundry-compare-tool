"""Developer regression checks for v6.4 manual stain callouts (circle a spot, magnified inset in a corner).
Needs Python, Playwright, Pillow and numpy; Chromium via CHROMIUM_EXECUTABLE or on PATH. Fixtures are synthetic, never customer photos."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw
import numpy as np, io, os, shutil, tempfile, json, base64, zipfile

root = Path(__file__).resolve().parents[1]
work = Path(tempfile.mkdtemp(prefix='en-callout-tests-'))
exe = os.environ.get('CHROMIUM_EXECUTABLE') or shutil.which('chromium') or shutil.which('google-chrome')

def make(name, base):
    im = Image.new('RGB', (800, 1000), (232, 230, 224)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((140, 200, 660, 880), radius=40, fill=base)
    # a distinctive "stain": magenta square with a yellow dot, at a known place
    d.rectangle((360, 560, 440, 640), fill=(230, 20, 160)); d.ellipse((385, 585, 415, 615), fill=(250, 230, 40))
    im.save(work / name)
make('c_before.png', (110, 120, 150)); make('c_after.png', (90, 160, 170))
make('d_before.png', (120, 120, 140)); make('d_after.png', (100, 150, 160))

results = []
def record(name, ok, detail=''):
    results.append({'test': name, 'passed': bool(ok), 'detail': str(detail)})
    print(('PASS ' if ok else 'FAIL ') + name, detail, flush=True)
    assert ok, (name, detail)

def png_of(page, expr):
    d = page.evaluate(expr); return Image.open(io.BytesIO(base64.b64decode(d))).convert('RGB')
RENDER = "(()=>{const cv=document.createElement('canvas');renderCanvas(cv,DOC);return cv.toDataURL('image/png').split(',')[1];})()"
def render(page, doc_expr='currentDoc()'):
    return png_of(page, RENDER.replace('DOC', doc_expr))

def decode_download(path):
    return Image.open(path).convert('RGB')

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=exe, headless=True)
    ctx = browser.new_context(viewport={'width': 1440, 'height': 980}, accept_downloads=True)
    page = ctx.new_page(); errors = []
    page.on('pageerror', lambda e: errors.append(str(e))); page.on('dialog', lambda d: d.accept())
    page.goto((root / 'index.html').as_uri()); page.wait_for_timeout(400)
    record('Starts without JS errors', not errors, errors)
    page.locator('#fileInput').set_input_files([str(work / 'c_before.png'), str(work / 'c_after.png')])
    page.wait_for_function('() => !S.importing && S.items.length >= 2'); page.wait_for_timeout(300)
    record('Panel exists with Chinese labels', '圈出污漬放大' in page.locator('#settings').inner_text())
    record('Version shows v6.4', 'v6.4' in page.locator('.brand').inner_text())
    record('No callouts at start', page.evaluate('S.calls.before.length+S.calls.after.length') == 0)
    plain = render(page)

    # ---- drawing by mouse
    page.click('#callMode')
    record('Circle mode turns on', page.evaluate("document.getElementById('callMode').classList.contains('primary')"))
    def canvas_xy(side, u, v):
        return page.evaluate('''([side,u,v])=>{const r=overlay.getBoundingClientRect();const rec=item(S[side]);const pt=(()=>{const g=imageGeometry(rec,geom[side],S.tr[side],S.cfg.fit);return {x:g.cx+(u-.5)*g.w,y:g.cy+(v-.5)*g.h};})();return [r.left+pt.x/geom.W*r.width, r.top+pt.y/geom.H*r.height, r.width/geom.W];}''', [side, u, v])
    def drag_circle(side, u, v, rad_src, touch=None):
        x, y, k = canvas_xy(side, u, v); rr = rad_src * k * page.evaluate("(()=>{const rec=item(S['%s']);return imageGeometry(rec,geom['%s'],S.tr['%s'],S.cfg.fit).s;})()" % (side, side, side))
        if touch is None:
            page.mouse.move(x - rr * .7071, y - rr * .7071); page.mouse.down(); page.mouse.move(x + rr * .7071, y + rr * .7071, steps=8); page.mouse.up()
        else:
            touch(x - rr * .7071, y - rr * .7071, x + rr * .7071, y + rr * .7071)
        page.wait_for_timeout(250)
    # stain centre in source: (400,600) of 800x1000 -> u=.5 v=.6
    drag_circle('before', .5, .6, 60)
    calls = page.evaluate('JSON.stringify(S.calls)')
    c0 = page.evaluate('S.calls.before[0]')
    record('Mouse drag on the before photo adds one callout', page.evaluate('S.calls.before.length') == 1 and page.evaluate('S.calls.after.length') == 0, calls)
    record('Callout centre matches the circled spot', abs(c0['x'] - .5) < .01 and abs(c0['y'] - .6) < .01, c0)
    record('Callout radius matches the drag size', abs(c0['r'] - 60 / 800) < .012, c0)
    drag_circle('after', .5, .6, 60)
    record('Mouse drag on the after photo adds one callout there', page.evaluate('S.calls.after.length') == 1)
    # tiny drag ignored
    x, y, k = canvas_xy('before', .3, .3); page.mouse.move(x, y); page.mouse.down(); page.mouse.move(x + 2, y + 2); page.mouse.up(); page.wait_for_timeout(150)
    record('A tiny drag is ignored with a hint', page.evaluate('S.calls.before.length') == 1 and '太小' in page.locator('#status').text_content())
    # limit 3 per side
    drag_circle('before', .35, .4, 40); drag_circle('before', .65, .4, 40)
    record('Three callouts on one photo are allowed', page.evaluate('S.calls.before.length') == 3)
    drag_circle('before', .5, .8, 40)
    record('A fourth callout on the same photo is refused', page.evaluate('S.calls.before.length') == 3 and 'error' in (page.locator('#status').get_attribute('class') or ''))
    # undo / redo
    page.click('#undoBtn'); page.wait_for_timeout(100)
    record('Undo removes the last added callout', page.evaluate('S.calls.before.length') == 2)
    page.click('#redoBtn'); page.wait_for_timeout(100)
    record('Redo brings it back', page.evaluate('S.calls.before.length') == 3)
    # delete one from the list
    page.locator('#callList button.danger').nth(1).click(); page.wait_for_timeout(100)
    record('Delete button removes that callout', page.evaluate('S.calls.before.length') == 2)
    page.click('#undoBtn'); page.wait_for_timeout(100)
    record('Undo restores a deleted callout', page.evaluate('S.calls.before.length') == 3)
    page.click('#callMode')
    record('Circle mode turns off', not page.evaluate("document.getElementById('callMode').classList.contains('primary')"))
    # normal dragging still works after leaving the mode
    before_tr = page.evaluate('JSON.stringify(S.tr)')
    x, y, k = canvas_xy('before', .5, .3); page.mouse.move(x, y); page.mouse.down(); page.mouse.move(x + 20, y + 10, steps=4); page.mouse.up(); page.wait_for_timeout(200)
    record('Outside circle mode, dragging still moves the photo and adds no callout', page.evaluate('JSON.stringify(S.tr)') != before_tr and page.evaluate('S.calls.before.length') == 3)
    page.click('#undoBtn'); page.wait_for_timeout(100)

    # ---- render: inset pixels match the source region scaled up
    page.evaluate("S.calls={before:[S.calls.before[0]],after:[]};S.callOpts={zoom:3,corner:'br',labelOn:false,label:'放大'};syncCallUI();commit()")
    page.wait_for_timeout(200)
    img = render(page); W, H = img.size
    lay = page.evaluate('calloutLayout(currentDoc())')[0]
    cx, cy, R = lay['cx'], lay['cy'], lay['r']
    def patch_stats(im, box):
        a = np.asarray(im.crop(box)).astype(int)
        mag = (np.abs(a - [230, 20, 160]).sum(axis=2) < 90).mean(); yel = (np.abs(a - [250, 230, 40]).sum(axis=2) < 90).mean()
        return mag, yel
    # expected: the source square of half-size rSrc*zoom, i.e. the stain (80 px wide) appears  R/(rSrc*zoom) times larger
    zoom = 3
    def stain_width(im, cx, cy, R):
        a = np.asarray(im).astype(int); H_, W_ = a.shape[:2]
        yy, xx = np.mgrid[0:H_, 0:W_]
        inside = (xx - cx) ** 2 + (yy - cy) ** 2 <= (R * 0.92) ** 2
        m = inside & (np.abs(a - [230, 20, 160]).sum(axis=2) < 90)
        ys, xs = np.where(m)
        yel = inside & (np.abs(a - [250, 230, 40]).sum(axis=2) < 90)
        return (xs.max() - xs.min() + 1 if len(xs) else 0), float(yel.sum())
    spotR = page.evaluate('''()=>{const rec=item(S.before);const g=geometry(currentDoc());const ig=imageGeometry(rec,g.before,S.tr.before,S.cfg.fit);const c=S.calls.before[0];return c.r*Math.min(rec.w,rec.h)*ig.s;}''')
    mag_expected = spotR * zoom / (page.evaluate('S.calls.before[0].r') * 800)
    width, yel = stain_width(img, cx, cy, R)
    record('Inset shows the circled stain, magnified by the chosen zoom (width within 8%)', abs(width - 80 * mag_expected) / (80 * mag_expected) < .08, (int(width), round(80 * mag_expected, 1)))
    record('Inset keeps the stain detail (yellow dot inside the magenta square)', yel > 20, yel)
    widths = {}
    for z in (2, 4):
        page.evaluate('S.callOpts.zoom=%d;commit()' % z); page.wait_for_timeout(100)
        widths[z] = stain_width(render(page), cx, cy, R)[0]
    record('Zoom 4x shows the stain about twice as large as zoom 2x', 1.8 < widths[4] / max(1, widths[2]) < 2.2, widths)
    page.evaluate('S.callOpts.zoom=3;commit()')
    # circle on the original spot: orange pixels near the stain edge on the before side
    page.evaluate("S.cfg.showLabels=false;commit()"); page.wait_for_timeout(100)
    img = render(page); a = np.asarray(img).astype(int)
    spot = page.evaluate('''()=>{const rec=item(S.before);const g=geometry(currentDoc());const ig=imageGeometry(rec,g.before,S.tr.before,S.cfg.fit);const c=S.calls.before[0];return {x:ig.cx+(c.x-.5)*ig.w,y:ig.cy+(c.y-.5)*ig.h,R:c.r*Math.min(rec.w,rec.h)*ig.s};}''')
    ring = a[int(spot['y'] - spot['R'] - 4):int(spot['y'] - spot['R'] + 5), int(spot['x'] - 3):int(spot['x'] + 4)]
    orange = (np.abs(ring - [217, 72, 15]).sum(axis=2) < 120).any()
    record('A circle outline is drawn on the original spot', bool(orange))
    # corner choice moves the inset
    page.evaluate("S.callOpts.corner='tl';commit()"); tl = page.evaluate('calloutLayout(currentDoc())')[0]
    record('Choosing the top-left corner moves the inset', tl['cx'] < W / 2 and tl['cy'] < H / 2, tl)
    page.evaluate("S.callOpts.corner='br';commit()")
    # label under the inset
    nolab = render(page); page.evaluate("S.callOpts.labelOn=true;commit()"); page.wait_for_timeout(100); lab = render(page)
    record('Optional label under the inset changes the output', not np.array_equal(np.asarray(nolab), np.asarray(lab)))
    page.evaluate("S.callOpts.labelOn=false;commit()")

    # ---- same rendering in preview, exports and formats
    doc_png = render(page)
    for fmt in ('png', 'webp'):
        with page.expect_download() as dl:
            page.click('#exportPng' if fmt == 'png' else '#exportWebp')
        path = work / ('out.' + fmt); dl.value.save_as(str(path))
        got = decode_download(path)
        diff = np.abs(np.asarray(got).astype(int) - np.asarray(doc_png).astype(int)).mean()
        record('Exported %s matches the rendered document (mean diff %.2f)' % (fmt.upper(), diff), got.size == doc_png.size and diff < (1.0 if fmt == 'png' else 6.0), round(float(diff), 3))
    with page.expect_download() as dl:
        page.click('#exportSvg')
    path = work / 'out.svg'; dl.value.save_as(str(path))
    svg = path.read_text(encoding='utf-8')
    import re
    m = re.search(r'base64,([A-Za-z0-9+/=]+)', svg)
    got = Image.open(io.BytesIO(base64.b64decode(m.group(1)))).convert('RGB')
    diff = np.abs(np.asarray(got).astype(int) - np.asarray(doc_png).astype(int)).mean()
    record('Exported SVG embeds the same picture with the callouts', diff < 1.0, round(float(diff), 3))
    prev = page.evaluate("document.getElementById('preview').toDataURL('image/png').split(',')[1]")
    pv = Image.open(io.BytesIO(base64.b64decode(prev))).convert('RGB')
    lay2 = page.evaluate('calloutLayout(currentDoc())')[0]
    k = pv.size[0] / W
    box = (int((lay2['cx'] - lay2['r'] * .5) * k), int((lay2['cy'] - lay2['r'] * .5) * k), int((lay2['cx'] + lay2['r'] * .5) * k), int((lay2['cy'] + lay2['r'] * .5) * k))
    magp = (np.abs(np.asarray(pv.crop(box)).astype(int) - [230, 20, 160]).sum(axis=2) < 110).mean()
    record('Preview shows the inset in the same place', magp > .3, float(magp))

    # ---- batch cases keep their own callouts and batch export renders them
    page.click('#casesTab'); page.click('#addCase'); page.wait_for_timeout(200)
    record('Adding to the batch stores the callouts with the case', page.evaluate('JSON.stringify(S.cases[0].doc.calls)') == page.evaluate('JSON.stringify(S.calls)'))
    page.locator('#fileInput').set_input_files([str(work / 'd_before.png'), str(work / 'd_after.png')])
    page.wait_for_function('() => !S.importing && S.items.length >= 4'); page.wait_for_timeout(300)
    # open the saved case again
    page.click('#casesTab'); page.locator('#cases button', has_text='預覽 / 調整').first.click(); page.wait_for_timeout(300)
    record('Reopening a batch case restores its callouts', page.evaluate('S.calls.before.length') == 1, page.evaluate('JSON.stringify(S.calls)'))
    page.evaluate("S.cases[0].checked=true;renderCases()")
    page.click('#casesTab')
    with page.expect_download() as dl:
        page.click('#batchExport')
    zp = work / 'batch.zip'; dl.value.save_as(str(zp))
    z = zipfile.ZipFile(zp); names = [n for n in z.namelist() if n.endswith(('.webp', '.png', '.svg'))]
    im = Image.open(io.BytesIO(z.read(names[0]))).convert('RGB')
    lay3 = page.evaluate('calloutLayout(S.cases[0].doc)')[0]
    box = (int(lay3['cx'] - lay3['r'] * .5), int(lay3['cy'] - lay3['r'] * .5), int(lay3['cx'] + lay3['r'] * .5), int(lay3['cy'] + lay3['r'] * .5))
    magb = (np.abs(np.asarray(im.crop(box)).astype(int) - [230, 20, 160]).sum(axis=2) < 110).mean()
    record('Batch ZIP output contains the callout inset', magb > .3, (names, float(magb)))

    # ---- project file round trip
    with page.expect_download() as dl:
        page.click('#photosTab'); page.click('#saveProject')
    pp = work / 'p.enproj'; dl.value.save_as(str(pp))
    pj = json.loads(zipfile.ZipFile(pp).read('project.json'))
    record('Project file stores the callouts', len(pj['compare']['cases'][0]['doc'].get('calls', {}).get('before', [])) == 1, list(pj['compare'].keys()))
    page.reload(); page.wait_for_timeout(400)
    page.locator('#projectInput').set_input_files(str(pp)); page.wait_for_timeout(1500)
    record('Reopening the project restores callouts of the batch case', page.evaluate('S.cases.length') == 1 and page.evaluate('S.cases[0].doc.calls.before.length') == 1, page.evaluate('JSON.stringify(S.cases.map(c=>c.doc.calls))'))

    # ---- old data without callouts
    old = {'version': '5.8', 'cfg': {'width': 1200, 'layout': 'custom', 'height': 800, 'autoHeight': False}}
    page.locator('#settingsInput').set_input_files({'name': 'old.json', 'mimeType': 'application/json', 'buffer': json.dumps(old).encode()}); page.wait_for_timeout(200)
    record('An old settings file loads and leaves callouts alone', page.evaluate('S.cfg.width') == 1200 and not errors, errors)
    record('Old project data without callouts gives empty callouts', page.evaluate("cleanCalls(undefined).before.length===0 && cleanCalls(null).after.length===0 && cleanOpts(undefined).zoom===3"))
    record('Bad callout data is cleaned instead of breaking', page.evaluate("(()=>{const c=cleanCalls({before:[{x:'a',y:1,r:.1},{x:.5,y:.5,r:9},{x:.2,y:.2,r:.05},{x:.3,y:.3,r:.05},{x:.4,y:.4,r:.05}],after:'x'});return c.before.length===3&&c.before[0].r===0.5&&c.after.length===0})()"))
    # swap keeps callouts with their photos
    page.evaluate("S.calls={before:[{x:.5,y:.6,r:.07}],after:[]};commit()")
    page.click('#swap'); page.wait_for_timeout(150)
    record('Swapping before/after carries the callouts with the photos', page.evaluate('S.calls.after.length') == 1 and page.evaluate('S.calls.before.length') == 0)
    page.click('#swap'); page.wait_for_timeout(150)
    # assigning another photo to a side clears that side's callouts
    other = page.evaluate("S.items.find(i=>i.id!==S.before&&i.id!==S.after).id")
    page.evaluate("assign('before', %s)" % json.dumps(other)); page.wait_for_timeout(150)
    record('Putting a different photo on a side clears that side\'s callouts', page.evaluate('S.calls.before.length') == 0)
    record('No unhandled JS errors in the whole run', not errors, errors)

    # ---- mobile touch
    mctx = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    pm = mctx.new_page(); merr = []; pm.on('pageerror', lambda e: merr.append(str(e))); pm.on('dialog', lambda d: d.accept())
    pm.goto((root / 'index.html').as_uri()); pm.wait_for_timeout(400)
    pm.locator('#fileInput').set_input_files([str(work / 'c_before.png'), str(work / 'c_after.png')])
    pm.wait_for_function('() => S.items.length >= 2'); pm.wait_for_timeout(500)
    pm.locator('#callMode').scroll_into_view_if_needed(); pm.tap('#callMode')
    pm.locator('#overlay').scroll_into_view_if_needed(); pm.wait_for_timeout(200)
    x, y, k = None, None, None
    pos = pm.evaluate('''()=>{const r=overlay.getBoundingClientRect();const rec=item(S.before);const g=imageGeometry(rec,geom.before,S.tr.before,S.cfg.fit);return {x:r.left+(g.cx)/geom.W*r.width,y:r.top+(g.cy+(0.6-.5)*g.h)/geom.H*r.height,k:r.width/geom.W*g.s};}''')
    rr = 60 * pos['k']
    cdp = mctx.new_cdp_session(pm)
    x0, y0, x1, y1 = pos['x'] - rr * .7071, pos['y'] - rr * .7071, pos['x'] + rr * .7071, pos['y'] + rr * .7071
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x0, 'y': y0}]})
    for i in range(1, 7):
        cdp.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x0 + (x1 - x0) * i / 6, 'y': y0 + (y1 - y0) * i / 6}]})
    cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
    pm.wait_for_timeout(400)
    mc = pm.evaluate('S.calls.before[0]||null')
    record('Mobile: a finger drag circles a stain and adds a callout', mc is not None and abs(mc['x'] - .5) < .03 and abs(mc['y'] - .6) < .03, mc)
    record('Mobile: no horizontal scrolling', pm.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1'))
    pm.screenshot(path=str(work / 'mobile.png'))
    record('Mobile: no JS errors', not merr, merr)
    browser.close()

out = root / 'tests' / 'results_callout.json'
out.write_text(json.dumps({'total': len(results), 'passed': sum(r['passed'] for r in results), 'results': results}, ensure_ascii=False, indent=1), encoding='utf-8')
print('TOTAL', len(results), 'PASS', sum(r['passed'] for r in results))
