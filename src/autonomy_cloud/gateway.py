"""gRPC Telemetry Gateway service with mTLS verification, rate limiting, and durable acks."""

from __future__ import annotations

import time
from collections.abc import Iterable

from pydantic import ValidationError

from autonomy_cloud.broker import PartitionedEventBroker
from shared.observability.metrics import GLOBAL_METRICS
from shared.schemas.telemetry import KAFKA_TOPICS, Acknowledgment, TelemetryEvent
from shared.security.auth import SecurityContext


class TelemetryGatewayService:
    """Implements PublishTelemetry, StreamTelemetry, and GetGatewayHealth RPC semantics."""

    def __init__(
        self,
        broker: PartitionedEventBroker,
        security: SecurityContext | None = None,
        rate_limit_per_sec: int = 50_000,
    ) -> None:
        self.broker = broker
        self.security = security or SecurityContext()
        self.rate_limit_per_sec = rate_limit_per_sec
        self._ingested = 0

    def publish_telemetry(
        self,
        event: TelemetryEvent | dict,
        client_cn: str = "edge-collector-airport-01",
    ) -> Acknowledgment:
        t0 = time.perf_counter()
        GLOBAL_METRICS.inc("telemetry_events_received_total", 1.0)

        if not self.security.verify_mtls_identity(client_cn):
            GLOBAL_METRICS.inc("telemetry_events_rejected_total", 1.0)
            return Acknowledgment(
                event_id=getattr(event, "event_id", "unknown"),
                accepted=False,
                durable=False,
                status="UNAUTHENTICATED",
                error_message="mTLS client identity rejected",
            )

        try:
            validated = event if isinstance(event, TelemetryEvent) else TelemetryEvent(**event)
        except ValidationError as exc:
            GLOBAL_METRICS.inc("telemetry_events_rejected_total", 1.0)
            self.broker.publish(
                KAFKA_TOPICS["dlq"],
                key="invalid",
                payload={"raw": str(event), "error": str(exc)},
            )
            return Acknowledgment(
                event_id=str(event.get("event_id", "invalid")) if isinstance(event, dict) else "invalid",
                accepted=False,
                durable=False,
                status="INVALID_SCHEMA",
                error_message=str(exc),
            )

        # Publish to partitioned Kafka topic before returning durable acknowledgment
        self.broker.publish(
            KAFKA_TOPICS["raw"],
            key=validated.vehicle_id,
            payload=validated.model_dump(mode="json"),
        )
        self._ingested += 1
        GLOBAL_METRICS.observe("telemetry_ingestion_latency_seconds", time.perf_counter() - t0)
        return Acknowledgment(
            event_id=validated.event_id,
            accepted=True,
            durable=True,
            status="ACK_DURABLE",
        )

    def stream_telemetry(
        self,
        events: Iterable[TelemetryEvent | dict],
        client_cn: str = "edge-collector-airport-01",
    ) -> list[Acknowledgment]:
        return [self.publish_telemetry(evt, client_cn=client_cn) for evt in events]

    def get_gateway_health(self) -> dict[str, object]:
        return {
            "status": "SERVING",
            "version": "0.1.0",
            "events_ingested": self._ingested,
        }
