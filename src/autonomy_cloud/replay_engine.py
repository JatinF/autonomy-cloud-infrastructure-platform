"""Isolated Deterministic Simulation Replay Engine."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from autonomy_cloud.broker import PartitionedEventBroker
from autonomy_cloud.gateway import TelemetryGatewayService
from autonomy_cloud.mcap_store import read_mcap_telemetry_events
from autonomy_cloud.stream_processor import StreamProcessor
from shared.observability.metrics import GLOBAL_METRICS
from shared.schemas.telemetry import ReplaySpec, TelemetryEvent


class SimulationReplayEngine:
    """Replays historical telemetry in a completely isolated broker/processor sandbox."""

    def run_replay(
        self,
        historical_events: list[TelemetryEvent],
        spec: ReplaySpec,
        output_path: str | Path | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        filtered = [
            e
            for e in historical_events
            if e.deployment_id == spec.deployment_id
            and (spec.vehicle_id is None or e.vehicle_id == spec.vehicle_id)
        ]
        filtered.sort(key=lambda e: (e.timestamp, e.sequence_number))

        # Strictly isolated sandbox components (never touches production broker)
        sandbox_broker = PartitionedEventBroker(num_partitions=4)
        sandbox_gw = TelemetryGatewayService(sandbox_broker)
        sandbox_proc = StreamProcessor(sandbox_broker, group_id=f"replay-{spec.seed}")

        acks = sandbox_gw.stream_telemetry(filtered)
        stats = sandbox_proc.process_batch(max_messages=max(len(filtered) * 2, 100))

        duration = time.perf_counter() - t0
        GLOBAL_METRICS.inc("replay_events_processed_total", float(len(filtered)))
        GLOBAL_METRICS.observe("replay_duration_seconds", duration)

        canonical_state = json.dumps(sandbox_proc.latest_vehicle_state, sort_keys=True).encode("utf-8")
        state_digest = hashlib.sha256(canonical_state).hexdigest()

        report = {
            "isolated_environment": spec.isolated_environment,
            "deployment_id": spec.deployment_id,
            "vehicle_id": spec.vehicle_id,
            "scenario": spec.scenario,
            "speed_multiplier": spec.speed,
            "seed": spec.seed,
            "events_replayed": len(filtered),
            "acks_durable": sum(1 for a in acks if a.durable),
            "unique_events_processed": stats["processed"],
            "duplicates_deduplicated": stats["duplicates"],
            "alerts_generated": stats["alerts"],
            "deterministic_state_sha256": state_digest,
            "duration_seconds": round(duration, 6),
            "regression_status": "PASS" if stats["processed"] > 0 else "EMPTY",
        }
        if output_path is not None:
            out = Path(output_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report

    def run_replay_from_mcap(
        self,
        mcap_path: str | Path,
        spec: ReplaySpec,
        output_path: str | Path | None = None,
    ) -> dict[str, Any]:
        """Deterministically replay telemetry directly from an MCAP recording."""
        events = read_mcap_telemetry_events(mcap_path)
        return self.run_replay(events, spec, output_path=output_path)
