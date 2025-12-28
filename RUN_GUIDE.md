# 🚀 PFA Project - Complete Run Guide

This guide provides step-by-step instructions to run the Intelligent Agricultural System on your local machine.

## 📋 Prerequisites

### Required Software:
1. **Python 3.8+** - [Download Python](https://www.python.org/downloads/)
2. **Git** - [Download Git](https://git-scm.com/downloads)
3. **Node.js 16+ & npm** - [Download Node.js](https://nodejs.org/) (for blockchain features)
4. **Docker & Docker Compose** (Optional) - [Download Docker](https://www.docker.com/products/docker-desktop/)

### Recommended:
- **Visual Studio Code** or any code editor
- **Postman** or **curl** for API testing

## 🛠️ Installation & Setup

### 1. Clone the Repository
```bash
git clone <your-repository-url>
cd pfa_starter
```

### 2. Set Up Python Environment
```bash
# Create virtual environment
python -m venv .venv

# Activate virtual environment
# On Windows:
.venv\Scripts\activate
# On macOS/Linux:
source .venv/bin/activate

# Install Python dependencies
pip install -r requirements.txt

# Install additional packages for dashboard
pip install plotly streamlit-autorefresh
```

### 3. Configure Environment Variables
```bash
# Copy example environment file
cp .env.example .env

# Edit .env file with your configuration
# Important variables to set:
# - API_URL (default: http://localhost:8000)
# - MQTT settings (if using MQTT)
# - Blockchain settings (if using Polygon)
```

### 4. Set Up Blockchain (Optional)
```bash
cd blockchain
npm install
npx hardhat compile

# Configure blockchain environment
cp .env.example .env
# Edit .env with your Polygon Amoy RPC URL and private key
```

## 🚀 Running the Project

### Option 1: Docker Compose (Recommended - Easiest)
```bash
# From project root
docker-compose up

# Or run in background
docker-compose up -d

# Check running services
docker-compose ps

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Option 2: Manual Setup (More Control)

#### **Step 1: Start the API**
```bash
cd api
python main.py
# API will run on http://localhost:8000
```

#### **Step 2: Start the Dashboard**
```bash
cd dashboard
streamlit run app.py
# Dashboard will open at http://localhost:8501
```

#### **Step 3: Start the Worker (Optional - for MQTT)**
```bash
cd workers
python mqtt_ingestor.py
```

#### **Step 4: Run Simulator (Optional - for test data)**
```bash
python olive_simulator.py
# Or use the script
python scripts/feed_sim_to_api.py
```

## 🌐 Accessing the Application

### Web Interfaces:
- **Dashboard**: http://localhost:8501
- **API Documentation**: http://localhost:8000/docs (Swagger UI)
- **API Health Check**: http://localhost:8000/health

### Default Ports:
- **API**: 8000
- **Dashboard**: 8501
- **Hardhat Node**: 8545 (if running blockchain locally)

## 📊 Testing the System

### 1. Test API Health
```bash
curl http://localhost:8000/health
# Should return: {"status":"ok"}
```

### 2. Test Dashboard
Open browser to http://localhost:8501
- You should see the Olive Intelligence Console
- Interactive charts should load (requires plotly)
- Sidebar filters should work

### 3. Inject Test Data
From the dashboard:
1. Go to "Demo Tools" section
2. Click "Post test reading to /ingest"
3. Check if data appears in telemetry table

### 4. Run Automated Tests
```bash
# Run API tests
cd api
pytest tests/

# Run blockchain tests
cd blockchain
npx hardhat test
```

## 🔧 Troubleshooting

### Common Issues:

#### 1. "ImportError: attempted relative import with no known parent package"
**Solution**: Run API from project root:
```bash
python -m api.main
```

#### 2. "Install plotly for interactive charts" message
**Solution**: Install plotly:
```bash
pip install plotly
```

#### 3. Dashboard shows "API unreachable"
**Solution**: 
- Make sure API is running on port 8000
- Check if API_URL in .env is correct
- Try accessing http://localhost:8000/health directly

#### 4. Database issues
**Solution**: Delete and recreate database:
```bash
rm pfa.db
# Restart API - it will create a new database
```

#### 5. Port conflicts
**Solution**: Change ports in:
- API: Edit `api/main.py` or use uvicorn with different port
- Dashboard: Use `streamlit run app.py --server.port 8502`
- Update .env file accordingly

### Reset Everything:
```bash
# Stop all services
# Delete database
rm pfa.db test_ingest.db

# Clear Python cache
find . -type d -name "__pycache__" -exec rm -rf {} +
find . -type f -name "*.pyc" -delete

# Reinstall dependencies
pip install --upgrade -r requirements.txt
pip install plotly streamlit-autorefresh

# Restart services
```

## 📁 Project Structure
```
pfa_starter/
├── api/              # FastAPI backend
├── dashboard/        # Streamlit dashboard
├── blockchain/       # Smart contracts & deployment
├── workers/          # MQTT worker
├── ai/              # Machine learning models
├── data/            # Simulation data
├── scripts/         # Utility scripts
├── docs/            # Documentation
├── .env.example     # Environment template
├── requirements.txt # Python dependencies
├── docker-compose.yml # Docker setup
└── README.md        # Project overview
```

## 🎯 Quick Start Commands Summary

```bash
# One-liner to start everything (after setup)
cd api && python main.py & cd ../dashboard && streamlit run app.py &

# Or use the test script
python test_dashboard.py
```

## 📞 Support

If you encounter issues:
1. Check the troubleshooting section above
2. Verify all prerequisites are installed
3. Check if ports are available
4. Review error logs in terminal

## 📝 Notes

- The project uses SQLite by default (pfa.db)
- For production, consider using PostgreSQL
- Blockchain features require Polygon Amoy testnet configuration
- MQTT features require a running MQTT broker

---
*Last updated: December 2025*