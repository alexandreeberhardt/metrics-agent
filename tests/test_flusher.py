import pytest

from agent.config import Config
from agent.flusher import Flusher
from agent.parser import parse_line
from tests.conftest import values_by_name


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


def test_failed_flush_drops_the_series(aggregator, config):
    aggregator.add(parse_line("hits:1|c"))
    flusher = Flusher(aggregator, config, send=RecordingBackend(fail=True))

    flusher.flush_once(force=True)

    remaining = [s["metric"] for s in aggregator.flush(force=True)]
    assert "hits" not in remaining


def test_flush_reports_its_own_health(aggregator, config):
    aggregator.add(parse_line("hits:1|c"))
    aggregator.add(parse_line("queue.size:3|g"))
    flusher = Flusher(aggregator, config, send=RecordingBackend())

    flusher.flush_once(force=True)

    values = values_by_name(aggregator.flush(force=True))
    assert values["agent.series.sent"] == 2
    assert values["agent.flush.duration.count"] == 1


def test_failed_flush_is_counted(aggregator, config):
    aggregator.add(parse_line("hits:1|c"))
    flusher = Flusher(aggregator, config, send=RecordingBackend(fail=True))

    flusher.flush_once(force=True)

    series = aggregator.flush(force=True)
    errors = [s for s in series if s["metric"] == "agent.flush.errors"]
    assert errors[0]["tags"] == ["error:ConnectionError"]
    assert values_by_name(series)["agent.series.dropped"] == 1
