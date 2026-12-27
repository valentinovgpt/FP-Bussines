"""Small read-only HTTP surface for the storefront.

The browser is intentionally not allowed to create or mark an order as paid.
Only FunPay's verified order events reach the delivery worker.
"""

from __future__ import annotations

import json
import logging
import math
import os
import threading
from collections.abc import Callable
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit


logger = logging.getLogger(__name__)
CatalogLoader = Callable[[], list[dict[str, Any]]]


class CatalogError(ValueError):
    """The configured catalog is missing or malformed."""


def load_catalog_from_environment() -> list[dict[str, Any]]:
    """Load a public catalog from PRODUCT_CATALOG_JSON.

    An unset variable intentionally returns an empty catalog. The service must
    never invent browser products that are not configured for the FunPay shop.
    """
    raw = os.getenv("PRODUCT_CATALOG_JSON", "").strip()
    if not raw:
        return []
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as error:
        raise CatalogError("PRODUCT_CATALOG_JSON содержит невалидный JSON") from error
    if not isinstance(value, list):
        raise CatalogError("PRODUCT_CATALOG_JSON должен быть JSON-массивом")

    catalog: list[dict[str, Any]] = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise CatalogError(f"Товар под индексом {index} должен быть объектом")
        product_id = item.get("id")
        name = item.get("name")
        price = item.get("price")
        if product_id is None or not str(product_id).strip() or not str(name or "").strip():
            raise CatalogError(f"Товар под индексом {index} должен иметь id и name")
        if (
            isinstance(price, bool)
            or not isinstance(price, (int, float))
            or not math.isfinite(float(price))
            or price < 0
        ):
            raise CatalogError(f"Товар под индексом {index} имеет неверную цену")
        # Return only storefront fields. Internal credentials or arbitrary
        # metadata in the environment must never be exposed to the browser.
        product: dict[str, Any] = {
            "id": product_id,
            "name": str(name).strip(),
            "price": price,
        }
        for field in ("type", "icon", "desc", "description", "currency"):
            if field in item and isinstance(item[field], (str, int, float, type(None))):
                product[field] = item[field]
        if "desc" not in product and "description" in product:
            product["desc"] = product["description"]
        catalog.append(product)
    return catalog


class _RequestHandler(BaseHTTPRequestHandler):
    server: "CommerceHTTPServer"
    protocol_version = "HTTP/1.1"
    _STATIC_ASSETS = {
        "/": ("index.html", "text/html; charset=utf-8"),
        "/index.html": ("index.html", "text/html; charset=utf-8"),
        "/app.js": ("app.js", "text/javascript; charset=utf-8"),
        "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    }

    def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
        path = urlsplit(self.path).path
        if path == "/health":
            self._json(HTTPStatus.OK, {"status": "ok"})
            return
        if path == "/api/products":
            try:
                products = self.server.catalog_loader()
            except CatalogError as error:
                logger.error("Catalog configuration error: %s", error)
                self._json(
                    HTTPStatus.SERVICE_UNAVAILABLE,
                    {"error": "catalog_unavailable", "message": "Каталог не настроен или повреждён"},
                )
                return
            self._json(HTTPStatus.OK, products)
            return
        if path in self._STATIC_ASSETS:
            filename, content_type = self._STATIC_ASSETS[path]
            asset_path = self.server.static_dir / filename
            try:
                body = asset_path.read_bytes()
            except OSError:
                self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def do_POST(self) -> None:  # noqa: N802 - stdlib handler API
        path = urlsplit(self.path).path
        if path == "/api/orders":
            self._discard_body()
            self._json(
                HTTPStatus.CONFLICT,
                {
                    "error": "browser_order_creation_disabled",
                    "message": "Оплата и создание заказов из браузера отключены.",
                    "next_step": "Оформите заказ на FunPay: только подтверждённое событие FunPay запускает выдачу.",
                },
            )
            return
        self._discard_body()
        self._json(HTTPStatus.NOT_FOUND, {"error": "not_found"})

    def do_OPTIONS(self) -> None:  # noqa: N802 - stdlib handler API
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Allow", "GET, POST, OPTIONS")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, format: str, *args: Any) -> None:
        logger.info("HTTP %s", format % args)

    def _discard_body(self) -> None:
        raw_length = self.headers.get("Content-Length", "0")
        try:
            length = min(max(int(raw_length), 0), 1024 * 1024)
        except ValueError:
            length = 0
        if length:
            self.rfile.read(length)

    def _json(self, status: HTTPStatus, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class CommerceHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        address: tuple[str, int],
        catalog_loader: CatalogLoader,
        static_dir: Path,
    ) -> None:
        self.catalog_loader = catalog_loader
        self.static_dir = static_dir
        super().__init__(address, _RequestHandler)


class CommerceAPI:
    """Lifecycle wrapper for the HTTP server used by ``app.__main__``."""

    def __init__(
        self,
        host: str,
        port: int,
        catalog_loader: CatalogLoader = load_catalog_from_environment,
        static_dir: Path | None = None,
    ) -> None:
        if not host.strip():
            raise ValueError("WEB_HOST не может быть пустым")
        if port < 0 or port > 65535:
            raise ValueError("WEB_PORT должен быть от 0 до 65535")
        # This directory is the repository's four tracked storefront assets.
        # The request handler uses an allow-list and never joins user input to
        # this path, so DATA_DIR and other files remain inaccessible.
        static_dir = static_dir or Path(__file__).resolve().parent.parent
        self.server = CommerceHTTPServer((host, port), catalog_loader, static_dir)
        self._thread: threading.Thread | None = None

    @property
    def address(self) -> tuple[str, int]:
        return self.server.server_address[:2]

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(
            target=self.server.serve_forever,
            name="commerce-http-api",
            daemon=True,
        )
        self._thread.start()
        logger.info("HTTP API listening on %s:%s", *self.address)

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None
