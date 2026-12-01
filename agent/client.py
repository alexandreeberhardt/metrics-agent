"""Client used by applications to send metrics to the agent.

Metrics are sent over UDP: fire and forget. If the agent is down,
the application must not slow down or crash.
"""

import random
import socket


class StatsClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 8125, default_tags=()):
        self.address = (host, port)
        self.default_tags = list(default_tags)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def increment(self, name: str, value: float = 1, tags=(), sample_rate: float = 1.0) -> None:
        self._send(name, value, "c", tags, sample_rate)

    def gauge(self, name: str, value: float, tags=()) -> None:
        self._send(name, value, "g", tags)

    def timing(self, name: str, milliseconds: float, tags=(), sample_rate: float = 1.0) -> None:
        self._send(name, milliseconds, "ms", tags, sample_rate)

    def _send(self, name, value, metric_type, tags, sample_rate=1.0) -> None:
        if sample_rate < 1 and random.random() > sample_rate:
            return
        line = f"{name}:{value}|{metric_type}"
        if sample_rate < 1:
            line += f"|@{sample_rate}"
        all_tags = self.default_tags + list(tags)
        if all_tags:
            line += "|#" + ",".join(all_tags)
        try:
            self.sock.sendto(line.encode(), self.address)
        except OSError:
            pass
