import pytest

from agent.server import UDPServer
from tests.conftest import values_by_name


@pytest.fixture
def server(aggregator):
    server = UDPServer(aggregator, "127.0.0.1", 0)
    yield server
    server.sock.close()


def test_packet_metrics_reach_the_aggregator(server, aggregator):
    server.handle_packet(b"hits:1|c\nhits:2|c\nqueue.size:5|g")

    assert values_by_name(aggregator.flush(force=True)) == {"hits": 3, "queue.size": 5}


def test_invalid_lines_do_not_stop_the_packet(server, aggregator):
    server.handle_packet(b"garbage\nhits:1|c")

    assert values_by_name(aggregator.flush(force=True)) == {"hits": 1}
