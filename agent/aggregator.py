"""Aggregate metrics into fixed time windows before they are sent.

The UDP server thread calls add() for every metric it receives.
The flusher thread calls flush() at a fixed interval.
Both threads share the buckets, hence the lock.
"""

import threading
import time
from dataclasses import dataclass, field

from agent.parser import Metric

# (name, type, sorted tags): one key per time series
SeriesKey = tuple[str, str, tuple[str, ...]]


@dataclass
class TimerStats:
    count: int = 0
    total: float = 0.0
    min: float = float("inf")
    max: float = float("-inf")
    values: list[float] = field(default_factory=list)

    def add(self, value: float) -> None:
        self.count += 1
        self.total += value
        self.min = min(self.min, value)
        self.max = max(self.max, value)
        self.values.append(value)

    def percentile(self, p: float) -> float:
        ordered = sorted(self.values)
        return ordered[int(p * len(ordered))]


class Aggregator:
    def __init__(self, bucket_size: float = 10.0, clock=time.time):
        self.bucket_size = bucket_size
        self._clock = clock
        self._lock = threading.Lock()
        # bucket start timestamp -> series key -> aggregated value
        self._buckets: dict[int, dict[SeriesKey, object]] = {}

    def add(self, metric: Metric) -> None:
        key = (metric.name, metric.type, tuple(sorted(metric.tags)))
        with self._lock:
            bucket = self._buckets.setdefault(self._bucket_start(self._clock()), {})
            if metric.type == "counter":
                bucket[key] = bucket.get(key, 0.0) + metric.value
            elif metric.type == "gauge":
                bucket[key] = metric.value
            else:
                bucket.setdefault(key, TimerStats()).add(metric.value)

    def flush(self, force: bool = False) -> list[dict]:
        """Remove the finished buckets and return them as series.

        The current bucket is still receiving metrics, so it is kept,
        unless force is True (used at shutdown).
        """
        current = self._bucket_start(self._clock())
        with self._lock:
            ready = [start for start in self._buckets if force or start < current]
            buckets = {start: self._buckets.pop(start) for start in ready}

        series = []
        for start in sorted(buckets):
            for key, value in buckets[start].items():
                series.extend(to_series(start, key, value, self.bucket_size))
        return series

    def _bucket_start(self, timestamp: float) -> int:
        return int(timestamp // self.bucket_size * self.bucket_size)


def to_series(start: int, key: SeriesKey, value, interval: float) -> list[dict]:
    name, metric_type, tags = key

    def point(series_name: str, series_value: float, series_type: str = "gauge") -> dict:
        return {
            "metric": series_name,
            "type": series_type,
            "points": [[start, series_value]],
            "tags": list(tags),
            "interval": interval,
        }

    if metric_type == "counter":
        return [point(name, value, "count")]
    if metric_type == "gauge":
        return [point(name, value)]
    return [
        point(f"{name}.count", value.count, "count"),
        point(f"{name}.avg", value.total / value.count),
        point(f"{name}.min", value.min),
        point(f"{name}.max", value.max),
        point(f"{name}.p50", value.percentile(0.50)),
        point(f"{name}.p95", value.percentile(0.95)),
        point(f"{name}.p99", value.percentile(0.99)),
    ]
