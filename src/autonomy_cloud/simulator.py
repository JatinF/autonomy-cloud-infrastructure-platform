"""Autonomous Airport Ground-Support Fleet Telemetry Simulator."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np

from shared.schemas.telemetry import (
    NetworkStatus,
    OperationalState,
    Position,
    SensorHealth,
    TelemetryEvent,
    VehicleType,
)

VEHICLE_TYPES: list[VehicleType] = [
    "BAGGAGE_TRACTOR",
    "CARGO_TOW",
    "GROUND_CART",
    "AIRCRAFT_SERVICE",
    "MAINTENANCE",
]


class FleetSimulator:
    """Deterministic synthetic fleet generator with fault injection (duplicates, out-of-order, outages)."""

    def __init__(
        self,
        fleet_size: int = 10,
        deployment_id: str = "airport-simulation-01",
        seed: int = 42,
    ) -> None:
        self.fleet_size = fleet_size
        self.deployment_id = deployment_id
        self.rng = np.random.default_rng(seed)

    def generate_events(
        self,
        steps_per_vehicle: int = 20,
        duplicate_rate: float = 0.05,
        out_of_order_rate: float = 0.05,
        outage_rate: float = 0.05,
    ) -> list[TelemetryEvent]:
        base_time = datetime(2026, 12, 17, 20, 0, 0, tzinfo=timezone.utc)
        events: list[TelemetryEvent] = []

        for v_idx in range(self.fleet_size):
            vid = f"fleet-vehicle-{v_idx + 1:03d}"
            vtype = VEHICLE_TYPES[v_idx % len(VEHICLE_TYPES)]
            x = float(self.rng.uniform(0.0, 500.0))
            y = float(self.rng.uniform(0.0, 500.0))
            battery = float(self.rng.uniform(75.0, 99.0))

            for seq in range(1, steps_per_vehicle + 1):
                speed = float(self.rng.uniform(0.5, 6.0))
                x += speed * float(self.rng.uniform(-1.0, 1.0))
                y += speed * float(self.rng.uniform(-1.0, 1.0))
                battery = max(5.0, battery - float(self.rng.uniform(0.1, 0.4)))
                net_status: NetworkStatus = "DISCONNECTED" if self.rng.random() < outage_rate else "CONNECTED"
                sensor_health: SensorHealth = "DEGRADED" if self.rng.random() < 0.02 else "NORMAL"
                op_state: OperationalState = "CHARGING" if battery < 20.0 else "ACTIVE"

                ts = base_time + timedelta(seconds=seq * 2 + v_idx)
                evt = TelemetryEvent(
                    event_id=f"evt-{v_idx + 1:03d}-{seq:06d}",
                    vehicle_id=vid,
                    deployment_id=self.deployment_id,
                    vehicle_type=vtype,
                    timestamp=ts,
                    sequence_number=seq,
                    position=Position(x=round(x, 2), y=round(y, 2)),
                    speed_mps=round(speed, 2),
                    battery_percent=round(battery, 2),
                    operational_state=op_state,
                    sensor_health=sensor_health,
                    network_status=net_status,
                )
                events.append(evt)
                if self.rng.random() < duplicate_rate:
                    events.append(evt.model_copy(deep=True))

        # Inject controlled out-of-order swaps
        n_swaps = int(len(events) * out_of_order_rate)
        for _ in range(n_swaps):
            if len(events) > 2:
                idx = int(self.rng.integers(1, len(events)))
                events[idx - 1], events[idx] = events[idx], events[idx - 1]
        return events
