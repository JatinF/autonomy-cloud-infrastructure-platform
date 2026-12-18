"""S3-compatible partitioned Data Lake writer (raw/validated/curated/simulation/quarantine)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from shared.observability.metrics import GLOBAL_METRICS


class DataLakeWriter:
    """Writes date- and deployment-partitioned telemetry layers locally (S3-compatible layout)."""

    def __init__(self, root_dir: str | Path = "data/lake") -> None:
        self.root_dir = Path(root_dir)

    def write_records(
        self,
        layer: str,
        dataset: str,
        deployment_id: str,
        date_str: str,
        records: list[dict[str, Any]],
        simulate_failure: bool = False,
    ) -> Path:
        if simulate_failure:
            GLOBAL_METRICS.inc("data_lake_write_failures_total", 1.0)
            raise IOError("Simulated S3 transient write failure")

        part_dir = self.root_dir / layer / dataset / f"deployment={deployment_id}" / f"date={date_str}"
        part_dir.mkdir(parents=True, exist_ok=True)
        out_file = part_dir / "part-00000.jsonl"
        with out_file.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec) + "\n")
        return out_file

    def read_layer(self, layer: str, dataset: str) -> list[dict[str, Any]]:
        base = self.root_dir / layer / dataset
        if not base.exists():
            return []
        rows: list[dict[str, Any]] = []
        for f in sorted(base.rglob("*.jsonl")):
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rows.append(json.loads(line))
        return rows
