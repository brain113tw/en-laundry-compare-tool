// Every language says everything, with the same blanks to fill in.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { LANGUAGES, WORDS, fill, pickLanguage } from '../../studio/src/i18n.js';

test('no language has a gap, an extra word or a different blank', () => {
  const blanks = s => (s.match(/\{\w+\}/g) || []).sort().join(); assert.deepEqual(Object.keys(LANGUAGES).sort(), Object.keys(WORDS).sort());
  for (const [lang, words] of Object.entries(WORDS)) { assert.deepEqual(Object.keys(words).sort(), Object.keys(WORDS.en).sort(), lang); for (const key of Object.keys(words)) { assert.ok(words[key].trim(), `${lang}.${key} is empty`); assert.equal(blanks(words[key]), blanks(WORDS.en[key]), `${lang}.${key}`); } }
});
test('every word the page asks for exists', () => {
  const read = f => readFileSync(new URL('../../studio/src/' + f, import.meta.url), 'utf8'), asked = new Set([...read('template.html').matchAll(/data-t="(\w+)"/g), ...read('app.js').matchAll(/\bt\('(\w+)'/g)].map(m => m[1])); for (const key of asked) assert.ok(key in WORDS.en, key + ' is missing');
});
test("a visitor gets their own language if we have it", () => { assert.equal(pickLanguage(['zh-TW', 'en']), 'zh-Hant'); assert.equal(pickLanguage(['zh-CN']), 'zh-Hant'); assert.equal(pickLanguage(['ja-JP']), 'ja'); assert.equal(pickLanguage(['fr-FR', 'ja']), 'ja'); assert.equal(pickLanguage(['fr-FR']), 'en'); assert.equal(pickLanguage([]), 'en'); });
test('blanks are filled, unknown ones stay visible', () => assert.equal(fill('{a} and {b}', { a: 1 }), '1 and {b}'));
