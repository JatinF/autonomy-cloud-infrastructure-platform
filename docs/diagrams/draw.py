"""Architecture diagrams for this repository: python docs/diagrams/draw.py

Writes sketch-*.svg next to this file. Edit the specs here, never the SVGs.
"""

from pathlib import Path

from sketch import write_all

OUT = Path(__file__).resolve().parent

DIAGRAMS = {
    "sketch-architecture": {
        "title": "Autonomy Cloud: what runs, and what is only declared",
        "subtitle": "Solid boxes run in one Python process with simulated vehicles. "
        "Dashed boxes are manifests and IaC that have not been applied.",
        "rows": [
            {
                "label": "Edge (simulated)",
                "color": "gray",
                "chain": True,
                "boxes": [
                    (
                        "sim",
                        "Fleet simulator",
                        "seeded · 20 vehicles\n8% duplicates · 5% swaps",
                        "white",
                    ),
                    (
                        "ros",
                        "ROS 2 bridge",
                        "topic and QoS mapping\nMCAP-framed recording",
                        "white",
                    ),
                    (
                        "edge",
                        "Edge collector",
                        "SQLite buffer\nbackoff + jitter",
                        "yellow",
                    ),
                ],
            },
            {
                "label": "Ingest and process (in-process)",
                "color": "blue",
                "chain": True,
                "boxes": [
                    (
                        "gw",
                        "Telemetry gateway",
                        "client name allowlist\nschema check · ack",
                        "blue",
                    ),
                    (
                        "bus",
                        "Partitioned broker",
                        "Kafka-shaped, in memory\nkeyed by vehicle_id",
                        "blue",
                    ),
                    (
                        "proc",
                        "Stream processor",
                        "event_id dedupe\nsequence-ordered state",
                        "blue",
                    ),
                    (
                        "lake",
                        "Data lake writer",
                        "S3 layout on local disk\nJSONL partitions",
                        "green",
                    ),
                ],
            },
            {
                "groups": [
                    {
                        "label": "Rejected",
                        "color": "red",
                        "frac": 0.7,
                        "boxes": [
                            ("dlq", "Dead-letter topic", "invalid schema", "red")
                        ],
                    },
                    {
                        "label": "Operate and replay",
                        "color": "green",
                        "frac": 2.3,
                        "cols": 3,
                        "boxes": [
                            ("api", "Fleet API", "FastAPI · /metrics", "green"),
                            ("ota", "OTA manager", "canary · rollback", "green"),
                            (
                                "replay",
                                "Replay engine",
                                "separate sandbox broker\nSHA-256 state digest",
                                "purple",
                            ),
                        ],
                    },
                ]
            },
            {
                "label": "Declared, not deployed",
                "color": "gray",
                "fill": "white",
                "dash": "6 5",
                "boxes": [
                    ("msk", "Kafka / MSK", "compose service"),
                    ("grpc", "gRPC + mTLS", "proto contract only"),
                    ("k8s", "Kubernetes", "Deployment · HPA · PDB"),
                    ("tf", "Terraform · CFN", "VPC and S3 modules"),
                    ("obs", "Prometheus · Grafana", "config and dashboard"),
                ],
            },
        ],
        "edges": [
            ("edge", "gw", "batches"),
            ("gw", "dlq", "invalid"),
            ("proc", "api"),
            ("lake", "replay"),
        ],
        "notes": [
            "Recorded demo: 1,078 events, 539 buffered during the outage, 0 lost, "
            "78 duplicates dropped (benchmarks/results/local_demo_benchmark.json).",
        ],
    },
}

if __name__ == "__main__":
    write_all(DIAGRAMS, OUT)
