import argparse
from pathlib import Path
from typing import List

import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

DEFAULT_DATA = Path("data/olive_sim_data.xlsx")
DEFAULT_MODEL = Path("ai/models/risk_model.joblib")


def train(
    data_path: Path,
    feature_cols: List[str],
    target_col: str = "label_anomaly",
    model_out: Path = DEFAULT_MODEL,
) -> None:
    df = pd.read_excel(data_path)
    missing = [c for c in feature_cols + [target_col] if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns in data: {missing}")

    X = df[feature_cols]
    y = df[target_col]

    X_train, X_val, y_train, y_val = train_test_split(
        X, y, test_size=0.2, stratify=y, random_state=42
    )

    pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
        ]
    )
    pipe.fit(X_train, y_train)

    pred = pipe.predict_proba(X_val)[:, 1]
    roc = roc_auc_score(y_val, pred)
    pr = average_precision_score(y_val, pred)
    print(f"ROC AUC={roc:.4f} PR AUC={pr:.4f}")

    model_out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": pipe, "features": feature_cols}, model_out)
    print(f"Saved model to {model_out}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Train anomaly risk model")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA, help="Path to Excel data file")
    parser.add_argument(
        "--features",
        nargs="+",
        default=["temp_c", "rh_pct"],
        help="Feature columns to use",
    )
    parser.add_argument("--target", type=str, default="label_anomaly", help="Target label column")
    parser.add_argument(
        "--out",
        type=Path,
        default=DEFAULT_MODEL,
        help="Path to save trained model joblib",
    )
    args = parser.parse_args()
    train(args.data, args.features, args.target, args.out)


if __name__ == "__main__":
    main()
