from pathlib import Path
from typing import Iterable, List, Optional

import joblib
import numpy as np
import pandas as pd

DEFAULT_MODEL = Path("ai/models/risk_model.joblib")


class RiskModel:
    """
    Lightweight wrapper around the trained logistic regression pipeline.
    """

    def __init__(self, model_path: Path = DEFAULT_MODEL):
        self.model_path = model_path
        self.pipeline = None
        self.features: List[str] = []
        self._load()

    def _load(self) -> None:
        if not self.model_path.exists():
            return
        payload = joblib.load(self.model_path)
        self.pipeline = payload["model"]
        self.features = payload["features"]

    def ready(self) -> bool:
        return self.pipeline is not None

    def predict_proba(self, row: dict) -> Optional[float]:
        if not self.pipeline:
            return None
        try:
            values = {f: float(row[f]) for f in self.features if f in row}
            if set(values) != set(self.features):
                return None
            X = pd.DataFrame([values], columns=self.features)
            prob = float(self.pipeline.predict_proba(X)[0, 1])
            return prob
        except Exception:
            return None


def load_default() -> RiskModel:
    return RiskModel()
