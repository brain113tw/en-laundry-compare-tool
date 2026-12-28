# 第三方元件聲明 / Third-party software in this folder

**中文摘要**：這個資料夾的 `heic-decoder.html` 內含一個第三方元件 libheif-js 1.23.5，用來在 Chrome、Edge 這類不能直接顯示 HEIC 的瀏覽器裡解碼 iPhone 的 HEIC 照片。它採用 LGPL-3.0 授權，原樣收錄、沒有修改，授權全文在同資料夾的 `LICENSE-libheif-js.txt`。其他第三方內容列在本文件後面：imagetracerjs（v6.5）與標題字型 Archivo（v7.0）。

`heic-decoder.html` contains one third-party component. The other third-party parts of this repository are listed further down: imagetracerjs and the font Archivo.

| | |
|---|---|
| Component | libheif-js 1.23.5, file `libheif-wasm/libheif-bundle.js` (2,044,206 bytes) |
| What it is | An Emscripten (WebAssembly) build of libheif with the libde265 HEVC decoder. The library reports libheif 1.23.5 and libde265 1.0.15 |
| Obtained from | The npm registry, package `libheif-js`, version `1.23.5` |
| SHA-256 of that file | `074b2b55ef3de477ba9f794ca381f3f0324c1cba8c91b4af07395f39c22d54cc` |
| Licence | GNU Lesser General Public License version 3 (LGPL-3.0). Full text, as shipped with the package: `LICENSE-libheif-js.txt` in this folder |
| Changes | None. The file is embedded byte for byte as a text block of `heic-decoder.html` |

## Where the source code is

- libheif-js, the build scripts and JavaScript wrapper: <https://github.com/catdad-experiments/libheif-js>
- libheif: <https://github.com/strukturag/libheif>
- libde265: <https://github.com/strukturag/libde265>

Take the releases that match the versions in the table above.

## How it is used

`index.html` loads `heic-decoder.html` only when a HEIC photo is added and the browser cannot show it. The page runs in a frame with `sandbox="allow-scripts"` and its own policy `default-src 'none'`: it receives the bytes of one photo and answers with pixels, and a fresh frame is used for every photo. It has no network access and cannot reach the tool, its storage or other files. `docs/SECURITY_REVIEW.md` describes this and `tests/check_heic.py` checks it in a real browser.

The only code of this project inside `heic-decoder.html` is the small glue script, whose source is `tools/heic_decoder_glue.js`.

## Checking or replacing the library

- `node tools/build_heic_decoder.mjs --check` verifies that the committed page holds exactly the file with the hash above and the glue script from `tools/`.
- To use another libheif build, your own included: put the name, version and SHA-256 of its `libheif-bundle.js` into `LIB` in `tools/build_heic_decoder.mjs`, then run `node tools/build_heic_decoder.mjs <path to libheif-bundle.js>`. Nothing else has to change, because the tool talks to this page only through the message format described at the top of `tools/heic_decoder_glue.js`.

## imagetracerjs 1.2.6（v6.5 新增）

**中文摘要**：v6.5 的「09 點陣圖轉向量圖」使用第三方元件 imagetracerjs 1.2.6，把 PNG / JPG 轉成 SVG。它採用 The Unlicense（公眾領域），原樣收錄、沒有修改。同一份程式碼放在兩個地方：vendor/vector-worker.js 內（背景執行緒用），以及 index.html 內（只有在瀏覽器無法啟動背景執行緒時才用到）。授權全文在 vendor/LICENSE-imagetracerjs.txt。

| | |
|---|---|
| Component | imagetracerjs 1.2.6, file imagetracer_v1.2.6.js (47,118 bytes) |
| What it is | A raster image tracer / vectorizer written in JavaScript |
| Obtained from | The npm registry, package imagetracerjs, version 1.2.6 |
| SHA-256 of that file | 1f7e21062196c53f2565120fc0708eac197c8403ec1bea28b381056ea0c3fdb9 |
| Licence | The Unlicense (public domain). Full text, as shipped with the package: LICENSE-imagetracerjs.txt in this folder |
| Changes | None. The file is embedded byte for byte between the BEGIN imagetracerjs 1.2.6 and END imagetracerjs 1.2.6 markers |

Source: https://github.com/jankovicsandras/imagetracerjs

How it is used: the page sends the pixels of the chosen image to vendor/vector-worker.js with postMessage, and gets the SVG string back. The worker is loaded from the same site (worker-src 'self'); the page policy keeps connect-src 'none', so neither the page nor the worker can send data anywhere. tests/check_vector.py checks the conversion in Chromium and WebKit.

## Archivo（v7.0 新增的標題字型）

**中文摘要**：`studio.html` 的標題與標籤使用字型 Archivo，採 SIL Open Font License 1.1 授權。只取英文、數字與常用符號的子集，字重與字寬固定成需要的範圍，並依授權的保留名稱慣例改名為「Studio Label」。字型檔是 `studio/assets/label.woff2`，也內嵌在 `studio.html` 裡；授權全文在 `studio/assets/label-LICENSE.txt`。

| | |
|---|---|
| Component | Archivo, a typeface by Omnibus-Type |
| Licence | SIL Open Font License 1.1. Full text: `studio/assets/label-LICENSE.txt` |
| Changes | Reduced to Latin letters, digits and common signs, limited to the weights and the width the page uses, converted to WOFF2, renamed to "Studio Label" |

Source: https://github.com/Omnibus-Type/Archivo

The sample pictures in `studio/assets` and everything in `docs/media` were made for this repository by the scripts in `studio/samples` and `tools`. They contain no third-party models, textures or photos.
