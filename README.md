# autonomy-cloud-infrastructure-platform

**Autonomy Cloud** — Production-oriented edge-to-cloud infrastructure for autonomous fleets, featuring resilient telemetry ingestion, Kafka streaming, gRPC services, Kubernetes, AWS data infrastructure, deterministic simulation replay, automated provisioning, and real-time observability.

## System Architecture

```mermaid
flowchart LR
    SIM["Autonomous Fleet Simulator"] --> EDGE["Edge Data Collector<br/>(SQLite Persistent Buffer)"]
    EDGE -->|"gRPC + mTLS"| GW["gRPC Telemetry Gateway"]
    GW --> KAFKA["Apache Kafka<br/>(Partitioned by vehicle_id)"]
    KAFKA --> PROC["Stream Processing Service<br/>(Idempotent Deduplication)"]
    KAFKA --> DL["Data Lake Ingestion<br/>(S3 Raw/Validated/Curated)"]
    PROC --> API["Fleet Operations API<br/>(FastAPI)"]
    API --> UI["Operations Dashboard<br/>(React + TypeScript)"]
    DL --> REPLAY["Simulation Replay Engine<br/>(Isolated Sandbox)"]
    GW --> OBS["Prometheus / OpenTelemetry<br/>& Grafana"]
    PROC --> OBS
```

## AWS Cloud Infrastructure

```mermaid
flowchart TB
    EDGE["Simulated On-Premises Edge"] -->|"mTLS / Private Link"| NLB["AWS Network Load Balancer"]
    NLB --> EKS["Amazon EKS<br/>(gRPC Gateway + Stream Processors + Fleet API)"]
    EKS --> MSK["Amazon MSK (Kafka)"]
    EKS --> RDS["Amazon RDS / TimescaleDB"]
    EKS --> REDIS["ElastiCache Redis"]
    EKS --> S3["Amazon S3 Data Lake (KMS)"]
    S3 --> GLUE["AWS Glue + Athena"]
    EKS --> MON["CloudWatch + Prometheus + Grafana"]
```

## Quickstart (Local Verification)

```bash
pip install -e ".[dev]"
pytest tests/ -v
python -m scripts.run_demo
uvicorn services.fleet-api.src.main:app --host 0.0.0.0 --port 8000
```

## Key Engineering Highlights

- **At-Least-Once + Idempotent Pipeline**: SQLite persistent edge buffering survives network outages and restarts; gateway issues durable acks only after broker publish; stream processor deduplicates by `event_id` and resolves out-of-order packets by `sequence_number`.
- **Isolated Simulation Replay**: Replays historical fleet telemetry in a dedicated sandbox broker/processor without touching production topics.
- **Infrastructure as Code & GitOps**: Modular Terraform (`infrastructure/terraform/`), alternative CloudFormation (`infrastructure/cloudformation/`), Kubernetes Deployment/HPA/PDB (`kubernetes/base/`), ArgoCD (`gitops/argocd/`), GitHub Actions, and `Jenkinsfile`.
- **Staff-Level Documentation**: 12 Architecture Decision Records ([ADR-001-to-012.md](docs/adr/ADR-001-to-012.md)) and operational runbooks ([edge-outage-and-lag.md](docs/runbooks/edge-outage-and-lag.md)).
