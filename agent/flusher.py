"""Send the aggregated series to the backend at a fixed interval."""

import json
import logging
import threading
import time
import urllib.error
import urllib.request

from agent.aggregator import Aggregator
from agent.config import Config

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_DELAY = 2.0  # seconds


class BackendError(Exception):
    def __init__(self, status: int):
        super().__init__(f"backend answered HTTP {status}")
        self.status = status


class Flusher:
    def __init__(self, aggregator: Aggregator, config: Config, send=None):
        self.aggregator = aggregator
        self.config = config
        self._send = send or self._post
        self._stop = threading.Event()
        # Series that could not be sent yet. They are retried at the next flush.
        self._pending: list[dict] = []

    def run(self) -> None:
        while not self._stop.wait(self.config.flush_interval):
            self.flush_once()
        self.flush_once(force=True)

    def stop(self) -> None:
        self._stop.set()

    def flush_once(self, force: bool = False) -> None:
        series = self.aggregator.flush(force)
        for s in series:
            s["host"] = self.config.hostname
        self._pending.extend(series)
        if not self._pending:
            return

        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                self._send({"series": self._pending})
            except Exception as exc:
                log.warning("flush attempt %d/%d failed: %s", attempt, MAX_ATTEMPTS, exc)
                time.sleep(RETRY_DELAY)
                continue
            log.info("flushed %d series", len(self._pending))
            self._pending = []
            return

        log.error("flush failed, keeping %d series for the next flush", len(self._pending))

    def _post(self, payload: dict) -> None:
        request = urllib.request.Request(
            self.config.backend_url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "X-Api-Key": self.config.api_key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=5):
                pass
        except urllib.error.HTTPError as exc:
            raise BackendError(exc.code) from None
