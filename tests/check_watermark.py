"""Developer regression checks for the toolbox's text watermarks (v7.1): bottom bar, slanted tiles, round stamp and typefaces.

    python tests/check_watermark.py                 everything
    python tests/check_watermark.py panel phone     only some parts: panel, drawing, faces, hands, keeping, phone (they can run side by side)

Needs Python, Playwright, Pillow, numpy and Chromium (set CHROMIUM_EXECUTABLE or have `chromium` on PATH).
Photos are made up here, never customer photos. Which Chinese typefaces this machine has does not matter.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw
import numpy as np
import base64, io, json, os, shutil, sys, tempfile, time, zipfile

root = Path(__file__).resolve().parents[1]
parts = sys.argv[1:] or ['panel', 'drawing', 'faces', 'hands', 'keeping', 'phone']
work = Path(tempfile.mkdtemp(prefix='en-watermark-tests-')); print('Temporary test artifacts:', work)
results = []


def record(name, ok, detail=''):
    results.append({'test': name, 'passed': bool(ok), 'detail': str(detail)}); print(('PASS ' if ok else 'FAIL ') + name, detail, flush=True); assert ok, (name, detail)


GREY = (120, 130, 140); W, H = 1200, 900
Image.new('RGB', (W, H), GREY).save(work / 'grey.png')
scene = Image.new('RGB', (W, H), (205, 214, 208)); pen = ImageDraw.Draw(scene)
for n in range(9): pen.ellipse((n * 130 - 40, 60 + n % 3 * 240, n * 130 + 160, 260 + n % 3 * 240), fill=(40 + n * 22, 90 + n * 12, 190 - n * 15))
scene.save(work / 'scene.png')
tall = Image.new('RGB', (700, 1300), (90, 120, 112)); tall.save(work / 'tall.png')
logo = Image.new('RGBA', (300, 200), (230, 40, 160, 255)); logo.save(work / 'logo.png')


# ---------------------------------------------------------------- the page
def visit(browser, photos=('grey.png',), init=None, **screen):
    page = browser.new_context(**{'viewport': {'width': 1440, 'height': 960}, 'accept_downloads': True, **screen}).new_page()
    page.errors, page.requests = [], []
    page.on('pageerror', lambda e: page.errors.append(str(e))); page.on('console', lambda m: m.type == 'error' and page.errors.append(m.text)); page.on('request', lambda r: page.requests.append(r.url)); page.on('dialog', lambda d: d.accept())
    if init: page.add_init_script(init)
    page.goto((root / 'index.html').as_uri()); page.locator('#fileInput').set_input_files([str(work / f) for f in photos])
    until(page, f'!S.importing && S.items.length === {len(photos)}'); page.locator('#toolboxOpen').click(); page.locator('[data-tb-tab="mark"]').click(); settle(page); return page


def until(page, expression, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        if page.evaluate(expression): return
        page.wait_for_timeout(60)
    raise AssertionError('never happened: ' + expression)


def settle(page, ms=60):
    page.wait_for_timeout(ms); page.evaluate("new Promise(done => { let n = 3; const next = () => n-- ? requestAnimationFrame(next) : setTimeout(done, 5); next(); })")


def cfg(page): return page.evaluate('EnToolbox.getState().doc.cfg')
def pick(page, what): page.locator(f'[data-tb-pick="{what}"]').click(); settle(page)


def put(page, key, value):
    """Set a control the way the browser does when someone uses it."""
    page.locator('#tb-' + key).evaluate("(e, v) => { e.focus(); e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })); e.dispatchEvent(new Event('change', { bubbles: true })); e.blur(); }", str(value)); settle(page, 20)


DRAW = """([over, edge, n]) => { const s = EnToolbox.getState(), d = JSON.parse(JSON.stringify(s.doc)); Object.assign(d.cfg, over); const cv = EnToolbox.core.renderDoc(S.items[n], d, null, edge).cv; return cv.toDataURL('image/png').split(',')[1]; }"""
def draw(page, over=None, edge=0, n=0):
    return np.asarray(Image.open(io.BytesIO(base64.b64decode(page.evaluate(DRAW, [{'sizeMode': 'original', **(over or {})}, edge, n])))).convert('RGB')).astype(int)


def changed(page, over, edge=0, n=0, least=12):
    """Where the watermark altered the picture, by how much it did."""
    return np.abs(draw(page, {'textOn': True, **over}, edge, n) - draw(page, {**over, 'textOn': False}, edge, n)).sum(axis=2) >= least


def box(mask):
    ys, xs = np.where(mask); return (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1) if len(xs) else None


def hues(mask): return round(float(mask.mean()) * 100, 2)


# ---------------------------------------------------------------- parts
def panel(browser):
    page = visit(browser, ('grey.png', 'scene.png'))
    record('Starts without errors and says v7.1', not page.errors and 'v7.1' in page.locator('.tb-brand').inner_text() and 'v7.1' in page.title(), page.errors)
    names = page.locator('.tb-picks button').all_inner_texts(); record('Four styles and four typefaces are offered', names == ['一般文字', '底部橫條', '斜向平鋪', '圓形印章', '粗黑體', '圓體', '明體', '楷體'], names)
    pressed = lambda: page.locator('[data-tb-pick^="textStyle"][aria-pressed="true"]').all_inner_texts()
    record('Before a watermark is switched on no style is marked as chosen', pressed() == [] and not cfg(page)['textOn'])
    before = draw(page); pick(page, 'textStyle:bar')
    record('One press on a style switches the watermark on and marks the button', cfg(page)['textOn'] and cfg(page)['textStyle'] == 'bar' and pressed() == ['底部橫條'] and page.locator('#tb-textOn').is_checked() and (draw(page) != before).any())
    page.locator('#tbUndo').click(); settle(page); record('One undo takes the whole step back', not cfg(page)['textOn'] and cfg(page)['textStyle'] == 'plain' and pressed() == [] and (draw(page) == before).all())
    page.locator('#tbRedo').click(); settle(page); record('Redo brings it back', cfg(page)['textOn'] and pressed() == ['底部橫條'])
    own = {'plain': ['textSize', 'textColor', 'textOpacity', 'textX', 'textY', 'text2'], 'bar': ['barSize', 'barColor', 'barBackColor', 'barOpacity', 'barY', 'text2'], 'tile': ['tileSize', 'tileColor', 'tileOpacity', 'tileAngle', 'tileGap', 'text2'], 'stamp': ['stampText', 'stampSize', 'stampColor', 'stampOpacity', 'stampAngle']}
    seen = {}
    for style in own:
        pick(page, 'textStyle:' + style); seen[style] = [k for k in dict.fromkeys(sum(own.values(), [])) if page.locator('#tb-' + k).is_visible()]
    record('Each style shows its own controls and nobody else\'s', all(sorted(seen[s]) == sorted(own[s]) for s in own), {s: seen[s] for s in own if sorted(seen[s]) != sorted(own[s])})
    record('Every control has a label', page.evaluate("[...document.querySelectorAll('[data-tb-panel=mark] [data-tb]')].every(e => e.labels.length && e.labels[0].textContent.trim())"))
    pick(page, 'textStyle:tile'); put(page, 'tileAngle', 45); put(page, 'tileOpacity', 20); pick(page, 'textStyle:stamp'); put(page, 'stampSize', 50); pick(page, 'textStyle:plain'); put(page, 'textSize', 77); pick(page, 'textStyle:tile'); c = cfg(page)
    record('Going back to a style finds it as it was left', (c['tileAngle'], c['tileOpacity'], c['stampSize'], c['textSize']) == (45, 20, 50, 77) and page.locator('#tb-tileAngle').input_value() == '45')
    put(page, 'text', '測試店名'); put(page, 'text2', '禁止轉載'); kept = {}
    for style in ('plain', 'bar', 'tile'): pick(page, 'textStyle:' + style); kept[style] = (page.locator('#tb-text').input_value(), page.locator('#tb-text2').input_value())
    pick(page, 'textStyle:stamp'); record('The words are shared by the styles; the stamp has its own middle', set(kept.values()) == {('測試店名', '禁止轉載')} and page.locator('#tb-stampText').input_value() == '本店實拍' and '印章外圈' in page.locator('label[for="tb-text"]').inner_text(), kept)
    page.locator('#tbOriginalView').click(); settle(page); pick(page, 'textStyle:bar'); record('Choosing a style while the original is shown goes back to the result', page.evaluate("EnToolbox.getState().view") == 'result')
    page.evaluate('EnToolbox.select(S.items[1].id)'); settle(page); record('Another photo has its own watermark settings', not cfg(page)['textOn'] and cfg(page)['text2'] == '')
    hints = {}
    for style in own: pick(page, 'textStyle:' + style); hints[style] = page.locator('#tbHint').inner_text()
    record('The line under the picture explains the chosen style', len(set(hints.values())) == 4, hints)
    pick(page, 'textStyle:plain'); size = page.locator('#tb-textSize'); was = float(size.input_value()); size.focus(); [page.keyboard.press('ArrowUp') for _ in range(5)]; settle(page); record('The arrow keys change the size of plain text by whole steps, as they always did', float(size.input_value()) == was + 5 and cfg(page)['textSize'] == was + 5, (was, size.input_value()))
    wide = page.evaluate("[...document.querySelectorAll('.tb-picks button')].filter(b => b.scrollWidth > b.clientWidth + 1).length"); page.set_viewport_size({'width': 900, 'height': 800}); settle(page)
    record('Button texts fit, also in a narrow window', wide == 0 and page.evaluate("[...document.querySelectorAll('.tb-picks button')].filter(b => b.scrollWidth > b.clientWidth + 1).length") == 0)
    record('No errors, and nothing was requested from anywhere', not page.errors and all(u.startswith(('file:', 'blob:', 'data:')) for u in page.requests), (page.errors, [u for u in page.requests if u.startswith('http')]))


OLD = """([c, W, H, grey]) => { const cv = document.createElement('canvas'); cv.width = W; cv.height = H; const ctx = cv.getContext('2d'); ctx.fillStyle = grey; ctx.fillRect(0, 0, W, H);
 let size = c.textSize; const font = s => `600 ${s}px "Microsoft JhengHei","Segoe UI",sans-serif`; ctx.font = font(size); let w = ctx.measureText(c.text).width + 12, h = size * 1.5; const f = Math.min(1, (W - 8) / Math.max(1, w), (H - 8) / Math.max(1, h)); size *= f; w *= f; h *= f; const x = (W - w) * c.textX / 100, y = (H - h) * c.textY / 100;
 ctx.globalAlpha = c.textOpacity / 100; ctx.font = font(size); ctx.fillStyle = c.textColor; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.shadowColor = '#00000088'; ctx.shadowBlur = 3; ctx.shadowOffsetY = 1; ctx.fillText(c.text, x + w / 2, y + h / 2); return cv.toDataURL('image/png').split(',')[1]; }"""


def drawing(browser):
    page = visit(browser, ('grey.png', 'scene.png', 'tall.png'))
    olds = [{'text': '沂恩精緻洗衣坊', 'textSize': 28, 'textColor': '#ffffff', 'textOpacity': 85, 'textX': 97, 'textY': 97}, {'text': ' Shop gjpqy ', 'textSize': 93.5, 'textColor': '#aa2211', 'textOpacity': 40, 'textX': 12.3, 'textY': 50}, {'text': '很長的店名' * 18, 'textSize': 150, 'textColor': '#102030', 'textOpacity': 100, 'textX': 0, 'textY': 0}, {'text': '沂恩', 'textSize': 160, 'textColor': '#ffffff', 'textOpacity': 85, 'textX': 100, 'textY': 100}, {'text': '沂恩', 'textSize': 131, 'textColor': '#ffffff', 'textOpacity': 85, 'textX': 0, 'textY': 0}]
    same = [bool((np.asarray(Image.open(io.BytesIO(base64.b64decode(page.evaluate(OLD, [o, W, H, '#%02x%02x%02x' % GREY])))).convert('RGB')).astype(int) == draw(page, {'textOn': True, **o})).all()) for o in olds]
    record('Plain text looks exactly as it did before v7.1, pixel for pixel', all(same), same)

    def widths(m):
        # of each line of letters by itself: lines are what the empty rows of the picture separate
        full = np.concatenate([[False], m.any(axis=1), [False]]); edge = np.flatnonzero(full[1:] != full[:-1]).reshape(-1, 2); return [int(np.ptp(np.flatnonzero(m[a:z].any(axis=0)))) + 1 for a, z in edge if z - a > 3]
    lines = {}
    for a, b in (('沂恩精緻洗衣坊', '電話 04-2222-3333'), ('沂恩', '04-2222-3333')):
        for face in ('hei', 'yuan', 'ming', 'kai'):
            for size in (40, 110, 180): two = {'text': a, 'text2': b, 'textFont': face, 'textSize': size, 'textOpacity': 100, 'textY': 50}; lines[a, face, size] = [widths(changed(page, {**two, 'textX': x}, least=90)) for x in (50, 0, 97, 100)]
    whole = lambda w: all(len(k) == 2 for k in w) and all(max(k) - min(k) <= 2 for k in zip(*w)); record('Two lines of plain text are complete at every size, in the middle as well as on either side', all(map(whole, lines.values())), {k: w for k, w in lines.items() if not whole(w)})

    # ---- bar
    bar = {'textStyle': 'bar', 'barBackColor': '#102030', 'barColor': '#ffffff'}; m = changed(page, {**bar, 'barOpacity': 100}); b = box(m); solid = draw(page, {'textOn': True, **bar, 'barOpacity': 100})
    record('The bar spans the whole width and sits on the bottom edge', b[0] == 0 and b[2] == W and b[3] == H and .05 < (H - b[1]) / H < .16, b)
    record('At full opacity it has exactly the chosen colour', (solid[H - 1] == [16, 32, 48]).all() and (solid[b[1] + 1] == [16, 32, 48]).all(), solid[H - 1, 5].tolist())
    half = draw(page, {'textOn': True, **bar, 'barOpacity': 50})[H - 1, 3]; record('Half opacity lets half of the photo through', (np.abs(half - [(a + c) / 2 for a, c in zip(GREY, (16, 32, 48))]) <= 1).all(), half.tolist())
    top = box(changed(page, {**bar, 'barY': 0})); record('It can go to the top as well', top[1] == 0 and top[3] == b[3] - b[1], top)
    words = lambda over: box(np.abs(draw(page, {'textOn': True, **bar, 'barOpacity': 100, **over})[b[1]:] - [16, 32, 48]).sum(axis=2) > 60); left, mid, right = (words({'barX': x}) for x in (0, 50, 100))
    record('Its words go left, middle and right', left[0] < W * .06 and abs((mid[0] + mid[2]) / 2 - W / 2) < 4 and right[2] > W * .94, (left, mid, right))
    centre = (mid[1] + mid[3]) / 2 / (H - b[1]); record('and stand in the middle of its height', .46 < centre < .54, round(centre, 3))
    two = box(changed(page, {**bar, 'text2': '電話 02-2345-6789', 'barOpacity': 100})); record('A second line makes it taller', (H - two[1]) > 1.3 * (H - b[1]), (H - b[1], H - two[1]))
    long = {**bar, 'text': '非常長的店名與說明' * 11, 'barSize': 15}; lm = changed(page, {**long, 'barOpacity': 0}); lb = box(lm); record('Very long words shrink instead of leaving the picture', lb[0] >= 4 and lb[2] <= W - 4, lb)

    # ---- tiles
    tile = {'textStyle': 'tile'}; m = changed(page, tile); cells = [m[y * H // 4:(y + 1) * H // 4, x * W // 4:(x + 1) * W // 4].mean() for y in range(4) for x in range(4)]
    record('Tiles cover the whole picture evenly', min(cells) > .4 * max(cells) and min(cells) > .02, [round(c, 3) for c in cells])
    flat = changed(page, {**tile, 'tileAngle': 0, 'tileOpacity': 100}); record('Without a slant there are free lines between the rows, with one there are none', (~flat.any(axis=1)).sum() > 100 and changed(page, {**tile, 'tileOpacity': 100}).any(axis=1).all(), int((~flat.any(axis=1)).sum()))
    gaps = [hues(changed(page, {**tile, 'tileGap': g, 'tileOpacity': 100})) for g in (40, 100, 300)]; record('A wider spacing leaves more of the photo free', gaps[0] > 1.5 * gaps[1] > 2.2 * gaps[2], gaps)
    force = [int(np.abs(draw(page, {'textOn': True, **tile, 'tileColor': '#ffffff', 'tileOpacity': o}) - np.array(GREY)).max()) for o in (20, 60)]; record('Opacity decides how strong they are', 2.6 < force[1] / force[0] < 3.4, force)
    ribbon = changed(page, {**tile, 'sizeMode': 'box', 'width': 8192, 'height': 64, 'tileSize': 1.5, 'tileGap': 20, 'tileAngle': 0, 'tileOpacity': 100, 'text': '洗衣坊'}).any(axis=1); lines = int((ribbon[1:] & ~ribbon[:-1]).sum() + ribbon[0]); record('On a very flat picture the tiles stay large enough to read', 2 <= lines <= 7, lines)
    up, down = (changed(page, {**tile, 'tileAngle': a, 'tileOpacity': 100}) for a in (-40, 40)); lean = lambda k, s: (k[:-60, 60:] & k[60:, :-60]).mean() if s > 0 else (k[:-60, :-60] & k[60:, 60:]).mean()
    record('Minus slants upwards, plus slants downwards', lean(up, 1) > lean(up, -1) and lean(down, -1) > lean(down, 1), [round(float(v), 4) for v in (lean(up, 1), lean(up, -1), lean(down, -1), lean(down, 1))])

    # ---- stamp
    size = 60; stamp = {'textStyle': 'stamp', 'stampSize': size, 'stampX': 50, 'stampY': 50, 'stampAngle': 0, 'stampOpacity': 100, 'stampColor': '#ffffff'}; art = draw(page, {'textOn': True, **stamp}); ink = np.abs(art - 255).sum(axis=2) < 30; R = H * size / 200
    yy, xx = np.mgrid[0:H, 0:W]; far = np.hypot(xx - W / 2 + .5, yy - H / 2 + .5) / R; share = lambda a, z, k=ink: float(k[(far >= a) & (far < z)].mean())
    record('The stamp is round, as large as asked for, and nothing lies outside it', share(.95, .985) > .97 and share(1.005, 9) == 0 and abs((box(ink)[2] - box(ink)[0]) / (2 * R) - .99) < .008, (round(share(.95, .985), 3), box(ink)))
    record('Its ring carries the words and its middle the second text', .1 < share(.63, .85) < .6 and share(0, .5) > .15 and share(.51, .56) == 0, [round(share(*q), 3) for q in ((.63, .85), (0, .5), (.51, .56))])
    turns = [float(ink[(far > .63) & (far < .85) & (np.floor((np.arctan2(yy - H / 2, xx - W / 2) + np.pi) / (np.pi / 4)) == q)].mean()) for q in range(8)]; record('The words are spread around the whole ring', min(turns) > .05, [round(t, 3) for t in turns])
    around = np.rot90(np.abs(draw(page, {'textOn': True, **{**stamp, 'stampAngle': 180}}) - 255).sum(axis=2) < 30, 2); agree = float((around == ink)[far < 1].mean()); record('The angle turns the stamp around its own middle', agree > .985, round(agree, 4))
    alone = np.abs(draw(page, {'textOn': True, **stamp, 'stampText': ''}) - 255).sum(axis=2) < 30; other = np.abs(draw(page, {'textOn': True, **stamp, 'text': ' '}) - 255).sum(axis=2) < 30
    record('With only one text, that text goes into the middle', share(0, .75, alone) > .15 and share(0, .5, other) > .15 and not (alone == other).all(), (round(share(0, .75, alone), 3), round(share(0, .5, other), 3)))
    record('With no text at all nothing is drawn', all(not changed(page, {'textStyle': s, 'text': '  ', 'text2': '', 'stampText': ''}, least=1).any() for s in ('plain', 'bar', 'tile', 'stamp')))
    for text in ('沂', 'EN Laundry', '沂恩精緻洗衣坊有限公司臺中西屯分店專業包包清洗服務中心' * 3): k = np.abs(draw(page, {'textOn': True, **stamp, 'text': text, 'stampText': text[:18]}) - 255).sum(axis=2) < 30; assert share(1.005, 9, k) == 0 and share(.59, .62, k) < .02 and share(.63, .85, k) > .02 and share(.51, .56, k) < .02, (text, share(.59, .62, k), share(.51, .56, k))
    record('Short, English and very long words all stay between the rings', True)

    # ---- for all styles
    looks = {'plain': {'text2': '第二行', 'textSize': 70}, 'bar': {'text2': '第二行'}, 'tile': {'text2': '第二行'}, 'stamp': {}}
    wild = page.evaluate('''() => { let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647, pick = a => a[Math.floor(rnd() * a.length)], base = EnToolbox.getState().doc, bad = [], words = ['', ' ', '沂', '沂恩精緻洗衣坊', 'EN Laundry', '\\u{1F468}\\u200D\\u{1F469}\\u200D\\u{1F467} family', '\\u{20BB7}野家', '長'.repeat(100), 'W '.repeat(50), '\\u200b'];
      const range = { textSize: [8, 180], textX: [0, 100], textY: [0, 100], barSize: [1.5, 15], barX: [0, 100], barY: [0, 100], tileSize: [1.5, 15], tileAngle: [-90, 90], tileGap: [20, 400], stampSize: [8, 100], stampAngle: [-180, 180], stampX: [0, 100], stampY: [0, 100] };
      for (let i = 0; i < 160; i++) { const c = { textOn: true, textStyle: pick(['plain', 'bar', 'tile', 'stamp']), textFont: pick(['hei', 'yuan', 'ming', 'kai']), text: pick(words), text2: pick(words), stampText: pick(words), sizeMode: 'box', width: pick([64, 333, 1600]), height: pick([64, 333, 1600]) }; for (const [k, [a, z]] of Object.entries(range)) c[k] = rnd() < .3 ? pick([a, z]) : a + (z - a) * rnd();
        try { EnToolbox.core.renderDoc(S.items[0], { ...base, cfg: { ...base.cfg, ...c } }, null, pick([0, 50, 400])); } catch (e) { bad.push([e.message, c]); } } return bad.slice(0, 2); }''')
    record('160 random combinations of words, sizes and places all draw', wild == [], wild)
    took = page.evaluate('''() => { const base = EnToolbox.getState().doc, out = {}; for (const [name, over] of Object.entries({ dense: { tileSize: 1.5, tileGap: 20, text: '洗' }, long: { tileSize: 15, tileGap: 20, tileAngle: 45, text: '沂恩精緻洗衣坊'.repeat(14) } })) { const t = performance.now(), cv = EnToolbox.core.renderDoc(S.items[0], { ...base, cfg: { ...base.cfg, textOn: true, textStyle: 'tile', sizeMode: 'edge', edge: 5100, upscale: true, ...over } }, null).cv; cv.getContext('2d').getImageData(0, 0, 1, 1); out[name] = Math.round(performance.now() - t); } return out; }''')
    record('The densest and the longest tiling on a 19-megapixel picture take a few seconds at most', max(took.values()) < 8000, took)
    near = {}
    for s, over in looks.items():
        small = draw(page, {'textOn': True, 'textStyle': s, **over}, edge=600, n=1); full = np.asarray(Image.fromarray(draw(page, {'textOn': True, 'textStyle': s, **over}, n=1).astype('uint8')).resize((small.shape[1], small.shape[0]), Image.BOX)).astype(int); near[s] = round(float(np.abs(small - full).mean()), 2)
    record('The preview shows what is saved', max(near.values()) < 2.2, near)
    share_of = {}
    for s in ('bar', 'tile', 'stamp'):
        big, little = (hues(changed(page, {'textStyle': s, 'sizeMode': 'edge', 'edge': e, 'textOpacity': 100, 'tileOpacity': 100})) for e in (1200, 400)); share_of[s] = round(little / big, 2)
    record('A smaller picture gets a proportionally smaller watermark', all(.8 < v < 1.25 for v in share_of.values()), share_of)
    upright = box(changed(page, {'textStyle': 'stamp'}, n=2)); record('On an upright photo the size follows the width', abs(upright[2] - upright[0] - 700 * .32) < 12, upright)
    tones = {}
    for name, over in {'plain hei': {'textSize': 170, 'textOpacity': 50, 'textX': 50, 'textY': 50, 'textColor': '#ffffff', 'text': '沂恩'}, 'plain yuan': {'textSize': 170, 'textOpacity': 50, 'textX': 50, 'textY': 50, 'textColor': '#ffffff', 'text': '沂恩', 'textFont': 'yuan'}, 'tile': {'tileSize': 15, 'tileOpacity': 50, 'tileColor': '#ffffff', 'textFont': 'yuan'}, 'stamp': {'stampSize': 90, 'stampOpacity': 50, 'stampColor': '#ffffff', 'textFont': 'yuan'}}.items():
        values, counts = np.unique(draw(page, {'textOn': True, 'textStyle': name.split()[0], **over})[:, :, 0], return_counts=True); bright = values > GREY[0] + 3; tones[name] = (int(values[bright][counts[bright].argmax()]), int(values.max()))
    record('Half-transparent tiles and stamps have one even tone: exactly the chosen one, nowhere lighter or darker', all(abs(a - (GREY[0] + 255) / 2) <= 1 and top - a <= 1 for a, top in (tones['tile'], tones['stamp'])), tones)
    record('Outlined plain letters look as strong as the unoutlined ones', all(abs(a - b) <= 3 for a, b in zip(tones['plain hei'], tones['plain yuan'])), tones)
    record('A light mark gets a dark edge and a dark mark a light one, so both can be read on any photo', (draw(page, {'textOn': True, **stamp}) < np.array(GREY) - 20).any() and (draw(page, {'textOn': True, **{**stamp, 'stampColor': '#101010'}}) > np.array(GREY) + 20).any())
    record('No errors', not page.errors, page.errors)


def faces(browser):
    # Whether 明體 and 楷體 exist depends on the device, so both answers are staged here.
    none = visit(browser, init="const real = CanvasRenderingContext2D.prototype.getImageData; CanvasRenderingContext2D.prototype.getImageData = function (...a) { const d = real.apply(this, a); if (a[2] === 108) d.data.fill(7); return d; };")
    state = lambda p: ([p.locator(f'[data-tb-pick="textFont:{k}"]').is_enabled() for k in ('hei', 'yuan', 'ming', 'kai')], p.locator('#tbFontNote').inner_text() if p.locator('#tbFontNote').is_visible() else '')
    got = state(none); record('A device without 明體 and 楷體 cannot choose them, and is told why', got[0] == [True, True, False, False] and '沒有明體、楷體' in got[1], got)
    none.evaluate("(() => { const s = EnToolbox.getState(); const c = { ...s.doc.cfg, textOn: true, textFont: 'kai' }; window.kai = JSON.stringify({ type: 'en-toolbox-presets', version: '6.2.1', presets: [{ name: '楷體版', cfg: c }] }); })()")
    none.locator('#tbPresetInput').set_input_files({'name': 'kai.json', 'mimeType': 'application/json', 'buffer': none.evaluate('window.kai').encode()}); settle(none, 200); none.locator('[data-tb-tab="presets"]').click(); none.get_by_role('button', name='套用至目前照片').click(); none.locator('[data-tb-tab="mark"]').click(); settle(none); got = state(none)
    record('A preset that asks for 楷體 there says what is used instead, and still draws', cfg(none)['textFont'] == 'kai' and '楷體' in got[1] and '黑體' in got[1] and changed(none, {'textFont': 'kai'}).any(), got[1])
    every = visit(browser, init="const real = CanvasRenderingContext2D.prototype.getImageData; let n = 0; CanvasRenderingContext2D.prototype.getImageData = function (...a) { const d = real.apply(this, a); if (a[2] === 108) d.data.fill(++n); return d; };")
    got = state(every); record('A device that has them offers all four without a note', got == ([True] * 4, ''), got)
    pick(every, 'textStyle:bar'); shown = {}
    for k in ('hei', 'yuan', 'ming', 'kai'): pick(every, 'textFont:' + k); shown[k] = every.locator('[data-tb-pick^="textFont"][aria-pressed="true"]').all_inner_texts()
    record('Each typeface can be chosen and is marked', shown == {'hei': ['粗黑體'], 'yuan': ['圓體'], 'ming': ['明體'], 'kai': ['楷體']}, shown)
    heavy, rounded = (np.abs(draw(every, {'textOn': True, 'textStyle': 'bar', 'textFont': k, 'barSize': 12, 'barOpacity': 0, 'barColor': '#ffffff'}) - 255).sum(axis=2) < 30 for k in ('hei', 'yuan')); record('圓體 is drawn differently from 粗黑體 on every device', heavy.any() and rounded.any() and (heavy != rounded).sum() > 500, int((heavy != rounded).sum()))
    level = visit(browser, init="const real = CanvasRenderingContext2D.prototype.fillText; CanvasRenderingContext2D.prototype.fillText = function (t, x, y, ...more) { if (t !== '國永鬱') return real.call(this, t, x, y, ...more); const own = /(^|[^-])serif/.test(this.font); this.fillRect(x, y - (this.textBaseline === 'middle' ? 16 + own : 28), 90, 27); };")
    got = state(level); record('The same letters a little higher or lower are not taken for another typeface', got[0] == [True, True, False, False] and '沒有明體、楷體' in got[1], got)
    real = visit(browser); got = state(real); record('On this computer the buttons and the note agree', got[0][:2] == [True, True] and all(ok or name in got[1] for ok, name in zip(got[0][2:], ('明體', '楷體'))) and (got[1] != '') == (not all(got[0])), got)
    record('No errors', not (none.errors + every.errors + level.errors + real.errors), none.errors + every.errors + level.errors + real.errors)


def hands(browser):
    page = visit(browser, ('grey.png',)); page.locator('#tb-sizeMode').evaluate("e => { e.value = 'original'; e.dispatchEvent(new Event('change', { bubbles: true })); }"); settle(page); area = page.locator('#tbOverlay').bounding_box(); k = area['width'] / W; at = lambda x, y: (area['x'] + x * k, area['y'] + y * k)
    def drag(x0, y0, x1, y1): page.mouse.move(*at(x0, y0)); page.mouse.down(); page.mouse.move(*at((x0 + x1) / 2, (y0 + y1) / 2), steps=4); page.mouse.move(*at(x1, y1), steps=4); page.mouse.up(); settle(page)
    pick(page, 'textStyle:stamp'); size = H * .32; x, y = (W - size) * .96, (H - size) * .96; mid = (x + size / 2, y + size / 2)
    drag(*mid, mid[0] - 300, mid[1] - 200); c = cfg(page); want = (100 * (x - 300) / (W - size), 100 * (y - 200) / (H - size)); record('The stamp follows the mouse', abs(c['stampX'] - want[0]) < .6 and abs(c['stampY'] - want[1]) < .6, (c['stampX'], c['stampY'], [round(v, 1) for v in want]))
    page.locator('#tbUndo').click(); settle(page); record('One undo puts it back', (cfg(page)['stampX'], cfg(page)['stampY']) == (96, 96))
    drag(x, y, x - 90, y - 90); grown = cfg(page)['stampSize']; record('In the bottom right corner the handle is at the top left, where there is room to pull it larger', abs(grown - 32 * (size + 90) / size) < 1, grown)
    page.locator('[data-tb-align="stamp:0:0"]').click(); settle(page); s = H * cfg(page)['stampSize'] / 100; drag(s, s, s - 120, s - 120); less = cfg(page); record('In the top left corner it is at the bottom right', less['stampSize'] < grown - 8 and (less['stampX'], less['stampY']) == (0, 0), less['stampSize'])
    pick(page, 'textStyle:bar'); by = box(changed(page, {'barOpacity': 100}))[1]; height = H - by; drag(300, by + height / 2, 300, by + height / 2 - 400); c = cfg(page); record('The bar can be pulled up from anywhere along its length', abs(c['barY'] - 100 * (by - 400) / by) < 1 and c['barX'] == 50, (c['barY'], c['barX']))
    top = by * c['barY'] / 100; drag(200, top + height / 2, 212, top + height / 2 + 390); record('Near the bottom it clicks into place', cfg(page)['barY'] == 100 and cfg(page)['barX'] == 50, cfg(page)['barY'])
    drag(600, by + height / 2, 900, by + height / 2); right = cfg(page); record('Pulled sideways, the words move along the bar', right['barX'] > 65 and right['barY'] == 100, right['barX'])
    page.locator('[data-tb-align="bar:50:"]').click(); settle(page); record('The button puts the words back in the middle and leaves the bar where it is', (cfg(page)['barX'], cfg(page)['barY']) == (50, 100))
    words = box(np.abs(draw(page, {'textOn': True, 'barOpacity': 100, 'barBackColor': '#000000', 'barColor': '#ffffff'})[by:]).sum(axis=2) > 380); before = cfg(page)['barSize']; w = page.evaluate("() => { const c = EnToolbox.getState().doc.cfg, x = document.createElement('canvas').getContext('2d'); x.font = `600 ${c.barSize * 9}px \"Microsoft JhengHei\",\"Segoe UI\",sans-serif`; return x.measureText(c.text).width; }")
    drag(W / 2 + w / 2, by, W / 2 + w / 2 + w * .5, by - 20); record('The small square makes its words larger', cfg(page)['barSize'] > before * 1.35, (before, cfg(page)['barSize'], words))
    pick(page, 'textStyle:tile'); was = cfg(page); drag(500, 400, 700, 500); record('Tiles have nothing to pull: a drag on the picture changes nothing', cfg(page) == was)
    page.locator('#tbLogoInput').set_input_files(str(work / 'logo.png')); until(page, "EnToolbox.getState().doc.cfg.logoOn"); put(page, 'logoX', 1); put(page, 'logoY', 99); pick(page, 'textStyle:bar'); put(page, 'barSize', 6); lw, lh = W * .18, W * .12; lx, ly = (W - lw) * .01, (H - lh) * .99
    shot = page.evaluate("() => { const c = document.getElementById('tbPreview'), x = c.getContext('2d', { willReadFrequently: true }); return [...x.getImageData(Math.round(c.width * .05), Math.round(c.height * .965), 1, 1).data]; }"); was = cfg(page); drag(lx + lw / 2, ly + lh * .8, lx + lw / 2 + 250, ly + lh * .8 - 100); c = cfg(page)
    record('A logo lies on top of the bar and can be taken hold of there', shot[0] > 180 and shot[1] < 80 and c['logoX'] > 20 and (c['barX'], c['barY']) == (was['barX'], was['barY']), (shot, c['logoX'], c['barY']))
    page.locator('#tbLogoClear').click(); put(page, 'text', '洗衣坊'); put(page, 'text2', '電話'); page.locator('[data-tb-align="bar:50:"]').click(); settle(page)
    sides = page.evaluate('''async () => { const e = document.getElementById('tb-barSize'), o = document.getElementById('tbOverlay'), seen = {}; for (let n = 15; n <= 150; n++) { e.value = n / 10; e.dispatchEvent(new Event('input', { bubbles: true })); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
      const d = o.getContext('2d', { willReadFrequently: true }).getImageData(0, 0, o.width, o.height).data; let left = 0, right = 0; for (let i = 0; i < d.length; i += 4) if (d[i] === 255 && d[i + 1] === 255 && d[i + 2] === 255 && d[i + 3] === 255) i / 4 % o.width < o.width / 2 ? left++ : right++; const side = left > right ? 'left' : 'right'; seen[side] = (seen[side] || 0) + 1; } return seen; }''')
    record('The small square of the bar keeps its side while the size changes', len(sides) == 1, sides)
    put(page, 'text', '長' * 28); put(page, 'barSize', 4.5); put(page, 'barY', 100); drag(300, H - 40, 304, H - 340); c = cfg(page); record('Words that fill the bar stay as they are when the bar is pulled up with an unsteady hand', c['barX'] == 50 and c['barY'] < 75, (c['barX'], c['barY']))
    pick(page, 'textStyle:stamp'); put(page, 'stampSize', 100); page.locator('[data-tb-align="stamp:100:100"]').click(); settle(page); was = cfg(page); drag(W - 450, 450, W - 600, 460); c = cfg(page); record('A stamp as high as the picture can be pulled sideways without jumping to the top edge', c['stampX'] < was['stampX'] - 30 and c['stampY'] == was['stampY'], (was['stampX'], was['stampY'], c['stampX'], c['stampY']))
    reach = {}; out = 6 / k; far = 40 / k; boxes = lambda: page.evaluate("(() => { const d = EnToolbox.getState().doc; return { privacy: d.masks[0], draw: d.shapes[0], crop: d.crop }; })()")
    page.locator('[data-tb-tab="privacy"]').click(); page.locator('#tbMaskAdd').click(); settle(page); m = boxes()['privacy']; drag((m['x'] + m['w']) * W + out, (m['y'] + m['h']) * H + out, W + far, H + far); drag(m['x'] * W - out, m['y'] * H - out, -far, -far); m = boxes()['privacy']; reach['privacy'] = [round(v, 9) for v in (m['x'], m['y'], m['w'], m['h'])]
    page.locator('[data-tb-tab="draw"]').click(); page.locator('#tbDrawType').select_option('rect'); page.locator('#tbDrawAdd').click(); settle(page); m = boxes()['draw']; drag((m['x'] + m['w']) * W + out, (m['y'] + m['h']) * H + out, W + far, H + far); m = boxes()['draw']; reach['draw'] = [round(m['x'] + m['w'], 9), round(m['y'] + m['h'], 9)]
    page.locator('[data-tb-tab="crop"]').click(); settle(page); drag(W - 1, H - 1, W * .6, H * .6); m = boxes()['crop']; inner = m and round(m['w'], 2); drag((m['x'] + m['w']) * W + out, (m['y'] + m['h']) * H + out, W + far, H + far); reach['crop'] = (inner, boxes()['crop'], page.locator('#tbCropInfo').inner_text())
    record('A corner that was taken hold of a little outside still reaches the very edge of the photo: covered areas, markers, crop', reach['privacy'] == [0, 0, 1, 1] and reach['draw'] == [1, 1] and reach['crop'] == (.6, None, '目前保留全圖'), reach)
    page.locator('[data-tb-tab="privacy"]').click(); page.locator('#tbMaskDelete').click() if page.locator('#tbMaskDelete').is_enabled() else None; page.locator('[data-tb-tab="mark"]').click(); page.locator('#tbResultView').click(); settle(page); area = page.locator('#tbOverlay').bounding_box(); k = area['width'] / W; put(page, 'text', '沂恩精緻洗衣坊')
    pick(page, 'textStyle:plain'); put(page, 'text2', '第二行'); put(page, 'textSize', 60); b = box(changed(page, {})); drag((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, (b[0] + b[2]) / 2 - 500, (b[1] + b[3]) / 2 - 300); after = box(changed(page, {}))
    record('Two lines of plain text move together', abs(b[0] - after[0] - 500) < 45 and abs(b[1] - after[1] - 300) < 12, (b, after)); record('No errors', not page.errors, page.errors)


FIELDS = {'textStyle': 'stamp', 'textFont': 'yuan', 'text': '外圈文字', 'text2': '第二行', 'stampText': '中間', 'barSize': 7.5, 'barColor': '#123456', 'barBackColor': '#fedcba', 'barOpacity': 33, 'barX': 12.5, 'barY': 80, 'tileSize': 9, 'tileColor': '#010203', 'tileOpacity': 41, 'tileAngle': 15, 'tileGap': 250, 'stampSize': 44, 'stampColor': '#c8102e', 'stampOpacity': 66, 'stampAngle': 30, 'stampX': 5, 'stampY': 7}


def keeping(browser):
    page = visit(browser, ('grey.png', 'scene.png', 'tall.png')); preset = lambda c, version='6.2.1': {'name': 'p.json', 'mimeType': 'application/json', 'buffer': json.dumps({'type': 'en-toolbox-presets', 'version': version, 'presets': [{'name': '測試', 'cfg': c}]}).encode()}
    def load(c, version='6.2.1'): page.locator('#tbPresetInput').set_input_files(preset(c, version)); settle(page, 200); return page.evaluate('EnToolbox.getState().presets')
    good = load({**FIELDS, 'textOn': True}); record('A preset file carries every watermark setting', len(good) == 1 and all(good[0]['cfg'][k] == v for k, v in FIELDS.items()), {k: good[0]['cfg'][k] for k, v in FIELDS.items() if good[0]['cfg'][k] != v})
    page.locator('[data-tb-tab="presets"]').click(); page.get_by_role('button', name='套用至目前照片').click(); settle(page); record('Applying it to a photo uses them', all(cfg(page)[k] == v for k, v in FIELDS.items()))
    bad = [('textStyle', 'spiral'), ('textFont', 'x"; }'), ('barColor', 'red'), ('stampColor', '#12'), ('tileAngle', '30'), ('stampText', 5), ('textStyle', None)]; kept = []
    for key, value in bad: now = load({**FIELDS, key: value}); kept.append(now == good)
    record('A file with an unknown style, typeface, colour or number is refused and changes nothing', all(kept), [b for b, ok in zip(bad, kept) if not ok])
    over = load({**FIELDS, 'stampSize': 9999, 'tileGap': -5, 'tileAngle': 720, 'text2': '長' * 500 + '\u0000'})[0]['cfg']; record('Numbers out of range are brought back into it, and long words are cut', (over['stampSize'], over['tileGap'], over['tileAngle'], len(over['text2'])) == (100, 20, 90, 100), (over['stampSize'], over['tileGap'], over['tileAngle'], len(over['text2'])))
    old = load({'sizeMode': 'edge', 'edge': 1200, 'textOn': True, 'text': '舊版型', 'textSize': 40, 'textX': 3, 'textY': 3})[0]['cfg']; record('A preset from before v7.1 still means plain text in the heavy typeface', (old['textStyle'], old['textFont'], old['text2'], old['text'], old['textSize']) == ('plain', 'hei', '', '舊版型', 40))

    page.locator('[data-tb-tab="privacy"]').click(); page.evaluate('EnToolbox.select(S.items[1].id)'); page.locator('#tbMaskAdd').click(); page.evaluate('EnToolbox.select(S.items[0].id)'); page.locator('#tbSelectAll').click(); page.locator('[data-tb-tab="batch"]').click(); page.locator('#tbApplyChecked').click(); settle(page)
    docs = page.evaluate("S.items.map(i => { EnToolbox.select(i.id); return EnToolbox.getState().doc; })"); record('All ticked photos get the watermark in one go, and keep their own covered areas', all(d['cfg'][k] == v for d in docs for k, v in FIELDS.items()) and [len(d['masks']) for d in docs] == [0, 1, 0])
    with page.expect_download() as d: page.locator('#tbBatchExport').click()
    d.value.save_as(work / 'batch.zip'); z = zipfile.ZipFile(work / 'batch.zip'); pics = {n: Image.open(io.BytesIO(z.read(n))).convert('RGB') for n in z.namelist() if n.endswith('.webp')}; tones = {n: min(sum(abs(a - b) for a, b in zip(p, (200, 16, 46))) for p in im.resize((300, 300)).getdata()) for n, im in pics.items()}
    record('The stamp is in every saved picture', len(pics) == 3 and max(tones.values()) < 260, tones)
    page.evaluate('EnToolbox.select(S.items[0].id)'); page.locator('[data-tb-tab="size"]').click(); page.locator('#tb-format').select_option('png'); settle(page)
    with page.expect_download() as d: page.locator('#tbExport').click()
    d.value.save_as(work / 'one.png'); saved = np.asarray(Image.open(work / 'one.png').convert('RGB')).astype(int); record('The saved file is exactly the picture that was drawn', saved.shape == (H, W, 3) and (saved == draw(page, {'sizeMode': 'edge'})).all())

    with page.expect_download() as d: page.locator('#tbSaveProject').click()
    project = work / 'job.enproj'; d.value.save_as(project)
    again = visit(browser, ('tall.png',)); again.locator('#tbBack').click(); again.locator('#projectInput').set_input_files(str(project)); until(again, 'S.items.length === 3 && !S.importing && !S.busy'); again.locator('#toolboxOpen').click(); again.evaluate('EnToolbox.select(S.items[0].id)'); settle(again)
    record('A project file brings every setting back', all(cfg(again)[k] == v for k, v in FIELDS.items()) and (draw(again, {'sizeMode': 'edge'}) == saved).all(), {k: cfg(again)[k] for k, v in FIELDS.items() if cfg(again)[k] != v})
    def rewritten(change):
        # The same project with other settings in it, as an older version or somebody else could have written it.
        with zipfile.ZipFile(project) as old, zipfile.ZipFile(work / 'other.enproj', 'w', zipfile.ZIP_STORED) as new:
            for entry in old.infolist():
                data = old.read(entry.filename)
                if entry.filename == 'project.json': told = json.loads(data); [change(doc['cfg']) for doc in told['toolbox']['docs'].values()]; data = json.dumps(told, ensure_ascii=False).encode()
                new.writestr(entry.filename, data)
        return str(work / 'other.enproj')
    known = [k for k in FIELDS if k != 'text']; second = visit(browser, ('tall.png',)); second.locator('#tbBack').click(); second.locator('#projectInput').set_input_files(rewritten(lambda c: [c.pop(k) for k in known])); until(second, 'S.items.length === 3 && !S.importing && !S.busy'); second.locator('#toolboxOpen').click(); second.evaluate('EnToolbox.select(S.items[0].id)'); settle(second); c = cfg(second)
    record('A project saved before v7.1 opens with the plain text it had', (c['textStyle'], c['textFont'], c['text'], c['textOn']) == ('plain', 'hei', FIELDS['text'], True) and (draw(second) == draw(second, {'textStyle': 'plain', 'textFont': 'hei', 'text2': ''})).all())
    was = second.evaluate('S.items.map(i => i.id)'); second.locator('#tbBack').click(); second.locator('#projectInput').set_input_files(rewritten(lambda c: c.update(textStyle='spiral'))); settle(second, 900); told = second.locator('#status').inner_text(); record('A project with an unknown style is refused, and the open work stays', second.evaluate('S.items.map(i => i.id)') == was, told)
    page.locator('[data-tb-tab="mark"]').click(); put(page, 'text2', '<img src=x onerror="window.pwned=1">'); pick(page, 'textStyle:bar'); record('Words are only ever drawn, never read as code', page.evaluate('window.pwned === undefined') and changed(page, {}).any())
    page.locator('#tbToCompare').click(); until(page, 'S.items.length === 4 && !S.importing && !S.busy'); record('The marked picture can go to the comparison', page.evaluate("S.items[3].file.name") == 'grey_edited.png'); record('No errors', not (page.errors + again.errors + second.errors), page.errors + again.errors + second.errors)


def phone(browser):
    page = visit(browser, ('scene.png',), viewport={'width': 390, 'height': 700}, is_mobile=True, has_touch=True, device_scale_factor=2); peek = page.locator('#tbPeek'); see = lambda: page.locator('#tbStage').scroll_into_view_if_needed(); see(); settle(page, 150)
    record('While the picture is in view there is no small copy', not peek.is_visible())
    page.locator('[data-tb-pick="textStyle:plain"]').scroll_into_view_if_needed(); page.evaluate("document.querySelector('.tb-picks').scrollIntoView({ block: 'center' })"); until(page, "!document.getElementById('tbPeek').classList.contains('hidden')"); photo = lambda: page.evaluate("document.getElementById('tbPeekView').toDataURL()"); looks = [photo()]
    for s in ('bar', 'tile', 'stamp'): page.locator(f'[data-tb-pick="textStyle:{s}"]').tap(); settle(page, 120); looks.append(photo())
    record('Below the picture a small copy shows every change at once', peek.is_visible() and len(set(looks)) == 4)
    b = peek.bounding_box(); foot = page.locator('.tb-footer').bounding_box(); record('It keeps to a corner, above the bottom line', b['x'] < 20 and b['width'] < 140 and b['height'] < 160 and b['y'] + b['height'] <= foot['y'] + 1, (b, foot['y']))
    page.screenshot(path=str(work / 'phone.png')); fits = page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1 && document.getElementById('tbApp').scrollWidth <= innerWidth + 1"); record('Nothing is wider than the screen', fits)
    small = page.evaluate("[...document.querySelectorAll('.tb-picks button')].filter(b => b.getBoundingClientRect().height < 40).length"); record('The buttons are large enough for a finger', small == 0, small)
    see(); settle(page, 150); area = page.locator('#tbOverlay').bounding_box(); k = area['width'] / page.evaluate("document.getElementById('tbPreview').width"); finger = page.context.new_cdp_session(page)
    def swipe(x0, y0, x1, y1):
        for kind, x, y in (('touchStart', x0, y0), *(('touchMove', x0 + (x1 - x0) * i / 5, y0 + (y1 - y0) * i / 5) for i in range(1, 6)), ('touchEnd', 0, 0)): finger.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [] if kind == 'touchEnd' else [{'x': x, 'y': y}]})
        settle(page, 80)
    mark = lambda: page.evaluate("(() => { const s = EnToolbox.getState(), c = s.doc.cfg, v = document.getElementById('tbOverlay').getBoundingClientRect(), w = Math.min(v.width, v.height) * c.stampSize / 100; return { x: v.x + (v.width - w) * c.stampX / 100, y: v.y + (v.height - w) * c.stampY / 100, w, size: c.stampSize, at: [c.stampX, c.stampY] }; })()")
    m = mark(); swipe(m['x'] - 14, m['y'] - 14, m['x'] - 14, m['y'] - 14); still = mark()['size']; swipe(m['x'] - 14, m['y'] - 14, m['x'] - 44, m['y'] - 44); grown = mark(); record('A finger next to the small square gets hold of it; the size starts from where it was', abs(still - m['size']) < .2 and abs(grown['size'] / m['size'] - (m['w'] + 30) / m['w']) < .03, (m['size'], still, grown['size']))
    swipe(grown['x'] + grown['w'] / 2, grown['y'] + grown['w'] / 2, grown['x'] + grown['w'] / 2 - 60, grown['y'] + grown['w'] / 2 - 30); record('A finger on the stamp moves it', mark()['size'] == grown['size'] and abs(grown['x'] - mark()['x'] - 60) < 2 and abs(grown['y'] - mark()['y'] - 30) < 2, (grown, mark()))
    page.locator('[data-tb-pick="textStyle:plain"]').tap(); put(page, 'text', '店名'); see(); settle(page, 150); c = cfg(page); swipe(area['x'] + area['width'] - 14, area['y'] + area['height'] - 10, area['x'] + area['width'] - 94, area['y'] + area['height'] - 90); moved = cfg(page); record('Even a tiny text can still be moved, not only resized', moved['textSize'] == c['textSize'] and moved['textX'] < 80 and moved['textY'] < 80, (moved['textSize'], moved['textX'], moved['textY'])); page.locator('[data-tb-pick="textStyle:stamp"]').tap()
    page.locator('#tbLogoClear').scroll_into_view_if_needed(); last = page.evaluate("(() => { const a = document.getElementById('tbApp'); a.scrollTop = a.scrollHeight; return 1; })()"); settle(page, 150); low = page.locator('[data-tb-panel="mark"] .tb-help').last.bounding_box(); record('At the end of the settings nothing stays hidden behind it', low['y'] + low['height'] <= peek.bounding_box()['y'] + 1, (low, peek.bounding_box()))
    where = {}
    for size in ((390, 700), (320, 568)):
        page.set_viewport_size({'width': size[0], 'height': size[1]}); page.evaluate("document.querySelector('.tb-picks').scrollIntoView({ block: 'center' })"); until(page, "!document.getElementById('tbPeek').classList.contains('hidden')"); peek.tap(); until(page, "document.getElementById('tbPeek').classList.contains('hidden')", 8); rest = None
        while rest != (rest := page.locator('#tbStage').bounding_box()): settle(page, 120)
        where[size] = (page.locator('.tb-rail').bounding_box(), rest, page.locator('.tb-footer').bounding_box())
    record('A tap on it leads back to the whole picture, free of the bars above and below, also on a small phone', all(rail['y'] + rail['height'] <= r['y'] + 1 and r['y'] + r['height'] <= bottom['y'] + 1 for rail, r, bottom in where.values()), {k: [round(v['y']) for v in q] for k, q in where.items()})
    page.set_viewport_size({'width': 320, 'height': 568}); page.evaluate("EnToolbox.notify('很長的訊息'.repeat(14))"); page.evaluate("document.querySelector('.tb-picks').scrollIntoView({ block: 'center' })"); until(page, "!document.getElementById('tbPeek').classList.contains('hidden')"); settle(page, 150); b = peek.bounding_box(); foot = page.locator('.tb-footer').bounding_box(); record('It makes way for a message of several lines', foot['height'] > 58 and b['y'] + b['height'] <= foot['y'] + 1, (b, foot)); page.set_viewport_size({'width': 390, 'height': 700}); see(); settle(page, 200)
    page.locator('[data-tb-tab="privacy"]').tap(); page.locator('#tbMaskAdd').tap(); see(); settle(page, 200); area = page.locator('#tbOverlay').bounding_box(); m = page.evaluate('EnToolbox.getState().doc.masks[0]'); swipe(area['x'] + (m['x'] + m['w']) * area['width'] + 15, area['y'] + (m['y'] + m['h']) * area['height'] + 15, 388, area['y'] + area['height'] + 26); m = page.evaluate('EnToolbox.getState().doc.masks[0]')
    record('A covered area can be pulled to the very edge of the photo with a finger next to its corner', round(m['x'] + m['w'], 9) == 1 and round(m['y'] + m['h'], 9) == 1, (m['x'] + m['w'], m['y'] + m['h'])); page.locator('[data-tb-tab="mark"]').tap(); settle(page)
    page.locator('#tbBack').tap(); settle(page); record('It is gone with the toolbox', not peek.is_visible()); record('No errors', not page.errors, page.errors)

    small = visit(browser, ('tall.png',), viewport={'width': 375, 'height': 553}, is_mobile=True, has_touch=True, device_scale_factor=2); early = {}; peek = small.locator('#tbPeek'); down = lambda: (small.evaluate("document.querySelector('.tb-picks').scrollIntoView({ block: 'center' })"), settle(small, 250))
    for size in ((375, 553), (320, 454)): small.set_viewport_size({'width': size[0], 'height': size[1]}); small.evaluate("document.getElementById('tbApp').scrollTop = 0"); settle(small, 250); early[size] = [peek.is_visible()]; down(); early[size].append(peek.is_visible())
    record('On a very small phone the copy waits until the picture has been scrolled away', all(e[0] is False for e in early.values()) and early[375, 553][1], early)
    lying = {}
    for size in ((844, 390), (844, 340), (800, 312), (667, 331), (640, 280), (568, 232)):
        small.set_viewport_size({'width': size[0], 'height': size[1]}); down(); rail, foot = (small.locator(q).bounding_box() for q in ('.tb-rail', '.tb-footer')); b = peek.bounding_box() if peek.is_visible() else None; lying[size] = b and [round(b['y'] - rail['y'] - rail['height']), round(foot['y'] - b['y'] - b['height']), round(b['width'] / b['height'], 2)]
    record('On a phone held sideways it is smaller or absent, and never covers the tools above', all(v is None or v[0] >= 0 and v[1] >= 0 and abs(v[2] - 7 / 13) < .06 for v in lying.values()) and lying[844, 390] and lying[667, 331], lying)
    small.set_viewport_size({'width': 375, 'height': 700}); down(); there = peek.is_visible(); small.evaluate("document.querySelector('#tbFiles .tb-file button').click()"); until(small, 'S.items.length === 0'); settle(small, 150); record('When the last photo is removed, its small copy goes too', there and not peek.is_visible(), there); record('No errors on a small phone', not small.errors, small.errors)


with sync_playwright() as play:
    browser = play.chromium.launch(executable_path=os.environ.get('CHROMIUM_EXECUTABLE') or shutil.which('chromium'), headless=True)
    for part in parts: t = time.time(); globals()[part](browser); print(f'-- {part}: {time.time() - t:.0f} s', flush=True)
    (work / 'test-results.json').write_text(json.dumps({'browser': browser.version, 'parts': parts, 'results': results}, ensure_ascii=False, indent=2), encoding='utf-8'); browser.close()
print('TOTAL', len(results), 'PASS', sum(r['passed'] for r in results), flush=True)
