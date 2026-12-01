# metrics-agent

A small agent that receives metrics from applications, aggregates them,
and forwards them to a metrics backend.

```
 application ──UDP──▶ UDPServer ──▶ Aggregator ──▶ Flusher ──HTTP──▶ backend
 (StatsClient)        server.py     aggregator.py  flusher.py
                      parser.py
```

- `agent/parser.py`: parses the text format sent by applications.
- `agent/server.py`: receives UDP packets and passes the metrics to the aggregator.
- `agent/aggregator.py`: groups metrics by time window and by series (name + tags).
- `agent/flusher.py`: every `flush_interval` seconds, sends the finished windows to the backend.
- `agent/client.py`: the client library that applications use.

Supported metric types: counter (`c`), gauge (`g`), timer (`ms`).

## Run it

Python 3.10+, no dependency outside the standard library.
Tests need pytest:

```
python3 -m venv .venv
source .venv/bin/activate
pip install pytest
```

Then, in three terminals (with the venv activated):

```
python tools/fake_backend.py      # terminal 1: prints what the agent sends
python -m agent                   # terminal 2: the agent
python -m examples.shop           # terminal 3: an application sending metrics
```

Configuration is read from environment variables (see `agent/config.py`).

## Tests

```
pytest
```
