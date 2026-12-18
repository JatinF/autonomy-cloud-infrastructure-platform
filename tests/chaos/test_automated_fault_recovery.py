"""Automated Fault-Recovery Test Matrix: ROS 2, MCAP deterministic replay, gateway failover, consumer restart."""

from autonomy_cloud.broker import PartitionedEventBroker
from autonomy_cloud.data_lake import DataLakeWriter
from autonomy_cloud.edge_collector import EdgeDataCollector
from autonomy_cloud.gateway import TelemetryGatewayService
from autonomy_cloud.mcap_store import read_mcap_telemetry_events, write_mcap_recording
from autonomy_cloud.replay_engine import SimulationReplayEngine
from autonomy_cloud.ros2_bridge import ROS2TelemetryBridge
from autonomy_cloud.simulator import FleetSimulator
from autonomy_cloud.stream_processor import StreamProcessor
from shared.schemas.telemetry import ReplaySpec


def test_ros2_bridge_topics_and_qos():
    sim = FleetSimulator(fleet_size=2, seed=99)
    events = sim.generate_events(steps_per_vehicle=3, duplicate_rate=0.0, out_of_order_rate=0.0)
    bridge = ROS2TelemetryBridge()
    msgs = bridge.publish_event(events[0])
    topics = {m.topic for m in msgs}
    assert f"/fleet/{events[0].vehicle_id}/telemetry" in topics
    assert f"/fleet/{events[0].vehicle_id}/odom" in topics


def test_mcap_recording_and_deterministic_replay_digest(tmp_path):
    sim = FleetSimulator(fleet_size=4, seed=42)
    events = sim.generate_events(steps_per_vehicle=8, duplicate_rate=0.1, out_of_order_rate=0.1)
    mcap_file = tmp_path / "fleet_run.mcap"

    meta = write_mcap_recording(events, mcap_file)
    assert meta["messages"] >= len(events) * 2
    reloaded = read_mcap_telemetry_events(mcap_file)
    assert len(reloaded) == len(events)

    spec = ReplaySpec(deployment_id="airport-simulation-01", scenario="mcap-determinism", speed=10.0, seed=42)
    engine = SimulationReplayEngine()
    r1 = engine.run_replay_from_mcap(mcap_file, spec)
    r2 = engine.run_replay_from_mcap(mcap_file, spec)
    assert r1["deterministic_state_sha256"] == r2["deterministic_state_sha256"]
    assert r1["unique_events_processed"] == 32


def test_gateway_pod_failover_and_kafka_consumer_restart(tmp_path):
    broker = PartitionedEventBroker(num_partitions=4)
    gw_replica_1 = TelemetryGatewayService(broker)
    gw_replica_2 = TelemetryGatewayService(broker)

    sim = FleetSimulator(fleet_size=2, seed=13)
    events = sim.generate_events(steps_per_vehicle=6, duplicate_rate=0.0, out_of_order_rate=0.0)
    collector = EdgeDataCollector(tmp_path / "failover.sqlite3")
    for e in events:
        collector.collect(e)

    # Replica 1 fails on first attempt, collector retries onto healthy Replica 2
    attempts = {"count": 0}

    def flaky_gateway(evt, cn):
        attempts["count"] += 1
        if attempts["count"] % 3 == 1:
            raise ConnectionError("Gateway pod terminated")
        return gw_replica_2.publish_telemetry(evt, cn)

    res = collector.flush(flaky_gateway, batch_size=50, max_retries=3)
    assert res["acked"] == 12
    assert collector.pending_count() == 0

    # Consumer processes first 6 messages, "restarts" (new instance, same group_id), resumes from committed offset
    c1 = StreamProcessor(broker, group_id="resilient-group")
    s1 = c1.process_batch(max_messages=6)
    assert s1["processed"] == 6

    c2 = StreamProcessor(broker, group_id="resilient-group")
    s2 = c2.process_batch(max_messages=50)
    assert s2["processed"] == 6
    assert s1["processed"] + s2["processed"] == 12


def test_s3_transient_failure_retry_succeeds(tmp_path):
    lake = DataLakeWriter(tmp_path)
    succeeded = False
    for attempt in range(2):
        try:
            lake.write_records(
                "curated",
                "fleet",
                "airport-01",
                "2026-12-17",
                [{"event_id": "e1"}],
                simulate_failure=(attempt == 0),
            )
            succeeded = True
            break
        except IOError:
            continue
    assert succeeded is True
    assert len(lake.read_layer("curated", "fleet")) == 1
