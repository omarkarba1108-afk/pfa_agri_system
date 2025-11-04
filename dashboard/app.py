import os
import streamlit as st
import pandas as pd
import requests
import qrcode
from PIL import Image
from io import BytesIO
from datetime import datetime, timezone



# ---- Config (env-driven so you can point to other ports easily)
API           = os.getenv("API_URL", "http://127.0.0.1:8000")
TELEMETRY_GET = os.getenv("TELEMETRY_GET", "/latest")   # discovered earlier
ALERTS_GET    = os.getenv("ALERTS_GET", "/alerts")
LIMIT_PARAM   = os.getenv("LIMIT_PARAM", "n")           # /latest?n=...

st.set_page_config(page_title="Smart Olive Dashboard", layout="wide")
st.title("🌿 Smart Olive – Live Telemetry & Alerts")

# Health + route caption
status = "🔴"
try:
    requests.get(f"{API}/health", timeout=2).raise_for_status()
    status = "🟢"
except Exception:
    pass
st.caption(f"API={API} • GET={TELEMETRY_GET} • LIMIT_PARAM={LIMIT_PARAM} • Health {status}")

col1, col2 = st.columns([2, 1])
n = st.sidebar.slider("History window (rows)", 20, 500, 100, step=10)

@st.cache_data(ttl=3)
def fetch_latest(limit: int) -> pd.DataFrame:
    url = f"{API}{TELEMETRY_GET}"
    r = requests.get(url, params={LIMIT_PARAM: limit}, timeout=5)
    r.raise_for_status()
    df = pd.DataFrame(r.json())
    if "timestamp" in df.columns:
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    return df

@st.cache_data(ttl=3)
def fetch_alerts(limit: int) -> pd.DataFrame:
    url = f"{API}{ALERTS_GET}"
    r = requests.get(url, params={"n": limit}, timeout=5)  # your /alerts uses n
    r.raise_for_status()
    return pd.DataFrame(r.json())

# --- Optional: quick injector to prove end-to-end
with st.sidebar.expander("Debug: inject sample row"):
    if st.button("Post test reading to /ingest"):
        try:
            payload = {
                            "plot_id": "OLIVE_PLOT_A",
                            "temp_c": 45.0,
                            "rh_pct": 20.0,
                            "risk_score": 0,
                            # Let the server assign id; don't send it
                            "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
                      }

            r = requests.post(f"{API}/ingest", json=payload, timeout=5)
            r.raise_for_status()
            st.success("Posted. Refreshing…")
            st.cache_data.clear()  # show it immediately
        except Exception as e:
            st.error(f"POST /ingest failed: {e}")

# ---- Main panes
try:
    df = fetch_latest(n)
except Exception as e:
    st.error(f"API error: {e}")
    df = pd.DataFrame()

if not df.empty:
    col1.subheader("Telemetry")
    col1.dataframe(df, use_container_width=True, hide_index=True)

    chart_df = None
    if {"timestamp", "temp_c", "rh_pct"}.issubset(df.columns):
        chart_df = (df.sort_values("timestamp")
                      .set_index("timestamp")[["temp_c", "rh_pct"]])
    elif {"id", "temp_c", "rh_pct"}.issubset(df.columns):
        chart_df = (df.sort_values("id")
                      .set_index("id")[["temp_c", "rh_pct"]])
    if chart_df is not None and not chart_df.empty:
        col1.line_chart(chart_df)

    # Alerts
    try:
        aldf = fetch_alerts(50)
    except Exception as e:
        aldf = pd.DataFrame()
        st.error(f"Alerts error: {e}")

    col2.subheader("🔔 Alerts")
    if not aldf.empty:
        col2.dataframe(aldf, use_container_width=True, hide_index=True)
        # QR to the latest alert endpoint
        trace_url = f"{API}{ALERTS_GET}?n=1"
        qr = qrcode.make(trace_url)
        if hasattr(qr, "get_image"):
            qr = qr.get_image()  # unwrap to a real PIL.Image.Image
        col2.caption("QR – latest alert link")
        col2.image(qr, use_container_width=True)

    else:
        col2.info("No alerts yet.")
else:
    st.warning("No data. Start the simulator or use the sidebar to POST a test row to /ingest.")
