import pytest

from agent.aggregator import Aggregator


class FakeClock:
    def __init__(self, now: float = 1000.0):
        self.now = now

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def aggregator(clock):
    return Aggregator(bucket_size=10, clock=clock)


def values_by_name(series: list[dict]) -> dict[str, float]:
    return {s["metric"]: s["points"][0][1] for s in series}
