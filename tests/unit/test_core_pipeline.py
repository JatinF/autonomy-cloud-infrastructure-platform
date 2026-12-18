"""Unit tests for fleet simulator, partitioned broker, and stream processor."""

from autonomy_cloud.broker import PartitionedEventBroker
from autonomy_cloud.gateway import TelemetryGatewayService
from autonomy_cloud.simulator import FleetSimulator
from autonomy_cloud.stream_processor import StreamProcessor


def test_simulator_deterministic_and_deduplication():
    sim1 = FleetSimulator(fleet_size=3, seed=42)
    sim2 = FleetSimulator(fleet_size=3, seed=42)
    e1 = sim1.generate_events(steps_per_vehicle=5, duplicate_rate=0.2)
    e2 = sim2.generate_events(steps_per_vehicle=5, duplicate_rate=0.2)
    assert [x.event_id for x in e1] == [x.event_id for x in e2]

    broker = PartitionedEventBroker(num_partitions=4)
    gw = TelemetryGatewayService(broker)
    proc = StreamProcessor(broker)
    gw.stream_telemetry(e1)
    stats = proc.process_batch(max_messages=200)
    assert stats["processed"] == 15  # 3 vehicles * 5 unique steps
    assert stats["duplicates"] == len(e1) - 15


def test_broker_partitions_deterministically_by_vehicle_id():
    broker = PartitionedEventBroker(num_partitions=8)
    p1 = broker.partition_for_key("fleet-vehicle-001")
    p2 = broker.partition_for_key("fleet-vehicle-001")
    assert p1 == p2
    assert 0 <= p1 < 8
