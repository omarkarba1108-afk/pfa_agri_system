import os

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List
from .database import SessionLocal, init_db, Telemetry, Alert
from .schemas import TelemetryIn, TelemetryOut, AlertOut
from .blockchain import record_event, record_event_digest
from ai.model import load_default

RISK_MODEL = None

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
    global RISK_MODEL
    RISK_MODEL = load_default()

@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/chain/status")
def chain_status():
    configured = all(os.getenv(k) for k in ["WEB3_RPC_URL", "PRIVATE_KEY", "CONTRACT_ADDRESS"])
    return {"configured": bool(configured)}

@app.post("/ingest", response_model=TelemetryOut)
def ingest(row: TelemetryIn, db: Session = Depends(get_db)):
    model_score = None
    try:
        if RISK_MODEL and RISK_MODEL.ready():
            model_score = RISK_MODEL.predict_proba({"temp_c": row.temp_c, "rh_pct": row.rh_pct})
    except Exception:
        model_score = None

    risk_score = float(model_score) if model_score is not None else float(row.risk_score)
    anomaly = (risk_score >= 0.6) or (row.temp_c >= 35) or (row.rh_pct >= 85 and 15 <= row.temp_c <= 26)
    t = Telemetry(timestamp=row.timestamp, plot_id=row.plot_id, temp_c=row.temp_c,
                  rh_pct=row.rh_pct, risk_score=risk_score, anomaly=bool(anomaly))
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


@app.post("/anchor/{alert_id}")
def anchor_alert(alert_id: int):
    db: Session = SessionLocal()
    try:
        alert = db.query(Alert).filter(Alert.id == alert_id).first()
        if not alert:
            raise HTTPException(status_code=404, detail="Alert not found")
        if not alert.notes or not str(alert.notes).startswith("0x"):
            raise HTTPException(status_code=400, detail="Alert has no digest to anchor")

        tx = record_event_digest(
            plot_id=alert.plot_id,
            timestamp=alert.timestamp,
            risk_score=float(alert.risk_score),
            digest_hex=str(alert.notes),
        )
        if tx:
            alert.tx_hash = tx
            db.commit()
        return {"id": alert.id, "tx_hash": alert.tx_hash}
    finally:
        db.close()
