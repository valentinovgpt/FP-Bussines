const API_BASE = String(window.FCO_API_BASE || '').replace(/\/+$/, '');
const API_PATH = `${API_BASE}/api/v1`;
const ORDER_STATUSES = new Set(['received', 'reserved', 'delivering', 'delivered', 'out_of_stock', 'failed']);
const state = {
  catalog: [],
  orders: [],
  backendAvailable: false,
  adminAuthorized: false,
  activeFilter: 'all',
};

const $ = (selector) => document.querySelector(selector);

function text(value, fallback = '') {
  return typeof value === 'string' ? value : fallback;
}

function validCatalogItem(item) {
  return item && typeof item.id === 'string' && typeof item.name === 'string'
    && typeof item.description === 'string' && Number.isInteger(item.price_minor)
    && item.price_minor >= 0 && typeof item.currency === 'string'
    && typeof item.category === 'string';
}

function validOrder(item) {
  return item && typeof item.id === 'string' && typeof item.description === 'string'
    && typeof item.status === 'string' && ORDER_STATUSES.has(item.status)
    && typeof item.created_at === 'string' && typeof item.updated_at === 'string';
}

async function request(path, options = {}) {
  const response = await fetch(`${API_PATH}${path}`, {
    ...options,
    headers: { Accept: 'application/json', ...(options.headers || {}) },
  });
  let payload = null;
  try {
    payload = await response.json();
  } catch (_) {
    payload = null;
  }
  if (!response.ok) {
    const message = payload && typeof payload.message === 'string' ? payload.message : `HTTP ${response.status}`;
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }
  return payload;
}

function setBackendState(available, detail = '') {
  state.backendAvailable = available;
  const status = $('#systemStatus');
  const dot = $('#statusDot');
  const badge = $('#liveBadge');
  const notice = $('#backendNotice');
  const headline = $('#automationStatus');
  const description = $('#automationDetail');
  const chip = $('#backendChip');
  if (status) status.textContent = available ? 'Backend онлайн' : 'Backend недоступен';
  if (dot) dot.classList.toggle('offline', !available);
  if (badge) {
    badge.textContent = available ? 'ONLINE' : 'OFFLINE';
    badge.classList.toggle('offline-badge', !available);
  }
  if (headline) headline.textContent = available ? 'Онлайн' : 'Офлайн';
  if (description) description.textContent = detail || (available ? 'API отвечает' : 'Ожидается подключение API');
  if (chip) { chip.classList.toggle('offline', !available); chip.classList.toggle('online', available); }
  if (notice) {
    notice.hidden = available;
    notice.textContent = detail || 'Подключение к backend не установлено. Каталог и статусы заказов не загружены.';
  }
  const progress = $('#backendProgress');
  if (progress) progress.style.width = available ? '100%' : '0%';
}

function formatPrice(item) {
  const amount = item.price_minor / 100;
  return `${amount.toLocaleString('ru-RU', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${text(item.currency, 'RUB')}`;
}

function clearElement(element) {
  while (element && element.firstChild) element.removeChild(element.firstChild);
}

function renderCatalog() {
  const catalog = $('#catalog');
  if (!catalog) return;
  clearElement(catalog);
  const items = state.catalog.filter((item) => state.activeFilter === 'all' || item.category === state.activeFilter);
  if (!state.backendAvailable || items.length === 0) {
    const empty = document.createElement('p');
    empty.className = 'empty';
    empty.textContent = state.backendAvailable ? 'В этой категории пока нет товаров.' : 'Каталог появится после подключения backend.';
    catalog.appendChild(empty);
    return;
  }
  for (const item of items) {
    const article = document.createElement('article');
    article.className = 'product';
    const art = document.createElement('div');
    art.className = 'product-art';
    art.setAttribute('aria-hidden', 'true');
    art.textContent = item.category === 'currency' ? '◈' : item.category === 'items' ? '✦' : '◉';
    const title = document.createElement('h3');
    title.textContent = item.name;
    const description = document.createElement('p');
    description.textContent = item.description;
    const footer = document.createElement('div');
    footer.className = 'product-foot';
    const price = document.createElement('span');
    price.className = 'price';
    price.textContent = formatPrice(item);
    const buy = document.createElement('button');
    buy.className = 'buy';
    buy.type = 'button';
    buy.disabled = true;
    buy.title = 'Оплата и заказ проходят через FunPay; выдача выполняется Telegram-ботом после подтверждения.';
    buy.setAttribute('aria-disabled', 'true');
    buy.setAttribute('aria-label', 'Заказ через FunPay, в браузере недоступен');
    buy.textContent = 'Заказ через FunPay';
    footer.append(price, buy);
    article.append(art, title, description, footer);
    article.setAttribute('role', 'listitem');
    catalog.appendChild(article);
  }
}

function statusLabel(status) {
  const labels = {
    received: 'Получен', reserved: 'Зарезервирован', delivering: 'Выдаётся',
    delivered: 'Выдан', out_of_stock: 'Нет товара', failed: 'Ошибка',
  };
  return labels[status] || 'Неизвестно';
}

function renderOrders() {
  const count = $('#orderCount');
  const list = $('#orderList');
  const todayRevenue = $('#todayRevenue');
  const todayOrders = $('#todayOrders');
  if (count) count.textContent = state.adminAuthorized ? String(state.orders.length) : '—';
  if (todayRevenue) todayRevenue.textContent = state.adminAuthorized ? '—' : '—';
  if (todayOrders) todayOrders.textContent = state.adminAuthorized ? String(state.orders.length) : '—';
  if (!list) return;
  clearElement(list);
  if (!state.adminAuthorized) {
    const empty = document.createElement('p');
    empty.className = 'empty';
    empty.textContent = 'Статусы заказов доступны через защищённый API владельца.';
    list.appendChild(empty);
    return;
  }
  if (state.orders.length === 0) {
    const empty = document.createElement('p');
    empty.className = 'empty';
    empty.textContent = 'Заказов пока нет.';
    list.appendChild(empty);
    return;
  }
  for (const order of state.orders) {
    const row = document.createElement('div');
    row.className = 'order-row';
    const details = document.createElement('div');
    const name = document.createElement('strong');
    name.textContent = order.description || order.id;
    const time = document.createElement('small');
    time.textContent = `${order.id} · ${new Date(order.created_at).toLocaleString('ru-RU')}`;
    details.append(name, time);
    const status = document.createElement('b');
    status.textContent = statusLabel(order.status);
    row.append(details, status);
    list.appendChild(row);
  }
}

async function loadCatalog() {
  try {
    const payload = await request('/catalog');
    if (!payload || !Array.isArray(payload.items)) throw new Error('Некорректный ответ каталога');
    state.catalog = payload.items.filter(validCatalogItem);
    setBackendState(true, 'Каталог загружен с SQLite через API');
    renderCatalog();
  } catch (error) {
    state.catalog = [];
    setBackendState(false, `Backend недоступен: ${error.message}`);
    renderCatalog();
  }
}

async function loadOrders() {
  try {
    const payload = await request('/orders');
    if (!payload || !Array.isArray(payload.orders)) throw new Error('Некорректный ответ заказов');
    state.orders = payload.orders.filter(validOrder);
    state.adminAuthorized = true;
  } catch (error) {
    state.orders = [];
    state.adminAuthorized = false;
    const note = $('#ordersNote');
    if (note) note.textContent = error.status === 401 ? 'Нужна авторизация владельца' : 'API недоступен';
  }
  renderOrders();
}

document.querySelectorAll('.filter').forEach((button) => {
  button.addEventListener('click', () => {
    document.querySelectorAll('.filter').forEach((item) => {
      const active = item === button;
      item.classList.toggle('active', active);
      item.setAttribute('aria-pressed', String(active));
    });
    state.activeFilter = button.dataset.filter || 'all';
    renderCatalog();
  });
});

$('#scrollCatalog')?.addEventListener('click', () => $('.section-head')?.scrollIntoView({ behavior: 'smooth' }));
$('#openOrders')?.addEventListener('click', () => $('.orders')?.scrollIntoView({ behavior: 'smooth', block: 'center' }));

renderCatalog();
renderOrders();
loadCatalog();
loadOrders();
