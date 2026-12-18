"""ROS 2 Telemetry Bridge (rclpy-compatible with pure-Python local simulation mode).

Maps autonomous fleet telemetry to standard ROS 2 topic namespaces and QoS profiles:
  - /fleet/{vehicle_id}/telemetry   (QoS: RELIABLE, KEEP_LAST=10)
  - /fleet/{vehicle_id}/odom        (QoS: BEST_EFFORT, KEEP_LAST=5)
  - /fleet/{vehicle_id}/diagnostics (QoS: RELIABLE, TRANSIENT_LOCAL)
"""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass, field
from typing import Any

from shared.schemas.telemetry import TelemetryEvent


@dataclass(frozen=True)
class ROS2QoSProfile:
    reliability: str = "RELIABLE"
    durability: str = "VOLATILE"
    history: str = "KEEP_LAST"
    depth: int = 10


@dataclass
class ROS2Message:
    topic: str
    msg_type: str
    stamp_ns: int
    qos: ROS2QoSProfile
    payload: dict[str, Any]


class ROS2TelemetryBridge:
    """Publishes/subscribes fleet telemetry using ROS 2 topic conventions and QoS."""

    def __init__(self, namespace: str = "/fleet") -> None:
        self.namespace = namespace.rstrip("/")
        self.rclpy_available = importlib.util.find_spec("rclpy") is not None
        self.published_messages: list[ROS2Message] = []

    def telemetry_to_ros2_messages(self, event: TelemetryEvent) -> list[ROS2Message]:
        stamp_ns = int(event.timestamp.timestamp() * 1e9)
        vid = event.vehicle_id
        msgs = [
            ROS2Message(
                topic=f"{self.namespace}/{vid}/telemetry",
                msg_type="autonomy_msgs/msg/FleetTelemetry",
                stamp_ns=stamp_ns,
                qos=ROS2QoSProfile(reliability="RELIABLE", durability="VOLATILE", depth=10),
                payload=event.model_dump(mode="json"),
            ),
            ROS2Message(
                topic=f"{self.namespace}/{vid}/odom",
                msg_type="nav_msgs/msg/Odometry",
                stamp_ns=stamp_ns,
                qos=ROS2QoSProfile(reliability="BEST_EFFORT", durability="VOLATILE", depth=5),
                payload={
                    "header": {"stamp_ns": stamp_ns, "frame_id": "map"},
                    "pose": {"position": {"x": event.position.x, "y": event.position.y, "z": 0.0}},
                    "twist": {"linear": {"x": event.speed_mps, "y": 0.0, "z": 0.0}},
                },
            ),
        ]
        if event.sensor_health != "NORMAL" or event.battery_percent < 20.0:
            msgs.append(
                ROS2Message(
                    topic=f"{self.namespace}/{vid}/diagnostics",
                    msg_type="diagnostic_msgs/msg/DiagnosticArray",
                    stamp_ns=stamp_ns,
                    qos=ROS2QoSProfile(reliability="RELIABLE", durability="TRANSIENT_LOCAL", depth=20),
                    payload={
                        "vehicle_id": vid,
                        "sensor_health": event.sensor_health,
                        "battery_percent": event.battery_percent,
                        "operational_state": event.operational_state,
                    },
                )
            )
        return msgs

    def publish_event(self, event: TelemetryEvent) -> list[ROS2Message]:
        msgs = self.telemetry_to_ros2_messages(event)
        self.published_messages.extend(msgs)
        return msgs
