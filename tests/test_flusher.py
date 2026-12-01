import pytest

from agent.config import Config
from agent.flusher import Flusher
from agent.parser import parse_line


class RecordingBackend:
    def __init__(self, fail: bool = False):
        self.payloads = []
        self.fail = fail

    def __call__(self, payload: dict) -> None:
        if self.fail:
            raise ConnectionError("backend unreachable")
        self.payloads.append(payload)


@pytest.fixture
def config():
    return Config(hostname="web-1")


def test_flush_sends_series_with_host(aggregator, config):
    backend = RecordingBackend()
    aggregator.add(parse_line("hits:1|c"))

    Flusher(aggregator, config, send=backend).flush_once(force=True)

    [payload] = backend.payloads
    assert payload["series"][0]["metric"] == "hits"
    assert payload["series"][0]["host"] == "web-1"


def test_nothing_is_sent_when_there_is_no_data(aggregator, config):
    backend = RecordingBackend()

    Flusher(aggregator, config, send=backend).flush_once(force=True)

    assert backend.payloads == []


class FlakyBackend:
    """Fails the first `failures` calls, then accepts everything."""

    def __init__(self, failures: int):
        self.failures = failures
        self.calls = 0
        self.payloads = []

    def __call__(self, payload: dict) -> None:
        self.calls += 1
        if self.calls <= self.failures:
            raise ConnectionError("backend unreachable")
        self.payloads.append(payload)


def test_flush_is_retried_after_a_failure(aggregator, config):
    backend = FlakyBackend(failures=1)
    aggregator.add(parse_line("hits:1|c"))

    Flusher(aggregator, config, send=backend).flush_once(force=True)

    assert backend.calls == 2
    assert backend.payloads[0]["series"][0]["metric"] == "hits"


def test_unsent_series_are_sent_at_the_next_flush(aggregator, config):
    backend = FlakyBackend(failures=3)
    flusher = Flusher(aggregator, config, send=backend)
    aggregator.add(parse_line("hits:1|c"))
    flusher.flush_once(force=True)

    aggregator.add(parse_line("errors:1|c"))
    flusher.flush_once(force=True)

    sent = [s["metric"] for s in backend.payloads[0]["series"]]
    assert sent == ["hits", "errors"]
