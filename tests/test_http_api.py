import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

from app.http_api import make_server
from app.inventory import Inventory


def _request(server, path, method="GET", token=None):
    url = f"http://127.0.0.1:{server.server_port}{path}"
    request = urllib.request.Request(url, method=method)
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def _raw_request(server, path, method="GET"):
    url = f"http://127.0.0.1:{server.server_port}{path}"
    request = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(request, timeout=3) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()


def _server(tmp_path: Path):
    inventory = Inventory(tmp_path / "store.db")
    server = make_server("127.0.0.1", 0, inventory.store, "test-admin-token")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def test_catalog_is_server_owned_and_health_is_explicit(tmp_path):
    server, thread = _server(tmp_path)
    try:
        status, health = _request(server, "/health")
        assert status == 200
        assert health["storage"] == "sqlite"
        assert health["payments"] == "not_configured"

        status, catalog = _request(server, "/api/v1/catalog")
        assert status == 200
        assert catalog["source"] == "sqlite"
        assert catalog["items"]
        assert all("price_minor" in item for item in catalog["items"])
    finally:
        server.shutdown()
        thread.join(timeout=3)
        server.server_close()


def test_orders_require_admin_auth_and_browser_cannot_create_paid_orders(tmp_path):
    server, thread = _server(tmp_path)
    try:
        status, payload = _request(server, "/api/v1/orders")
        assert status == 401
        assert payload["error"] == "admin_auth_required"

        status, payload = _request(server, "/api/v1/orders", token="test-admin-token")
        assert status == 200
        assert payload == {"orders": []}

        status, payload = _request(server, "/api/v1/orders", method="POST")
        assert status == 501
        assert payload["error"] == "payment_not_configured"
    finally:
        server.shutdown()
        thread.join(timeout=3)
        server.server_close()


def test_static_routes_are_served_with_explicit_content_types(tmp_path):
    server, thread = _server(tmp_path)
    try:
        expected = {
            "/": ("text/html", b"FunPay Commerce OS"),
            "/index.html": ("text/html", b"FunPay Commerce OS"),
            "/app.js": ("text/javascript", b"API_BASE"),
            "/styles.css": ("text/css", b"--bg:"),
        }
        for path, (content_type, marker) in expected.items():
            status, headers, body = _raw_request(server, path)
            assert status == 200
            assert headers.get_content_type() == content_type
            assert marker in body
    finally:
        server.shutdown()
        thread.join(timeout=3)
        server.server_close()


def test_unknown_and_traversal_paths_are_not_static_files(tmp_path):
    server, thread = _server(tmp_path)
    try:
        for path in ("/does-not-exist", "/../../app.py", "/%2e%2e/app.py"):
            status, headers, body = _raw_request(server, path)
            assert status == 404
            assert headers.get_content_type() == "application/json"
            assert json.loads(body.decode("utf-8"))["error"] == "not_found"
    finally:
        server.shutdown()
        thread.join(timeout=3)
        server.server_close()
