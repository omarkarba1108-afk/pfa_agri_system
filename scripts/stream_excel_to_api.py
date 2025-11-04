import time
import argparse
from datetime import datetime, timezone
import os
import pandas as pd
import requests

API_DEFAULT = "http://127.0.0.1:8000"
POST_PATH_DEFAULT = "/ingest"
XLSX_DEFAULT = r"C:\Users\MohammedElghayam\Desktop\pfa_starter\data\olive_sim_data.xlsx"



def now_utc_iso() -> str:
    """Return current time in ISO 8601 UTC with Z suffix (no microseconds)."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

def coerce_ts(x) -> str:
    """Coerce any timestamp-like value to ISO 8601 UTC. Fallback to now."""
    try:
        if pd.isna(x):
            return now_utc_iso()
    except Exception:
        return now_utc_iso()
    dt = pd.to_datetime(x, utc=True, errors="coerce")
    if pd.isna(dt):
        return now_utc_iso()
    return dt.to_pydatetime().replace(microsecond=0).isoformat().replace("+00:00", "Z")

def main() -> None:
    parser = argparse.ArgumentParser(description="Stream Excel telemetry rows to FastAPI /ingest")
    parser.add_argument("--xlsx", default=XLSX_DEFAULT, help="Path to olive_sim_data.xlsx")
    parser.add_argument("--sheet", default=0, help="Excel sheet index or name")
    parser.add_argument("--api",  default=API_DEFAULT, help="Base API URL, e.g. http://127.0.0.1:8000")
    parser.add_argument("--post", default=POST_PATH_DEFAULT, help="POST path, e.g. /ingest")
    parser.add_argument("--delay", type=float, default=0.5, help="Seconds between rows")
    parser.add_argument("--limit", type=int, default=None, help="Max rows to send (optional)")
    args = parser.parse_args()

    # Load Excel
    ext = os.path.splitext(args.xlsx)[1].lower()
    if ext == ".csv":
        df = pd.read_csv(args.xlsx)
    else:
        # If user passes None by mistake, force 0 (first sheet)
        sheet = 0 if args.sheet is None else args.sheet
        df = pd.read_excel(args.xlsx, sheet_name=sheet, engine="openpyxl")

    # Ensure required columns exist
    required = ["plot_id", "temp_c", "rh_pct"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise SystemExit(f"Missing required columns in Excel: {missing}\nFound: {list(df.columns)}")

    # Fill optional columns
    if "timestamp" not in df.columns:
        df["timestamp"] = [now_utc_iso()] * len(df)
    if "risk_score" not in df.columns:
        df["risk_score"] = 0.0

    if args.limit:
        df = df.head(args.limit)

    total = len(df)
    print(f"Streaming {total} rows from '{args.xlsx}' to {args.api}{args.post}")

    for i, (_, row) in enumerate(df.iterrows(), start=1):
        payload = {
            "plot_id":   str(row["plot_id"]),
            "temp_c":    float(row["temp_c"]),
            "rh_pct":    float(row["rh_pct"]),
            "risk_score": float(row.get("risk_score", 0.0)) if pd.notna(row.get("risk_score", None)) else 0.0,
            "timestamp": coerce_ts(row["timestamp"]),
        }
        try:
            r = requests.post(f"{args.api}{args.post}", json=payload, timeout=10)
            r.raise_for_status()
            print(f"[{i}/{total}] OK {payload['plot_id']} {payload['timestamp']}  T={payload['temp_c']}  RH={payload['rh_pct']}")
        except Exception as e:
            print(f"[{i}/{total}] FAIL {e} :: {payload}")
        time.sleep(args.delay)

if __name__ == "__main__":
    main()

