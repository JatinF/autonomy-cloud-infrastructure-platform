"""Prometheus-compatible metrics registry for Autonomy Cloud."""

from __future__ import annotations

import threading
from collections import defaultdict


class MetricsRegistry:
    """Thread-safe metrics registry exporting Prometheus text exposition format."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.counters: dict[str, float] = defaultdict(float)
        self.gauges: dict[str, float] = defaultdict(float)
        self.histograms: dict[str, list[float]] = defaultdict(list)

        for name in [
            "telemetry_events_received_total",
            "telemetry_events_processed_total",
            "telemetry_events_rejected_total",
            "telemetry_duplicate_events_total",
            "edge_reconnection_total",
            "pipeline_processing_errors_total",
            "replay_events_processed_total",
            "data_lake_write_failures_total",
        ]:
            self.counters[name] = 0.0

        for name in ["edge_buffer_utilization_bytes", "kafka_consumer_lag"]:
            self.gauges[name] = 0.0

    def inc(self, name: str, value: float = 1.0) -> None:
        with self._lock:
            self.counters[name] += value

    def set_gauge(self, name: str, value: float) -> None:
        with self._lock:
            self.gauges[name] = value

    def observe(self, name: str, value: float) -> None:
        with self._lock:
            self.histograms[name].append(value)

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            return {
                "counters": dict(self.counters),
                "gauges": dict(self.gauges),
                "histograms": {k: len(v) for k, v in self.histograms.items()},
            }

    def export_prometheus_text(self) -> str:
        lines: list[str] = []
        with self._lock:
            for k, v in sorted(self.counters.items()):
                lines.append(f"# TYPE {k} counter")
                lines.append(f"{k} {v}")
            for k, v in sorted(self.gauges.items()):
                lines.append(f"# TYPE {k} gauge")
                lines.append(f"{k} {v}")
            for k, vals in sorted(self.histograms.items()):
                lines.append(f"# TYPE {k} summary")
                lines.append(f"{k}_count {len(vals)}")
                lines.append(f"{k}_sum {sum(vals):.6f}")
        return "\n".join(lines) + "\n"


GLOBAL_METRICS = MetricsRegistry()
