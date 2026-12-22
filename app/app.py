"""Lightweight HTTP microservice exposing health, readiness, and metrics endpoints."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import threading
import time

START_TIME = time.time()
_LOCK = threading.Lock()
REQUEST_COUNT = 0


def build_health_payload() -> dict:
    """Return service health metadata."""
    return {
        "status": "ok",
        "service": os.getenv("SERVICE_NAME", "orders-api"),
        "version": os.getenv("APP_VERSION", "1.0.0"),
        "uptime_seconds": round(time.time() - START_TIME, 2),
    }


def build_metrics_payload() -> str:
    """Return Prometheus exposition format metrics."""
    uptime = round(time.time() - START_TIME, 2)
    with _LOCK:
        count = REQUEST_COUNT
    return (
        "# HELP app_requests_total Total HTTP requests served\n"
        "# TYPE app_requests_total counter\n"
        f"app_requests_total {count}\n"
        "# HELP app_uptime_seconds Service uptime in seconds\n"
        "# TYPE app_uptime_seconds gauge\n"
        f"app_uptime_seconds {uptime}\n"
    )


class ServiceHandler(BaseHTTPRequestHandler):
    """HTTP request handler for microservice health, readiness, and metrics."""

    def _send(self, status_code: int, body: str, content_type: str = "application/json") -> None:
        encoded = body.encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self) -> None:
        global REQUEST_COUNT
        with _LOCK:
            REQUEST_COUNT += 1

        if self.path in ("/", "/healthz", "/readyz"):
            self._send(200, json.dumps(build_health_payload()))
        elif self.path == "/metrics":
            self._send(200, build_metrics_payload(), "text/plain; version=0.0.4")
        else:
            self._send(404, json.dumps({"error": "not_found"}))

    def log_message(self, format: str, *args) -> None:
        return


def create_server(host: str = "0.0.0.0", port: int = 8080) -> ThreadingHTTPServer:
    """Create the HTTP server instance."""
    return ThreadingHTTPServer((host, port), ServiceHandler)


def main() -> None:
    port = int(os.getenv("PORT", "8080"))
    server = create_server("0.0.0.0", port)
    print(f"Listening on 0.0.0.0:{port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
