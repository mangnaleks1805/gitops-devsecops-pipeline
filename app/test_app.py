"""Unit tests for the microservice health and metrics helpers."""

import unittest
from app import build_health_payload, build_metrics_payload


class TestServiceApp(unittest.TestCase):
    def test_health_payload_status(self) -> None:
        payload = build_health_payload()
        self.assertEqual(payload["status"], "ok")
        self.assertIn("uptime_seconds", payload)

    def test_metrics_payload_format(self) -> None:
        metrics = build_metrics_payload()
        self.assertIn("app_requests_total", metrics)
        self.assertIn("app_uptime_seconds", metrics)


if __name__ == "__main__":
    unittest.main()
