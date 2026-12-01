"""Send the aggregated series to the backend at a fixed interval."""

import json
import logging
import threading
import time
import urllib.error
import urllib.request

from agent.aggregator import Aggregator
from agent.config import Config
from agent.parser import Metric

log = logging.getLogger(__name__)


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

    def run(self) -> None:
        while not self._stop.wait(self.config.flush_interval):
            self.flush_once()
        self.flush_once(force=True)

    def stop(self) -> None:
        self._stop.set()

    def flush_once(self, force: bool = False) -> None:
        series = self.aggregator.flush(force)
        if not series:
            return
        for s in series:
            s["host"] = self.config.hostname

        started = time.monotonic()
        try:
            self._send({"series": series})
        except Exception as exc:
            error_tag = f"error:{type(exc).__name__}"
            self.aggregator.add(Metric("agent.flush.errors", 1, "counter", (error_tag,)))
            self.aggregator.add(Metric("agent.series.dropped", len(series), "counter"))
            log.error("flush failed, %d series dropped: %s", len(series), exc)
            return
        finally:
            elapsed_ms = (time.monotonic() - started) * 1000
            self.aggregator.add(Metric("agent.flush.duration", elapsed_ms, "timer"))
        self.aggregator.add(Metric("agent.series.sent", len(series), "counter"))
        log.info("flushed %d series", len(series))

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
