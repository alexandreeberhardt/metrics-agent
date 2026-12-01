import threading

from agent.aggregator import Aggregator
from agent.parser import parse_line
from tests.conftest import values_by_name


def add_lines(aggregator, *lines):
    for line in lines:
        aggregator.add(parse_line(line))


def test_counters_are_summed(aggregator):
    add_lines(aggregator, "hits:1|c", "hits:2|c", "hits:3|c")

    series = aggregator.flush(force=True)

    assert values_by_name(series) == {"hits": 6}
    assert series[0]["type"] == "count"


def test_gauge_keeps_last_value(aggregator):
    add_lines(aggregator, "queue.size:10|g", "queue.size:7|g")

    assert values_by_name(aggregator.flush(force=True)) == {"queue.size": 7}


def test_timer_stats(aggregator):
    add_lines(aggregator, "latency:10|ms", "latency:20|ms", "latency:60|ms")

    assert values_by_name(aggregator.flush(force=True)) == {
        "latency.count": 3,
        "latency.avg": 30,
        "latency.min": 10,
        "latency.max": 60,
    }


def test_tag_order_does_not_matter(aggregator):
    add_lines(aggregator, "hits:1|c|#env:prod,service:shop", "hits:1|c|#service:shop,env:prod")

    series = aggregator.flush(force=True)

    assert len(series) == 1
    assert series[0]["tags"] == ["env:prod", "service:shop"]


def test_different_tags_make_different_series(aggregator):
    add_lines(aggregator, "hits:1|c|#status:ok", "hits:1|c|#status:error")

    assert len(aggregator.flush(force=True)) == 2


def test_current_bucket_is_kept_until_it_is_finished(aggregator, clock):
    clock.now = 1003
    add_lines(aggregator, "hits:1|c")

    assert aggregator.flush() == []

    clock.now = 1012
    series = aggregator.flush()
    assert values_by_name(series) == {"hits": 1}
    assert series[0]["points"][0][0] == 1000


def test_each_bucket_gives_its_own_point(aggregator, clock):
    clock.now = 1001
    add_lines(aggregator, "hits:1|c")
    clock.now = 1011
    add_lines(aggregator, "hits:5|c")

    series = aggregator.flush(force=True)

    assert [s["points"][0] for s in series] == [[1000, 1], [1010, 5]]


def test_concurrent_adds_are_not_lost():
    aggregator = Aggregator(clock=lambda: 1000.0)

    def send_hits():
        for _ in range(1000):
            aggregator.add(parse_line("hits:1|c"))

    threads = [threading.Thread(target=send_hits) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert values_by_name(aggregator.flush(force=True)) == {"hits": 2000}
