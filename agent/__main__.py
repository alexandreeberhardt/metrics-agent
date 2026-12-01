"""Run the agent: python -m agent"""

import logging
import threading

from agent.aggregator import Aggregator
from agent.config import Config
from agent.flusher import Flusher
from agent.server import UDPServer

log = logging.getLogger("agent")


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    config = Config.from_env()
    aggregator = Aggregator(bucket_size=config.flush_interval)
    flusher = Flusher(aggregator, config)
    server = UDPServer(aggregator, config.listen_host, config.listen_port)

    flush_thread = threading.Thread(target=flusher.run, name="flusher")
    flush_thread.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("shutting down")
    finally:
        flusher.stop()
        flush_thread.join()


if __name__ == "__main__":
    main()
