"""Parse metrics sent by applications.

Wire format, one metric per line (a UDP packet may hold several lines):

    <name>:<value>|<type>[|@<sample_rate>][|#<tag>,<tag>,...]

Examples:

    shop.checkout:1|c|#env:prod,status:ok
    shop.cart.open:42|g
    db.query.latency:12.5|ms|@0.5
"""

from dataclasses import dataclass

TYPES = {"c": "counter", "g": "gauge", "ms": "timer"}


class ParseError(ValueError):
    pass


@dataclass(frozen=True)
class Metric:
    name: str
    value: float
    type: str
    tags: tuple[str, ...] = ()
    sample_rate: float = 1.0


def parse_line(line: str) -> Metric:
    head, separator, rest = line.partition("|")
    name, colon, raw_value = head.partition(":")
    if not separator or not colon or not name:
        raise ParseError(f"malformed line: {line!r}")

    sections = rest.split("|")
    metric_type = TYPES.get(sections[0])
    if metric_type is None:
        raise ParseError(f"unknown metric type: {sections[0]!r}")

    value = _to_float(raw_value)
    sample_rate = 1.0
    tags: tuple[str, ...] = ()
    for section in sections[1:]:
        if section.startswith("@"):
            sample_rate = _to_float(section[1:])
            if not 0 < sample_rate <= 1:
                raise ParseError(f"sample rate out of range: {sample_rate}")
        elif section.startswith("#"):
            tags = tuple(tag for tag in section[1:].split(",") if tag)
        else:
            raise ParseError(f"unknown section: {section!r}")

    return Metric(name, value, metric_type, tags, sample_rate)


def parse_packet(data: bytes) -> tuple[list[Metric], int]:
    """Parse every line of a packet.

    Return the valid metrics and the number of invalid lines.
    """
    metrics = []
    invalid = 0
    for line in data.decode("utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            metrics.append(parse_line(line))
        except ParseError:
            invalid += 1
    return metrics, invalid


def _to_float(raw: str) -> float:
    try:
        return float(raw)
    except ValueError:
        raise ParseError(f"not a number: {raw!r}") from None
