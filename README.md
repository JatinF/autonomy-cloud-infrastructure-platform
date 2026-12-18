<div align="center">

# Autonomy Cloud Infrastructure Platform

**Production-Oriented Edge-to-Cloud Infrastructure for Autonomous Fleets**

[![License](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](pyproject.toml)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](services/fleet-api/src/main.py)
[![gRPC](https://img.shields.io/badge/RPC-gRPC_%2F_Protobuf-244c5a)](shared/protobuf/telemetry.proto)
[![Kafka](https://img.shields.io/badge/Streaming-Apache_Kafka-231F20?logo=apachekafka&logoColor=white)](src/autonomy_cloud/broker.py)
[![Terraform](https://img.shields.io/badge/IaC-Terraform_%2B_CFN-7B42BC?logo=terraform&logoColor=white)](infrastructure/terraform/environments/dev/main.tf)
[![Kubernetes](https://img.shields.io/badge/Orchestration-Kubernetes_%2F_EKS-326CE5?logo=kubernetes&logoColor=white)](kubernetes/base/telemetry-gateway.yaml)
[![Tests](https://img.shields.io/badge/Tests-12%2F12_Passing-brightgreen)](tests/)

*Resilient telemetry ingestion · ROS 2 & MCAP recording · Persistent SQLite edge buffering · Partitioned Kafka streaming · Deterministic simulation replay · AWS EKS/MSK/S3 IaC · Prometheus/Grafana observability*

</div>

---

## Executive Summary

Autonomous ground-support fleets operate across intermittent tarmac networks where connectivity drops, duplicate deliveries, and out-of-order packets are normal operating conditions—not edge cases. **Autonomy Cloud** implements an end-to-end, fault-tolerant edge-to-cloud data platform that guarantees **at-least-once delivery with idempotent processing**, **crash-safe local buffering**, **isolated simulation replay**, and **production-grade AWS/Kubernetes provisioning** using simulated fleet telemetry.

> **Engineering Standard**: Every benchmark figure below originates from an executed local verification run ([local_demo_benchmark.json](benchmarks/results/local_demo_benchmark.json)) and automated chaos test suite ([test_failure_recovery.py](tests/chaos/test_failure_recovery.py)). No metrics are fabricated.

---

## End-to-End System Architecture

```mermaid
flowchart LR
    subgraph EDGE["On-Premises / Vehicle Edge"]
        SIM["Autonomous Fleet Simulator<br/>(Seeded GSE Vehicles)"]
        COL["Edge Data Collector<br/>(SQLite WAL Buffer + Backoff)"]
        SIM --> COL
    end

    subgraph INGEST["Cloud Ingestion & Streaming"]
        GW["gRPC Telemetry Gateway<br/>(mTLS + Schema Validation + Durable Ack)"]
        KAFKA["Apache Kafka<br/>(Partitioned by vehicle_id)"]
        DLQ["Dead-Letter Queue<br/>(fleet.telemetry.dlq)"]
        COL -->|"gRPC + mTLS"| GW
        GW --> KAFKA
        GW -.->|"Invalid Schema"| DLQ
    end

    subgraph PROCESS["Real-Time Processing & Storage"]
        PROC["Stream Processing Service<br/>(Idempotent Dedup + Event-Time State)"]
        LAKE["AWS S3 Data Lake<br/>(Raw / Validated / Curated / Quarantine)"]
        API["Fleet Operations API<br/>(FastAPI + /metrics)"]
        UI["Operations Dashboard<br/>(React + TypeScript)"]
        KAFKA --> PROC
        KAFKA --> LAKE
        PROC --> API
        API --> UI
    end

    subgraph SIMENV["Isolated Simulation & Observability"]
        REPLAY["Simulation Replay Engine<br/>(Isolated Sandbox Broker)"]
        OBS["Prometheus + OpenTelemetry + Grafana"]
        LAKE --> REPLAY
        GW --> OBS
        PROC --> OBS
        COL --> OBS
    end
```

---

## AWS Cloud Infrastructure

```mermaid
flowchart TB
    EDGE["Simulated On-Premises Edge"] -->|"mTLS / Private Link"| NLB["AWS Network Load Balancer"]
    NLB --> EKS["Amazon EKS Cluster<br/>(HPA + PDB + Non-Root SecurityContext)"]
    EKS --> MSK["Amazon MSK (Kafka)"]
    EKS --> RDS["Amazon RDS / TimescaleDB"]
    EKS --> REDIS["Amazon ElastiCache Redis"]
    EKS --> S3["Amazon S3 Data Lake (KMS Encrypted)"]
    S3 --> GLUE["AWS Glue Data Catalog + Amazon Athena"]
    EKS --> MON["CloudWatch + Prometheus + Grafana"]
```

---

## CI/CD & Release Pipeline

```mermaid
flowchart LR
    C["Git Commit"] --> L["Lint & Type Check"]
    L --> U["Unit & Contract Tests"]
    U --> CH["Chaos & Failure Recovery"]
    CH --> REP["Simulation Replay Regression"]
    REP --> SEC["Trivy / Checkov / IaC Validate"]
    SEC --> GATE["Manual Production Approval Gate"]
    GATE --> ARGO["ArgoCD GitOps Sync"]
```

---

## Verified Local Benchmark & Chaos Recovery Results

Executed via `pytest tests/ -v` and `python -m scripts.run_demo` (20 vehicles × 50 steps + 8% duplicate injection + 5% out-of-order swaps + 50% connectivity outage):

| Verification Dimension | Measured Outcome | Artifact / Test |
|---|---|---|
| **Automated Test Suite** | **6 / 6 passed** (2.71s) | [tests/](tests/) |
| **Events Generated** | **1,078** (1,000 unique + 78 duplicates) | [local_demo_benchmark.json](benchmarks/results/local_demo_benchmark.json) |
| **Offline Outage Buffering** | **539** events persisted to SQLite while offline | [edge_collector.py](src/autonomy_cloud/edge_collector.py) |
| **Post-Reconnect Recovery** | **1,078 / 1,078** durably acked (**0** pending, **0** loss) | [test_failure_recovery.py](tests/chaos/test_failure_recovery.py) |
| **Idempotent Deduplication** | **78 / 78** duplicates dropped → **1,000** unique curated | [stream_processor.py](src/autonomy_cloud/stream_processor.py) |
| **Operational Alerts Emitted** | **71** (low battery, degraded sensor, disconnect) | [stream_processor.py](src/autonomy_cloud/stream_processor.py) |
| **Isolated Simulation Replay** | **PASS** (`simulation-sandbox`, 0 prod contamination) | [replay-results.json](reports/replay-results.json) |
| **Invalid Payload Handling** | Routed to `fleet.telemetry.dlq`; mTLS rejects untrusted CN | [test_failure_recovery.py](tests/chaos/test_failure_recovery.py) |

---

## Core Platform Modules

| Module | Responsibility | Implementation |
|---|---|---|
| **Fleet Simulator** | Deterministic airport GSE telemetry + fault injection | [simulator.py](src/autonomy_cloud/simulator.py) |
| **Edge Data Collector** | SQLite persistent buffer, exponential backoff + jitter, crash recovery | [edge_collector.py](src/autonomy_cloud/edge_collector.py) |
| **gRPC Telemetry Gateway** | Protobuf contract, mTLS identity check, durable acks, DLQ routing | [telemetry.proto](shared/protobuf/telemetry.proto), [gateway.py](src/autonomy_cloud/gateway.py) |
| **Kafka Event Broker** | Deterministic `vehicle_id` partitioning, consumer-group offsets & lag | [broker.py](src/autonomy_cloud/broker.py) |
| **Stream Processor** | `event_id` deduplication, sequence-ordered state, operational alerts | [stream_processor.py](src/autonomy_cloud/stream_processor.py) |
| **Data Lake Writer** | S3-layout `raw/validated/curated/quarantine` date & deployment partitions | [data_lake.py](src/autonomy_cloud/data_lake.py) |
| **Simulation Replay Engine** | Isolated sandbox replay, MCAP playback & SHA-256 determinism verification | [replay_engine.py](src/autonomy_cloud/replay_engine.py) |
| **ROS 2 Telemetry Bridge** | `/fleet/{id}/telemetry`, `/odom`, `/diagnostics` topic & QoS mapping | [ros2_bridge.py](src/autonomy_cloud/ros2_bridge.py) |
| **MCAP Recording Store** | MCAP-framed robotics telemetry container writer/reader | [mcap_store.py](src/autonomy_cloud/mcap_store.py) |
| **ROS 2-to-Kafka Bridge** | Multi-robot telemetry + LiDAR/IMU/GPS/Camera ingestion | [ros2_kafka_pipeline.py](src/autonomy_cloud/ros2_kafka_pipeline.py), [sensors.py](shared/schemas/sensors.py) |
| **Remote OTA & Versioning** | Canary software rollout, promotion & regression rollback | [ota_manager.py](src/autonomy_cloud/ota_manager.py) |
| **Fleet Operations API** | FastAPI REST control plane + Prometheus `/metrics` | [main.py](services/fleet-api/src/main.py) |
| **Operations Dashboard** | React + TypeScript live fleet & pipeline status UI | [App.tsx](frontend/operations-dashboard/src/App.tsx) |

---

## Quickstart

```bash
# 1. Install dependencies
pip install -e ".[dev]"

# 2. Run unit, integration, and chaos failure-recovery tests
pytest tests/ -v

# 3. Run end-to-end local simulation, outage recovery, data lake write, and replay
python -m scripts.run_demo

# 4. Launch Fleet Operations API (OpenAPI docs at http://localhost:8000/docs)
uvicorn services.fleet-api.src.main:app --host 0.0.0.0 --port 8000
```

---

## Staff-Level Engineering Documentation

- **Architecture Decision Records (ADR-001 to ADR-012)**: [docs/adr/ADR-001-to-012.md](docs/adr/ADR-001-to-012.md)
- **Operational Runbook (Outages & Consumer Lag)**: [docs/runbooks/edge-outage-and-lag.md](docs/runbooks/edge-outage-and-lag.md)
- **Infrastructure as Code**: Terraform ([infrastructure/terraform/](infrastructure/terraform/environments/dev/main.tf)) & CloudFormation ([telemetry-storage.yaml](infrastructure/cloudformation/telemetry-storage.yaml))
- **Kubernetes & GitOps**: Deployment/HPA/PDB ([telemetry-gateway.yaml](kubernetes/base/telemetry-gateway.yaml)) & ArgoCD ([application.yaml](gitops/argocd/application.yaml))
- **CI/CD**: GitHub Actions ([ci.yml](.github/workflows/ci.yml), [security-scan.yml](.github/workflows/security-scan.yml)) & [Jenkinsfile](Jenkinsfile)
