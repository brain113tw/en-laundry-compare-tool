"""Developer regression checks for studio.html, used the way a visitor uses it: from outside, with mouse, finger and keyboard.

    python tests/check_studio.py                 everything
    python tests/check_studio.py first saves     only some parts: first, phone, saves, photos, edits, bridge (they can run side by side)

Needs Python, Playwright, Pillow and Chromium (set CHROMIUM_EXECUTABLE or have `chromium` on PATH). ffmpeg and ffprobe are used
for the video checks when they are installed. The page itself needs none of this.
Photos are made up here or rendered by us, never customer photos.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat
import base64, functools, http.server, io, json, math, os, random, re, shutil, subprocess, sys, tempfile, threading, time, urllib.parse

root = Path(__file__).resolve().parents[1]
parts = sys.argv[1:] or ['first', 'phone', 'saves', 'photos', 'edits', 'bridge']
work = Path(tempfile.mkdtemp(prefix='en-studio-tests-')); print('Temporary test artifacts:', work)
site = work / 'site'; (site / 'vendor').mkdir(parents=True)
for f in ('studio.html', 'index.html', 'sw.js', 'vendor/heic-decoder.html'): shutil.copy(root / f, site / f)
lone = work / 'lone'; lone.mkdir(); shutil.copy(root / 'index.html', lone / 'index.html')
results = []


def record(name, ok, detail=''):
    results.append({'test': name, 'passed': bool(ok), 'detail': str(detail)}); print(('PASS ' if ok else 'FAIL ') + name, detail, flush=True); assert ok, (name, detail)


# ---------------------------------------------------------------- made-up photos
def picture(seed, tint, size=(900, 700)):
    """A few hundred random shapes: plenty to recognise. The same seed gives the same scene, tint decides its colour."""
    r = random.Random(seed); im = Image.new('RGB', size, tuple(int(110 * t) for t in tint)); d = ImageDraw.Draw(im)
    for _ in range(260):
        x, y, a, b, v = r.uniform(-60, size[0]), r.uniform(-60, size[1]), r.uniform(14, 110), r.uniform(14, 90), r.randint(40, 235); d.ellipse((x, y, x + a, y + b), fill=tuple(min(255, int(v * t)) for t in tint)) if r.random() < .5 else d.rectangle((x, y, x + a, y + b), fill=tuple(min(255, int(v * t)) for t in tint))
    return im.filter(ImageFilter.GaussianBlur(1))


def saved(im, name, **kw): im.save(work / name, **kw); return str(work / name)


def tilted(im):
    """The same thing photographed from slightly further to one side: each corner lands somewhere else."""
    w, h = im.size; ends = [((0, 0), (w * .06, h * .045)), ((w, 0), (w * .985, -h * .01)), ((w, h), (w * 1.03, h * .92)), ((0, h), (-w * .025, h * 1.03))]; rows = []
    for (u, v), (x, y) in ends: rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y, u], [0, 0, 0, x, y, 1, -v * x, -v * y, v]]
    for i in range(8):                                   # eight equations, eight unknowns
        k = max(range(i, 8), key=lambda r: abs(rows[r][i])); rows[i], rows[k] = rows[k], rows[i]; rows[i] = [a / rows[i][i] for a in rows[i]]
        for r in range(8):
            if r != i: rows[r] = [a - rows[r][i] * b for a, b in zip(rows[r], rows[i])]
    return im.transform(im.size, Image.PERSPECTIVE, [r[8] for r in rows], Image.BICUBIC)


red, blue = (1.0, .45, .40), (.40, .55, 1.0)
before_png = saved(picture(5, red), 'sofa_before.png'); after_png = saved(picture(5, blue).rotate(3, Image.BICUBIC, fillcolor=(60, 80, 140)), 'sofa_after.png'); other_png = saved(picture(99, blue), 'garden.png')


def tone(im, box=None):
    """'red', 'blue' or 'mixed': which of our two tints a picture (or a part of it) has."""
    r, g, b = ImageStat.Stat(im.crop(box) if box else im).mean[:3]; return 'red' if r > b * 1.3 else 'blue' if b > r * 1.3 else 'mixed'


def difference(a, b, size=(135, 169)): return sum(ImageStat.Stat(ImageChops.difference(a.convert('RGB').resize(size, Image.LANCZOS), b.convert('RGB').resize(size, Image.LANCZOS))).mean) / 3


def until(page, expression, seconds=20):
    """Wait for something to become true. Playwright's own wait_for_function needs eval(), which these pages rightly forbid."""
    end = time.time() + seconds
    while time.time() < end:
        if page.evaluate(expression): return
        page.wait_for_timeout(60)
    raise AssertionError('never happened: ' + expression + ' ' + str(page.evaluate("({ y: scrollY, window: [innerWidth, innerHeight], page: document.documentElement.scrollHeight, at: document.activeElement?.id, hint: document.getElementById('hint')?.textContent, trouble: document.getElementById('trouble')?.textContent, note: document.getElementById('matchNote')?.textContent })")))


def settle(page, ms=100):
    """Wait a moment, and then until everything asked for so far has been painted, however busy the computer is."""
    page.wait_for_timeout(ms); page.evaluate("new Promise(done => { let n = 4; const next = () => n-- ? requestAnimationFrame(next) : setTimeout(done, 5); next(); })")


# ---------------------------------------------------------------- the page
class Visit:
    def __init__(self, browser, url, init='', **options):
        self.context = browser.new_context(**{'viewport': {'width': 1440, 'height': 900}, 'locale': 'en-US', 'accept_downloads': True, **options}); self.page = p = self.context.new_page(); self.errors, self.requests = [], []
        p.on('pageerror', lambda e: self.errors.append(str(e))); p.on('console', lambda m: self.errors.append(m.text) if m.type == 'error' else None); p.on('request', lambda r: self.requests.append(r.url))
        if init: p.add_init_script(init)
        p.goto(url); p.wait_for_selector('#matchNote:not(:empty)', timeout=20000); settle(p, 300)

    def __enter__(self): return self
    def __exit__(self, *_): self.context.close()
    def text(self, selector): return self.page.locator(selector).inner_text().strip()
    def pick(self, group, value): self.page.locator(f'[name={group}][value={value}]').check(force=True); settle(self.page, 120)
    def stage(self): return Image.open(io.BytesIO(base64.b64decode(self.page.evaluate("document.getElementById('stage').toDataURL('image/png')").split(',')[1]))).convert('RGB')

    def after(self, action):
        """Do something that changes the photos, wait until they have been compared, and return what the page says about it."""
        self.page.evaluate("document.getElementById('matchNote').textContent = ''"); action()
        for _ in range(250):
            note = self.text('#matchNote')
            if note and note not in ('Comparing the two photos…', '正在比對兩張照片…'): return note
            settle(self.page, 100)
        raise AssertionError('never finished comparing')

    def seek(self, part): self.page.locator('#seek').evaluate('(e, v) => { e.value = v; e.dispatchEvent(new Event("input")); }', part * 1000); settle(self.page, 90); return self.stage()

    def save(self, kind, name):
        self.pick('kind', kind)
        with self.page.expect_download(timeout=150000) as d: self.page.locator('#save').click()
        path = work / (name + Path(d.value.suggested_filename).suffix); d.value.save_as(path); self.page.wait_for_selector('#result:not([hidden])'); return path, d.value.suggested_filename

    def at(self, x, y): b = self.page.locator('#stage').bounding_box(); return b['x'] + b['width'] * x, b['y'] + b['height'] * y

    def scrub(self, mouse=None, rows=9):
        m = self.page.mouse; m.move(*self.at(.1, .08)); m.down()
        for i in range(rows):
            a, b = (.06, .94) if i % 2 == 0 else (.94, .06)
            for k in range(13): m.move(*self.at(a + (b - a) * k / 12, .08 + .88 * i / (rows - 1))); self.page.wait_for_timeout(8)
            if not self.page.locator('#print.scrub').count(): break
        m.up()


def home(folder=site): return (folder / 'studio.html').as_uri()


def first(browser):
    if shutil.which('node'):
        r = subprocess.run(['node', 'tools/build_studio.mjs', '--check'], cwd=root, capture_output=True, text=True); record('studio.html is exactly what its sources give', r.returncode == 0, (r.stdout + r.stderr).strip()[-120:])
    with Visit(browser, home()) as v:
        p = v.page
        record('Opens from disk without errors', not v.errors, v.errors)
        record('Says that the sample photos are renderings', '3D renderings' in v.text('#sampleNote'))
        m = re.search(r'turned ([\d.]+)° and enlarged ([\d.]+)%', v.text('#matchNote'))
        record('The sample is lined up as its 3D cameras say (2.6 degrees, 7.5 %)', m and abs(float(m[1]) - 2.6) <= .3 and abs(float(m[2]) - 7.5) <= .7, v.text('#matchNote'))
        dirty = v.stage(); settle(p, 1700); record('Shows what the sponge does before anybody touches it', difference(dirty, v.stage()) > 1.5, round(difference(dirty, v.stage()), 1))
        v.scrub(); until(p, "document.getElementById('hint').textContent.startsWith('Spotless')", 8)
        record('Scrubbing with the mouse gets it clean, and the scrub becomes the reveal', p.locator('[name=effect][value=scrub]').is_checked() and p.locator('#play.playing').count() == 1, v.text('#hint'))
        for effect in ('foam', 'wipe', 'iris', 'fade'):
            v.pick('effect', effect); p.locator('#seek').evaluate("(e) => { e.value = 60; e.dispatchEvent(new Event('input')); }"); settle(p, 80); a = v.stage(); p.locator('#seek').evaluate("(e) => { e.value = 660; e.dispatchEvent(new Event('input')); }"); settle(p, 80); b = v.stage()
            if effect == 'foam': start, end = a, b
            else: record(f'{effect}: starts with the same Before and ends with the same After as foam', difference(a, start) < 1.2 and difference(b, end) < 2.5, (round(difference(a, start), 2), round(difference(b, end), 2)))
        p.locator('#stage').focus(); p.keyboard.press('Space'); playing = p.locator('#play.playing').count(); p.keyboard.press('Space'); record('The space bar plays and pauses', playing == 1 and p.locator('#play.playing').count() == 0)
        blocked = p.evaluate("""() => new Promise(done => { const seen = []; document.addEventListener('securitypolicyviolation', e => seen.push(e.effectiveDirective)); setTimeout(async () => { let sent = 0; try { await fetch('https://example.invalid/', {mode: 'no-cors'}); sent = 1; } catch (e) {}
            const i = new Image(); i.src = 'https://example.invalid/a.png'; const s = document.createElement('script'); s.textContent = 'window.__ran = 1'; document.head.append(s); setTimeout(() => done([sent, window.__ran || 0, seen.sort().join()]), 300); }, 0); })""")
        record('The browser refuses to send, load or run anything else on this page', blocked[0] == 0 and blocked[1] == 0 and 'connect-src' in blocked[2] and 'img-src' in blocked[2] and 'script-src' in blocked[2], blocked)
        outside = [u for u in v.requests if not u.startswith(('file:', 'data:', 'blob:'))]; record('No request left the page', not [u for u in outside if 'example.invalid' not in u], outside[:3])
    with Visit(browser, home()) as v:
        p = v.page; p.locator('#language').select_option('zh-Hant'); settle(p, 200)
        record('Traditional Chinese: headline, labels and buttons change', v.text('#headline') == '來，把熊熊刷乾淨。' and p.locator('#word1').input_value() == '洗前' and v.text('#save') == '存成影片' and p.locator('html').get_attribute('lang') == 'zh-Hant', v.text('#headline'))
        p.locator('#word1').fill('Vorher'); p.locator('#wordBy').fill('@shop'); settle(p, 300); p.locator('#language').select_option('ja'); settle(p, 200)
        record('Japanese: a label somebody typed stays, the other one is translated', p.locator('#word1').input_value() == 'Vorher' and p.locator('#word2').input_value() == 'アフター' and v.text('#headline') == 'くまを洗ってみて。')
        q = v.context.new_page(); q.goto(home() + '#zh-Hant&patio'); q.wait_for_selector('#matchNote:not(:empty)'); a = q.locator('#headline').inner_text(); q.goto('about:blank'); q.goto(home() + '#toString&constructor'); q.wait_for_selector('#matchNote:not(:empty)'); record('A link can choose language and sample, and nonsense in it does no harm', a == '來，把磁磚刷乾淨。' and q.locator('html').get_attribute('lang') == 'ja', a); q.close()
        p.reload(); p.wait_for_selector('#matchNote:not(:empty)'); record('Language and shop name are remembered, photos and labels are not', p.locator('html').get_attribute('lang') == 'ja' and p.locator('#wordBy').input_value() == '@shop' and p.locator('#word1').input_value() == 'ビフォー')
    wide = []
    with Visit(browser, home()) as v:
        for lang in ('en', 'zh-Hant', 'ja'):
            v.page.locator('#language').select_option(lang)
            for w, h in ((320, 640), (390, 844), (768, 1024), (1024, 768), (1440, 900), (1920, 1080)):
                v.page.set_viewport_size({'width': w, 'height': h}); settle(v.page, 220); over = v.page.evaluate('document.documentElement.scrollWidth - innerWidth'); b = v.page.locator('#stage').bounding_box(); v.page.locator('#slotBefore').scroll_into_view_if_needed(); go = v.page.locator('#save').bounding_box(); v.page.evaluate('scrollTo(0, 0)')
                if over > 0 or b['x'] < 0 or b['x'] + b['width'] > w or go['y'] + go['height'] > h + 1 or b['width'] < 120: wide.append((lang, w, over, b, go))
        record('Nothing sticks out at six window sizes in three languages, and the save button stays in view next to the controls', not wide, wide[:2])
    with Visit(browser, home(), reduced_motion='reduce') as v:
        a = v.stage(); settle(v.page, 900); record('Stands still for people who asked for less motion', difference(a, v.stage()) < .05 and v.page.locator('#play.playing').count() == 0)


def phone(browser):
    sizes = {'small Android': (360, 640), 'iPhone SE': (375, 553), 'iPhone': (390, 664), 'big Android': (412, 785), 'big iPhone': (430, 739)}; bad = []; touch = dict(has_touch=True, is_mobile=True)
    where = '''() => { const r = q => { const e = document.querySelector(q); if (!e.getClientRects().length) return null; const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; }; return { title: r('.name b'), tongue: r('.tongue'), star: r('.star'), stage: r('#stage'), deck: r('.deck'), bar: r('#go'), save: r('#save'), tools: [...document.querySelectorAll('#playTools > *')].filter(e => e.getClientRects().length).map(e => Math.round(e.getBoundingClientRect().top + e.offsetHeight / 2)), wide: document.documentElement.scrollWidth - innerWidth, high: innerHeight, y: scrollY }; }'''
    fits = lambda r, rows: r['wide'] <= 0 and r['deck'][3] <= r['bar'][1] + 1 and r['bar'][3] <= r['high'] + 1 and r['title'][2] <= r['tongue'][0] + 1 and r['tongue'][2] <= r['star'][0] + 1 and r['star'][3] - r['star'][1] < 45 and r['stage'][2] - r['stage'][0] >= 170 and len(set(r['tools'])) <= rows
    for lang in ('en', 'zh-Hant', 'ja'):
        for name, (w, h) in sizes.items():
            with Visit(browser, home() + '#' + lang, viewport={'width': w, 'height': h}, **touch) as v:
                r = v.page.evaluate(where); fits(r, 1) or bad.append((lang, name, 'opened', r)); v.page.locator('#play').tap(); settle(v.page, 120); r = v.page.evaluate(where); fits(r, 1) or bad.append((lang, name, 'playing', r))
    record('Five phone sizes, three languages: headline, picture, hint, buttons and Save fit on the first screen', not bad, bad[:2])
    with Visit(browser, home(), viewport={'width': 390, 'height': 664}, device_scale_factor=2, **touch) as v:
        p = v.page; s = v.context.new_cdp_session(p); send = lambda kind, pts: s.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [{'x': x, 'y': y} for x, y in pts]}); send('touchStart', [v.at(.1, .1)])
        for i in range(10):
            a, b = (.05, .95) if i % 2 == 0 else (.95, .05)
            for k in range(11): send('touchMove', [v.at(a + (b - a) * k / 10, .08 + .88 * i / 9)]); p.wait_for_timeout(6)
        send('touchEnd', []); until(p, "document.getElementById('hint').textContent.startsWith('Spotless')", 8); r = p.evaluate(where); record('Works with a finger, the page does not scroll away under it, and Save is right there', r['y'] == 0 and fits(r, 1) and v.text('#scrubIt') == 'Scrub again' and not v.errors, r)
        p.locator('#hop').tap(); until(p, "document.getElementById('panel').getBoundingClientRect().top < 40 && document.getElementById('hop').title === 'Back to the picture'"); settle(p, 300); p.locator('#hop').tap(); until(p, "scrollY === 0 && document.getElementById('hop').title === 'Settings'"); record('The button next to Save goes to the settings and back', True)
        p.locator('#hop').tap(); until(p, "scrollY > 300"); settle(p, 500); p.locator('#byHand').tap(); until(p, "scrollY === 0"); settle(p, 200); free = p.evaluate('''() => ['#editReset', '#editDone', '#handTools button:last-child'].every(q => { const e = document.querySelector(q), b = e.getBoundingClientRect(); return document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2) === e; })'''); record('Adjusting by hand, chosen in the settings, goes up to the picture, and nothing covers its buttons', p.locator('#handTools').is_visible() and free, free); p.locator('#editDone').tap()
        p.locator('#pickBefore').set_input_files([str(root / 'studio' / 'assets' / f) for f in ('patio-before.webp', 'patio-after.webp')]); until(p, "document.getElementById('sampleNote').hidden && document.querySelector('#matchNote.good')", 25); settle(p, 300); r = p.evaluate(where); record('Own photos: the bigger picture, the time line and the buttons fit as well', fits(r, 2) and v.text('#hint') == '' and r['y'] == 0, r)
        # a photo whose colour tells the place: what is under two fingers has to stay under them
        ruler = Image.new('RGB', (900, 700)); ruler.putdata([(x * 255 // 899, y * 255 // 699, 90) for y in range(700) for x in range(900)]); pair = [saved(Image.new('RGB', (900, 700), (128, 128, 128)), 'grey_before.png'), saved(ruler, 'ruler_after.png')]; p.locator('#pickBefore').set_input_files(pair); until(p, "document.querySelector('#matchNote.poor')", 25); settle(p, 300)
        def pinch(tool, turn):
            p.locator(tool).evaluate('e => e.click()'); settle(p, 500); a = v.stage(); b = p.locator('#stage').bounding_box(); ends = lambda k: [(b['x'] + b['width'] * (.38 + .24 * k) + s * (30 + 26 * k) * math.cos(turn * k), b['y'] + b['height'] * (.45 + .08 * k) + s * (30 + 26 * k) * math.sin(turn * k)) for s in (-1, 1)]; send('touchStart', ends(0))
            for i in range(1, 11): send('touchMove', ends(i / 10)); p.wait_for_timeout(16)
            send('touchEnd', []); settle(p, 250); c = v.stage(); at = lambda im, x, y: im.getpixel((round(im.width * x), round(im.height * y))); there = at(a, .38, .45), at(c, .62, .53), at(c, .38, .45); p.locator('#editDone').tap(); settle(p, 200); return max(abs(x - y) for x, y in zip(*there[:2])), max(abs(x - y) for x, y in zip(there[0], there[2])), there
        one = pinch('#frameIt', 0); p.locator('#swap').tap(); until(p, "document.querySelector('#matchNote.poor')", 25); settle(p, 300); two = pinch('#byHand', .4); record('Two fingers move, enlarge and turn a photo in one go, and what is under them stays there', max(one[0], two[0]) <= 5 and min(one[1], two[1]) > 8, (one, two))
        p.evaluate("document.querySelector('[name=kind][value=page]').click()")
        with p.expect_download(timeout=30000): p.locator('#save').tap()
        until(p, "!document.getElementById('result').hidden"); settle(p); p.evaluate('scrollTo(0, 1e6)'); settle(p, 300); a = p.locator('footer').bounding_box(); b = p.locator('#go').bounding_box(); record('After saving, the end of the page can still be scrolled above the bar', a['y'] + a['height'] <= b['y'] + 1, (a, b))
        size = p.locator('#stage').bounding_box()['width']; p.set_viewport_size({'width': 390, 'height': 720}); settle(p, 300); record('The picture keeps its size when the address bar folds away', abs(p.locator('#stage').bounding_box()['width'] - size) < 1, size); record('No script errors on the phone', not v.errors, v.errors)


def frames_of(path, times):
    out = []
    for t in times:
        f = work / f'{path.stem}-{t}.png'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', str(path), '-frames:v', '1', '-update', '1', str(f)], check=True); out.append(Image.open(f).convert('RGB'))
    return out


def saves(browser):
    with Visit(browser, home()) as v:
        p = v.page; p.locator('#word1').fill('<b>"Then"'); p.locator('#word2').fill('Now'); p.locator('#wordBy').fill('Tom & <i>Co'); settle(p, 300); slider, name = v.save('page', 'slider'); html = slider.read_text(encoding='utf-8')
        photos = [Image.open(io.BytesIO(base64.b64decode(x))).convert('RGB') for x in re.findall(r'src="data:image/jpeg;base64,([^"]+)"', html)]; now, then = photos
        record('Web slider: one file with both photos in it and nothing to load', name == 'bear-before-after.html' and len(photos) == 2 and then.size == now.size and not re.search(r'(src|href)="(?!data:|THIS)', html), (name, then.size, len(html) // 1024))
        record('The embed code is offered', p.locator('#copyCode').is_visible() and 'Star it on GitHub' in v.text('#result')); record('The shop name is on the slider too, as text and not as code', html.count('Tom &amp; &lt;i&gt;Co</p>') == 1 and '<i>Co' not in html)
        q = v.context.new_page(); bad = []; q.on('pageerror', lambda e: bad.append(str(e))); q.on('console', lambda m: bad.append(m.text) if m.type == 'error' else None); q.set_viewport_size({'width': 800, 'height': 1000}); q.goto(slider.as_uri()); settle(q, 300); b = q.locator('.ba').bounding_box(); q.mouse.move(b['x'] + 60, 500); q.mouse.down(); q.mouse.move(b['x'] + b['width'] * .25, 500, steps=4); q.mouse.up(); pos = lambda: float(q.evaluate("document.querySelector('.ba').style.getPropertyValue('--p')").rstrip('%')); a = pos(); q.keyboard.press('ArrowRight'); q.keyboard.press('ArrowRight')
        record('The saved slider moves with the mouse and the arrow keys, and shows typed words as words', abs(a - 25) < 1 and pos() == a + 1 or abs(pos() - a - 1) < .6 and not bad and q.locator('.one').inner_text() == '<b>"Then"', (a, pos(), bad)); q.close()
        p.locator('#word1').fill('Before'); p.locator('#word2').fill('After'); settle(p, 300)
        v.pick('effect', 'wipe'); film, name = v.save('video', 'film'); record('Video: saved as MP4 and thanked for', name == 'bear-before-after.mp4' and film.stat().st_size > 300000 and film.read_bytes()[4:8] == b'ftyp' and 'Saved' in v.text('#resultNote'), v.text('#resultNote'))
        if shutil.which('ffprobe') and shutil.which('ffmpeg'):
            i = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(film)], capture_output=True, text=True, check=True).stdout); s = i['streams'][0]
            record('Video: H.264, 1080 x 1350, 30 frames a second, standard colours', (s['codec_name'], s['width'], s['height'], s['r_frame_rate'], s['pix_fmt'], s.get('color_range'), s.get('color_space')) == ('h264', 1080, 1350, '30/1', 'yuv420p', 'tv', 'bt709') and abs(float(s['duration']) - 5.2) < .05 and int(s['nb_frames']) == 156, (s['duration'], s['nb_frames']))
            errors = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(film), '-f', 'null', '-'], capture_output=True, text=True).stderr; a, b = frames_of(film, (.3, 3.4)); record('Video: decodes cleanly, starts with the Before and rests on the After, in the same colours', not errors and difference(a, then) < 3.2 and difference(b, now) < 3.2 and difference(a, now) > 12, (errors[:80], round(difference(a, then), 2), round(difference(b, now), 2)))
        gif, name = v.save('gif', 'anim'); im = Image.open(gif); total = 0; last = None
        for k in range(im.n_frames): im.seek(k); total += im.info['duration']; last = im.convert('RGB') if k == int(im.n_frames * .66) else last
        record('GIF: plays for as long as the video, loops, and shows the After', name.endswith('.gif') and im.n_frames == 78 and abs(total - 5200) < 40 and im.info.get('loop') == 0 and difference(last, now) < 5, (im.size, im.n_frames, total, round(difference(last, now), 2), gif.stat().st_size // 1024))
        v.pick('kind', 'picture'); v.pick('shape', 'photo'); shown = v.stage(); jpg, name = v.save('picture', 'pair'); im = Image.open(jpg).convert('RGB'); w, h = im.size
        record('Picture: both photos whole, side by side, and exactly what the preview showed', name.endswith('.jpg') and (w, h) == (1620, 1080) and difference(im, shown, (160, 107)) < 2 and difference(im.crop((0, 0, w // 2, h)), im.crop((w // 2, 0, w, h))) > 12, (w, h, round(difference(im, shown, (160, 107)), 2)))
        for shape, size in (('story', (1080, 1920)), ('square', (1080, 1080)), ('wide', (1920, 1080))): v.pick('shape', shape); f, _ = v.save('picture', shape); assert Image.open(f).size == size, (shape, Image.open(f).size)
        record('Picture: every shape has the size social networks ask for', True)
        v.pick('kind', 'video'); v.pick('shape', 'wide'); p.locator('#save').click(); p.locator('#stop').click(timeout=10000); until(p, "document.getElementById('trouble').textContent.startsWith('Stopped')", 15); record('Stop stops: nothing is saved and the page is ready again', p.locator('#save').is_enabled() and p.locator('#result').is_hidden() and v.text('#save') == 'Save video')
        record('No script errors while saving', not v.errors, v.errors)
    # browsers that cannot write H.264, and browsers that cannot write any video
    with Visit(browser, home(), "const ask = VideoEncoder.isConfigSupported.bind(VideoEncoder); VideoEncoder.isConfigSupported = async c => /^avc/.test(c.codec) ? { supported: false, config: c } : ask(c);") as v:
        v.pick('effect', 'wipe'); v.pick('shape', 'square'); film, name = v.save('video', 'spare')
        if shutil.which('ffprobe') and shutil.which('ffmpeg'):
            s = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', str(film)], capture_output=True, text=True, check=True).stdout)['streams'][0]; errors = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(film), '-f', 'null', '-'], capture_output=True, text=True).stderr; a, b = frames_of(film, (.3, 3.4)); record('Without H.264 the video is written as VP9, and it plays', (s['codec_name'], s['width'], s['height'], int(s['nb_frames'])) == ('vp9', 1080, 1080, 156) and not errors and difference(a, b, (135, 135)) > 12 and not v.errors, (s['codec_name'], s['nb_frames'], errors[:80], v.errors))
    with Visit(browser, home(), 'delete window.VideoEncoder;') as v:
        until(v.page, "document.querySelector('[name=kind][value=video]').disabled", 5); told = v.text('[data-pick=video]'); start = v.text('#save'); gif, name = v.save('gif', 'instead'); v.page.locator('#language').select_option('zh-Hant'); settle(v.page); record('Without any video encoder the page says so, and makes a GIF instead', 'Not in this browser' in told and start == 'Save GIF' and '不支援' in v.text('[data-pick=video]') and name.endswith('.gif') and gif.stat().st_size > 100000 and not v.errors, (told, start, v.errors))


def photos(browser):
    with Visit(browser, home()) as v:
        p = v.page
        with p.expect_file_chooser() as c: p.locator('#mine').click()
        c.value.set_files(before_png); until(p, "document.getElementById('slotAfter').classList.contains('empty')"); lonely = (p.locator('#mine').inner_text(), p.locator('#play').is_visible(), p.locator('#save').is_enabled())
        with p.expect_file_chooser() as c: p.locator('#mine').click()
        note = v.after(lambda: c.value.set_files(after_png)); record('One photo at a time: the button under the picture asks for the one that is missing', lonely == ('Add the After photo', False, False) and 'Lined up' in note and p.locator('#mine').is_hidden() and p.locator('#save').is_enabled(), (lonely, note))
        note = v.after(lambda: p.locator('#pickBefore').set_input_files([after_png, before_png])); v.pick('kind', 'picture'); f, name = v.save('picture', 'own'); im = Image.open(f).convert('RGB'); w, h = im.size
        record('Two photos at once: their names decide which is the Before', tone(im, (0, 0, w, h // 2)) == 'red' and tone(im, (0, h // 2, w, h)) == 'blue' and name == 'sofa_after-before-after.jpg', name)
        record('Own photos are lined up: the 3 degree turn is found', re.search(r'turned (2\.9|3\.0|3\.1)°', note) and p.locator('#hello').is_hidden(), note)
        v.after(lambda: p.locator('#swap').click()); f, _ = v.save('picture', 'swapped'); im = Image.open(f).convert('RGB'); record('Swap swaps them', tone(im, (0, 0, w, h // 2)) == 'blue')
        v.after(lambda: p.locator('#swap').click()); note = v.after(lambda: p.locator('#pickAfter').set_input_files(other_png)); record('Photos of different things are not forced together', 'too different' in note and p.locator('#matchNote.poor').count() == 1, note)
        note = work / 'note.txt'; note.write_text('not a photo'); p.locator('#pickAfter').set_input_files(str(note)); until(p, "document.getElementById('trouble').textContent.includes('note.txt')"); svg = work / 'x.svg'; svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="9" height="9"/>'); p.locator('#pickAfter').set_input_files(str(svg)); until(p, "document.getElementById('trouble').textContent.includes('x.svg')")
        record('A file that is no photo is named and changes nothing', p.locator('#slotAfter.empty').count() == 0, v.text('#trouble'))
        give = """([kind, files]) => { const dt = new DataTransfer(); for (const [name, b64] of files) dt.items.add(new File([Uint8Array.from(atob(b64), c => c.charCodeAt(0))], name, {type: 'image/png'}));
            const at = kind === 'paste' ? window : document.querySelector(kind), e = kind === 'paste' ? new ClipboardEvent('paste', {clipboardData: dt, bubbles: true, cancelable: true}) : new DragEvent('drop', {dataTransfer: dt, bubbles: true, cancelable: true}); at.dispatchEvent(e); return e.defaultPrevented; }"""; b64 = lambda f: base64.b64encode(Path(f).read_bytes()).decode()
        note = v.after(lambda: p.evaluate(give, ['#slotAfter', [['x.png', b64(after_png)]]])); record('A photo dropped on a slot goes into that slot', 'Lined up' in note, note)
        note = v.after(lambda: p.evaluate(give, ['#stage', [['1.png', b64(before_png)], ['2.png', b64(after_png)], ['3.png', b64(other_png)]]])); until(p, "document.getElementById('trouble').textContent.includes('Two photos are enough')"); record('Three photos: the first two are used, and the page says so', 'Lined up' in note, note)
        taken = []; note = v.after(lambda: taken.append(p.evaluate(give, ['paste', [['c.png', b64(other_png)]]]))); record('A photo can be pasted', taken == [True] and 'too different' in note, note)
        v.after(lambda: p.evaluate(give, ['#stage', [['1_before.png', b64(before_png)], ['2_after.png', b64(after_png)]]])); p.locator('#auto').uncheck(force=True); settle(p, 200); off = v.text('#matchNote'); p.locator('#auto').check(force=True); settle(p, 200); record('Lining up can be switched off and on again', 'Off' in off and 'Lined up' in v.text('#matchNote'), off)
        p.locator('#byHand').click(); a = v.stage(); p.keyboard.press('ArrowRight'); [p.keyboard.press('ArrowRight') for _ in range(12)]; p.locator('[data-hand="turn,0.5"]').click(); settle(p, 100); b = v.stage(); p.locator('#editDone').click(); by_hand = v.text('#matchNote'); p.locator('#byHand').click(); p.locator('#editReset').click(); p.locator('#editDone').click()
        record('Adjusting by hand moves the Before photo; starting over brings the automatic result back', difference(a, b) > .5 and by_hand == 'Lined up by hand.' and v.text('#matchNote').startswith('Lined up. The'), (round(difference(a, b), 2), by_hand))
        p.locator('#frameIt').click(); m = p.mouse; m.move(*v.at(.5, .5)); m.wheel(0, -500); settle(p, 150)
        for x, y in ((.95, .95), (.05, .05), (.95, .05), (.05, .95)):
            for _ in range(3): m.move(*v.at(.5, .5)); m.down(); m.move(*v.at(x, y), steps=5); m.up(); p.wait_for_timeout(60)
            s = v.stage(); w, h = s.size; assert all(max(abs(a - b) for a, b in zip(s.getpixel(q), (223, 228, 238))) > 3 for q in ((1, 1), (w - 2, 1), (1, h - 2), (w - 2, h - 2))), ('empty corner', x, y)
        record('However the crop is dragged, no empty corner shows', True); p.locator('#editDone').click(); record('No script errors with own photos', not v.errors, v.errors)
        fx = root / 'tests' / 'fixtures'; p.locator('#pickBefore').set_input_files([str(fx / 'heic_patches.heic'), str(fx / 'heic_p3_icc.heic')]); until(p, "document.querySelectorAll('.slot.empty').length === 0 && document.querySelectorAll('iframe').length === 0 && document.getElementById('hint').textContent === ''", 30); record('iPhone photos (HEIC) open through the sandboxed decoder, which is gone afterwards', v.text('#trouble') == '', v.text('#trouble'))
        note = v.after(lambda: (p.locator('[data-sample=bear]').click(), settle(p, 300), p.locator('#pickBefore').set_input_files(str(fx / 'heic_patches.heic')), p.locator('#pickAfter').set_input_files(after_png))); until(p, "document.querySelectorAll('.slot.empty').length === 0 && document.getElementById('sampleNote').hidden && document.querySelectorAll('iframe').length === 0 && document.getElementById('hint').textContent === ''", 30); record('A photo chosen while an iPhone photo is still opening does not push that one out', v.text('#trouble') == '' and p.locator('#frameIt').is_visible(), v.text('#trouble'))
        order = []; shared = p.locator('#slotBefore canvas')
        for first, second in (('a.png', 'b.png'), ('b.png', 'a.png')):      # one letter says nothing: the older photo is the Before
            pair = [str(shutil.copy(f, work / n)) for f, n in ((before_png, first), (after_png, second))]; os.utime(pair[0], (1.7e9, 1.7e9)); os.utime(pair[1], (1.7e9 + 60, 1.7e9 + 60)); v.after(lambda: p.locator('#pickBefore').set_input_files(sorted(pair))); order.append(tone(Image.open(io.BytesIO(shared.screenshot())).convert('RGB')))
        record('Photos called a and b: the older one is the Before', order == ['red', 'red'], order)
        odd = [str(shutil.copy(f, work / n)) for f, n in ((before_png, 'sofa #1?.png'), (after_png, 'sofa #2 100%.png'))]; v.after(lambda: p.locator('#pickBefore').set_input_files(odd)); _, name = v.save('page', 'odd'); p.evaluate("navigator.clipboard.writeText = async words => { window.copied = words; }"); p.locator('#copyCode').click(); settle(p, 100); src = re.search(r'src="([^"]+)"', p.evaluate('window.copied'))[1]; record('The embed code finds a file with # or % in its name', '#' not in src and urllib.parse.unquote(src) == name, (name, src))
    alone = work / 'alone'; alone.mkdir(exist_ok=True); shutil.copy(root / 'studio.html', alone / 'studio.html')
    with Visit(browser, home(alone)) as v: v.page.locator('#pickBefore').set_input_files(str(root / 'tests' / 'fixtures' / 'heic_patches.heic')); until(v.page, "document.getElementById('trouble').textContent.includes('vendor')", 30); record('Without the vendor folder the page says what a HEIC needs, and keeps the sample', v.page.locator('.slot.empty').count() == 0, v.text('#trouble')[:80])


def edits(browser):
    empty = (223, 228, 238); ends = lambda s: [s.getpixel(q) for q in ((1, 1), (s.width - 2, 1), (1, s.height - 2), (s.width - 2, s.height - 2))]; bare = lambda s: [c for c in ends(s) if max(abs(a - b) for a, b in zip(c, empty)) <= 3]
    with Visit(browser, home()) as v:
        p, m = v.page, v.page.mouse; p.evaluate("""() => { window.seen = []; const n = document.getElementById('matchNote'); new MutationObserver(() => seen.push([n.textContent.slice(0, 9), document.getElementById('save').disabled, document.getElementById('byHand').disabled])).observe(n, {childList: true}); }""")
        v.after(lambda: p.locator('#pickBefore').set_input_files([before_png, after_png])); seen = [x for x in p.evaluate('window.seen') if x[0]]; record('Nothing can be saved or moved by hand before the two photos have been compared', seen[0] == ['Comparing', True, True] and seen[-1][0] == 'Lined up.' and p.locator('#save').is_enabled() and p.locator('#byHand').is_enabled(), seen)
        def push(): p.locator('#byHand').click(); m.move(*v.at(.4, .4)); m.down(); m.move(*v.at(.75, .6), steps=6); m.up(); settle(p, 100)
        push(); path, _ = v.save('gif', 'by_hand'); a, b = Image.open(path).convert('RGB'), v.seek(0); record('Saving in the middle of adjusting by hand: the file is what the preview shows, without empty edges', not bare(a) and not bare(b) and difference(a, b) < 3 and v.text('#matchNote') == 'Lined up by hand.', (bare(a), round(difference(a, b), 2)))
        push(); v.pick('effect', 'fade'); s = v.seek(0); record('Choosing an effect in the middle of it works out the crop as well', not bare(s) and p.locator('#playTools').is_visible(), bare(s))
        p.locator('#byHand').click(); p.locator('#auto').uncheck(force=True); settle(p, 100); a = v.stage(); p.locator('[data-hand="turn,0.5"]').click(); settle(p, 100); b = v.stage(); p.locator('#auto').check(force=True); settle(p, 100); c = v.stage(); p.keyboard.press('Escape'); settle(p, 150)
        record('Switching the automatic answer off and on while adjusting starts from that answer, and the tools keep working', difference(a, b) > .3 and difference(b, c) > 1 and v.text('#matchNote').startswith('Lined up. The') and not v.errors, (round(difference(a, b), 2), round(difference(b, c), 2), v.errors))
        got = []; p.on('download', lambda d: got.append(d)); v.pick('kind', 'gif'); p.locator('#save').click(); until(p, "/ [1-9]/.test(document.getElementById('saveWord').textContent)"); note = v.after(lambda: p.locator('#swap').click()); until(p, "!document.getElementById('save').disabled"); record('Other photos stop a file that is being made', v.text('#trouble').startswith('Stopped') and not got and 'Lined up' in note, v.text('#trouble'))
    with Visit(browser, home()) as v:
        p = v.page; p.locator('#stage').focus(); p.keyboard.press('Space'); settle(p, 150); chosen = p.locator('[name=effect]:checked').get_attribute('value'); a = v.seek(.5); p.locator('[name=effect][value=foam]').click(force=True); settle(p, 100); b = v.seek(.5); record('Space plays the effect that is marked', chosen == 'foam' and difference(a, b) < .5, (chosen, round(difference(a, b), 2)))
        square = [saved(picture(11, t, (900, 900)), f'square_{n}.png') for n, t in (('before', red), ('after', blue))]; v.after(lambda: p.locator('#pickBefore').set_input_files(square)); v.pick('shape', 'square'); path, _ = v.save('picture', 'square'); how = lambda im: 'beside' if (tone(im, (0, 0, im.width // 3, im.height)), tone(im, (im.width * 2 // 3, 0, im.width, im.height))) == ('red', 'blue') else 'stacked'; looks = [how(Image.open(path).convert('RGB'))]
        for w, h in ((1440, 900), (1366, 768), (1920, 1080), (1280, 720), (1111, 777)): p.set_viewport_size({'width': w, 'height': h}); until(p, f'innerWidth === {w} && innerHeight === {h}'); settle(p, 200); looks.append(how(v.stage()))
        record('A picture is arranged alike in the file and in the preview, whatever the size of the window', set(looks) == {'beside'}, looks); p.set_viewport_size({'width': 1440, 'height': 900})
        v.after(lambda: p.locator('#pickBefore').set_input_files([before_png, after_png])); v.pick('shape', 'post'); settle(p, 200); whole = v.stage(); p.locator('#frameIt').click(); settle(p, 200); half = v.stage(); m = p.mouse; m.move(*v.at(.5, .5)); m.wheel(0, -500); settle(p, 150); m.down(); m.move(*v.at(.9, .5), steps=5); m.up(); settle(p, 150); half2 = v.stage(); p.keyboard.press('Enter'); settle(p, 250); whole2 = v.stage()
        part = lambda im: im.crop((0, im.height - round(im.height * .496), im.width, im.height)); alike = [round(difference(half, part(whole)), 2), round(difference(half2, part(whole2)), 2)]; record('"Move the crop" for a picture shows one half of it, exactly as the picture will show it', abs(half.width / half.height - whole.width / part(whole).height) < .03 and max(alike) < 6 and difference(whole, whole2) > 8, (alike, half.size, whole.size)); v.pick('kind', 'video')
        tall = [saved(picture(12, t, (400, 3000)), f'tall_{n}.png') for n, t in (('before', red), ('after', blue))]; v.after(lambda: p.locator('#pickBefore').set_input_files(tall)); v.pick('shape', 'wide'); a, b = v.seek(0), v.seek(.72); record('A long, narrow screenshot in a wide shape', (tone(a), tone(b)) == ('red', 'blue') and not bare(a) and not bare(b) and v.text('#trouble') == '' and not v.errors, (ends(a), ends(b), v.errors))  # both at rest: passing foam can have the colour of an empty edge
        plain = picture(31, red); lit = plain.copy(); lit.paste((235, 240, 255), (86, 56, 150, 92)); v.after(lambda: p.locator('#pickBefore').set_input_files([saved(plain, 'spot_before.png'), saved(lit, 'spot_after.png')])); v.pick('shape', 'photo'); ink = {}
        letters = lambda s: sum(max(c) < 75 and c[2] > c[0] + 15 for c in (s.getpixel((x, y)) for x in range(0, s.width // 3, 2) for y in range(0, s.height // 5, 2)))
        for e in ('foam', 'scrub'): v.pick('effect', e); ink[e] = [letters(v.seek(k / 100)) for k in range(67, 87, 2)]
        record('A sparkle never stands in front of the words', all(min(n) > 60 and min(n) > max(n) * .95 for n in ink.values()), ink); v.pick('effect', 'foam')
        mask = Image.new('L', (900, 700), 0); ImageDraw.Draw(mask).ellipse((80, 60, 820, 640), fill=255); cut = []
        for n, t in (('before', red), ('after', blue)): im = picture(21, t).convert('RGBA'); im.putalpha(mask); cut.append(saved(tilted(im) if n == 'after' else im, f'cut_{n}.png'))
        note = v.after(lambda: p.locator('#pickBefore').set_input_files(cut)); v.pick('shape', 'photo'); p.locator('#word1').fill(''); p.locator('#word2').fill(''); settle(p, 300); v.pick('effect', 'fade'); a, b = v.seek(0), v.seek(.75); record('Cut-out photos with a transparent background, lined up in perspective, stand on the same light grey', 'viewpoint' in note and len(bare(a)) == 4 and len(bare(b)) == 4, (note, ends(a), ends(b))); record('No script errors while editing', not v.errors, v.errors)
    look = lambda init: (lambda v: ([v.__enter__(), v.page.locator('#play').click(), v.seek(0)][2], v.errors, v.__exit__())[:2])(Visit(browser, home() + '#en&patio', init)); (a, e1), (b, e2) = look(''), look("const get = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (kind, ...more) { return /webgl/.test(kind) ? null : get.call(this, kind, ...more); };")
    record('Without a graphics card the perspective is the same, only drawn more slowly', max(max(c) for c in ImageChops.difference(a, b).getextrema()) <= 3 and not e1 + e2, round(difference(a, b), 3))


def bridge(browser):
    context = browser.new_context(viewport={'width': 1440, 'height': 900}, locale='en-US', accept_downloads=True); p = context.new_page(); errors = []; p.on('pageerror', lambda e: errors.append(str(e))); p.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None); p.on('dialog', lambda d: d.accept())
    p.goto((site / 'index.html').as_uri()); p.locator('#fileInput').set_input_files([before_png, after_png]); until(p, 'S.items.length === 2 && !S.importing'); names = p.evaluate('[item(S.before).file.name, item(S.after).file.name]')
    p.evaluate("document.getElementById('studioOpen').click(); document.getElementById('studioOpen').click()"); f = p.frame_locator('#studioPane iframe'); f.locator('#matchNote.good').wait_for(timeout=20000); opened = time.time(); panes = p.locator('#studioPane').count(); record('A double click opens one studio, not two', panes == 1, panes); record('The full editor hands over its pair, its labels and the shop name, in Chinese', f.locator('#word1').input_value() == '洗前' and f.locator('#wordBy').input_value() == '沂恩精緻洗衣坊' and '3.0°' in f.locator('#matchNote').inner_text().replace('2.9', '3.0').replace('3.1', '3.0') and f.locator('#editorLink').is_hidden(), (names, f.locator('#matchNote').inner_text()))
    f.locator('[name=kind][value=picture]').check(force=True)
    with p.expect_download(timeout=60000) as d: f.locator('#save').click()
    d.value.save_as(work / 'from_editor.jpg'); im = Image.open(work / 'from_editor.jpg').convert('RGB'); w, h = im.size; record('Saving from inside the editor works', tone(im, (0, 0, w, h // 2)) == 'red' and tone(im, (0, h // 2, w, h)) == 'blue', d.value.suggested_filename)
    f.locator('#wordBy').focus(); inside = next(x for x in p.frames if x.url.endswith('studio.html')); inside.evaluate("document.getElementById('wordBy').dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', isComposing: true, bubbles: true}))"); settle(p, 100); typing = p.locator('#studioPane').count() == 1 and f.locator('#wordBy').evaluate('e => document.activeElement === e'); p.keyboard.press('Escape'); settle(p, 100); left = p.locator('#studioPane').count() == 1 and f.locator('#wordBy').evaluate('e => document.activeElement !== e'); f.locator('#byHand').click(); p.keyboard.press('Escape'); settle(p, 100); done = p.locator('#studioPane').count() == 1 and f.locator('#playTools').is_visible()
    record('Escape while typing Chinese, in a text field or while adjusting does not close the studio', typing and left and done, (typing, left, done)); p.wait_for_timeout(max(0, int((opened + 6.6 - time.time()) * 1000))); told = p.locator('.studio-bar span').inner_text(); record('The bar does not claim after a while that the studio is missing', told == '已帶入目前這組照片。', told)
    f.locator('#stage').focus(); p.keyboard.press('Escape'); until(p, "!document.getElementById('studioPane')"); record('Escape closes it, gives the focus back and leaves the editor as it was', p.evaluate("document.activeElement.id === 'studioOpen' && !document.querySelector('.app').inert && S.items.length === 2 && !!S.before && !!S.after"))
    p.locator('#toolboxOpen').click(); p.locator('[data-tb-tab=privacy]').click(); p.locator('#tbMaskAdd').click(); until(p, "EnToolbox.getState().doc.masks.length === 1"); p.locator('#tbBack').click(); p.locator('#studioOpen').click(); f.locator('#matchNote.good').wait_for(timeout=20000); told = p.locator('.studio-bar span.careful').inner_text()
    record('A photo with a covered area in the toolbox: the bar warns that the original is used', '原始照片' in told and '遮蔽' in told and '加入對比素材' in told, told); p.locator('#studioClose').click()
    p.evaluate("window.postMessage({type: 'studio:ready'}, '*'); window.postMessage({type: 'studio:close'}, '*')"); settle(p, 100); p.locator('#clearFiles').click(); p.locator('#studioOpen').click(); f.locator('#headline').wait_for(timeout=10000); settle(p, 400); record('Without photos the studio opens with the bear', f.locator('#headline').inner_text() == '來，把熊熊刷乾淨。' and '尚未指定' in p.locator('.studio-bar span').inner_text()); p.locator('#studioClose').click(); record('No script errors in the editor', not errors, errors)
    p.goto((lone / 'index.html').as_uri()); p.locator('#studioOpen').click(); until(p, "document.querySelector('.studio-bar span')?.textContent.includes('找不到 studio.html')", 12); record('A copy of the editor without studio.html explains what is missing', p.locator('#studioClose').is_visible()); context.close()
    handler = functools.partial(type('Quiet', (http.server.SimpleHTTPRequestHandler,), {'log_message': lambda *a: None}), directory=str(site)); server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler); threading.Thread(target=server.serve_forever, daemon=True).start(); base = 'http://127.0.0.1:%d/' % server.server_address[1]
    with Visit(browser, base + 'studio.html') as v: note = v.after(lambda: v.page.locator('#pickBefore').set_input_files([before_png, after_png])); record('Works the same from a web server, and asks it for nothing but the page', 'Lined up' in note and not v.errors and [u for u in v.requests if u.startswith('http')] == [base + 'studio.html'], [u for u in v.requests if u.startswith('http')])
    with Visit(browser, base + 'studio.html') as v:
        p = v.page; p.evaluate("navigator.serviceWorker.register('sw.js').then(() => navigator.serviceWorker.ready).then(() => 1)"); until(p, "caches.keys().then(async k => k.length && !!(await caches.match('studio.html')))", 10); p.reload(); p.wait_for_selector('#matchNote:not(:empty)'); server.shutdown(); server.server_close(); p.reload(); p.wait_for_selector('#matchNote:not(:empty)'); note = v.after(lambda: p.locator('#pickBefore').set_input_files([before_png, after_png])); q = v.context.new_page(); q.goto(base + 'index.html'); record('Once visited, studio and editor also open without a network', 'Lined up' in note and '沂恩' in q.title(), (note, q.title()))


with sync_playwright() as play:
    browser = play.chromium.launch(executable_path=os.environ.get('CHROMIUM_EXECUTABLE') or shutil.which('chromium'), headless=True)
    for part in parts: t = time.time(); globals()[part](browser); print(f'-- {part}: {time.time() - t:.0f} s', flush=True)
    (work / 'test-results.json').write_text(json.dumps({'browser': browser.version, 'parts': parts, 'results': results}, ensure_ascii=False, indent=2), encoding='utf-8'); browser.close()
print('TOTAL', len(results), 'PASS', sum(r['passed'] for r in results), flush=True)
