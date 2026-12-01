"""Receive metrics over UDP and hand them to the aggregator."""

import logging
import socket
import threading

from agent.aggregator import Aggregator
from agent.parser import Metric, parse_packet

log = logging.getLogger(__name__)

MAX_PACKET_SIZE = 65535


class UDPServer:
    def __init__(self, aggregator: Aggregator, host: str, port: int):
        self.aggregator = aggregator
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind((host, port))
        # Wake up regularly so that stop() is noticed.
        self.sock.settimeout(0.5)
        self._stop = threading.Event()

    def serve_forever(self) -> None:
        log.info("listening on %s:%d", *self.sock.getsockname())
        try:
            while not self._stop.is_set():
                try:
                    data, _address = self.sock.recvfrom(MAX_PACKET_SIZE)
                except socket.timeout:
                    continue
                self.handle_packet(data)
        finally:
            self.sock.close()

    def stop(self) -> None:
        self._stop.set()

    def handle_packet(self, data: bytes) -> None:
        metrics, invalid = parse_packet(data)
        for metric in metrics:
            self.aggregator.add(metric)
        self.aggregator.add(Metric("agent.packets.received", 1, "counter"))
        self.aggregator.add(Metric("agent.metrics.received", len(metrics), "counter"))
        if invalid:
            self.aggregator.add(Metric("agent.lines.invalid", invalid, "counter"))
            log.warning("%d invalid lines ignored", invalid)
