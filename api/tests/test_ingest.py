from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from api.database import Base
from api.main import app, get_db

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_ingest.db"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
    yield


def test_ingest_happy_path():
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "plot_id": "OLIVE_PLOT_A",
        "temp_c": 30.2,
        "rh_pct": 60.5,
        "risk_score": 0.5,
    }
    response = client.post("/ingest", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["plot_id"] == payload["plot_id"]
    assert body["anomaly"] in (True, False)
    assert "id" in body


def test_ingest_validation_error():
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "plot_id": "",
        "temp_c": 120,
        "rh_pct": 200,
        "risk_score": 2,
    }
    response = client.post("/ingest", json=payload)
    assert response.status_code == 422
