import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

const [html, js, css] = await Promise.all([
  readFile(new URL('../index.html', import.meta.url), 'utf8'),
  readFile(new URL('../app.js', import.meta.url), 'utf8'),
  readFile(new URL('../styles.css', import.meta.url), 'utf8'),
]);

test('storefront exposes an API-backed checkout dialog', () => {
  assert.match(html, /data-catalog-endpoint="\/api\/products"/);
  assert.match(html, /data-order-endpoint="\/api\/orders"/);
  assert.match(html, /id="checkoutDialog"[^>]+role="dialog"/);
  assert.match(html, /id="buyerUsername"[^>]+required/);
  assert.doesNotMatch(html, /\son\w+\s*=/i, 'event handlers must stay in app.js');
});

test('storefront never claims a click is paid', () => {
  assert.match(js, /fetch\(config\.orderEndpoint/);
  assert.match(js, /config\.demoOrders/);
  assert.match(js, /state\.catalogSource = ['"]empty['"]/);
  assert.match(js, /Настройте PRODUCT_CATALOG_JSON/);
  assert.match(js, /Тестовый заказ/);
  assert.doesNotMatch(js, /status:\s*['"]Оплачен['"]/);
  assert.match(js, /textContent/);
  assert.match(js, /replaceChildren/);
  assert.match(js, /checkoutTrigger/);
  assert.match(js, /isConnected/);
});

test('storefront has responsive and keyboard-visible styles', () => {
  assert.match(css, /@media\(max-width:600px\)/);
  assert.match(css, /:focus-visible/);
  assert.match(css, /\.modal\[hidden\]/);
});
