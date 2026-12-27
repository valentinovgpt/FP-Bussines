# Бесплатное размещение

## Что выбрать

Для постоянно работающего Telegram/FunPay-процесса нужен сервер, а не Render Background Worker: у Render фоновые workers не входят в бесплатный compute-план. Практичный бесплатный вариант для этого проекта — VM в Oracle Cloud Always Free (при наличии свободной квоты в выбранном регионе). Бесплатность не гарантируется провайдером навсегда: доступность VM, лимиты и правила нужно проверить в аккаунте.

Проект рассчитан на Docker Compose и хранит инвентарь/ledger в постоянном Docker volume. Не запускайте две копии одного бота одновременно: Telegram polling и FunPay polling будут конфликтовать.

## Развёртывание на бесплатной VM

1. Создайте Ubuntu VM в Oracle Cloud Always Free. Разрешите входящий SSH только со своего IP. Открывайте порт приложения наружу только если нужен веб-каталог.
2. Установите Docker Engine и Compose plugin из официальной документации Docker.
3. Клонируйте репозиторий и перейдите на ветку релиза:

   ```bash
   git clone https://github.com/valentinovgpt/FP-Bussines.git
   cd FP-Bussines
   git checkout release/funpay-autonomous
   ```

4. Создайте локальный файл окружения. Не коммитьте его:

   ```bash
   cp .env.example .env
   chmod 600 .env
   nano .env
   ```

   Обязательно заполните `TELEGRAM_BOT_TOKEN`, `FUNPAY_GOLDEN_KEY` и `TELEGRAM_ADMIN_IDS`. Значение `TELEGRAM_ADMIN_IDS` — числовые Telegram ID через запятую. В Compose `WEB_HOST=0.0.0.0` нужен, чтобы опубликованный порт достигал процесса внутри контейнера; не открывайте этот порт в cloud firewall, если веб-каталог не нужен. Если открываете каталог, разрешите только нужный порт и по возможности поставьте reverse proxy.

5. Проверьте конфигурацию и запустите ровно один экземпляр:

   ```bash
   docker compose config
   docker compose up -d --build
   docker compose ps
   docker compose logs --tail=100 shop
   ```

6. Проверяйте состояние:

   ```bash
   docker inspect --format '{{.State.Health.Status}}' "$(docker compose ps -q shop)"
   curl -fsS http://127.0.0.1:8080/health
   ```

   Имя контейнера может отличаться. Используйте `docker compose ps -q shop` в команде `docker inspect`, если Compose выбрал другой project name.

## Обновление и резервная копия

Перед обновлением остановите только текущий Compose-проект, затем сохраните volume:

```bash
git pull --ff-only
docker compose up -d --build
docker run --rm -v funpay-commerce-os_shop-data:/data -v "$PWD:/backup" alpine \
  tar czf /backup/shop-data-$(date +%F).tgz -C /data .
```

Если имя volume другое, узнайте его командой `docker volume ls`. Не удаляйте volume при обычном обновлении.

## Важные ограничения

- Браузерный `POST /api/orders` намеренно отклоняется. Реальная выдача должна запускаться только после подтверждённого заказа FunPay через Cardinal/интеграцию.
- Каталог из `PRODUCT_CATALOG_JSON` и инвентарь — это данные магазина, а не секреты. Секреты держите только в `.env` или secret manager.
- После смены Telegram-токена или FunPay Golden Key обновите `.env` и выполните `docker compose up -d`; не публикуйте эти значения в GitHub, логах или скриншотах.
- Не используйте бесплатный хостинг, который усыпляет процесс или не поддерживает фоновые workers, если нужна круглосуточная автовыдача.

## Локальная проверка перед запуском

```bash
cp .env.example .env
python scripts/release_check.py
python -m unittest discover -s tests -v
node --test tests/storefront-smoke.mjs
docker compose -f docker-compose.yml config
```

Последнюю проверку Docker image нужно выполнить на машине, где установлен Docker.
