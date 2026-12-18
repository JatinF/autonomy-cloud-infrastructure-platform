"""ROS 2-to-Kafka Integration Pipeline for multi-robot telemetry and sensor streams."""

from __future__ import annotations

from autonomy_cloud.broker import PartitionedEventBroker
from autonomy_cloud.ros2_bridge import ROS2TelemetryBridge
from shared.schemas.sensors import MultiModalSensorBundle
from shared.schemas.telemetry import KAFKA_TOPICS, TelemetryEvent


class ROS2ToKafkaBridge:
    """Bridges ROS 2 fleet telemetry and multi-modal sensor topics into partitioned Kafka topics."""

    def __init__(self, broker: PartitionedEventBroker) -> None:
        self.broker = broker
        self.ros2 = ROS2TelemetryBridge()
        self.bridged_count = 0

    def ingest_fleet_event(self, event: TelemetryEvent) -> int:
        ros_msgs = self.ros2.publish_event(event)
        for msg in ros_msgs:
            target_topic = (
                KAFKA_TOPICS["health"]
                if msg.topic.endswith("/diagnostics")
                else KAFKA_TOPICS["raw"]
            )
            self.broker.publish(
                target_topic,
                key=event.vehicle_id,
                payload={"ros2_topic": msg.topic, "msg_type": msg.msg_type, **msg.payload},
            )
            self.bridged_count += 1
        return len(ros_msgs)

    def ingest_sensor_bundle(self, bundle: MultiModalSensorBundle) -> int:
        """Route LiDAR, IMU, GPS, and Camera telemetry into partitioned Kafka sensor topic."""
        sensors = {
            "lidar": bundle.lidar.model_dump(mode="json"),
            "imu": bundle.imu.model_dump(mode="json"),
            "gps": bundle.gps.model_dump(mode="json"),
            "camera": bundle.camera.model_dump(mode="json"),
        }
        for modality, payload in sensors.items():
            self.broker.publish(
                "fleet.sensors.raw",
                key=bundle.vehicle_id,
                payload={
                    "event_id": f"{bundle.event_id}-{modality}",
                    "vehicle_id": bundle.vehicle_id,
                    "ros2_topic": f"/fleet/{bundle.vehicle_id}/{modality}",
                    "timestamp": bundle.timestamp.isoformat(),
                    "data": payload,
                },
            )
            self.bridged_count += 1
        return len(sensors)
