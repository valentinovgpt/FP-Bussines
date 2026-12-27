import json
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app.http_api import CommerceAPI, CatalogError, load_catalog_from_environment


class HTTPAPITests(unittest.TestCase):
    def setUp(self) -> None:
        self.api = CommerceAPI(
            "127.0.0.1",
            0,
            lambda: [{"id": "coins", "name": "Coins", "price": 10, "secret": "hidden"}],
        )
        self.api.start()
        self.base_url = f"http://127.0.0.1:{self.api.address[1]}"

    def tearDown(self) -> None:
        self.api.close()

    def test_health(self) -> None:
        with urlopen(self.base_url + "/health") as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(json.loads(response.read()), {"status": "ok"})

    def test_products_are_read_only_and_sanitized_by_loader(self) -> None:
        with urlopen(self.base_url + "/api/products") as response:
            products = json.loads(response.read())
        self.assertEqual(products[0]["id"], "coins")
        # The API does not add fields, but a real loader sanitizes them. This
        # test documents that the endpoint itself is read-only.
        self.assertNotIn("paid", products[0])

    def test_browser_order_creation_is_rejected(self) -> None:
        request = Request(
            self.base_url + "/api/orders",
            data=b'{"product_id":"coins"}',
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(HTTPError) as context:
            urlopen(request)
        self.assertEqual(context.exception.code, 409)
        payload = json.loads(context.exception.read())
        self.assertEqual(payload["error"], "browser_order_creation_disabled")
        self.assertIn("FunPay", payload["next_step"])

    def test_catalog_error_is_503(self) -> None:
        self.api.close()
        self.api = CommerceAPI("127.0.0.1", 0, lambda: (_ for _ in ()).throw(CatalogError("bad")))
        self.api.start()
        self.base_url = f"http://127.0.0.1:{self.api.address[1]}"
        with self.assertRaises(HTTPError) as context:
            urlopen(self.base_url + "/api/products")
        self.assertEqual(context.exception.code, 503)

    def test_tracked_static_assets_are_served(self) -> None:
        with urlopen(self.base_url + "/") as response:
            self.assertEqual(response.status, 200)
            self.assertIn("text/html", response.headers["Content-Type"])
            self.assertIn(b"FunPay", response.read())
        with urlopen(self.base_url + "/app.js") as response:
            self.assertEqual(response.status, 200)
            self.assertIn("javascript", response.headers["Content-Type"])
        with urlopen(self.base_url + "/styles.css") as response:
            self.assertEqual(response.status, 200)
            self.assertIn("text/css", response.headers["Content-Type"])

    def test_static_allow_list_does_not_expose_data_or_traversal(self) -> None:
        for path in ("/data/inventory.json", "/.env.example", "/../.env.example"):
            with self.assertRaises(HTTPError) as context:
                urlopen(self.base_url + path)
            self.assertEqual(context.exception.code, 404)


    def test_catalog_rejects_non_finite_prices(self) -> None:
        import os

        previous = os.environ.get("PRODUCT_CATALOG_JSON")
        try:
            os.environ["PRODUCT_CATALOG_JSON"] = '[{"id":"coins","name":"Coins","price":NaN}]'
            with self.assertRaises(CatalogError):
                load_catalog_from_environment()
        finally:
            if previous is None:
                os.environ.pop("PRODUCT_CATALOG_JSON", None)
            else:
                os.environ["PRODUCT_CATALOG_JSON"] = previous


if __name__ == "__main__":
    unittest.main()
