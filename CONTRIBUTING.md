# How to contribute

Thank you for looking in. Small changes are welcome, and so are bug reports. 用中文寫 issue 或 pull request 也可以。

## Report a problem

Open an [issue](https://github.com/brain113tw/en-laundry-compare-tool/issues) and tell us your browser, your device and what you did. **Please do not attach photos of customers or other people.** The two samples in the page are usually enough to show a problem. For security problems, see [SECURITY.md](SECURITY.md).

We are especially curious about Safari, Windows and real phones, because nobody has tested those yet.

## Add a language

1. Open [`studio/src/i18n.js`](studio/src/i18n.js), copy the `en` block and translate the right-hand side. Leave `{curly}` parts as they are.
2. Add the language to `LANGUAGES` at the top of the same file.
3. Run `node tools/build_studio.mjs`, open `studio.html` and look at it in a narrow window too.
4. Run `node --test "tests/studio/*.test.mjs"`. It tells you when a word is missing or a `{curly}` part got lost.

## Change the studio

The sources are in `studio/src`. `studio.html` is generated: never edit it by hand, run `node tools/build_studio.mjs` and commit both. You only need Node 22, there is nothing to install.

Three promises have to stay true:

- **Nothing leaves the device.** No request, no analytics, no font or script from elsewhere. The page forbids it, and the tests check that it does.
- **The photos stay honest.** They are moved, turned, resized and cropped, never brightened or retouched.
- **It stays one file without dependencies.** If something needs a library, open an issue first.

`tests/check_studio.py` uses the page like a visitor would. It needs Python with Playwright and Pillow:

```sh
pip install playwright pillow && playwright install chromium
python tests/check_studio.py
```

If you change `studio/src/align.js` or `studio/src/outline.js`, please also run the [benchmark](tests/studio/bench/make_pairs.py) and put the result into your pull request. `node tools/match_samples.mjs` then refreshes the stored answers for the two samples.

`tests/check_browsers.py` tries the main features of both pages in real Firefox or in WebKitGTK, which shares its engine with Safari. The first lines of the file say what it needs.

## Change the full editor

`index.html` is one hand-written file, and `en_compare_manager_v6_2_toolbox.html` is its exact copy. After a change, run `node tools/update_csp.mjs`: it updates the script hashes and the copy. The `tests/check_*.py` files cover it.
