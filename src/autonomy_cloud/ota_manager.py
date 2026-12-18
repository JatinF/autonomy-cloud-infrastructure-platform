"""Remote Software Deployment & Fleet Version Management (Canary Rollout & Rollback)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class FleetDeploymentRecord:
    deployment_id: str
    target_version: str
    previous_version: str
    canary_vehicles: list[str]
    all_vehicles: list[str]
    status: str = "CANARY_ACTIVE"
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class FleetOTAManager:
    """Manages staged remote software rollouts, version tracking, and automatic rollback."""

    def __init__(self, vehicle_ids: list[str], initial_version: str = "v1.0.0") -> None:
        self.vehicle_versions: dict[str, str] = {vid: initial_version for vid in vehicle_ids}
        self.active_rollout: FleetDeploymentRecord | None = None
        self.history: list[FleetDeploymentRecord] = []

    def start_canary_rollout(
        self, target_version: str, canary_count: int = 1
    ) -> FleetDeploymentRecord:
        vehicles = sorted(self.vehicle_versions.keys())
        canaries = vehicles[: max(1, min(canary_count, len(vehicles)))]
        prev = self.vehicle_versions[canaries[0]]
        for vid in canaries:
            self.vehicle_versions[vid] = target_version
        rec = FleetDeploymentRecord(
            deployment_id=f"ota-{len(self.history) + 1:03d}",
            target_version=target_version,
            previous_version=prev,
            canary_vehicles=canaries,
            all_vehicles=vehicles,
            status="CANARY_ACTIVE",
        )
        self.active_rollout = rec
        self.history.append(rec)
        return rec

    def promote_rollout(self) -> FleetDeploymentRecord:
        if self.active_rollout is None:
            raise ValueError("No active canary rollout to promote")
        for vid in self.active_rollout.all_vehicles:
            self.vehicle_versions[vid] = self.active_rollout.target_version
        self.active_rollout.status = "PROMOTED"
        return self.active_rollout

    def rollback(self, reason: str = "regression_detected") -> FleetDeploymentRecord:
        if self.active_rollout is None:
            raise ValueError("No active rollout to roll back")
        for vid in self.active_rollout.all_vehicles:
            self.vehicle_versions[vid] = self.active_rollout.previous_version
        self.active_rollout.status = f"ROLLED_BACK:{reason}"
        return self.active_rollout
