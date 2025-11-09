# Data Flow
Telemetry travels from simulated sensors through ingestion to dashboards and the optional blockchain anchor.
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

# Sequence - Publish Telemetry
This sequence illustrates how simulated telemetry is ingested and surfaced by the dashboard.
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

# Sequence - Daily Hash Commit
This sequence shows a scheduled job hashing alerts and pushing proofs to Polygon Amoy.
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

# Deployment
This deployment view groups services by environment boundaries and external dependencies.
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
