# 🌿 Intelligent Agricultural System

End-to-end prototype that streams simulated olive-farm telemetry into FastAPI, stores it in SQLite, renders a Streamlit dashboard with interactive charts, and (optionally) notarizes anomalies on Polygon Amoy.

## 🚀 Quick Start

For detailed setup and running instructions, see [RUN_GUIDE.md](RUN_GUIDE.md).

### Prerequisites:
- Python 3.8+
- Node.js 16+ (for blockchain features)
- Docker (optional, for containerized setup)

### Quick Commands:
```bash
# Clone and setup
git clone <your-repo-url>
cd pfa_starter

# Setup environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Mac/Linux
pip install -r requirements.txt
pip install plotly streamlit-autorefresh

# Run with Docker (easiest)
docker-compose up

# Or run manually
# Terminal 1: cd api && python main.py
# Terminal 2: cd dashboard && streamlit run app.py
```

### Access:
- **Dashboard**: http://localhost:8501
- **API Docs**: http://localhost:8000/docs
- **API Health**: http://localhost:8000/health

## MQTT Ingestor Worker

The worker bridges the MQTT topic `farm/olive/telemetry` into the FastAPI `/ingest` route.

```bash
export MQTT_HOST=localhost
export MQTT_PORT=1883
export MQTT_TOPIC=farm/olive/telemetry
export API_BASE=http://127.0.0.1:8000
python workers/mqtt_ingestor.py
```

- `--dry-run` prints parsed JSON instead of POSTing.
- Set `API_KEY` to add an `Authorization: Bearer` header.
- The worker reconnects automatically and backs off exponentially on server-side (5xx) failures.

## Polygon Deployment (How to deploy)

```bash
cd blockchain
cp .env.example .env   # populate AMOY_RPC, PRIVATE_KEY, CONTRACT_ADDRESS, etc.
npm install
npx hardhat compile
npm run deploy:amoy
npm run record:amoy -- --plotId OLIVE_PLOT_A --timestamp 1730700000 --riskBps 7200 --hash 0x1234
```

The FastAPI service uses the same environment variables (`WEB3_RPC_URL`, `PRIVATE_KEY`, `CONTRACT_ADDRESS`) to anchor hashes whenever an anomaly is detected.

## Quickstart (Docker Compose)

```bash
cp .env.example .env  # adjust API/MQTT/Polygon settings
docker compose up --build
```

Services:

- `api`: FastAPI + Uvicorn with `DATABASE_URL` hot-reloaded from your local volume.
- `dashboard`: Streamlit UI on http://localhost:8501 with cached telemetry tables and charts.
- `worker`: `workers/mqtt_ingestor.py`, preconfigured via `.env` to watch `farm/olive/telemetry`.
- `sim`: Uses `scripts/feed_sim_to_api.py` to publish HTTP telemetry for local demos (swap to MQTT mode by overriding the service command).

## Tests

Run both FastAPI and Hardhat suites from the repo root:

```bash
make test
```
