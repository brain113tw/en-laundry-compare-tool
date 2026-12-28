<p align="center">
  <a href="https://brain113tw.github.io/en-laundry-compare-tool/studio.html"><img src="docs/media/hero.gif" width="760" alt="A yellow sponge scrubs a dirty teddy bear clean in the browser"></a>
</p>

<h1 align="center">Before/After Studio</h1>

<p align="center">
  Two photos in, a before and after video out.<br>
  <a href="https://brain113tw.github.io/en-laundry-compare-tool/studio.html"><b>Scrub the bear in your browser</b></a> &nbsp;·&nbsp; <a href="README.zh-TW.md">繁體中文</a>
</p>

You take a photo before and another one after. They never match: the second one is a little closer, a little crooked, taken from a slightly different spot. This page lines the two up by itself and turns them into a video for Reels or TikTok, a GIF, a slider for your website, or a picture.

It is one HTML file. Nothing to install, no account, no upload. Your photos stay on your device: the first lines of the page forbid it to contact any server, and your browser enforces that.

## What you get

<p align="center"><img src="docs/media/effects.gif" width="868" alt="The same teddy bear cleaned in five ways: foam, scrubbing sponge, wipe, circle and fade"></p>

Five ways to get from Before to After: foam, scrub, wipe, circle and fade. Or take the sponge and scrub the picture yourself; your own movement becomes the video.

| Save as | |
|---|---|
| **Video** | MP4 with 30 frames a second, in 9:16, 4:5, 1:1, 16:9 or the shape of your photo |
| **GIF** | For chats, email and READMEs. The one at the top was written by the same code |
| **Web slider** | One HTML file with both photos inside, to put on any website. Works with a mouse, a finger and the arrow keys |
| **Picture** | Both photos side by side |

The page speaks English, 繁體中文 and 日本語, and it opens iPhone photos (HEIC).

<p align="center"><img src="docs/media/studio.webp" width="868" alt="The whole page: the preview hangs on a clothes line on the left, photos and settings are on the right"></p>

## How the photos are lined up

<p align="center"><img src="docs/media/lineup.webp" width="640" alt="The same cut through two photos of a patio. As taken, the joints between the tiles do not meet. Lined up, they do."></p>

Two methods check each other. The first one finds corners in both photos, compares the pattern around each and keeps the matches that agree on one single move. That is very precise, but something that was just cleaned often has hardly any surface left in common. The second one only looks at the direction of the outlines, tries all turns and sizes at once, and can correct the perspective afterwards. If neither is sure, the page says so and moves nothing. You can always line the photos up by hand.

Measured on 48 altered photos with a known answer (turned, resized, tilted, in different light, with the middle of the picture replaced or stained): 45 right, usually within 0.13 pixels at a size of 640; 3 refused; none wrong. Of 48 pairs that show two different things, none was accepted. The [benchmark](tests/studio/bench/make_pairs.py) is part of this repository.

Photos are moved, turned, resized and cropped. They are never brightened or retouched. A before and after picture is only worth something if nobody helped the After along.

## Run it yourself

Download [`studio.html`](studio.html) and open it. That is the whole installation, and it works offline. To put it on your own site, upload that one file. Chrome, Edge and Firefox also need the [`vendor`](vendor) folder next to it to open HEIC photos.

A link can choose the language and the sample: `studio.html#ja`, `studio.html#zh-Hant&patio`.

## For developers

There is no framework, no dependency and no `npm install`. The sources are plain ES modules in [`studio/src`](studio/src), and a [short script](tools/build_studio.mjs) puts them into one file.

```sh
node tools/build_studio.mjs              # studio/src -> studio.html
node --test "tests/studio/*.test.mjs"    # unit tests, no setup needed
python tests/check_studio.py             # uses the page in a real browser (needs Playwright and Pillow)
```

Some of the modules may be useful to you on their own:

| Module | What it does |
|---|---|
| [`align.js`](studio/src/align.js), [`outline.js`](studio/src/outline.js) | `align(before, after)` returns the 3 × 3 matrix that moves one photo onto the other, or says why not |
| [`gif.js`](studio/src/gif.js) | Writes animated GIFs with one shared palette, storing only what changes from frame to frame |
| [`mp4.js`](studio/src/mp4.js), [`video.js`](studio/src/video.js) | Turns WebCodecs output into an MP4 file with correct colours |
| [`reveal.js`](studio/src/reveal.js) | The five animations and the sponge, drawn as a function of time |
| [`embed.js`](studio/src/embed.js) | The web slider |

The easiest way to help is a new language: one block of words in [`i18n.js`](studio/src/i18n.js). [How to contribute](CONTRIBUTING.md).

## What has been tested, and what has not

The automated tests use the page in Chromium on Linux and read the saved videos, GIFs and sliders back to check them. A [shorter run](tests/check_browsers.py) of the same pages passes in Firefox 162 and in WebKitGTK 2.52, which shares its engine with Safari but is not Safari. **Safari itself, Windows and real phones have not been tested yet.** Where a browser cannot write H.264 video, the page tries VP9, and if there is no video encoder at all it offers the GIF. If something does not work for you, please [open an issue](https://github.com/brain113tw/en-laundry-compare-tool/issues) and name your browser.

## Where this comes from

This started as the in-house tool of a laundry shop in Taiwan, [沂恩精緻洗衣坊](https://www.laundry.com.tw/), for its own before and after pictures. That [full editor](https://brain113tw.github.io/en-laundry-compare-tool/) is still here, in Chinese, with batches, privacy masks, watermarks (a bar, tiles or a round stamp) and project files; [this is what it can do](README.zh-TW.md).

The bear and the patio are 3D renderings, made by the scripts in [`studio/samples`](studio/samples). They are not real cleaning results.

If this saved you some work, a ⭐ helps other people find it. Need a custom tool or website? Get in touch: [brain113tw](https://github.com/brain113tw).

## License

[MIT](LICENSE) © 2026 Chiang Chiawei. Third-party parts keep [their own licenses](vendor/THIRD_PARTY_NOTICES.md): libheif-js (LGPL-3.0), imagetracerjs (Unlicense) and the font Archivo (OFL-1.1).
