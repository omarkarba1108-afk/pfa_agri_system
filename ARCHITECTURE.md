# Smart Agriculture Platform Architecture

## Executive Overview
Telemetry for the olive plots now flows end-to-end inside Docker Compose: the simulator emits CSV payloads, the MQTT→HTTP bridge posts them to FastAPI, and validated readings land in SQLite before being surfaced by the Streamlit dashboard. Every high-risk alert is hashed with SHA-256 and persisted in `alerts.notes`, and when `WEB3_RPC_URL`, `PRIVATE_KEY`, and `CONTRACT_ADDRESS` point to a funded Polygon Amoy wallet, the same digest is anchored on-chain with the returned `tx_hash`. The stack has been exercised with `docker compose up -d`, `docker compose exec api pytest -q` (2 tests), `/health` probes, `/latest` polling from the SIM container, and manual high `risk_score` submissions that create alerts containing `notes=0x…` and `tx_hash=null` when keys are absent.

## Component Map
| Component | Key responsibilities | Implementation | Interfaces |
| --- | --- | --- | --- |
| Simulation & load generation | Produce diurnal telemetry and feed the platform continuously for demos. | `olive_simulator.py`, `scripts/feed_sim_to_api.py`, `sim` service | HTTP `POST /ingest`; MQTT topic `farm/olive/telemetry`; CSV exports. |
| MQTT→API bridge | Subscribe to telemetry, parse CSV safely, retry with exponential backoff, support `--dry-run`, log in structured form, and respect env-driven endpoints. | `workers/mqtt_ingestor.py`, `worker` service | Env `MQTT_HOST`, `MQTT_PORT`, `MQTT_TOPIC`, `API_BASE`, `API_KEY`; MQTT client → HTTP `POST /ingest`. |
| FastAPI service | Validate payloads via Pydantic bounds, flag anomalies, persist telemetry and alerts, hash alerts, and optionally call `recordEvent`. | `api/main.py`, `api/schemas.py`, `api/blockchain.py` | `/health`, `/ingest`, `/latest`, `/alerts`; SQLAlchemy ORM; optional Polygon RPC. |
| Storage & ORM | Keep telemetry/alerts durable on a named Docker volume mounted at `/data/pfa.db`. | `api/database.py`, SQLite | Tables `telemetry`, `alerts`; `alerts.notes` stores the SHA-256 digest even when no tx is mined. |
| Dashboard | Poll `/latest` + `/alerts` for live telemetry, render charts, and offer manual injects at http://localhost:8501. | `dashboard/app.py`, `dashboard` service | HTTP GETs to API; optional POST helper for demos. |
| Blockchain anchor | Generate canonical hashes and submit `recordEvent` whenever Amoy credentials and POL funds are provided; otherwise return the digest only. | `api/blockchain.py`, `blockchain/` Hardhat workspace | Env `WEB3_RPC_URL`, `PRIVATE_KEY`, `CONTRACT_ADDRESS`, optional `WALLET_ADDRESS`; uses SHA-256 fallback. |
| Docker Compose & ops | Wire hot-reload source mounts, healthchecks, and the shared `pfa_data` volume across services. | `docker-compose.yml`, `docker-compose.override.yml` | Services `api`, `dashboard`, `worker`, `sim`; healthchecks hitting `/health` and the dashboard root. |
| Tests | Execute containerized FastAPI tests (2) to guard basic ingest behavior. | `docker compose exec api pytest -q` | Container-local pytest; extendable for CI. |

## Data Flow Diagram
```mermaid
graph TD
    SIM["Simulator & SIM service\n(olive_simulator.py / feed_sim_to_api.py)"]
    MQTT["MQTT Broker\n(farm/olive/telemetry)"]
    WORKER["workers/mqtt_ingestor.py"]
    API["FastAPI service\n(api/main.py)"]
    DB[("SQLite @ /data/pfa.db\npfa_data volume")]
    DASH["Streamlit dashboard\n(dashboard/app.py)"]
    CHAIN["Polygon Amoy\nrecordEvent()"]

    SIM -->|CSV publish| MQTT
    SIM -->|HTTP POST /ingest| API
    MQTT -->|topic message| WORKER
    WORKER -->|JSON POST /ingest| API
    API -->|Telemetry rows| DB
    API -->|Alerts + hashes| DB
    DB --> DASH
    API -->|Digest + tx_hash| CHAIN
    DASH -->|Poll /latest & /alerts| API
```

## Sequence: Publish Telemetry
```mermaid
sequenceDiagram
    participant Sim as Simulator/SIM
    participant Broker as MQTT Broker
    participant Worker as MQTT Worker
    participant API as FastAPI API
    participant DB as SQLite (/data/pfa.db)
    participant Dash as Dashboard

    Sim->>Broker: Publish CSV (farm/olive/telemetry)
    Broker-->>Worker: Deliver MQTT message
    Worker->>Worker: Parse CSV, validate floats
    Worker->>API: POST /ingest (JSON)
    API->>DB: Insert telemetry + anomaly flag
    API-->>Worker: 200 OK
    Dash->>API: Poll /latest and /alerts
    API-->>Dash: Fresh telemetry + alerts
```

## Sequence: Blockchain Anchor (with fallback)
```mermaid
sequenceDiagram
    participant API as FastAPI API
    participant Hasher as SHA-256 Hasher
    participant Polygon as Polygon Amoy
    participant DB as SQLite (/data/pfa.db)
    participant Dash as Dashboard

    API->>Hasher: Build digest(plot_id, timestamp, risk_score)
    Hasher-->>API: 0x… SHA-256
    alt WEB3_RPC_URL & PRIVATE_KEY & CONTRACT_ADDRESS & funded wallet
        API->>Polygon: recordEvent(digest, plot, ts, risk_bps)
        Polygon-->>API: tx_hash
        API->>DB: Persist digest + tx_hash in alerts
    else Fallback path
        API->>DB: Persist digest in alerts.notes, tx_hash = null
    end
    Dash->>API: GET /alerts
    API-->>Dash: notes=0x… digest, optional tx_hash
```

## API Endpoints (examples)
| Method | Path | Description | Example |
| --- | --- | --- | --- |
| GET | `/health` | Container healthcheck consumed by Docker. | `curl http://localhost:8000/health` |
| POST | `/ingest` | Accepts `TelemetryIn` (bounded via Pydantic) and returns `TelemetryOut` with `anomaly`. | See sample below. |
| GET | `/latest?n=50` | Returns up to the last `n` telemetry rows in ascending order. | `curl http://localhost:8000/latest?n=25` |
| GET | `/alerts?n=50` | Returns recent alerts with `notes` (digest) and optional `tx_hash`. | `curl http://localhost:8000/alerts` |

Example ingestion:
```bash
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{"timestamp":"2025-11-10T21:55:00Z","plot_id":"OLIVE-42","temp_c":33.4,"rh_pct":71.2,"risk_score":0.72}'
```

## Database Schema
### `telemetry`
| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK | Auto-increment row id. |
| `timestamp` | TEXT | ISO-8601 timestamp supplied by simulator/sensors. |
| `plot_id` | TEXT | Plot code (1–64 chars). |
| `temp_c` | REAL | -40 → 80 bounds enforced by Pydantic. |
| `rh_pct` | REAL | 0 → 100 bounds. |
| `risk_score` | REAL | 0 → 1 bounds. |
| `anomaly` | BOOLEAN | Derived risk/threshold flag. |

### `alerts`
| Column | Type | Notes |
| --- | --- | --- |
| `id` | INTEGER PK | Auto-increment row id. |
| `timestamp` | TEXT | Mirrors triggering telemetry timestamp. |
| `plot_id` | TEXT | Plot code for alert correlation. |
| `risk_score` | REAL | Risk observed when alert fired. |
| `tx_hash` | TEXT NULL | Polygon transaction hash when `recordEvent` succeeds; `null` while waiting for faucet funds. |
| `notes` | TEXT NULL | Always stores the SHA-256 digest (`0x…`) so traceability exists even off-chain. |

## Deployment
- `docker compose up -d` builds and starts `api`, `dashboard`, `worker`, and `sim` with source mounted for live reload.
- `docker-compose.override.yml` binds the named volume `pfa_data` to `/data` inside containers, and `.env` sets `DATABASE_URL=sqlite:////data/pfa.db`, so SQLite lives outside the mutable worktree.
- Healthchecks in `docker-compose.yml` probe `/health` and the dashboard root so dependent services wait for readiness.
- Smoke test: after the stack is healthy, `curl http://localhost:8000/latest` shows SIM-fed data, and the dashboard consumes the same feed.
- Run `docker compose exec api pytest -q` to execute the 2 FastAPI tests in-container.

## Ops Notes
- **Environment variables**: MQTT worker uses `MQTT_HOST`, `MQTT_PORT`, `MQTT_TOPIC`, `API_BASE`, `API_KEY`; the API honors `DATABASE_URL`, `LOG_LEVEL`, and blockchain keys `WEB3_RPC_URL`, `PRIVATE_KEY`, `CONTRACT_ADDRESS`, `WALLET_ADDRESS`.
- **Worker behavior**: `workers/mqtt_ingestor.py --dry-run` logs parsed JSON without hitting the API, and exponential reconnect/backoff keeps it resilient to broker outages.
- **Structured logging**: All services log to STDOUT with key/value pairs, simplifying `docker compose logs -f worker|api` triage.
- **Health & monitoring**: Compose healthchecks plus `/health` and `/alerts` endpoints provide quick liveness checks; add `watch -n 2 curl -s http://localhost:8000/alerts` for terminal monitoring.
- **Blockchain config**: Without funded keys the API still produces hashes; once faucet POL is available, supply the env vars and restart `api` to enable full anchoring.

## Gaps & Next Steps
- Harden the MQTT consumer (QoS > 0, dead-letter handling, and persisted checkpoints) before exposing it to unreliable networks.
- Add authentication and rate limiting on FastAPI (e.g., API keys or OAuth plus FastAPI dependencies) so `/ingest` is not anonymous.
- Introduce CI (GitHub Actions) to run `docker compose exec api pytest -q`, lint, and markdownlint on every push.
- Enable full on-chain anchoring once POL faucet funds arrive, including alerting on failed Amoy submissions.
