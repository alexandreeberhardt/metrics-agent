"""Fake shop service that sends metrics to the agent.

Run: python -m examples.shop
"""

import random
import time
import uuid

from agent.client import StatsClient

stats = StatsClient(default_tags=["service:shop", "env:dev"])


def handle_checkout(user_id: int) -> None:
    request_id = uuid.uuid4().hex
    start = time.monotonic()
    time.sleep(random.uniform(0.005, 0.05))  # pretend to call the payment provider
    status = "ok" if random.random() > 0.05 else "error"
    elapsed_ms = (time.monotonic() - start) * 1000

    # Request context, so that a dashboard can be filtered down to one user or one request.
    tags = [f"status:{status}", f"user_id:{user_id}", f"request_id:{request_id}"]
    stats.increment("shop.checkout", tags=tags)
    stats.timing("shop.checkout.latency", elapsed_ms, tags=tags)


def main() -> None:
    while True:
        handle_checkout(user_id=random.randint(1, 100_000))
        stats.gauge("shop.cart.open", random.randint(0, 50))
        # Page views are very frequent: only send one out of ten.
        stats.increment("shop.page.view", sample_rate=0.1)


if __name__ == "__main__":
    main()
