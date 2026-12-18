"""Real-time Stream Processor with idempotent deduplication and operational alerting."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from autonomy_cloud.broker import PartitionedEventBroker
from shared.observability.metrics import GLOBAL_METRICS
from shared.schemas.telemetry import KAFKA_TOPICS, OperationalAlert, TelemetryEvent


class StreamProcessor:
    """Consumes raw telemetry, deduplicates by event_id, updates state, and emits alerts."""

    def __init__(self, broker: PartitionedEventBroker, group_id: str = "stream-processor-v1") -> None:
        self.broker = broker
        self.group_id = group_id
        self.seen_event_ids: set[str] = set()
        self.latest_vehicle_state: dict[str, dict] = {}
        self.telemetry_history: dict[str, list[dict]] = defaultdict(list)
        self.alerts: list[OperationalAlert] = []
        self.duplicates_dropped: int = 0
        self.processed_count: int = 0

    def process_batch(self, max_messages: int = 1000) -> dict[str, int]:
        msgs = self.broker.poll(KAFKA_TOPICS["raw"], group_id=self.group_id, max_messages=max_messages)
        processed = dupes = alerts_emitted = 0

        for msg in msgs:
            evt = TelemetryEvent(**msg.payload)
            if evt.event_id in self.seen_event_ids:
                self.duplicates_dropped += 1
                dupes += 1
                GLOBAL_METRICS.inc("telemetry_duplicate_events_total", 1.0)
                continue

            self.seen_event_ids.add(evt.event_id)
            record = evt.model_dump(mode="json")
            self.telemetry_history[evt.vehicle_id].append(record)
            self.telemetry_history[evt.vehicle_id].sort(key=lambda r: r["sequence_number"])

            # Update latest state only if sequence is newer (handles out-of-order arrivals)
            prev = self.latest_vehicle_state.get(evt.vehicle_id)
            if prev is None or evt.sequence_number >= prev["sequence_number"]:
                self.latest_vehicle_state[evt.vehicle_id] = record

            self.broker.publish(KAFKA_TOPICS["validated"], key=evt.vehicle_id, payload=record)
            processed += 1
            self.processed_count += 1
            GLOBAL_METRICS.inc("telemetry_events_processed_total", 1.0)

            # Operational alert rules
            if evt.battery_percent < 20.0:
                self._emit_alert("WARNING", "battery-monitor", evt.vehicle_id, f"Low battery: {evt.battery_percent}%")
                alerts_emitted += 1
            if evt.sensor_health != "NORMAL":
                self._emit_alert("CRITICAL", "sensor-monitor", evt.vehicle_id, f"Sensor status: {evt.sensor_health}")
                alerts_emitted += 1
            if evt.network_status == "DISCONNECTED":
                self._emit_alert("WARNING", "connectivity-monitor", evt.vehicle_id, "Vehicle disconnected")
                alerts_emitted += 1

        return {"processed": processed, "duplicates": dupes, "alerts": alerts_emitted}

    def _emit_alert(self, severity: str, source: str, vehicle_id: str, message: str) -> None:
        alert = OperationalAlert(
            alert_id=f"alt-{len(self.alerts) + 1:05d}",
            severity=severity,  # type: ignore[arg-type]
            source=source,
            vehicle_id=vehicle_id,
            message=message,
            timestamp=datetime.now(timezone.utc),
        )
        self.alerts.append(alert)
        self.broker.publish(KAFKA_TOPICS["alerts"], key=vehicle_id, payload=alert.model_dump(mode="json"))
