import React, { useEffect, useState } from "react";

interface PipelineHealth {
  processed_total: number;
  duplicates_dropped: number;
  gateway: { status: string; events_ingested: number };
}

export function App() {
  const [health, setHealth] = useState<PipelineHealth | null>(null);
  const [vehicles, setVehicles] = useState<string[]>([]);
  const [alertsCount, setAlertsCount] = useState<number>(0);

  useEffect(() => {
    const base = (import.meta as any).env?.VITE_API_URL || "http://localhost:8000";
    fetch(`${base}/api/v1/pipelines/health`).then((r) => r.json()).then(setHealth).catch(() => {});
    fetch(`${base}/api/v1/vehicles`).then((r) => r.json()).then((d) => setVehicles(d.vehicles || [])).catch(() => {});
    fetch(`${base}/api/v1/alerts`).then((r) => r.json()).then((d) => setAlertsCount(d.count || 0)).catch(() => {});
  }, []);

  return (
    <main style={{ fontFamily: "system-ui, sans-serif", padding: "24px", maxWidth: "1080px", margin: "0 auto" }}>
      <h1>Autonomy Cloud — Operations Dashboard</h1>
      <section style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "16px", marginTop: "16px" }}>
        <div style={{ border: "1px solid #ddd", borderRadius: "8px", padding: "16px" }}>
          <strong>Gateway Status</strong>
          <p>{health?.gateway?.status ?? "CONNECTING"}</p>
        </div>
        <div style={{ border: "1px solid #ddd", borderRadius: "8px", padding: "16px" }}>
          <strong>Active Vehicles</strong>
          <p>{vehicles.length}</p>
        </div>
        <div style={{ border: "1px solid #ddd", borderRadius: "8px", padding: "16px" }}>
          <strong>Events Processed</strong>
          <p>{health?.processed_total ?? 0}</p>
        </div>
        <div style={{ border: "1px solid #ddd", borderRadius: "8px", padding: "16px" }}>
          <strong>Active Alerts</strong>
          <p>{alertsCount}</p>
        </div>
      </section>
    </main>
  );
}

export default App;
