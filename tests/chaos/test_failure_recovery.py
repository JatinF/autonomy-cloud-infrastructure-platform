"""Chaos & failure-recovery tests: edge outage, crash recovery, DLQ routing, and S3 write failure."""

import pytest

from autonomy_cloud.broker import PartitionedEventBroker
from autonomy_cloud.data_lake import DataLakeWriter
from autonomy_cloud.edge_collector import EdgeDataCollector
from autonomy_cloud.gateway import TelemetryGatewayService
from autonomy_cloud.simulator import FleetSimulator
from shared.schemas.telemetry import KAFKA_TOPICS


def test_edge_outage_and_process_crash_recovery(tmp_path):
    db_file = tmp_path / "edge.sqlite3"
    sim = FleetSimulator(fleet_size=2, seed=7)
    events = sim.generate_events(steps_per_vehicle=5, duplicate_rate=0.0, out_of_order_rate=0.0)

    # Collector buffers offline, then "crashes" (object discarded)
    c1 = EdgeDataCollector(db_file)
    c1.set_online(False)
    for evt in events:
        c1.collect(evt)
    assert c1.pending_count() == 10
    assert c1.flush(lambda e, cn: None)["acked"] == 0

    # New collector instance recovers unacked events from disk after reconnect
    c2 = EdgeDataCollector(db_file)
    c2.set_online(True)
    broker = PartitionedEventBroker()
    gw = TelemetryGatewayService(broker)
    res = c2.flush(gw.publish_telemetry, batch_size=50)
    assert res["acked"] == 10
    assert c2.pending_count() == 0


def test_invalid_telemetry_routed_to_dlq_and_mtls_rejection():
    broker = PartitionedEventBroker()
    gw = TelemetryGatewayService(broker)

    bad_ack = gw.publish_telemetry({"event_id": "bad-1", "battery_percent": 999.0})
    assert bad_ack.accepted is False
    assert bad_ack.status == "INVALID_SCHEMA"
    assert broker.topic_count(KAFKA_TOPICS["dlq"]) == 1

    unauth = gw.publish_telemetry({"event_id": "x"}, client_cn="untrusted-client")
    assert unauth.accepted is False
    assert unauth.status == "UNAUTHENTICATED"


def test_data_lake_simulated_s3_failure_raises(tmp_path):
    lake = DataLakeWriter(tmp_path)
    with pytest.raises(IOError):
        lake.write_records("curated", "fleet", "airport-01", "2026-12-17", [{"a": 1}], simulate_failure=True)
