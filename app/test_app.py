"""Unit and live HTTP endpoint tests for the orders-api microservice."""

import json
import threading
import unittest
import urllib.error
import urllib.request

from app import build_health_payload, build_metrics_payload, create_server


class TestServiceApp(unittest.TestCase):
    def test_health_payload_status(self) -> None:
        payload = build_health_payload()
        self.assertEqual(payload["status"], "ok")
        self.assertIn("uptime_seconds", payload)

    def test_metrics_payload_format(self) -> None:
        metrics = build_metrics_payload()
        self.assertIn("app_requests_total", metrics)
        self.assertIn("app_uptime_seconds", metrics)


class TestServiceHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def _get(self, path: str) -> tuple[int, str]:
        url = f"http://127.0.0.1:{self.port}{path}"
        with urllib.request.urlopen(url, timeout=3) as resp:
            return resp.status, resp.read().decode("utf-8")

    def test_health_and_readiness_endpoints(self) -> None:
        for path in ("/", "/healthz", "/readyz"):
            status, body = self._get(path)
            self.assertEqual(status, 200)
            data = json.loads(body)
            self.assertEqual(data["status"], "ok")

    def test_metrics_endpoint(self) -> None:
        status, body = self._get("/metrics")
        self.assertEqual(status, 200)
        self.assertIn("app_requests_total", body)

    def test_unknown_route_returns_404(self) -> None:
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._get("/nonexistent")
        self.assertEqual(ctx.exception.code, 404)
        ctx.exception.close()


if __name__ == "__main__":
    unittest.main()
