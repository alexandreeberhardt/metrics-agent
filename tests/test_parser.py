import pytest

from agent.parser import Metric, ParseError, parse_line, parse_packet


def test_parse_full_line():
    metric = parse_line("db.query.latency:12.5|ms|@0.5|#env:prod,db:orders")

    assert metric == Metric(
        name="db.query.latency",
        value=12.5,
        type="timer",
        tags=("env:prod", "db:orders"),
        sample_rate=0.5,
    )


def test_parse_minimal_line():
    assert parse_line("shop.cart.open:42|g") == Metric("shop.cart.open", 42.0, "gauge")


@pytest.mark.parametrize(
    "line",
    [
        "no_value|c",
        "x:1",
        ":1|c",
        "x:abc|c",
        "x:1|z",
        "x:1|c|@0",
        "x:1|c|@1.5",
        "x:1|c|oops",
    ],
)
def test_invalid_lines_are_rejected(line):
    with pytest.raises(ParseError):
        parse_line(line)


def test_packet_keeps_valid_lines_and_counts_invalid_ones():
    packet = b"a:1|c\nbroken\n\nb:2|g\n"

    metrics, invalid = parse_packet(packet)

    assert [m.name for m in metrics] == ["a", "b"]
    assert invalid == 1
