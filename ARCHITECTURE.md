# Intelligent Agricultural System - Technical Brief

## Executive Overview
The repository implements an end-to-end smart agriculture prototype where synthetic telemetry is generated in [olive_simulator.py](olive_simulator.py), pushed through MQTT or HTTP feeder scripts, ingested by a FastAPI service ([api/main.py](api/main.py)), persisted to SQLite, surfaced via a Streamlit dashboard ([dashboard/app.py](dashboard/app.py)), and optionally notarized on Polygon via Hardhat tooling ([blockchain](blockchain)). Each subsystem is intentionally decoupled so real sensor firmware, alternative brokers, or production databases can replace the provided examples without rewriting downstream consumers.

Today the solution operates as a developer sandbox: HTTP scripts bypass MQTT, blockchain anchors are stubbed, and the AI directory is empty. Authentication, alert escalation, and observability are also absent, so production-readiness relies on the action plan below.

## File Inventory (Feature <-> Language)
| Feature | Language(s) | Files |
| --- | --- | --- |
| Sensor simulator & feeders | Python | [olive_simulator.py](olive_simulator.py)<br>[scripts/feed_sim_to_api.py](scripts/feed_sim_to_api.py)<br>[scripts/stream_excel_to_api.py](scripts/stream_excel_to_api.py) |
| FastAPI ingest & persistence | Python | [api/main.py](api/main.py)<br>[api/database.py](api/database.py)<br>[api/schemas.py](api/schemas.py)<br>[api/blockchain.py](api/blockchain.py)<br>[list_routes.py](list_routes.py) |
| Dashboard & traceability UI | Python / Streamlit / Solidity | [dashboard/app.py](dashboard/app.py)<br>[dashboard/Traceability.sol](dashboard/Traceability.sol) |
| Blockchain & Hardhat layer | Solidity / TypeScript / Node | [blockchain/contracts/TelemetryTrace.sol](blockchain/contracts/TelemetryTrace.sol)<br>[blockchain/scripts/deploy.ts](blockchain/scripts/deploy.ts)<br>[blockchain/hardhat.config.ts](blockchain/hardhat.config.ts)<br>[blockchain/package.json](blockchain/package.json) |
| Data assets | SQLite / Excel | [pfa.db](pfa.db)<br>[data/olive_sim_data.xlsx](data/olive_sim_data.xlsx) |
| Configuration & dependencies | Text | [.env.example](.env.example)<br>[requirements.txt](requirements.txt)<br>[polygon api.txt](polygon api.txt) |
| AI/ML placeholder | Python (empty) | [ai/](ai) |

## Component Map
| Name | Purpose | Key Files | Interfaces |
| --- | --- | --- | --- |
| Simulator & Feeder CLI | Generates diurnal olive telemetry and forwards it toward the platform via CSV, MQTT, or HTTP. | [olive_simulator.py](olive_simulator.py), [scripts/feed_sim_to_api.py](scripts/feed_sim_to_api.py), [scripts/stream_excel_to_api.py](scripts/stream_excel_to_api.py) | MQTT topic `farm/olive/telemetry`, HTTP `POST /ingest`, CSV exports. |
| MQTT Broker (external) | Decouples sensors from ingestion services; currently assumed external (e.g., Mosquitto). | _External dependency_ | Accepts `farm/olive/telemetry` publishes; consumers subscribe and translate to HTTP/DB writes. |
| FastAPI ingest & alert service | Validates telemetry, flags anomalies, persists rows, and creates alert records when high risk is detected. | [api/main.py](api/main.py), [api/schemas.py](api/schemas.py) | REST (`/health`, `/ingest`, `/latest`, `/alerts`), optional blockchain hook via `record_event`. |
| SQLite persistence | Stores telemetry history and alert metadata. | [api/database.py](api/database.py), [pfa.db](pfa.db) | SQLAlchemy ORM sessions, file-backed SQLite connection string `sqlite:///./pfa.db`. |
| Streamlit dashboard | Displays live telemetry/alerts and offers a test injector + QR traceability link. | [dashboard/app.py](dashboard/app.py) | HTTP GETs to API, optional POST /ingest for debugging, QR pointing at `/alerts`. |
| Blockchain anchor layer | Hardhat project plus lightweight contract for logging alert hashes to Polygon Amoy. | [blockchain/contracts/TelemetryTrace.sol](blockchain/contracts/TelemetryTrace.sol), [blockchain/scripts/deploy.ts](blockchain/scripts/deploy.ts), [api/blockchain.py](api/blockchain.py) | Web3 RPC (Amoy), Hardhat deploy/verify tasks, FastAPI `record_event` hook that returns hashes + tx receipts. |
| ML/Risk scoring service (future) | Placeholder for advanced models that enrich or override rule-based risk. | [ai/](ai) | Planned batch/online scoring via DB pulls or REST/gRPC once implemented. |

### Blockchain Anchor Layer
[api/blockchain.py](api/blockchain.py) now computes a deterministic SHA-256 hash of every anomalous reading and, when Web3 credentials are present (`WEB3_RPC_URL`, `PRIVATE_KEY`, `CONTRACT_ADDRESS`), submits it to [TelemetryTrace.sol](blockchain/contracts/TelemetryTrace.sol) via `recordEvent(bytes32 payloadHash, string plotId, uint64 timestamp, uint16 riskBps)`. The function returns both the Polygon transaction hash (if available) and the off-chain digest so `/ingest` can persist the digest in `alerts.notes`, giving the dashboard immediate traceability even when Polygon is offline.

## API & Topics
### MQTT Topics
| Topic | Producer | Consumer | Notes |
| --- | --- | --- | --- |
| `farm/olive/telemetry` | [olive_simulator.py](olive_simulator.py) when run with `--mode mqtt` | External worker (not yet implemented) that should translate MQTT frames into HTTP/DB writes | Payload is a comma-separated string in the order `timestamp,plot_id,temp_c,rh_pct,heat_stress,cold_stress,disease_risk,risk_score,label_anomaly`.

Parsed example payload (the simulator actually sends CSV; JSON shown for clarity):
```json
{
  "timestamp": "2025-11-04T09:30:00.123456",
  "plot_id": "OLIVE_PLOT_A",
  "temp_c": 31.8,
  "rh_pct": 62.5,
  "heat_stress": 0,
  "cold_stress": 0,
  "disease_risk": 0,
  "risk_score": 0.0,
  "label_anomaly": 0
}
```

### REST API
All endpoints live in [api/main.py](api/main.py); schemas are defined in [api/schemas.py](api/schemas.py).

`GET /health` - readiness probe.
```json
{"status": "ok"}
```

`POST /ingest` - accepts telemetry rows, computes anomaly flag, writes telemetry and optional alert.
```json
// Request
{
  "timestamp": "2025-11-04T09:45:00Z",
  "plot_id": "OLIVE_PLOT_A",
  "temp_c": 36.2,
  "rh_pct": 68.0,
  "risk_score": 0.72
}
```
```json
// Response (TelemetryOut)
{
  "timestamp": "2025-11-04T09:45:00Z",
  "plot_id": "OLIVE_PLOT_A",
  "temp_c": 36.2,
  "rh_pct": 68.0,
  "risk_score": 0.72,
  "id": 1287,
  "anomaly": true
}
```

`GET /latest?n=50` - returns the newest `n` telemetry rows in chronological order.
```json
[
  {
    "timestamp": "2025-11-04T09:30:00Z",
    "plot_id": "OLIVE_PLOT_A",
    "temp_c": 32.1,
    "rh_pct": 70.4,
    "risk_score": 0.55,
    "id": 1286,
    "anomaly": false
  },
  {
    "timestamp": "2025-11-04T09:45:00Z",
    "plot_id": "OLIVE_PLOT_A",
    "temp_c": 36.2,
    "rh_pct": 68.0,
    "risk_score": 0.72,
    "id": 1287,
    "anomaly": true
  }
]
```

`GET /alerts?n=50` - returns most recent alert rows (created only when anomalies occur and blockchain hook succeeds/returns).
```json
[
  {
    "id": 44,
    "timestamp": "2025-11-04T09:45:00Z",
    "plot_id": "OLIVE_PLOT_A",
    "risk_score": 0.72,
    "tx_hash": null,
    "notes": null
  }
]
```

### Database Schema
Backed by SQLite via SQLAlchemy models in [api/database.py](api/database.py).

| Table | Columns | Description |
| --- | --- | --- |
| `telemetry` | `id` INTEGER PK, `timestamp` TEXT, `plot_id` TEXT, `temp_c` REAL, `rh_pct` REAL, `risk_score` REAL, `anomaly` BOOLEAN | Stores every ingested row; `anomaly` mirrors rule-based detection logic in `/ingest`. |
| `alerts` | `id` INTEGER PK, `timestamp` TEXT, `plot_id` TEXT, `risk_score` REAL, `tx_hash` TEXT NULL, `notes` TEXT NULL | One row per anomaly; `tx_hash` is set when `record_event` returns a hash from Polygon. |

## Data Flow Diagram
```mermaid
flowchart LR
    subgraph Field Edge
        sim["olive_simulator.py / sensors"]
        mqtt[("MQTT broker\nfarm/olive/telemetry")]
    end
    subgraph Integration Layer
        feeders["Feeder scripts\nfeed_sim_to_api.py / stream_excel_to_api.py"]
        api["FastAPI ingest\napi/main.py"]
        db[("SQLite pfa.db")]
    end
    subgraph Experience & Analytics
        dashboard["Streamlit dashboard\ndashboards/app.py"]
        ml["Future ML service\nai/"]
    end
    subgraph Trust Layer
        blockchain["record_event hook\napi/blockchain.py"]
        polygon["Polygon Amoy\nTelemetryTrace.sol"]
    end
    sim --> mqtt
    sim -->|CSV export| feeders
    mqtt --> feeders
    feeders -->|POST /ingest| api
    api --> db
    db --> dashboard
    api -->|/latest & /alerts| dashboard
    db --> ml
    api -.->|record_event| blockchain -.-> polygon
```

## Sequence Diagrams
### Publish Telemetry
```mermaid
sequenceDiagram
    autonumber
    participant Sim as Simulator
    participant MQTT as MQTT Broker
    participant Feeder as Feeder CLI/Worker
    participant API as FastAPI /ingest
    participant DB as SQLite
    participant UI as Streamlit Dashboard
    Sim->>Sim: generate_point()
    Sim->>MQTT: Publish CSV payload (farm/olive/telemetry)
    Note over Feeder,Sim: feed_sim_to_api.py currently imports the simulator directly when MQTT ingestion is offline.
    Feeder->>Feeder: Parse frame -> build JSON payload
    Feeder->>API: POST /ingest
    API->>DB: Insert telemetry (+alert if anomaly)
    DB-->>API: Telemetry row persisted
    API-->>Feeder: TelemetryOut JSON (anomaly flag)
    UI->>API: GET /latest & /alerts (polling every few seconds)
    API-->>UI: Render-ready JSON for charts/tables
```

### Daily Hash Commit to Polygon
```mermaid
sequenceDiagram
    autonumber
    participant Cron as Scheduler/Job
    participant API as FastAPI + ORM
    participant DB as SQLite
    participant Hardhat as Hardhat/Web3 client
    participant Polygon as Polygon Amoy
    Cron->>API: Invoke alert export (e.g., GET /alerts?n=100)
    API->>DB: Query unresolved alerts
    DB-->>API: Alert batch
    API-->>Cron: Alert JSON payload
    Cron->>Hardhat: Build hash + call recordEvent(plotId,timestamp,riskScaled)
    Hardhat->>Polygon: Submit transaction via RPC
    Polygon-->>Hardhat: Tx hash / receipt
    Hardhat-->>API: Return tx hash (record_event)
    API->>DB: Update alerts.tx_hash so dashboard can display traceability link
```

## Deployment Diagram
```mermaid
flowchart LR
    subgraph Edge Devices
        sim["Simulator CLI / sensor firmware"]
        mqtt[("MQTT broker")]
    end
    subgraph Core Platform (Docker/VM)
        api["FastAPI + Uvicorn"]
        db[("SQLite pfa.db")]
        dash["Streamlit dashboard"]
        job["Hardhat/Node job"]
        ml["Future ML service"]
    end
    subgraph External Services
        polygon["Polygon Amoy"]
        users["Browser users"]
    end
    sim --> mqtt
    sim --> api
    mqtt --> api
    api --> db
    dash --> api
    users --> dash
    job --> api
    job --> polygon
    ml --> db
```

## Codepaths to Know
- [olive_simulator.py](olive_simulator.py) lines 13-89 - diurnal waveform generation, stress heuristics, and MQTT/CSV emitters.
- [scripts/feed_sim_to_api.py](scripts/feed_sim_to_api.py) lines 11-37 - imports the simulator module and continuously POSTs JSON payloads to `/ingest`.
- [scripts/stream_excel_to_api.py](scripts/stream_excel_to_api.py) lines 30-82 - cleans Excel/CSV telemetry, coerces timestamps, and POSTs each row.
- [api/main.py](api/main.py) lines 33-55 - `/ingest`, `/latest`, `/alerts` FastAPI routes plus anomaly rules.
- [api/database.py](api/database.py) lines 13-33 - SQLAlchemy models for `telemetry` and `alerts`, including schema used when `init_db()` runs on startup.
- [api/blockchain.py](api/blockchain.py) lines 25-32 - Web3 client factory and `record_event` stub where Polygon anchoring should occur once env vars are set.
- [dashboard/app.py](dashboard/app.py) lines 33-110 - data fetch helpers, charts, alert table, QR traceability link, and sidebar test injector.

## Gaps & Risks
- No MQTT consumer service; simulators currently bypass the broker, so real sensors cannot yet push data without additional work.
- Authentication, authorization, and rate limiting are absent on every API and dashboard route.
- Secrets (Web3 keys, database URL) rely on `.env` with no vaulting or rotation; `polygon api.txt` contains plaintext hints.
- Blockchain anchoring is disabled (`record_event` returns `None`), so alerts never gain immutable proofs.
- SQLite lacks migrations, retention policies, and concurrency controls needed for multi-worker ingestion.
- Observability is missing (no structured logging, metrics, tracing, or alerting for failed ingests/blockchain submissions).
- UI text shows mojibake characters (encoding issues) and there is no localization or accessibility review.
- AI directory is empty, so no ML-based risk scoring or feedback loop exists yet.

## Action Plan
1. Ship a lightweight ingestion worker that subscribes to `farm/olive/telemetry`, validates frames, and POSTs (or writes directly) to the API with retries.
2. Harden the FastAPI surface: add Pydantic validation on numeric ranges, authentication (API keys or OAuth), structured logging, and rate limiting.
3. Move persistence to PostgreSQL (or TimescaleDB), add Alembic migrations, and implement retention/archival jobs for telemetry.
4. Finish the Polygon integration by implementing signed transactions in `api/blockchain.py`, persisting `tx_hash`, and surfacing links/QRs in the dashboard.
5. Containerize simulator, API, dashboard, and Hardhat job; add docker-compose or Helm charts plus CI to run tests (unit + contract) before deploys.
6. Staff the ML track (under `ai/`): train a classifier on telemetry+alerts, expose it via service or batch job, and feed scores back into `/ingest` for richer decisions.
7. Introduce monitoring/alerting (Prometheus/Grafana or cloud equivalents) to watch ingest latency, anomaly rates, and blockchain submission health.
