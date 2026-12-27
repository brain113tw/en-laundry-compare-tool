"""Developer regression checks for studio.html, used the way a visitor uses it: from outside, with mouse, finger and keyboard.

    python tests/check_studio.py                 everything
    python tests/check_studio.py first saves     only some parts: first, saves, photos, bridge (they can run side by side)

Needs Python, Playwright, Pillow and Chromium (set CHROMIUM_EXECUTABLE or have `chromium` on PATH). ffmpeg and ffprobe are used
for the video checks when they are installed. The page itself needs none of this.
Photos are made up here or rendered by us, never customer photos.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageStat
import base64, functools, http.server, io, json, os, random, re, shutil, subprocess, sys, tempfile, threading, time

root = Path(__file__).resolve().parents[1]
parts = sys.argv[1:] or ['first', 'saves', 'photos', 'bridge']
work = Path(tempfile.mkdtemp(prefix='en-studio-tests-')); print('Temporary test artifacts:', work)
site = work / 'site'; (site / 'vendor').mkdir(parents=True)
for f in ('studio.html', 'index.html', 'vendor/heic-decoder.html'): shutil.copy(root / f, site / f)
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
    raise AssertionError('never happened: ' + expression)


# ---------------------------------------------------------------- the page
class Visit:
    def __init__(self, browser, url, **options):
        self.context = browser.new_context(**{'viewport': {'width': 1440, 'height': 900}, 'locale': 'en-US', 'accept_downloads': True, **options}); self.page = p = self.context.new_page(); self.errors, self.requests = [], []
        p.on('pageerror', lambda e: self.errors.append(str(e))); p.on('console', lambda m: self.errors.append(m.text) if m.type == 'error' else None); p.on('request', lambda r: self.requests.append(r.url))
        p.goto(url); p.wait_for_selector('#matchNote:not(:empty)', timeout=20000); p.wait_for_timeout(300)

    def __enter__(self): return self
    def __exit__(self, *_): self.context.close()
    def text(self, selector): return self.page.locator(selector).inner_text().strip()
    def pick(self, group, value): self.page.locator(f'[name={group}][value={value}]').check(force=True); self.page.wait_for_timeout(120)
    def stage(self): return Image.open(io.BytesIO(base64.b64decode(self.page.evaluate("document.getElementById('stage').toDataURL('image/png')").split(',')[1]))).convert('RGB')

    def after(self, action):
        """Do something that changes the photos, wait until they have been compared, and return what the page says about it."""
        self.page.evaluate("document.getElementById('matchNote').textContent = ''"); action()
        for _ in range(250):
            note = self.text('#matchNote')
            if note and note not in ('Comparing the two photos…', '正在比對兩張照片…'): return note
            self.page.wait_for_timeout(100)
        raise AssertionError('never finished comparing')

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
        dirty = v.stage(); p.wait_for_timeout(1700); record('Shows what the sponge does before anybody touches it', difference(dirty, v.stage()) > 1.5, round(difference(dirty, v.stage()), 1))
        v.scrub(); until(p, "document.getElementById('hint').textContent.startsWith('Spotless')", 8)
        record('Scrubbing with the mouse gets it clean, and the scrub becomes the reveal', p.locator('[name=effect][value=scrub]').is_checked() and p.locator('#play.playing').count() == 1, v.text('#hint'))
        for effect in ('foam', 'wipe', 'iris', 'fade'):
            v.pick('effect', effect); p.locator('#seek').evaluate("(e) => { e.value = 60; e.dispatchEvent(new Event('input')); }"); p.wait_for_timeout(80); a = v.stage(); p.locator('#seek').evaluate("(e) => { e.value = 660; e.dispatchEvent(new Event('input')); }"); p.wait_for_timeout(80); b = v.stage()
            if effect == 'foam': start, end = a, b
            else: record(f'{effect}: starts with the same Before and ends with the same After as foam', difference(a, start) < 1.2 and difference(b, end) < 2.5, (round(difference(a, start), 2), round(difference(b, end), 2)))
        p.locator('#stage').focus(); p.keyboard.press('Space'); playing = p.locator('#play.playing').count(); p.keyboard.press('Space'); record('The space bar plays and pauses', playing == 1 and p.locator('#play.playing').count() == 0)
        blocked = p.evaluate("""() => new Promise(done => { const seen = []; document.addEventListener('securitypolicyviolation', e => seen.push(e.effectiveDirective)); setTimeout(async () => { let sent = 0; try { await fetch('https://example.invalid/', {mode: 'no-cors'}); sent = 1; } catch (e) {}
            const i = new Image(); i.src = 'https://example.invalid/a.png'; const s = document.createElement('script'); s.textContent = 'window.__ran = 1'; document.head.append(s); setTimeout(() => done([sent, window.__ran || 0, seen.sort().join()]), 300); }, 0); })""")
        record('The browser refuses to send, load or run anything else on this page', blocked[0] == 0 and blocked[1] == 0 and 'connect-src' in blocked[2] and 'img-src' in blocked[2] and 'script-src' in blocked[2], blocked)
        outside = [u for u in v.requests if not u.startswith(('file:', 'data:', 'blob:'))]; record('No request left the page', not [u for u in outside if 'example.invalid' not in u], outside[:3])
    with Visit(browser, home()) as v:
        p = v.page; p.locator('#language').select_option('zh-Hant'); p.wait_for_timeout(200)
        record('Traditional Chinese: headline, labels and buttons change', v.text('#headline') == '來，把熊熊刷乾淨。' and p.locator('#word1').input_value() == '洗前' and v.text('#save') == '存成影片' and p.locator('html').get_attribute('lang') == 'zh-Hant', v.text('#headline'))
        p.locator('#word1').fill('Vorher'); p.locator('#wordBy').fill('@shop'); p.wait_for_timeout(300); p.locator('#language').select_option('ja'); p.wait_for_timeout(200)
        record('Japanese: a label somebody typed stays, the other one is translated', p.locator('#word1').input_value() == 'Vorher' and p.locator('#word2').input_value() == 'アフター' and v.text('#headline') == 'さあ、くまを洗ってみて。')
        q = v.context.new_page(); q.goto(home() + '#zh-Hant&patio'); q.wait_for_selector('#matchNote:not(:empty)'); a = q.locator('#headline').inner_text(); q.goto('about:blank'); q.goto(home() + '#toString&constructor'); q.wait_for_selector('#matchNote:not(:empty)'); record('A link can choose language and sample, and nonsense in it does no harm', a == '來，把磁磚刷乾淨。' and q.locator('html').get_attribute('lang') == 'ja', a); q.close()
        p.reload(); p.wait_for_selector('#matchNote:not(:empty)'); record('Language and shop name are remembered, photos and labels are not', p.locator('html').get_attribute('lang') == 'ja' and p.locator('#wordBy').input_value() == '@shop' and p.locator('#word1').input_value() == 'ビフォー')
    wide = []
    with Visit(browser, home()) as v:
        for lang in ('en', 'zh-Hant', 'ja'):
            v.page.locator('#language').select_option(lang)
            for w, h in ((320, 640), (390, 844), (768, 1024), (1024, 768), (1440, 900), (1920, 1080)):
                v.page.set_viewport_size({'width': w, 'height': h}); v.page.wait_for_timeout(220); over = v.page.evaluate('document.documentElement.scrollWidth - innerWidth'); b = v.page.locator('#stage').bounding_box(); v.page.locator('#slotBefore').scroll_into_view_if_needed(); go = v.page.locator('#save').bounding_box(); v.page.evaluate('scrollTo(0, 0)')
                if over > 0 or b['x'] < 0 or b['x'] + b['width'] > w or go['y'] + go['height'] > h + 1 or b['width'] < 120: wide.append((lang, w, over, b, go))
        record('Nothing sticks out at six window sizes in three languages, and the save button stays in view next to the controls', not wide, wide[:2])
    with Visit(browser, home(), viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True, device_scale_factor=2) as v:
        s = v.context.new_cdp_session(v.page); send = lambda kind, pts: s.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [{'x': x, 'y': y} for x, y in pts]}); send('touchStart', [v.at(.1, .1)])
        for i in range(10):
            a, b = (.05, .95) if i % 2 == 0 else (.95, .05)
            for k in range(11): send('touchMove', [v.at(a + (b - a) * k / 10, .08 + .88 * i / 9)]); v.page.wait_for_timeout(6)
        send('touchEnd', []); until(v.page, "document.getElementById('hint').textContent.startsWith('Spotless')", 8); record('Works with a finger on a phone', not v.errors, v.text('#hint'))
    with Visit(browser, home(), reduced_motion='reduce') as v:
        a = v.stage(); v.page.wait_for_timeout(900); record('Stands still for people who asked for less motion', difference(a, v.stage()) < .05 and v.page.locator('#play.playing').count() == 0)


def frames_of(path, times):
    out = []
    for t in times:
        f = work / f'{path.stem}-{t}.png'; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', str(path), '-frames:v', '1', '-update', '1', str(f)], check=True); out.append(Image.open(f).convert('RGB'))
    return out


def saves(browser):
    with Visit(browser, home()) as v:
        p = v.page; p.locator('#word1').fill('<b>"Then"'); p.locator('#word2').fill('Now'); p.wait_for_timeout(300); slider, name = v.save('page', 'slider'); html = slider.read_text(encoding='utf-8')
        photos = [Image.open(io.BytesIO(base64.b64decode(x))).convert('RGB') for x in re.findall(r'src="data:image/jpeg;base64,([^"]+)"', html)]; now, then = photos
        record('Web slider: one file with both photos in it and nothing to load', name == 'bear-before-after.html' and len(photos) == 2 and then.size == now.size and not re.search(r'(src|href)="(?!data:|THIS)', html), (name, then.size, len(html) // 1024))
        record('The embed code is offered', p.locator('#copyCode').is_visible() and 'Star it on GitHub' in v.text('#result'))
        q = v.context.new_page(); bad = []; q.on('pageerror', lambda e: bad.append(str(e))); q.on('console', lambda m: bad.append(m.text) if m.type == 'error' else None); q.set_viewport_size({'width': 800, 'height': 1000}); q.goto(slider.as_uri()); q.wait_for_timeout(300); b = q.locator('.ba').bounding_box(); q.mouse.move(b['x'] + 60, 500); q.mouse.down(); q.mouse.move(b['x'] + b['width'] * .25, 500, steps=4); q.mouse.up(); pos = lambda: float(q.evaluate("document.querySelector('.ba').style.getPropertyValue('--p')").rstrip('%')); a = pos(); q.keyboard.press('ArrowRight'); q.keyboard.press('ArrowRight')
        record('The saved slider moves with the mouse and the arrow keys, and shows typed words as words', abs(a - 25) < 1 and pos() == a + 1 or abs(pos() - a - 1) < .6 and not bad and q.locator('.one').inner_text() == '<b>"Then"', (a, pos(), bad)); q.close()
        p.locator('#word1').fill('Before'); p.locator('#word2').fill('After'); p.wait_for_timeout(300)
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
        v.after(lambda: p.evaluate(give, ['#stage', [['1_before.png', b64(before_png)], ['2_after.png', b64(after_png)]]])); p.locator('#auto').uncheck(force=True); p.wait_for_timeout(200); off = v.text('#matchNote'); p.locator('#auto').check(force=True); p.wait_for_timeout(200); record('Lining up can be switched off and on again', 'Off' in off and 'Lined up' in v.text('#matchNote'), off)
        p.locator('#byHand').click(); a = v.stage(); p.keyboard.press('ArrowRight'); [p.keyboard.press('ArrowRight') for _ in range(12)]; p.locator('[data-hand="turn,0.5"]').click(); p.wait_for_timeout(100); b = v.stage(); p.locator('#editDone').click(); by_hand = v.text('#matchNote'); p.locator('#byHand').click(); p.locator('#editReset').click(); p.locator('#editDone').click()
        record('Adjusting by hand moves the Before photo; starting over brings the automatic result back', difference(a, b) > .5 and by_hand == 'Lined up by hand.' and v.text('#matchNote').startswith('Lined up. The'), (round(difference(a, b), 2), by_hand))
        p.locator('#frameIt').click(); m = p.mouse; m.move(*v.at(.5, .5)); m.wheel(0, -500); p.wait_for_timeout(150)
        for x, y in ((.95, .95), (.05, .05), (.95, .05), (.05, .95)):
            for _ in range(3): m.move(*v.at(.5, .5)); m.down(); m.move(*v.at(x, y), steps=5); m.up(); p.wait_for_timeout(60)
            s = v.stage(); w, h = s.size; assert all(max(abs(a - b) for a, b in zip(s.getpixel(q), (223, 228, 238))) > 3 for q in ((1, 1), (w - 2, 1), (1, h - 2), (w - 2, h - 2))), ('empty corner', x, y)
        record('However the crop is dragged, no empty corner shows', True); p.locator('#editDone').click(); record('No script errors with own photos', not v.errors, v.errors)
        fx = root / 'tests' / 'fixtures'; p.locator('#pickBefore').set_input_files([str(fx / 'heic_patches.heic'), str(fx / 'heic_p3_icc.heic')]); until(p, "document.querySelectorAll('.slot.empty').length === 0 && document.querySelectorAll('iframe').length === 0 && document.getElementById('hint').textContent === ''", 30); record('iPhone photos (HEIC) open through the sandboxed decoder, which is gone afterwards', v.text('#trouble') == '', v.text('#trouble'))
    alone = work / 'alone'; alone.mkdir(exist_ok=True); shutil.copy(root / 'studio.html', alone / 'studio.html')
    with Visit(browser, home(alone)) as v: v.page.locator('#pickBefore').set_input_files(str(root / 'tests' / 'fixtures' / 'heic_patches.heic')); until(v.page, "document.getElementById('trouble').textContent.includes('vendor')", 30); record('Without the vendor folder the page says what a HEIC needs, and keeps the sample', v.page.locator('.slot.empty').count() == 0, v.text('#trouble')[:80])


def bridge(browser):
    context = browser.new_context(viewport={'width': 1440, 'height': 900}, locale='en-US', accept_downloads=True); p = context.new_page(); errors = []; p.on('pageerror', lambda e: errors.append(str(e))); p.on('console', lambda m: errors.append(m.text) if m.type == 'error' else None); p.on('dialog', lambda d: d.accept())
    p.goto((site / 'index.html').as_uri()); p.locator('#fileInput').set_input_files([before_png, after_png]); until(p, 'S.items.length === 2 && !S.importing'); names = p.evaluate('[item(S.before).file.name, item(S.after).file.name]')
    p.locator('#studioOpen').click(); f = p.frame_locator('#studioPane iframe'); f.locator('#matchNote.good').wait_for(timeout=20000); record('The full editor hands over its pair, its labels and the shop name, in Chinese', f.locator('#word1').input_value() == '洗前' and f.locator('#wordBy').input_value() == '沂恩精緻洗衣坊' and '3.0°' in f.locator('#matchNote').inner_text().replace('2.9', '3.0').replace('3.1', '3.0') and f.locator('#editorLink').is_hidden(), (names, f.locator('#matchNote').inner_text()))
    f.locator('[name=kind][value=picture]').check(force=True)
    with p.expect_download(timeout=60000) as d: f.locator('#save').click()
    d.value.save_as(work / 'from_editor.jpg'); im = Image.open(work / 'from_editor.jpg').convert('RGB'); w, h = im.size; record('Saving from inside the editor works', tone(im, (0, 0, w, h // 2)) == 'red' and tone(im, (0, h // 2, w, h)) == 'blue', d.value.suggested_filename)
    f.locator('#stage').focus(); p.keyboard.press('Escape'); until(p, "!document.getElementById('studioPane')"); record('Escape closes it, gives the focus back and leaves the editor as it was', p.evaluate("document.activeElement.id === 'studioOpen' && !document.querySelector('.app').inert && S.items.length === 2 && !!S.before && !!S.after"))
    p.evaluate("window.postMessage({type: 'studio:ready'}, '*'); window.postMessage({type: 'studio:close'}, '*')"); p.wait_for_timeout(100); p.locator('#clearFiles').click(); p.locator('#studioOpen').click(); f.locator('#headline').wait_for(timeout=10000); p.wait_for_timeout(400); record('Without photos the studio opens with the bear', f.locator('#headline').inner_text() == '來，把熊熊刷乾淨。' and '尚未指定' in p.locator('.studio-bar span').inner_text()); p.locator('#studioClose').click(); record('No script errors in the editor', not errors, errors)
    p.goto((lone / 'index.html').as_uri()); p.locator('#studioOpen').click(); until(p, "document.querySelector('.studio-bar span')?.textContent.includes('找不到 studio.html')", 12); record('A copy of the editor without studio.html explains what is missing', p.locator('#studioClose').is_visible()); context.close()
    handler = functools.partial(type('Quiet', (http.server.SimpleHTTPRequestHandler,), {'log_message': lambda *a: None}), directory=str(site)); server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), handler); threading.Thread(target=server.serve_forever, daemon=True).start(); base = 'http://127.0.0.1:%d/' % server.server_address[1]
    with Visit(browser, base + 'studio.html') as v: note = v.after(lambda: v.page.locator('#pickBefore').set_input_files([before_png, after_png])); record('Works the same from a web server, and asks it for nothing but the page', 'Lined up' in note and not v.errors and [u for u in v.requests if u.startswith('http')] == [base + 'studio.html'], [u for u in v.requests if u.startswith('http')])
    server.shutdown()


with sync_playwright() as play:
    browser = play.chromium.launch(executable_path=os.environ.get('CHROMIUM_EXECUTABLE') or shutil.which('chromium'), headless=True)
    for part in parts: t = time.time(); globals()[part](browser); print(f'-- {part}: {time.time() - t:.0f} s', flush=True)
    (work / 'test-results.json').write_text(json.dumps({'browser': browser.version, 'parts': parts, 'results': results}, ensure_ascii=False, indent=2), encoding='utf-8'); browser.close()
print('TOTAL', len(results), 'PASS', sum(r['passed'] for r in results), flush=True)
