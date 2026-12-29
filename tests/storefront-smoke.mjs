import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

const root = new URL('../', import.meta.url);
const [html, js, css] = await Promise.all([
  readFile(new URL('index.html', root), 'utf8'),
  readFile(new URL('app.js', root), 'utf8'),
  readFile(new URL('styles.css', root), 'utf8'),
]);

test('storefront references tracked assets and server API', () => {
  assert.match(html, /href="styles\.css"/);
  assert.match(html, /src="app\.js"/);
  assert.match(js, /\/api\/v1/);
  assert.match(js, /payment_not_configured|FunPay/i);
});

test('storefront is truthful about payment and Cardinal flow', () => {
  assert.match(html, /FunPay/i);
  assert.match(html, /Telegram/i);
  assert.match(js, /payment_not_configured|не настроен|FunPay/i);
  assert.doesNotMatch(js, /status\s*[:=]\s*['"]paid['"]/i);
});

test('storefront has keyboard and reduced-motion safeguards', () => {
  assert.match(css, /:focus-visible/);
  assert.match(css, /prefers-reduced-motion/);
  assert.match(html, /skip-link/);
});
