"""Small authenticated HTTP surface for the storefront and owner dashboard.

This module intentionally does not create or mark paid orders.  A future
payment/FunPay event adapter must be the only component allowed to advance an
order into fulfilment.  The browser can read the server-owned catalog and
real order states, while owner-only endpoints require a bearer token.
"""

from __future__ import annotations

import json
import logging
import secrets
import socket
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from .storage import SQLiteStore

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
}


def _json_bytes(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n").encode(
        "utf-8"
    )


class BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """Threaded server with bounded request lifetime and graceful worker threads."""

    daemon_threads = True
    request_queue_size = 32

    def get_request(self):
        request, client_address = super().get_request()
        request.settimeout(10)
        return request, client_address


class StorefrontRequestHandler(BaseHTTPRequestHandler):
    """HTTP handler with no payment or order-creation side effects."""

    store: SQLiteStore
    admin_api_token: str
    static_root: Path = PROJECT_ROOT
    health_state: dict[str, Any] = {}
    server_version = "FunPayCommerceOS/1.0"

    def log_message(self, format: str, *args: object) -> None:
        logger.info("%s - %s", self.address_string(), format % args)

    def _send_json(self, status: int | HTTPStatus, payload: dict[str, Any]) -> None:
        body = _json_bytes(payload)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _send_static(self, path: str) -> bool:
        """Serve only the explicit tracked assets listed in STATIC_ASSETS.

        The request path is never joined to the filesystem. This keeps the
        static surface closed and makes encoded or dot-segment traversal paths
        fall through to the normal JSON 404 response.
        """

        asset = STATIC_ASSETS.get(path)
        if asset is None:
            return False
        filename, content_type = asset
        file_path = self.static_root / filename
        try:
            body = file_path.read_bytes()
        except OSError:
            logger.exception("Static asset is unavailable: %s", filename)
            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"error": "asset_not_found", "message": "Статический файл не найден"},
            )
            return True
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)
        return True

    def _authorized(self) -> bool:
        if not self.admin_api_token:
            return False
        value = self.headers.get("Authorization", "")
        scheme, _, token = value.partition(" ")
        return scheme.casefold() == "bearer" and secrets.compare_digest(
            token.strip(), self.admin_api_token
        )

    def _require_admin(self) -> bool:
        if self._authorized():
            return True
        self._send_json(
            HTTPStatus.UNAUTHORIZED,
            {"error": "admin_auth_required", "message": "Требуется токен администратора"},
        )
        return False

    def do_GET(self) -> None:  # noqa: N802 - stdlib handler API
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        if self._send_static(path):
            return

        if path == "/health":
            health = {
                "status": "ok",
                "service": "funpay-commerce-os",
                "storage": "sqlite",
                "payments": "not_configured",
                "fulfilment": "funpay_worker",
                "worker_online": True,
                "worker_offline": False,
                "worker_reason": None,
            }
            health.update(self.health_state)
            self._send_json(HTTPStatus.OK, health)
            return

        if path == "/api/v1/catalog":
            self._send_json(
                HTTPStatus.OK,
                {"items": self.store.list_catalog(), "source": "sqlite"},
            )
            return

        if path == "/api/v1/orders":
            if self._require_admin():
                self._send_json(HTTPStatus.OK, {"orders": self.store.list_orders()})
            return

        prefix = "/api/v1/orders/"
        if path.startswith(prefix):
            if not self._require_admin():
                return
            order_id = unquote(path[len(prefix) :]).strip()
            order = self.store.get_order(order_id) if order_id else None
            if order is None:
                self._send_json(
                    HTTPStatus.NOT_FOUND,
                    {"error": "order_not_found", "message": "Заказ не найден"},
                )
                return
            # Never expose reservation tokens or inventory gift values via HTTP.
            safe_order = {
                key: value
                for key, value in order.items()
                if key not in {"reservation_token", "inventory_item_id"}
            }
            self._send_json(HTTPStatus.OK, safe_order)
            return

        self._send_json(
            HTTPStatus.NOT_FOUND,
            {"error": "not_found", "message": "Маршрут не найден"},
        )

    def do_POST(self) -> None:  # noqa: N802 - stdlib handler API
        parsed = urlparse(self.path)
        if parsed.path.rstrip("/") == "/api/v1/orders":
            # A browser request is never proof of payment.  Leave order creation
            # to a verified FunPay/payment event adapter.
            self._send_json(
                HTTPStatus.NOT_IMPLEMENTED,
                {
                    "error": "payment_not_configured",
                    "message": (
                        "Создание заказа отключено: требуется подтверждённое событие "
                        "оплаты от FunPay или платёжного провайдера"
                    ),
                },
            )
            return
        self._send_json(
            HTTPStatus.NOT_FOUND,
            {"error": "not_found", "message": "Маршрут не найден"},
        )


def make_server(
    host: str,
    port: int,
    store: SQLiteStore,
    admin_api_token: str,
    static_root: Path | None = None,
    health_state: dict[str, Any] | None = None,
) -> BoundedThreadingHTTPServer:
    """Create a testable API server without starting its blocking loop."""

    class Handler(StorefrontRequestHandler):
        pass

    Handler.store = store
    Handler.admin_api_token = admin_api_token
    Handler.static_root = Path(static_root) if static_root is not None else PROJECT_ROOT
    Handler.health_state = health_state if health_state is not None else {}
    return BoundedThreadingHTTPServer((host, port), Handler)


def run_api_server(
    host: str,
    port: int,
    store: SQLiteStore,
    admin_api_token: str,
    health_state: dict[str, Any] | None = None,
) -> None:
    """Run the API until the worker process is stopped."""

    if not admin_api_token:
        logger.warning("ADMIN_API_TOKEN is empty; owner endpoints will reject every request")
    server = make_server(host, port, store, admin_api_token, health_state=health_state)
    logger.info("HTTP API listening on %s:%s", host, port)
    try:
        server.serve_forever()
    finally:
        server.server_close()
