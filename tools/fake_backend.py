"""Fake metrics backend that prints the series it receives.

Run: python tools/fake_backend.py
Set FAIL_RATE=0.5 to make half of the requests fail with HTTP 503.
"""

import json
import os
import random
from http.server import BaseHTTPRequestHandler, HTTPServer

FAIL_RATE = float(os.environ.get("FAIL_RATE", 0))


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if random.random() < FAIL_RATE:
            print("--- answering 503")
            self.send_response(503)
            self.end_headers()
            return

        print(f"--- received {len(body)} bytes")
        for series in json.loads(body)["series"]:
            timestamp, value = series["points"][0]
            tags = ",".join(series["tags"])
            print(f"{timestamp}  {series['metric']:<32} {value:>10.2f}  {tags}")
        self.send_response(202)
        self.end_headers()

    def log_message(self, *args) -> None:
        pass


if __name__ == "__main__":
    print("fake backend listening on http://127.0.0.1:8080")
    HTTPServer(("127.0.0.1", 8080), Handler).serve_forever()
