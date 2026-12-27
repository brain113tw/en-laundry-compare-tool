"""Makes 99 pairs of photos to measure how well studio/src/align.js lines them up.

    pip install numpy pillow scikit-image scikit-learn matplotlib
    python tests/studio/bench/make_pairs.py /some/empty/folder
    node tests/studio/bench/run.mjs /some/empty/folder

48 pairs have a known answer. They start from 16 example photos that come with the libraries above (none is copied into this
repository). The second picture of each pair is the first one turned by up to 11 degrees, resized by up to 22 percent, shifted
by up to a tenth of its size and, in two of three cases, tilted. A large part of the middle is replaced or stained, and the light,
the colours, the noise and the sharpness change as well.
48 pairs show two different things and have to be refused.
3 pairs are "real": one stereo photo and the two rendered samples of the page.
"""
import json, os, struct, sys
import matplotlib, numpy as np, skimage, sklearn
from PIL import Image, ImageDraw, ImageFilter

out, side, rng = sys.argv[1], 640, np.random.default_rng(5); os.makedirs(out, exist_ok=True)
D, K, M = (os.path.join(os.path.dirname(m.__file__), p) for m, p in ((skimage, 'data'), (sklearn, 'datasets/images'), (matplotlib, 'mpl-data/sample_data')))
files = [os.path.join(D, n) for n in 'motorcycle_left.png rocket.jpg astronaut.png coffee.png chelsea.png camera.png brick.png gravel.png grass.png ihc.png retina.jpg color.png coins.png'.split()] + [os.path.join(K, 'china.jpg'), os.path.join(K, 'flower.jpg'), os.path.join(M, 'grace_hopper.jpg')]
photos = {os.path.basename(p).split('.')[0]: Image.open(p).convert('RGB') for p in files}; keys = list(photos); manifest = []


def fit(im): k = side / max(im.size); return im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)


def save(im, name):
    im = im.convert('RGBA')
    with open(os.path.join(out, name), 'wb') as f: f.write(struct.pack('<II', *im.size) + im.tobytes())


def noise(w, h, cells): return np.asarray(Image.fromarray((rng.random((max(2, h // cells), max(2, w // cells))) * 255).astype('uint8')).resize((w, h), Image.BICUBIC)) / 255.0
def move(x, y): return np.array([[1, 0, x], [0, 1, y], [0, 0, 1.0]])


for name, im in photos.items():
    im = fit(im); w, h = im.size
    for v in range(3):
        a, s, (tx, ty) = np.deg2rad(rng.uniform(-11, 11)), np.exp(rng.uniform(np.log(.82), np.log(1.22))), rng.uniform(-.10, .10, 2) * side
        tilt = np.array([[1, 0, 0], [0, 1, 0], [*(rng.uniform(-1, 1, 2) * .00012), 1]]) if v else np.eye(3); turn = np.array([[s * np.cos(a), -s * np.sin(a), 0], [s * np.sin(a), s * np.cos(a), 0], [0, 0, 1]])
        truth = move(w / 2 + tx, h / 2 + ty) @ tilt @ turn @ move(-w / 2, -h / 2); truth /= truth[2, 2]
        # What was cleaned: a large ellipse near the middle that shows something else, or the same thing with stains on it.
        photo = np.asarray(im).astype(float); mask = Image.new('L', (w, h), 0); rx, ry = w * rng.uniform(.27, .38), h * rng.uniform(.27, .38); cx, cy = w / 2 + rng.uniform(-.1, .1) * w, h / 2 + rng.uniform(-.1, .1) * h
        ImageDraw.Draw(mask).ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=255); mask = np.asarray(mask.filter(ImageFilter.GaussianBlur(5)))[..., None] / 255.0
        other = np.asarray(photos[keys[(keys.index(name) + 6) % len(keys)]].resize((w, h), Image.LANCZOS)).astype(float) if v == 1 else np.clip(photo * (.55 + .5 * noise(w, h, 60)[..., None]) + 60 * noise(w, h, 17)[..., None], 0, 255)
        back = np.linalg.inv(truth); back /= back[2, 2]; after = Image.fromarray((photo * (1 - mask) + other * mask).astype('uint8')).transform((w, h), Image.PERSPECTIVE, back.reshape(-1)[:8], Image.BICUBIC, fillcolor=(128, 128, 128))
        light = (np.asarray(after) / 255.0) ** rng.uniform(.75, 1.3) * rng.uniform(.8, 1.15) * np.array([rng.uniform(.92, 1.08) for _ in range(3)]); light = light + rng.normal(0, rng.uniform(.004, .02), light.shape)
        save(im, f'{name}_{v}_a.bin'); save(Image.fromarray((np.clip(light, 0, 1) * 255).astype('uint8')).filter(ImageFilter.GaussianBlur(rng.uniform(0, .9))), f'{name}_{v}_b.bin')
        manifest.append({'name': f'{name} {v + 1}', 'kind': 'known', 'a': f'{name}_{v}_a.bin', 'b': f'{name}_{v}_b.bin', 'truth': truth.reshape(-1).tolist()})

save(fit(Image.open(os.path.join(D, 'motorcycle_right.png')).convert('RGB')), 'stereo_b.bin'); manifest.append({'name': 'stereo photo', 'kind': 'real', 'a': 'motorcycle_left_0_a.bin', 'b': 'stereo_b.bin'})
assets = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'studio', 'assets')
for n in ('bear', 'patio'):
    for part, t in (('before', 'a'), ('after', 'b')): save(fit(Image.open(os.path.join(assets, f'{n}-{part}.webp')).convert('RGB')), f'{n}_{t}.bin')
    manifest.append({'name': n, 'kind': 'real', 'a': n + '_a.bin', 'b': n + '_b.bin'})
for i, p in enumerate(keys):
    for d in (1, 3, 5): q = keys[(i + d) % len(keys)]; manifest.append({'name': f'{p} / {q}', 'kind': 'unrelated', 'a': f'{p}_0_a.bin', 'b': f'{q}_{d % 3}_b.bin'})
with open(os.path.join(out, 'manifest.json'), 'w') as f: json.dump(manifest, f)
print(len(manifest), 'pairs in', out)
