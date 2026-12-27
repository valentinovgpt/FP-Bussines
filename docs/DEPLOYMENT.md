# Production deployment

The root `Dockerfile` runs the FunPay/Telegram worker as a non-root user. The
Compose service persists only `DATA_DIR` in the named `shop-data` volume and
keeps the rest of the container read-only. The API and operations storefront
are exposed on `WEB_PORT` (8080 by default); the HTML/CSS/JS assets are copied
into the same image so a production build does not depend on the source tree.

## First deploy

```bash
cp .env.example .env
# Fill .env on the server; never commit it.
docker compose build --pull
docker compose up -d
docker compose ps
docker compose logs --tail=100 shop
# Open http://localhost:8080/ (or the value of WEB_PORT).
```

The container is healthy only when the inventory file is readable and the
required runtime variables are present. The health check never prints token or
cookie values.

## Updating

```bash
git pull --ff-only
docker compose build --pull
docker compose up -d --force-recreate
docker compose ps
```

Keep the `.env` file and the Docker volume outside source control. Rotate the
FunPay cookie and Telegram token immediately if either is exposed. Use a
private server, a firewall, and an encrypted backup of the `shop-data` volume.

## Release checklist

- `python scripts/release_check.py`
- `python -m compileall -q app scripts`
- `docker compose config` with a populated local `.env`
- `docker compose build --pull`
- Confirm `docker compose ps` reports `healthy` after startup
- Open `http://<host>:${WEB_PORT:-8080}/` and verify the operations storefront
- Exercise a test order with non-production inventory before enabling real lots
