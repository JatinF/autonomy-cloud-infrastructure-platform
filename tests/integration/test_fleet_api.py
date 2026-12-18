"""Integration tests for Fleet Operations FastAPI endpoints and isolated simulation replay."""

import importlib.util
from pathlib import Path

from fastapi.testclient import TestClient

_API_PATH = Path(__file__).resolve().parents[2] / "services" / "fleet-api" / "src" / "main.py"
_SPEC = importlib.util.spec_from_file_location("fleet_api_main", _API_PATH)
assert _SPEC and _SPEC.loader
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)
app = _MOD.app


def test_fleet_api_endpoints_and_isolated_replay():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert client.get("/ready").json()["ready"] is True
    assert "telemetry_events_received_total" in client.get("/metrics").text

    fleets = client.get("/api/v1/fleets").json()
    assert fleets["vehicle_count"] == 5

    vehicles = client.get("/api/v1/vehicles").json()["vehicles"]
    vid = vehicles[0]
    assert client.get(f"/api/v1/vehicles/{vid}/status").status_code == 200
    assert client.get(f"/api/v1/vehicles/{vid}/telemetry").json()["count"] == 10

    replay = client.post(
        "/api/v1/replays",
        json={"deployment_id": "airport-simulation-01", "scenario": "connectivity-loss", "speed": 10.0, "seed": 42},
    )
    assert replay.status_code == 200
    body = replay.json()
    assert body["isolated_environment"] == "simulation-sandbox"
    assert body["regression_status"] == "PASS"
    assert client.get(f"/api/v1/replays/{body['replay_id']}").status_code == 200
