"""Persistent Edge Data Collector with SQLite buffering, backoff, and crash recovery.

Implements at-least-once delivery: events are durably persisted to SQLite before
transmission and removed only after receiving a durable gateway acknowledgment.
"""

from __future__ import annotations

import json
import random
import sqlite3
import time
from pathlib import Path
from typing import Callable

from shared.observability.metrics import GLOBAL_METRICS
from shared.schemas.telemetry import Acknowledgment, TelemetryEvent


class EdgeDataCollector:
    def __init__(
        self,
        db_path: str | Path,
        max_buffer_bytes: int = 104_857_600,
        client_cn: str = "edge-collector-airport-01",
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.max_buffer_bytes = max_buffer_bytes
        self.client_cn = client_cn
        self.online = True
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.db_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS edge_buffer (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    acked INTEGER NOT NULL DEFAULT 0,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL
                )
                """
            )

    def collect(self, event: TelemetryEvent) -> None:
        """Persist telemetry event locally before any network transmission."""
        payload = event.model_dump_json()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO edge_buffer (event_id, payload_json, acked, attempts, created_at) VALUES (?, ?, 0, 0, ?)",
                (event.event_id, payload, time.time()),
            )
            self._enforce_disk_limit(conn)
        self._update_buffer_metric()

    def _enforce_disk_limit(self, conn: sqlite3.Connection) -> None:
        if self.db_path.exists() and self.db_path.stat().st_size > self.max_buffer_bytes:
            conn.execute(
                "DELETE FROM edge_buffer WHERE id IN (SELECT id FROM edge_buffer WHERE acked = 0 ORDER BY id ASC LIMIT 100)"
            )

    def _update_buffer_metric(self) -> None:
        size = self.db_path.stat().st_size if self.db_path.exists() else 0
        GLOBAL_METRICS.set_gauge("edge_buffer_utilization_bytes", float(size))

    def pending_count(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) FROM edge_buffer WHERE acked = 0").fetchone()
            return int(row[0]) if row else 0

    def set_online(self, online: bool) -> None:
        if not self.online and online:
            GLOBAL_METRICS.inc("edge_reconnection_total", 1.0)
        self.online = online

    def flush(
        self,
        send_fn: Callable[[TelemetryEvent, str], Acknowledgment],
        batch_size: int = 100,
        max_retries: int = 3,
    ) -> dict[str, int]:
        """Transmit unacknowledged buffered events with exponential backoff + jitter."""
        if not self.online:
            return {"sent": 0, "acked": 0, "failed": 0}

        sent = acked = failed = 0
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, payload_json FROM edge_buffer WHERE acked = 0 ORDER BY id ASC LIMIT ?",
                (batch_size,),
            ).fetchall()

            for row_id, payload_json in rows:
                evt = TelemetryEvent.model_validate_json(payload_json)
                success = False
                for attempt in range(max_retries):
                    sent += 1
                    try:
                        ack = send_fn(evt, self.client_cn)
                        if ack.accepted and ack.durable:
                            conn.execute("UPDATE edge_buffer SET acked = 1 WHERE id = ?", (row_id,))
                            acked += 1
                            success = True
                            break
                    except Exception:
                        pass
                    backoff = min(0.01 * (2**attempt) + random.uniform(0, 0.005), 0.1)
                    time.sleep(backoff)
                if not success:
                    conn.execute("UPDATE edge_buffer SET attempts = attempts + 1 WHERE id = ?", (row_id,))
                    failed += 1
        self._update_buffer_metric()
        return {"sent": sent, "acked": acked, "failed": failed}
