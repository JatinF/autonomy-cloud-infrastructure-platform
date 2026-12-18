"""End-to-end local demonstration: fleet simulation -> edge buffer outage -> gateway -> stream -> lake -> replay."""

from __future__ import annotations

import json
import time
from pathlib import Path

from autonomy_cloud.broker import PartitionedEventBroker
from autonomy_cloud.data_lake import DataLakeWriter
from autonomy_cloud.edge_collector import EdgeDataCollector
from autonomy_cloud.gateway import TelemetryGatewayService
from autonomy_cloud.replay_engine import SimulationReplayEngine
from autonomy_cloud.simulator import FleetSimulator
from autonomy_cloud.stream_processor import StreamProcessor
from shared.schemas.telemetry import ReplaySpec


def run_demo() -> dict:
    t0 = time.perf_counter()
    sim = FleetSimulator(fleet_size=20, deployment_id="airport-simulation-01", seed=42)
    events = sim.generate_events(steps_per_vehicle=50, duplicate_rate=0.08, out_of_order_rate=0.05)

    broker = PartitionedEventBroker(num_partitions=8)
    gw = TelemetryGatewayService(broker)
    proc = StreamProcessor(broker)
    lake = DataLakeWriter("data/lake")
    collector = EdgeDataCollector("data/demo_edge_buffer.sqlite3")

    # Simulate connectivity outage during first half, then recovery
    collector.set_online(False)
    for evt in events[: len(events) // 2]:
        collector.collect(evt)
    buffered_during_outage = collector.pending_count()

    collector.set_online(True)
    for evt in events[len(events) // 2 :]:
        collector.collect(evt)

    flushed_total = 0
    while collector.pending_count() > 0:
        res = collector.flush(gw.publish_telemetry, batch_size=250)
        flushed_total += res["acked"]

    proc_stats = proc.process_batch(max_messages=len(events) * 2)
    curated = [rec for hist in proc.telemetry_history.values() for rec in hist]
    lake_path = lake.write_records("curated", "fleet-performance", "airport-simulation-01", "2026-12-17", curated)

    replay = SimulationReplayEngine().run_replay(
        events,
        ReplaySpec(deployment_id="airport-simulation-01", scenario="connectivity-loss", speed=10.0, seed=42),
        output_path="reports/replay-results.json",
    )

    elapsed = time.perf_counter() - t0
    summary = {
        "events_generated": len(events),
        "buffered_during_outage": buffered_during_outage,
        "flushed_and_acked_durable": flushed_total,
        "pending_after_recovery": collector.pending_count(),
        "unique_processed": proc_stats["processed"],
        "duplicates_deduplicated": proc_stats["duplicates"],
        "alerts_emitted": proc_stats["alerts"],
        "data_lake_file": str(lake_path),
        "replay_status": replay["regression_status"],
        "throughput_events_per_sec": round(len(events) / max(elapsed, 1e-6), 1),
        "elapsed_seconds": round(elapsed, 4),
    }
    Path("benchmarks/results/local_demo_benchmark.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    run_demo()
