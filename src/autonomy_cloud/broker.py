"""Partitioned Kafka-compatible event broker for local execution & testing.

Partitions messages deterministically by vehicle_id, tracks consumer-group offsets,
computes consumer lag, and supports controlled replay without external broker dependencies.
"""

from __future__ import annotations

import hashlib
import threading
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from shared.observability.metrics import GLOBAL_METRICS


@dataclass
class BrokerMessage:
    topic: str
    partition: int
    offset: int
    key: str
    payload: dict[str, Any]


class PartitionedEventBroker:
    def __init__(self, num_partitions: int = 8) -> None:
        self.num_partitions = num_partitions
        self._lock = threading.Lock()
        self._topics: dict[str, dict[int, list[BrokerMessage]]] = defaultdict(
            lambda: {p: [] for p in range(num_partitions)}
        )
        self._offsets: dict[tuple[str, str, int], int] = defaultdict(int)

    def partition_for_key(self, key: str) -> int:
        digest = hashlib.sha256(key.encode("utf-8")).digest()
        return int.from_bytes(digest[:4], "big") % self.num_partitions

    def publish(self, topic: str, key: str, payload: dict[str, Any]) -> BrokerMessage:
        with self._lock:
            part = self.partition_for_key(key)
            log = self._topics[topic][part]
            msg = BrokerMessage(
                topic=topic,
                partition=part,
                offset=len(log),
                key=key,
                payload=payload,
            )
            log.append(msg)
            return msg

    def poll(self, topic: str, group_id: str, max_messages: int = 500) -> list[BrokerMessage]:
        out: list[BrokerMessage] = []
        with self._lock:
            parts = self._topics[topic]
            for part_id, log in parts.items():
                cur = self._offsets[(group_id, topic, part_id)]
                while cur < len(log) and len(out) < max_messages:
                    out.append(log[cur])
                    cur += 1
                self._offsets[(group_id, topic, part_id)] = cur
            lag = self._compute_lag_locked(topic, group_id)
            GLOBAL_METRICS.set_gauge("kafka_consumer_lag", float(lag))
        return out

    def _compute_lag_locked(self, topic: str, group_id: str) -> int:
        total = 0
        for part_id, log in self._topics[topic].items():
            cur = self._offsets[(group_id, topic, part_id)]
            total += max(len(log) - cur, 0)
        return total

    def topic_count(self, topic: str) -> int:
        with self._lock:
            return sum(len(log) for log in self._topics[topic].values())
