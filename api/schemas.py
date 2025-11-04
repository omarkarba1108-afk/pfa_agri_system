from pydantic import BaseModel
from typing import Optional, List

class TelemetryIn(BaseModel):
    timestamp: str
    plot_id: str
    temp_c: float
    rh_pct: float
    risk_score: float

class TelemetryOut(TelemetryIn):
    id: int
    anomaly: bool
    class Config:
        orm_mode = True

class AlertOut(BaseModel):
    id: int
    timestamp: str
    plot_id: str
    risk_score: float
    tx_hash: Optional[str] = None
    notes: Optional[str] = None
    class Config:
        orm_mode = True