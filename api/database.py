from sqlalchemy import create_engine, Column, Integer, Float, String, Boolean
from sqlalchemy.orm import sessionmaker, declarative_base
import os
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./pfa.db")

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Telemetry(Base):
    __tablename__ = "telemetry"
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(String, index=True)
    plot_id = Column(String, index=True)
    temp_c = Column(Float)
    rh_pct = Column(Float)
    risk_score = Column(Float)
    anomaly = Column(Boolean, default=False)

class Alert(Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(String, index=True)
    plot_id = Column(String, index=True)
    risk_score = Column(Float)
    tx_hash = Column(String, nullable=True)
    notes = Column(String, nullable=True)

def init_db():
    Base.metadata.create_all(bind=engine)