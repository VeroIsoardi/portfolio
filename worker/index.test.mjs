import assert from 'node:assert/strict';
import worker, { negotiate } from './index.js';

const cases = {
  'text/markdown': 'markdown',
  'text/html, text/markdown;q=0.5': 'html',
  'image/png': null,
  '*/*': 'html',
  'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8': 'html',
  'text/markdown, text/html': 'markdown',
  'text/html, text/markdown': 'markdown',
  'text/*': 'html',
  'text/html;q=0, */*': 'markdown',
  'TEXT/MARKDOWN': 'markdown',
  'text/markdown;q=abc, text/html;q=0.1': 'html',
  'text/markdown;q=0, */*': 'html',
  'text/markdown;q=0.9, */*;q=0.9': 'markdown',
  '': 'html',
};
for (const [accept, want] of Object.entries(cases)) assert.equal(negotiate(accept), want, accept);
assert.equal(negotiate(null), 'html');

// End to end against a stubbed origin.
const origin = {
  'https://veroisoardi.com/': ['<!doctype html>', 'text/html; charset=utf-8', 200],
  'https://veroisoardi.com/index.md': ['# Verónica', 'text/plain', 200],
};
globalThis.fetch = async (req) => {
  const [body, type, status] = origin[new URL(req.url).href] || ['nope', 'text/html', 404];
  return new Response(body, { status, headers: { 'Content-Type': type, Vary: 'Accept-Encoding' } });
};
const get = (accept, path = '/') =>
  worker.fetch(new Request(`https://veroisoardi.com${path}`, { headers: accept ? { Accept: accept } : {} }));

let res = await get('text/markdown');
assert.equal(await res.text(), '# Verónica');
assert.equal(res.headers.get('Content-Type'), 'text/markdown; charset=utf-8');
assert.equal(res.headers.get('Vary'), 'Accept-Encoding, Accept');

res = await get('text/html, text/markdown;q=0.5');
assert.equal(await res.text(), '<!doctype html>');
assert.equal(res.headers.get('Vary'), 'Accept-Encoding, Accept');

res = await get('image/png');
assert.equal(res.status, 406);
assert.equal(res.headers.get('Vary'), 'Accept');

res = await get('image/png', '/main.js'); // other paths untouched
assert.equal(res.status, 404);
assert.equal(res.headers.get('Vary'), 'Accept-Encoding');

delete origin['https://veroisoardi.com/index.md']; // Markdown missing: HTML, not 5xx
res = await get('text/markdown');
assert.equal(res.status, 200);
assert.equal(await res.text(), '<!doctype html>');

console.log('ok');
