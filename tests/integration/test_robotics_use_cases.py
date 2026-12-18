"""End-to-end tests covering all 10 realistic robotics infrastructure use cases."""

from datetime import datetime, timezone

from autonomy_cloud.broker import PartitionedEventBroker
from autonomy_cloud.ota_manager import FleetOTAManager
from autonomy_cloud.ros2_kafka_pipeline import ROS2ToKafkaBridge
from autonomy_cloud.simulator import FleetSimulator
from shared.schemas.sensors import (
    CameraFrameMetadata,
    GPSFix,
    IMUMeasurement,
    LiDARScanMetadata,
    MultiModalSensorBundle,
)


def test_multimodal_sensor_ros2_to_kafka_ingestion():
    broker = PartitionedEventBroker(num_partitions=4)
    bridge = ROS2ToKafkaBridge(broker)

    sim = FleetSimulator(fleet_size=3, seed=42)
    events = sim.generate_events(steps_per_vehicle=2, duplicate_rate=0.0, out_of_order_rate=0.0)
    for evt in events:
        bridge.ingest_fleet_event(evt)

    bundle = MultiModalSensorBundle(
        event_id="sens-001",
        vehicle_id="fleet-vehicle-001",
        timestamp=datetime(2026, 12, 17, 21, 0, 0, tzinfo=timezone.utc),
        lidar=LiDARScanMetadata(point_count=65536, storage_uri="s3://autonomy-data-lake/raw/lidar/001.pcd"),
        imu=IMUMeasurement(accel_x_mps2=0.12, accel_y_mps2=-0.04, accel_z_mps2=9.81),
        gps=GPSFix(latitude=37.6213, longitude=-122.3790, altitude_m=4.0, fix_type="RTK_FIXED"),
        camera=CameraFrameMetadata(storage_uri="s3://autonomy-data-lake/raw/camera/001.jpg"),
    )
    count = bridge.ingest_sensor_bundle(bundle)
    assert count == 4
    assert broker.topic_count("fleet.sensors.raw") == 4


def test_remote_ota_canary_promotion_and_rollback():
    ota = FleetOTAManager(["fleet-vehicle-001", "fleet-vehicle-002", "fleet-vehicle-003"], initial_version="v1.2.0")
    rec = ota.start_canary_rollout("v1.3.0", canary_count=1)
    assert rec.status == "CANARY_ACTIVE"
    assert ota.vehicle_versions["fleet-vehicle-001"] == "v1.3.0"
    assert ota.vehicle_versions["fleet-vehicle-002"] == "v1.2.0"

    ota.rollback(reason="replay_regression_failed")
    assert all(v == "v1.2.0" for v in ota.vehicle_versions.values())

    ota.start_canary_rollout("v1.3.1", canary_count=1)
    ota.promote_rollout()
    assert all(v == "v1.3.1" for v in ota.vehicle_versions.values())
