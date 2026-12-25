"""Typed platform configuration."""

from __future__ import annotations

import os

from pydantic import BaseModel


class PlatformSettings(BaseModel):
    env: str = os.getenv("AUTONOMY_ENV", "local")
    kafka_bootstrap: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
    edge_buffer_path: str = os.getenv("EDGE_BUFFER_DB_PATH", "data/edge_buffer.sqlite3")
    edge_buffer_max_bytes: int = int(os.getenv("EDGE_BUFFER_MAX_BYTES", "104857600"))
    data_lake_root: str = os.getenv("DATA_LAKE_ROOT", "data/lake")
    mtls_enabled: bool = os.getenv("MTLS_ENABLED", "false").lower() == "true"
