"""Fleet Operations FastAPI Service."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Response

from autonomy_cloud.broker import PartitionedEventBroker
from autonomy_cloud.gateway import TelemetryGatewayService
from autonomy_cloud.replay_engine import SimulationReplayEngine
from autonomy_cloud.simulator import FleetSimulator
from autonomy_cloud.stream_processor import StreamProcessor
from shared.observability.metrics import GLOBAL_METRICS
from shared.schemas.telemetry import ReplaySpec, TelemetryEvent

app = FastAPI(
    title="Autonomy Cloud Fleet Operations API",
    version="0.1.0",
    description="Operational telemetry, pipeline health, alerts, and isolated simulation replay API.",
)

BROKER = PartitionedEventBroker(num_partitions=8)
GATEWAY = TelemetryGatewayService(BROKER)
PROCESSOR = StreamProcessor(BROKER)
REPLAY_ENGINE = SimulationReplayEngine()
REPLAY_RUNS: dict[str, dict] = {}

# Bootstrap with deterministic initial fleet telemetry so endpoints return live state
_SIM = FleetSimulator(fleet_size=5, seed=42)
_INITIAL_EVENTS = _SIM.generate_events(steps_per_vehicle=10, duplicate_rate=0.05)
GATEWAY.stream_telemetry(_INITIAL_EVENTS)
PROCESSOR.process_batch(max_messages=500)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def ready() -> dict[str, object]:
    return {"ready": True, "gateway": GATEWAY.get_gateway_health()}


@app.get("/metrics")
def metrics() -> Response:
    return Response(content=GLOBAL_METRICS.export_prometheus_text(), media_type="text/plain")


@app.get("/api/v1/fleets")
def list_fleets() -> dict[str, object]:
    deployments = sorted({v["deployment_id"] for v in PROCESSOR.latest_vehicle_state.values()})
    return {"fleets": deployments, "vehicle_count": len(PROCESSOR.latest_vehicle_state)}


@app.get("/api/v1/vehicles")
def list_vehicles(limit: int = 50, offset: int = 0) -> dict[str, object]:
    vehicles = sorted(PROCESSOR.latest_vehicle_state.keys())
    return {"total": len(vehicles), "vehicles": vehicles[offset : offset + limit]}


@app.get("/api/v1/vehicles/{vehicle_id}/status")
def vehicle_status(vehicle_id: str) -> dict[str, object]:
    state = PROCESSOR.latest_vehicle_state.get(vehicle_id)
    if state is None:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return state


@app.get("/api/v1/vehicles/{vehicle_id}/telemetry")
def vehicle_telemetry(vehicle_id: str, limit: int = 100) -> dict[str, object]:
    hist = PROCESSOR.telemetry_history.get(vehicle_id)
    if not hist:
        raise HTTPException(status_code=404, detail="Vehicle telemetry not found")
    return {"vehicle_id": vehicle_id, "count": len(hist), "events": hist[-limit:]}


@app.get("/api/v1/pipelines/health")
def pipeline_health() -> dict[str, object]:
    return {
        "gateway": GATEWAY.get_gateway_health(),
        "processed_total": PROCESSOR.processed_count,
        "duplicates_dropped": PROCESSOR.duplicates_dropped,
        "metrics": GLOBAL_METRICS.snapshot(),
    }


@app.get("/api/v1/alerts")
def list_alerts(limit: int = 50) -> dict[str, object]:
    return {"count": len(PROCESSOR.alerts), "alerts": [a.model_dump(mode="json") for a in PROCESSOR.alerts[-limit:]]}


@app.post("/api/v1/replays")
def start_replay(spec: ReplaySpec) -> dict[str, object]:
    replay_id = f"replay-{len(REPLAY_RUNS) + 1:04d}"
    all_events = [
        TelemetryEvent(**rec)
        for recs in PROCESSOR.telemetry_history.values()
        for rec in recs
    ]
    result = REPLAY_ENGINE.run_replay(all_events, spec)
    REPLAY_RUNS[replay_id] = {"replay_id": replay_id, "status": "COMPLETED", **result}
    return REPLAY_RUNS[replay_id]


@app.get("/api/v1/replays/{replay_id}")
def get_replay(replay_id: str) -> dict[str, object]:
    if replay_id not in REPLAY_RUNS:
        raise HTTPException(status_code=404, detail="Replay ID not found")
    return REPLAY_RUNS[replay_id]
