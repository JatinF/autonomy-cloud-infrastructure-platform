"""MCAP Telemetry Recording & Deterministic Playback Container.

Implements an MCAP-framed binary container (magic bytes + length-prefixed JSON
channel/schema/message records + summary footer) for robotics telemetry logging
and deterministic replay without requiring native C++ extensions.
"""

from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path
from typing import Any

from autonomy_cloud.ros2_bridge import ROS2TelemetryBridge
from shared.schemas.telemetry import TelemetryEvent

MCAP_MAGIC = b"\x89MCAP0\r\n"
OP_HEADER = 0x01
OP_CHANNEL = 0x04
OP_MESSAGE = 0x05
OP_FOOTER = 0x02


def write_mcap_recording(
    events: list[TelemetryEvent],
    output_path: str | Path,
    profile: str = "ros2",
) -> dict[str, Any]:
    """Write TelemetryEvents as ROS 2 MCAP-framed records and return container metadata."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    bridge = ROS2TelemetryBridge()
    channels: dict[str, int] = {}
    msg_count = 0

    with out.open("wb") as fh:
        fh.write(MCAP_MAGIC)
        _write_record(fh, OP_HEADER, {"profile": profile, "library": "autonomy-cloud-mcap-0.1"})

        for seq, evt in enumerate(events, start=1):
            ros_msgs = bridge.telemetry_to_ros2_messages(evt)
            for rmsg in ros_msgs:
                if rmsg.topic not in channels:
                    ch_id = len(channels) + 1
                    channels[rmsg.topic] = ch_id
                    _write_record(
                        fh,
                        OP_CHANNEL,
                        {
                            "id": ch_id,
                            "topic": rmsg.topic,
                            "msg_type": rmsg.msg_type,
                            "encoding": "json",
                        },
                    )
                _write_record(
                    fh,
                    OP_MESSAGE,
                    {
                        "channel_id": channels[rmsg.topic],
                        "topic": rmsg.topic,
                        "sequence": seq,
                        "log_time_ns": rmsg.stamp_ns,
                        "publish_time_ns": rmsg.stamp_ns,
                        "data": rmsg.payload,
                    },
                )
                msg_count += 1

        _write_record(fh, OP_FOOTER, {"message_count": msg_count, "channel_count": len(channels)})
        fh.write(MCAP_MAGIC)

    sha256 = hashlib.sha256(out.read_bytes()).hexdigest()
    return {
        "path": str(out),
        "profile": profile,
        "channels": len(channels),
        "messages": msg_count,
        "sha256": sha256,
    }


def read_mcap_telemetry_events(path: str | Path) -> list[TelemetryEvent]:
    """Read FleetTelemetry events back from an MCAP recording in deterministic order."""
    p = Path(path)
    raw = p.read_bytes()
    if not raw.startswith(MCAP_MAGIC) or not raw.endswith(MCAP_MAGIC):
        raise ValueError("Invalid MCAP magic header/footer")

    pos = len(MCAP_MAGIC)
    end = len(raw) - len(MCAP_MAGIC)
    events: list[TelemetryEvent] = []

    while pos < end:
        opcode = raw[pos]
        pos += 1
        (length,) = struct.unpack("<Q", raw[pos : pos + 8])
        pos += 8
        body = json.loads(raw[pos : pos + length].decode("utf-8"))
        pos += length
        if opcode == OP_MESSAGE and str(body.get("topic", "")).endswith("/telemetry"):
            events.append(TelemetryEvent(**body["data"]))

    return events


def _write_record(fh, opcode: int, payload: dict[str, Any]) -> None:
    encoded = json.dumps(payload, sort_keys=True).encode("utf-8")
    fh.write(bytes([opcode]))
    fh.write(struct.pack("<Q", len(encoded)))
    fh.write(encoded)
