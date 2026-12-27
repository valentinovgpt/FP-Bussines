/* FunPay Commerce OS storefront. API endpoints are configured on <body>. */
(() => {
  'use strict';

  const DEMO_PRODUCTS = [
    { id: 'currency-basic', type: 'currency', icon: '◈', name: 'Игровая валюта', description: 'Быстрая выдача после подтверждения оплаты', price: 249, stock: null },
    { id: 'item-rare', type: 'items', icon: '✦', name: 'Редкий предмет', description: 'Проверенный товар в наличии', price: 799, stock: null },
    { id: 'account-game', type: 'accounts', icon: '◉', name: 'Игровой аккаунт', description: 'Безопасная передача данных', price: 1490, stock: null },
    { id: 'currency-pro', type: 'currency', icon: '⬡', name: 'Пакет валюты Pro', description: 'Выгодный набор для постоянных клиентов', price: 599, stock: null },
    { id: 'item-premium', type: 'items', icon: '⚡', name: 'Премиум-набор', description: 'Моментальная автоматическая выдача', price: 1190, stock: null },
    { id: 'account-start', type: 'accounts', icon: '♢', name: 'Стартовый аккаунт', description: 'Готов к игре сразу после покупки', price: 990, stock: null },
  ];
  const body = document.body;
  const config = {
    catalogEndpoint: body.dataset.catalogEndpoint || '/api/products',
    orderEndpoint: body.dataset.orderEndpoint || '/api/orders',
    demoOrders: new URLSearchParams(window.location.search).get('demo') === '1',
  };
  const state = { products: [], filter: 'all', selectedProduct: null, checkoutTrigger: null, orders: loadOrders(), catalogSource: 'loading' };
  const $ = (selector) => document.querySelector(selector);
  const currency = new Intl.NumberFormat('ru-RU');

  function loadOrders() {
    try {
      const stored = JSON.parse(window.localStorage.getItem('fco_orders') || '[]');
      return Array.isArray(stored) ? stored.filter((order) => order && order.id).slice(0, 8) : [];
    } catch (error) {
      return [];
    }
  }

  function persistOrders() {
    window.localStorage.setItem('fco_orders', JSON.stringify(state.orders.slice(0, 8)));
  }

  function normalizeProduct(raw, index) {
    if (!raw || typeof raw !== 'object') return null;
    const price = Number(raw.price ?? raw.amount);
    if (!Number.isFinite(price) || price < 0 || !raw.name) return null;
    return {
      id: String(raw.id ?? `product-${index + 1}`),
      type: ['currency', 'items', 'accounts'].includes(raw.type) ? raw.type : 'items',
      icon: String(raw.icon || '✦').slice(0, 2),
      name: String(raw.name).slice(0, 120),
      description: String(raw.description ?? raw.desc ?? 'Цифровой товар').slice(0, 240),
      price,
      stock: raw.stock == null ? null : Math.max(0, Number(raw.stock) || 0),
    };
  }

  async function loadCatalog() {
    setCatalogStatus('Загрузка каталога…');
    try {
      const response = await fetch(config.catalogEndpoint, { headers: { Accept: 'application/json' } });
      if (!response.ok) throw new Error(`catalog_${response.status}`);
      const payload = await response.json();
      const rawProducts = Array.isArray(payload) ? payload : payload.products;
      const products = Array.isArray(rawProducts) ? rawProducts.map(normalizeProduct).filter(Boolean) : [];
      if (!products.length) {
        if (config.demoOrders) {
          state.products = DEMO_PRODUCTS;
          state.catalogSource = 'demo';
          $('#systemStatus').textContent = 'Демо-каталог';
          setCatalogStatus('Демо-режим включён. Заказы не попадут в FunPay.', true);
        } else {
          state.products = [];
          state.catalogSource = 'empty';
          $('#systemStatus').textContent = 'Каталог не настроен';
          setCatalogStatus('Каталог пуст. Настройте PRODUCT_CATALOG_JSON на сервере.', true);
        }
      } else {
        state.products = products;
        state.catalogSource = 'api';
        $('#systemStatus').textContent = 'Система онлайн';
        setCatalogStatus('Каталог обновлён из магазина.');
      }
    } catch (error) {
      if (config.demoOrders) {
        state.products = DEMO_PRODUCTS;
        state.catalogSource = 'demo';
        $('#systemStatus').textContent = 'Демо-каталог';
        setCatalogStatus('Демо-режим включён. Заказы не попадут в FunPay.', true);
      } else {
        state.products = [];
        state.catalogSource = 'unavailable';
        $('#systemStatus').textContent = 'API недоступен';
        setCatalogStatus('API каталога недоступен. Оформление отключено.', true);
      }
    }
    renderCatalog();
  }

  function setCatalogStatus(message, warning = false) {
    const status = $('#catalogStatus');
    status.textContent = message;
    status.classList.toggle('warning', warning);
  }

  function renderCatalog() {
    const catalog = $('#catalog');
    catalog.replaceChildren();
    catalog.setAttribute('aria-busy', 'false');
    const visibleProducts = state.products.filter((product) => state.filter === 'all' || product.type === state.filter);
    if (!visibleProducts.length) {
      const empty = document.createElement('p');
      empty.className = 'empty catalog-empty';
      empty.textContent = 'В этой категории пока нет товаров.';
      catalog.append(empty);
      return;
    }
    visibleProducts.forEach((product) => catalog.append(createProductCard(product)));
  }

  function createProductCard(product) {
    const article = document.createElement('article');
    article.className = 'product';
    article.setAttribute('role', 'listitem');

    const art = document.createElement('div');
    art.className = 'product-art';
    art.setAttribute('aria-hidden', 'true');
    art.textContent = product.icon;
    article.append(art);

    const title = document.createElement('h3');
    title.textContent = product.name;
    article.append(title);
    const description = document.createElement('p');
    description.textContent = product.description;
    article.append(description);

    const footer = document.createElement('div');
    footer.className = 'product-foot';
    const price = document.createElement('span');
    price.className = 'price';
    price.textContent = `${currency.format(product.price)} ₽`;
    footer.append(price);
    const button = document.createElement('button');
    button.className = 'buy';
    button.type = 'button';
    const checkoutEnabled = state.catalogSource === 'api' || config.demoOrders;
    button.textContent = product.stock === 0 ? 'Нет в наличии' : checkoutEnabled ? 'Заказать' : 'Недоступно';
    button.disabled = product.stock === 0 || !checkoutEnabled;
    button.addEventListener('click', () => openCheckout(product, button));
    footer.append(button);
    article.append(footer);
    return article;
  }

  function openCheckout(product, trigger) {
    state.selectedProduct = product;
    state.checkoutTrigger = trigger instanceof HTMLButtonElement ? trigger : null;
    $('#checkoutProduct').textContent = `${product.name} · ${currency.format(product.price)} ₽`;
    $('#checkoutError').hidden = true;
    $('#checkoutDialog').hidden = false;
    $('#buyerUsername').value = '';
    $('#buyerUsername').focus();
  }

  function closeCheckout() {
    $('#checkoutDialog').hidden = true;
    state.selectedProduct = null;
    const trigger = state.checkoutTrigger;
    state.checkoutTrigger = null;
    if (trigger && trigger.isConnected && !trigger.disabled) trigger.focus();
  }

  async function submitCheckout(event) {
    event.preventDefault();
    const input = $('#buyerUsername');
    const buyer = input.value.trim();
    if (!state.selectedProduct || (state.catalogSource !== 'api' && !config.demoOrders)) {
      showCheckoutError('Оформление доступно только после подключения каталога магазина.');
      return;
    }
    if (buyer.length < 2 || buyer.length > 64 || /\s/.test(buyer)) {
      showCheckoutError('Укажите корректный логин FunPay без пробелов.');
      input.focus();
      return;
    }
    const submit = $('#submitCheckout');
    submit.disabled = true;
    submit.textContent = 'Отправляем…';
    try {
      if (config.demoOrders) {
        const order = makeOrder({ name: state.selectedProduct.name, price: state.selectedProduct.price, buyer, status: 'Тестовый заказ' });
        addOrder(order);
        closeCheckout();
        showToast(`Тестовый заказ ${order.id} создан`);
        return;
      }
      const response = await fetch(config.orderEndpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ product_id: state.selectedProduct.id, buyer, quantity: 1 }),
      });
      if (!response.ok) throw new Error(`order_${response.status}`);
      const payload = await response.json();
      const remoteOrder = payload.order || payload;
      const order = makeOrder({
        id: remoteOrder.id || remoteOrder.order_id || `FCO-${Date.now().toString().slice(-6)}`,
        name: remoteOrder.name || state.selectedProduct.name,
        price: Number(remoteOrder.price ?? state.selectedProduct.price),
        buyer,
        status: remoteOrder.status || 'Принят',
      });
      addOrder(order);
      closeCheckout();
      showToast(`Заказ ${order.id} отправлен`);
    } catch (error) {
      showCheckoutError('Не удалось отправить заказ. Проверьте соединение и попробуйте ещё раз.');
    } finally {
      submit.disabled = false;
      submit.textContent = 'Отправить заказ';
    }
  }

  function makeOrder(data) {
    return { id: String(data.id), name: String(data.name), price: Number(data.price) || 0, buyer: String(data.buyer || ''), created: new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }), status: String(data.status) };
  }

  function addOrder(order) {
    state.orders.unshift(order);
    state.orders = state.orders.slice(0, 8);
    persistOrders();
    renderOrders();
  }

  function renderOrders() {
    $('#orderCount').textContent = String(state.orders.length);
    $('#todayOrders').textContent = String(state.orders.length);
    $('#todayRevenue').textContent = `${currency.format(state.orders.reduce((sum, order) => sum + (Number(order.price) || 0), 0))} ₽`;
    const list = $('#orderList');
    list.replaceChildren();
    if (!state.orders.length) {
      const empty = document.createElement('p');
      empty.className = 'empty';
      empty.textContent = 'Заказы появятся после оформления.';
      list.append(empty);
      return;
    }
    state.orders.forEach((order) => {
      const row = document.createElement('div');
      row.className = 'order-row';
      const details = document.createElement('div');
      const name = document.createElement('strong');
      name.textContent = order.name;
      details.append(name);
      const meta = document.createElement('small');
      meta.textContent = `${order.id} · ${order.created}${order.buyer ? ` · ${order.buyer}` : ''}`;
      details.append(meta);
      row.append(details);
      const status = document.createElement('b');
      status.textContent = order.status;
      row.append(status);
      list.append(row);
    });
  }

  function showCheckoutError(message) {
    const error = $('#checkoutError');
    error.textContent = message;
    error.hidden = false;
  }

  function showToast(message) {
    const toast = $('#toast');
    toast.textContent = message;
    toast.classList.add('show');
    window.setTimeout(() => toast.classList.remove('show'), 2800);
  }

  document.querySelectorAll('.filter').forEach((button) => button.addEventListener('click', () => {
    document.querySelectorAll('.filter').forEach((item) => {
      item.classList.toggle('active', item === button);
      item.setAttribute('aria-pressed', item === button ? 'true' : 'false');
    });
    state.filter = button.dataset.filter;
    renderCatalog();
  }));
  document.querySelectorAll('.toggle').forEach((button) => button.addEventListener('click', () => {
    const enabled = button.classList.toggle('on');
    button.setAttribute('aria-pressed', String(enabled));
  }));
  $('#checkoutForm').addEventListener('submit', submitCheckout);
  $('#closeCheckout').addEventListener('click', closeCheckout);
  $('#checkoutDialog').addEventListener('click', (event) => { if (event.target === $('#checkoutDialog')) closeCheckout(); });
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape' && !$('#checkoutDialog').hidden) closeCheckout(); });
  $('#scrollCatalog').addEventListener('click', () => $('.section-head').scrollIntoView({ behavior: 'smooth' }));
  $('#openOrders').addEventListener('click', () => $('#orderPanel').scrollIntoView({ behavior: 'smooth', block: 'start' }));
  $('#clearOrders').addEventListener('click', () => {
    if (!state.orders.length || !window.confirm('Очистить локальную историю заказов?')) return;
    state.orders = [];
    persistOrders();
    renderOrders();
    showToast('История заказов очищена');
  });

  renderOrders();
  loadCatalog();
})();
