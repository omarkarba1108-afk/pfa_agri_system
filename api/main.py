from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List
from .database import SessionLocal, init_db, Telemetry, Alert
from .schemas import TelemetryIn, TelemetryOut, AlertOut
from .blockchain import record_event

app = FastAPI(title="PFA – Smart Agri API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.on_event("startup")
def startup():
    init_db()

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/ingest", response_model=TelemetryOut)
def ingest(row: TelemetryIn, db: Session = Depends(get_db)):
    anomaly = (row.risk_score >= 0.6) or (row.temp_c >= 35) or (row.rh_pct >= 85 and 15 <= row.temp_c <= 26)
    t = Telemetry(timestamp=row.timestamp, plot_id=row.plot_id, temp_c=row.temp_c,
                  rh_pct=row.rh_pct, risk_score=row.risk_score, anomaly=bool(anomaly))
    db.add(t); db.commit(); db.refresh(t)

    if t.anomaly:
        event_meta = record_event(t.plot_id, t.timestamp, t.risk_score) or {}
        txh = event_meta.get("tx_hash")
        offchain_hash = event_meta.get("hash")
        a = Alert(
            timestamp=t.timestamp,
            plot_id=t.plot_id,
            risk_score=t.risk_score,
            tx_hash=txh,
            notes=offchain_hash,
        )
        db.add(a); db.commit()

    return t

@app.get("/latest", response_model=List[TelemetryOut])
def latest(n: int = 50, db: Session = Depends(get_db)):
    rows = db.query(Telemetry).order_by(Telemetry.id.desc()).limit(n).all()
    return list(reversed(rows))

@app.get("/alerts", response_model=List[AlertOut])
def alerts(n: int = 50, db: Session = Depends(get_db)):
    rows = db.query(Alert).order_by(Alert.id.desc()).limit(n).all()
    return list(reversed(rows))
