from pydantic import BaseModel, Field
from typing import Optional

class TelemetryIn(BaseModel):
    timestamp: str
    plot_id: str = Field(..., min_length=1, max_length=64)
    temp_c: float = Field(..., ge=-40.0, le=80.0)
    rh_pct: float = Field(..., ge=0.0, le=100.0)
    risk_score: float = Field(..., ge=0.0, le=1.0)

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
