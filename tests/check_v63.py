"""Developer regression checks for the v6.3 additions (QR, exposure hint, auto-align, paste, remembered settings, pairing, slider, copy/share, PWA, mobile layout).
Needs Python, Playwright, Pillow, numpy and Chromium. OpenCV (cv2) is optional: with it the QR codes are decoded for real.
Fixtures are synthetic shapes, never customer photos."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw
import numpy as np, io, os, re, shutil, tempfile, threading, http.server, socketserver, functools, json, base64, hashlib
try:
    import cv2
except Exception:
    cv2 = None
root = Path(__file__).resolve().parents[1]
work = Path(tempfile.mkdtemp(prefix='en-v63-tests-'))
html = (root / 'index.html').read_text(encoding='utf-8')
exe = os.environ.get('CHROMIUM_EXECUTABLE') or shutil.which('chromium') or shutil.which('google-chrome')

def subject(name, canvas, box, color, bg=(236, 236, 230), seed=0):
    im = Image.new('RGB', canvas, bg); d = ImageDraw.Draw(im)
    d.rounded_rectangle(box, radius=30, fill=color, outline=(40, 60, 58), width=4)
    rng = np.random.default_rng(seed); a = np.asarray(im).astype(np.int16) + rng.integers(-4, 5, (canvas[1], canvas[0], 3)); Image.fromarray(np.clip(a, 0, 255).astype('uint8')).save(work / name)
subject('a_before.png', (800, 1000), (120, 250, 680, 800), (110, 120, 150))          # big subject, left-high
subject('a_after.png', (800, 1000), (330, 450, 570, 760), (90, 160, 170), seed=1)     # small subject, off-centre
subject('b_before.png', (800, 1000), (200, 200, 600, 800), (60, 70, 90))              # dark
subject('b_after.png', (800, 1000), (200, 200, 600, 800), (160, 190, 200), seed=2)    # bright
for n in range(1, 5): subject(f'IMG_000{n}.png', (600, 600), (150, 150, 450, 450), (100 + n * 20, 120, 140), seed=n)
Image.new('RGB', (300, 300), (200, 30, 30)).save(work / 'paste_me.png')

results = []
def record(name, ok, detail=''):
    results.append({'test': name, 'passed': bool(ok), 'detail': str(detail)})
    print(('PASS ' if ok else 'FAIL ') + name, detail, flush=True)
    assert ok, (name, detail)
def load(page, names):
    page.locator('#fileInput').set_input_files([str(work / n) for n in names])
    page.wait_for_function('() => !S.importing && S.items.length >= %d' % len(names), timeout=20000); page.wait_for_timeout(250)
def render_png(page, max_edge=0):
    data = page.evaluate('''async()=>{const cv=document.createElement('canvas');renderCanvas(cv,currentDoc());const b=await new Promise(r=>cv.toBlob(r,'image/png'));const u=new Uint8Array(await b.arrayBuffer());let s='';for(let i=0;i<u.length;i+=8192)s+=String.fromCharCode(...u.subarray(i,i+8192));return btoa(s);}''')
    return Image.open(io.BytesIO(base64.b64decode(data))).convert('RGB')
def lum(im, box): a = np.asarray(im.crop(box)).astype(float); return float((0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.7152 * 0 + 0.0722 * a[..., 2]).mean())

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
handler = functools.partial(Quiet, directory=str(root))
httpd = socketserver.TCPServer(('127.0.0.1', 0), handler); port = httpd.server_address[1]
threading.Thread(target=httpd.serve_forever, daemon=True).start()

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=exe, headless=True)
    ctx = browser.new_context(viewport={'width': 1440, 'height': 980}, accept_downloads=True, permissions=['clipboard-read', 'clipboard-write'])
    page = ctx.new_page(); errors = []
    page.on('pageerror', lambda e: errors.append(str(e))); page.on('dialog', lambda d: d.accept())
    page.goto(f'http://127.0.0.1:{port}/index.html'); page.wait_for_timeout(500)

    # ---- defaults and wording
    record('Starts without JS errors', not errors, errors)
    record('Default labels are Chinese', page.evaluate("S.cfg.beforeText==='洗前'&&S.cfg.afterText==='洗後'") and page.input_value('#beforeText') == '洗前')
    body_text = page.evaluate("document.querySelector('.app').innerText")
    record('No English section headings left in the main workspace', 'COMPARISON CANVAS' not in body_text and 'LAYOUT & EXPORT' not in body_text and 'BEFORE /' not in body_text.replace('BEFORE / AFTER', ''), '')
    page.click('#labelEn'); record('Label quick button BEFORE / AFTER', page.evaluate("S.cfg.beforeText==='BEFORE'&&S.cfg.afterText==='AFTER'"))
    page.click('#labelZh2'); record('Label quick button 清洗前 / 清洗後', page.evaluate("S.cfg.beforeText==='清洗前'&&S.cfg.afterText==='清洗後'"))
    page.click('#labelZh'); record('Label quick button 洗前 / 洗後', page.evaluate("S.cfg.beforeText==='洗前'"))
    page.click('#undoBtn'); record('Label change is undoable', page.evaluate("S.cfg.beforeText==='清洗前'"))
    page.click('#labelZh')

    # ---- QR codes
    urls = ['https://www.laundry.com.tw/', 'https://a.co', 'https://www.laundry.com.tw/products/clothes-care-guide?id=12345&ref=fb', 'https://www.laundry.com.tw/路/測試']
    if cv2 is not None:
        det = cv2.QRCodeDetector()
        for u in urls:
            png = page.evaluate('''async(u)=>{const m=qrMatrix(u);const n=m.length,s=10,cv=document.createElement('canvas');cv.width=cv.height=(n+8)*s;const x=cv.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,cv.width,cv.height);x.fillStyle='#000';for(let r=0;r<n;r++)for(let c=0;c<n;c++)if(m[r][c])x.fillRect((c+4)*s,(r+4)*s,s,s);return cv.toDataURL('image/png').split(',')[1];}''', u)
            arr = np.asarray(Image.open(io.BytesIO(base64.b64decode(png))).convert('RGB'))[:, :, ::-1].copy()
            text, pts, _ = det.detectAndDecode(arr)
            record('QR decodes: ' + u[:48], text == u, text)
    else:
        print('SKIP QR decoding (cv2 missing)')
    record('QR too long returns null', page.evaluate("qrMatrix('https://x.co/'+'a'.repeat(200))===null"))

    load(page, ['a_before.png', 'a_after.png'])
    page.check('#showQR'); page.wait_for_timeout(200)
    im = render_png(page); W, H = im.size
    if cv2 is not None:
        arr = np.asarray(im)[:, :, ::-1].copy(); text, pts, _ = det.detectAndDecode(arr)
        record('QR in the rendered output decodes to the shop URL', text == 'https://www.laundry.com.tw/', text)
    page.fill('#qrUrl', 'javascript:alert(1)'); page.wait_for_timeout(100)
    plain = render_png(page); page.check('#showQR')
    page.uncheck('#showQR'); off = render_png(page)
    record('QR with a non-http URL draws nothing', np.array_equal(np.asarray(plain), np.asarray(off)))
    page.fill('#qrUrl', 'https://www.laundry.com.tw/'); page.select_option('#qrCorner', 'tl'); page.check('#showQR'); page.wait_for_timeout(100)
    tl = render_png(page); record('QR corner option moves the code', not np.array_equal(np.asarray(tl), np.asarray(im)))
    page.uncheck('#showQR')

    # ---- auto-align
    page.evaluate("(()=>{S.cfg.fit='contain';syncControls();commit();})()")
    sb = page.evaluate("(()=>{const a=subjectBox(item(S.before)),b=subjectBox(item(S.after));return [a,b];})()")
    record('Subject detection finds both subjects', all(sb) and abs(sb[0]['w'] - 560 / 800) < .05 and abs(sb[1]['w'] - 240 / 800) < .05, sb)
    page.click('#autoAlign'); page.wait_for_timeout(300)
    record('Auto-align gives both photos a transform', page.evaluate("S.tr.before.scale!==100||S.tr.after.scale!==100") and page.evaluate("S.tr.after.scale>S.tr.before.scale"), page.evaluate("JSON.stringify(S.tr)"))
    im = render_png(page); W, H = im.size; a = np.asarray(im).astype(int)
    def bbox(img, x0, x1):
        sub = img[int(H * .08):int(H * .88), x0:x1]; bg = np.array([236, 236, 230])
        m = (np.abs(sub - bg).sum(axis=2) > 60); ys, xs = np.where(m)
        return xs.min() + x0, xs.max() + x0, ys.min(), ys.max()
    g = page.evaluate("(()=>{const g=geometry(currentDoc());return [g.before.w,g.after.x]})()")
    bb = bbox(a, 0, g[0]); ba = bbox(a, g[1], W)
    hb, ha = bb[3] - bb[2], ba[3] - ba[2]
    record('Auto-align: subjects end up the same height (±6%)', abs(hb - ha) / max(hb, ha) < .06, (hb, ha))
    cyb, cya = (bb[2] + bb[3]) / 2, (ba[2] + ba[3]) / 2
    record('Auto-align: subjects share the same vertical centre (±4% of height)', abs(cyb - cya) < H * .04, (cyb, cya))
    page.click('#undoBtn'); record('Auto-align is undoable', page.evaluate("S.tr.before.scale===100&&S.tr.after.scale===100"))
    page.evaluate("S.tr.before.rotation=10"); page.click('#autoAlign')
    record('Auto-align refuses rotated photos with a message', page.evaluate("S.tr.after.scale===100") and 'error' in (page.locator('#status').get_attribute('class') or ''))
    page.evaluate("S.tr.before.rotation=0;S.tr.before=freshTransform();S.tr.after=freshTransform();commit()")

    # ---- exposure hint and match
    page.evaluate("resetSession&&resetSession()") if page.evaluate("typeof resetSession==='function'") else None
    page.wait_for_timeout(100)
    load(page, ['b_before.png', 'b_after.png'])
    ids = page.evaluate("S.items.map(i=>i.file.name)")
    page.evaluate("(()=>{const b=S.items.find(i=>i.file.name==='b_before.png'),a=S.items.find(i=>i.file.name==='b_after.png');assign('before',b.id);assign('after',a.id);})()"); page.wait_for_timeout(300)
    hint = page.locator('#lightHint').text_content()
    record('Large exposure gap shows a plain-language hint', '光線差很多' in hint, hint)
    base_img = render_png(page); W, H = base_img.size
    lb0, la0 = lum(base_img, (10, 10, 60, 60)), lum(base_img, (W - 60, 10, W - 10, 60))
    page.check('#matchLight'); page.wait_for_timeout(200)
    m_img = render_png(page); lb1, la1 = lum(m_img, (10, 10, 60, 60)), lum(m_img, (W - 60, 10, W - 10, 60))
    ctr = lambda im, side: lum(im, (int(W * (.12 if side == 'b' else .62)), int(H * .3), int(W * (.38 if side == 'b' else .88)), int(H * .6)))
    gap0 = abs(ctr(base_img, 'b') - ctr(base_img, 'a')); gap1 = abs(ctr(m_img, 'b') - ctr(m_img, 'a'))
    record('Exposure match narrows the brightness gap but not completely (capped)', gap1 < gap0 and gap1 > gap0 * .3, (round(gap0, 1), round(gap1, 1)))
    page.uncheck('#matchLight'); page.wait_for_timeout(100)
    again = render_png(page); record('Exposure match off restores the original pixels', np.array_equal(np.asarray(again), np.asarray(base_img)))
    page.evaluate("S.cfg.matchLight=false")

    # ---- slider tab
    page.click('#sliderTab'); page.wait_for_timeout(250)
    record('Slider view opens and editor hides', page.evaluate("!document.getElementById('sliderView').classList.contains('hidden')&&document.getElementById('editorView').classList.contains('hidden')"))
    def slider_px():
        d = page.evaluate("document.getElementById('sliderCanvas').toDataURL('image/png').split(',')[1]"); return Image.open(io.BytesIO(base64.b64decode(d))).convert('RGB')
    s1 = slider_px(); page.fill('#sliderRange', '90'); page.dispatch_event('#sliderRange', 'input'); page.wait_for_timeout(150); s2 = slider_px()
    record('Moving the slider changes the picture', not np.array_equal(np.asarray(s1), np.asarray(s2)))
    box = page.locator('#sliderCanvas').bounding_box(); page.mouse.move(box['x'] + box['width'] * .5, box['y'] + box['height'] * .5); page.mouse.down(); page.mouse.move(box['x'] + box['width'] * .2, box['y'] + box['height'] * .5, steps=5); page.mouse.up()
    record('Dragging on the canvas moves the divider', 15 <= int(page.input_value('#sliderRange')) <= 25, page.input_value('#sliderRange'))
    page.click('#editorTab'); record('Back to the editor from the slider', page.evaluate("document.getElementById('sliderView').classList.contains('hidden')&&!document.getElementById('editorView').classList.contains('hidden')"))

    # ---- caption suggestions
    page.select_option('#capItem', '球鞋'); page.select_option('#capTreat', '除臭保養'); page.click('#capUse')
    cap = page.input_value('#capText')
    record('Caption fills the title and writes a post text', page.evaluate("S.cfg.title==='球鞋除臭保養案例'&&S.cfg.showTitle") and '球鞋除臭保養案例' in cap and 'laundry.com.tw' in cap, cap[:40])
    record('Caption text has none of the banned claim words', not any(w in cap for w in ['最', '第一', '唯一', '保證', '永久']))
    page.click('#capCopy'); page.wait_for_timeout(150)
    record('Caption copy reaches the clipboard', page.evaluate("navigator.clipboard.readText()") == cap)
    page.evaluate("S.cfg.showTitle=false;S.cfg.title='';syncControls();commit()")

    # ---- copy / share finished image
    page.click('#copyImg'); page.wait_for_timeout(1200)
    n = page.evaluate("(async()=>{const it=await navigator.clipboard.read();return it.length?it[0].types:[]})()")
    record('Copy image puts a PNG on the clipboard', 'image/png' in n, n)
    page2 = ctx.new_page(); page2.on('dialog', lambda d: d.accept()); page2.add_init_script("navigator.canShare=()=>true;navigator.share=async d=>{window.__shared={n:d.files[0].name,t:d.files[0].type,s:d.files[0].size};}")
    page2.goto(f'http://127.0.0.1:{port}/index.html'); page2.wait_for_timeout(400)
    page2.locator('#fileInput').set_input_files([str(work / 'a_before.png'), str(work / 'a_after.png')]); page2.wait_for_function('()=>S.items.length>=2'); page2.wait_for_timeout(300)
    page2.click('#shareImg'); page2.wait_for_function('()=>window.__shared!==null&&window.__shared!==undefined', timeout=15000)
    sh = page2.evaluate('window.__shared'); record('Share sends a JPG file to the share sheet', sh['t'] == 'image/jpeg' and sh['n'].endswith('.jpg') and sh['s'] > 1000, sh)
    page2.close()
    record('Share button is hidden when the browser has no Web Share', page.evaluate("('share' in navigator)||document.getElementById('shareImg').hidden===true"))

    # ---- paste
    page.click('#clearFiles'); page.wait_for_timeout(200)
    b64 = base64.b64encode((work / 'paste_me.png').read_bytes()).decode()
    page.evaluate('''b64=>{const u=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));const dt=new DataTransfer();dt.items.add(new File([u],'image.png',{type:'image/png'}));const ev=new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true});document.body.dispatchEvent(ev);window.__pasteHandled=ev.defaultPrevented;}''', b64)
    page.wait_for_function('()=>!S.importing&&S.items.length>=1', timeout=10000)
    record('Ctrl+V of an image adds a photo with a readable name', page.evaluate("S.items.length===1&&/^貼上_\\d{8}_\\d{6}_\\d+\\.png$/.test(S.items[0].file.name)&&window.__pasteHandled"), page.evaluate("S.items.map(i=>i.file.name)"))
    page.evaluate('''()=>{const dt=new DataTransfer();dt.setData('text/plain','hello');const ev=new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true});document.body.dispatchEvent(ev);window.__textPrevented=ev.defaultPrevented;}''')
    record('Pasting plain text is left alone', page.evaluate("window.__textPrevented===false&&S.items.length===1"))
    page.focus('#title'); page.evaluate('''b64=>{const u=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));const dt=new DataTransfer();dt.items.add(new File([u],'image.png',{type:'image/png'}));const ev=new ClipboardEvent('paste',{clipboardData:dt,bubbles:true,cancelable:true});document.activeElement.dispatchEvent(ev);window.__titlePrevented=ev.defaultPrevented;}''', b64)
    record('Pasting while typing in a text box is left alone', page.evaluate("window.__titlePrevented===false&&S.items.length===1"))

    # ---- pair by order
    page.click('#clearFiles'); page.wait_for_timeout(200)
    load(page, ['IMG_0001.png', 'IMG_0002.png', 'IMG_0003.png', 'IMG_0004.png'])
    page.click('#pairOrder'); page.wait_for_timeout(300)
    cs = page.evaluate("S.cases.map(c=>[item(c.doc.before).file.name,item(c.doc.after).file.name])")
    record('Pair by order makes 2 batch cases (1→2, 3→4)', cs == [['IMG_0001.png', 'IMG_0002.png'], ['IMG_0003.png', 'IMG_0004.png']], cs)
    page.click('#photosTab'); page.click('#pairOrder'); record('A second pass has nothing left to pair', len(page.evaluate("S.cases")) == 2)

    # ---- remembered settings (real origin, real localStorage)
    page.click('#photosTab')
    page.evaluate("(()=>{S.cfg.watermark='測試店名';S.cfg.afterLabelBg='#223344';S.cfg.showTitle=true;S.cfg.title='不應被記住';syncControls();commit();})()")
    page.wait_for_timeout(2200)
    page.reload(); page.wait_for_timeout(600)
    record('Reload brings back watermark and label colour', page.evaluate("S.cfg.watermark==='測試店名'&&S.cfg.afterLabelBg==='#223344'"))
    record('Reload does not bring back the title', page.evaluate("S.cfg.title===''&&S.cfg.showTitle===false"))
    record('Undo is empty right after the settings are restored', page.evaluate("document.getElementById('undoBtn').disabled===true"))
    page.uncheck('#rememberCfg'); page.wait_for_timeout(100)
    record('Turning memory off deletes the stored settings', page.evaluate("localStorage.getItem('en_compare_lastcfg_v1')===null"))
    page.evaluate("S.cfg.watermark='不該存';commit()"); page.wait_for_timeout(2000); record('With memory off nothing is stored', page.evaluate("localStorage.getItem('en_compare_lastcfg_v1')===null"))
    page.check('#rememberCfg'); page.click('#resetCfg'); page.wait_for_timeout(2000)
    record('Reset restores the defaults', page.evaluate("S.cfg.watermark==='沂恩精緻洗衣坊'&&S.cfg.beforeText==='洗前'"))
    page.evaluate("localStorage.setItem('en_compare_lastcfg_v1','{\"cfg\":{\"width\":99999999,\"layout\":\"bogus\"}}')"); page.reload(); page.wait_for_timeout(500)
    record('A corrupt stored setting is ignored', page.evaluate("S.cfg.width===1600") and not errors, errors)
    page.evaluate("localStorage.clear()")

    # ---- old saved data still loads (favourites and old settings files keep their own label text)
    old = {'version': '5.8', 'cfg': {'beforeText': 'BEFORE', 'afterText': 'AFTER', 'width': 1200, 'layout': 'custom', 'height': 800, 'autoHeight': False}}
    page.locator('#settingsInput').set_input_files({'name': 'old.json', 'mimeType': 'application/json', 'buffer': json.dumps(old).encode()}); page.wait_for_timeout(200)
    record('An old settings file keeps its BEFORE / AFTER text and gets defaults for new fields', page.evaluate("S.cfg.beforeText==='BEFORE'&&S.cfg.showQR===false&&S.cfg.matchLight===false&&S.cfg.qrSize===12"))
    page.evaluate("localStorage.setItem('en_compare_favorites_v1',JSON.stringify({type:'favorites',version:1,favorites:[{id:'x1',name:'舊版型',created:'2026-01-01T00:00:00Z',cfg:{width:1080,height:1080,layout:'custom',autoHeight:false,beforeText:'BEFORE',afterText:'AFTER'}}]}))")
    page.reload(); page.wait_for_timeout(500)
    fav = page.evaluate("document.getElementById('favoriteList').innerText")
    record('A favourite saved by v6.2 is still listed', '舊版型' in fav, fav[:60])
    page.evaluate("localStorage.clear()")

    # ---- PWA over http
    ctx2 = browser.new_context(viewport={'width': 1200, 'height': 800}); pw = ctx2.new_page(); reqs = []
    pw.on('request', lambda r: reqs.append(r.url)); pw.goto(f'http://127.0.0.1:{port}/index.html'); pw.wait_for_timeout(1500)
    sw = pw.evaluate("navigator.serviceWorker.getRegistration().then(r=>!!r)")
    record('Service worker registers over http', sw)
    mf = ctx2.request.get(f'http://127.0.0.1:{port}/manifest.webmanifest').json()
    record('Manifest has Chinese name, standalone display and icons', mf['display'] == 'standalone' and '沂恩' in mf['name'] and len(mf['icons']) >= 2, mf['name'])
    pw.evaluate("navigator.serviceWorker.ready.then(()=>1)"); pw.wait_for_timeout(800)
    ctx2.set_offline(True); pw.reload(); pw.wait_for_timeout(800)
    record('Offline reload still shows the tool', pw.locator('#toolboxOpen').count() == 1)
    ctx2.set_offline(False)
    cross = [u for u in reqs if not u.startswith(f'http://127.0.0.1:{port}') and not u.startswith('blob:') and not u.startswith('data:')]
    record('No request leaves the local server', not cross, cross)
    ctx2.close()

    # ---- mobile layout
    mctx = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True); pm = mctx.new_page(); pm.on('dialog', lambda d: d.accept())
    pm.goto(f'http://127.0.0.1:{port}/index.html'); pm.wait_for_timeout(500)
    top = pm.evaluate("document.getElementById('preview').getBoundingClientRect().top")
    record('Mobile: the preview canvas starts within the first screen', top < 500, top)
    pm.locator('#fileInput').set_input_files([str(work / 'a_before.png'), str(work / 'a_after.png')]); pm.wait_for_function('()=>S.items.length>=2'); pm.wait_for_timeout(400)
    hs = pm.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1")
    record('Mobile: no horizontal scrolling', hs)
    small = pm.evaluate("[...document.querySelectorAll('.top .actions button')].filter(b=>b.getBoundingClientRect().height<38).length")
    record('Mobile: header buttons are tall enough to tap', small == 0, small)
    mctx.close()

    record('No unhandled JS errors in the whole run', not errors, errors)
    browser.close()
httpd.shutdown()
out = root / 'tests' / 'results_v63.json'
out.write_text(json.dumps({'total': len(results), 'passed': sum(r['passed'] for r in results), 'results': results}, ensure_ascii=False, indent=1), encoding='utf-8')
print('TOTAL', len(results), 'PASS', sum(r['passed'] for r in results))
