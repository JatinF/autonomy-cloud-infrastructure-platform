# Operational Runbook: Edge Connectivity Outage & Kafka Consumer Lag

## 1. Edge Collector Buffer Growth (`EdgeBufferPressureHigh`)
1. Check `edge_buffer_utilization_bytes` and `edge_reconnection_total` in Grafana/Prometheus.
2. Verify gateway reachability (`/ready` and gRPC port `50051`) and mTLS certificate validity.
3. Confirm SQLite disk-pressure retention policy is active; do not delete unacknowledged buffer files manually unless disk exhaustion is imminent.

## 2. Kafka Consumer Lag (`HighKafkaConsumerLag`)
1. Inspect `kafka_consumer_lag` and `pipeline_processing_errors_total`.
2. Check DLQ topic (`fleet.telemetry.dlq`) for schema-mismatch spikes.
3. Scale `stream-processor` replicas (up to partition count) and verify downstream TimescaleDB/S3 write latency.
