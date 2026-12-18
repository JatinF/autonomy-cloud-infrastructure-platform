"""Canonical telemetry, acknowledgment, alert, and replay schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

KAFKA_TOPICS = {
    "raw": "fleet.telemetry.raw",
    "validated": "fleet.telemetry.validated",
    "health": "fleet.health.events",
    "operational": "fleet.operational.events",
    "alerts": "fleet.alerts",
    "replay": "fleet.simulation.replay",
    "dlq": "fleet.telemetry.dlq",
    "audit": "fleet.audit.events",
}

VehicleType = Literal[
    "BAGGAGE_TRACTOR",
    "CARGO_TOW",
    "GROUND_CART",
    "AIRCRAFT_SERVICE",
    "MAINTENANCE",
]

OperationalState = Literal["ACTIVE", "IDLE", "CHARGING", "MAINTENANCE", "FAULT"]
SensorHealth = Literal["NORMAL", "DEGRADED", "FAULT"]
NetworkStatus = Literal["CONNECTED", "INTERMITTENT", "DISCONNECTED"]


class Position(BaseModel):
    x: float
    y: float


class TelemetryEvent(BaseModel):
    event_id: str = Field(min_length=3)
    vehicle_id: str = Field(min_length=3)
    deployment_id: str = Field(default="airport-simulation-01")
    vehicle_type: VehicleType = "BAGGAGE_TRACTOR"
    timestamp: datetime
    sequence_number: int = Field(ge=0)
    position: Position
    speed_mps: float = Field(ge=0.0, le=30.0)
    battery_percent: float = Field(ge=0.0, le=100.0)
    operational_state: OperationalState = "ACTIVE"
    sensor_health: SensorHealth = "NORMAL"
    network_status: NetworkStatus = "CONNECTED"
    schema_version: str = "1.0"


class Acknowledgment(BaseModel):
    event_id: str
    accepted: bool
    durable: bool
    status: str
    error_message: str = ""


class OperationalAlert(BaseModel):
    alert_id: str
    severity: Literal["INFO", "WARNING", "CRITICAL"]
    source: str
    vehicle_id: str | None = None
    message: str
    timestamp: datetime


class ReplaySpec(BaseModel):
    deployment_id: str = "airport-simulation-01"
    vehicle_id: str | None = None
    scenario: str = "connectivity-loss"
    speed: float = Field(default=5.0, gt=0.0, le=100.0)
    seed: int = 42
    isolated_environment: str = "simulation-sandbox"
