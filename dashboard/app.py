# Optional dependencies: plotly.express (charts), streamlit-autorefresh (auto-refresh helper)
import os
from datetime import datetime, timezone
from io import BytesIO
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import qrcode
import requests
import streamlit as st

try:
    import plotly.express as px
except Exception:
    px = None

try:
    from streamlit_autorefresh import st_autorefresh
    AUTO_REFRESH_AVAILABLE = True
except Exception:
    st_autorefresh = None
    AUTO_REFRESH_AVAILABLE = False

DEFAULT_API_BASE = "http://api:8000"
LOCAL_API_BASE = "http://localhost:8000"
ENV_API_URL = os.getenv("API_URL")
API_BASE = (ENV_API_URL or DEFAULT_API_BASE).rstrip("/") or DEFAULT_API_BASE
TELEMETRY_GET = os.getenv("TELEMETRY_GET", "/latest")
ALERTS_GET = os.getenv("ALERTS_GET", "/alerts")
LIMIT_PARAM = os.getenv("LIMIT_PARAM", "n")

AVAILABLE_BASES: List[str] = []
for candidate in [API_BASE, LOCAL_API_BASE]:
    if ENV_API_URL and candidate == LOCAL_API_BASE:
        continue
    if candidate and candidate not in AVAILABLE_BASES:
        AVAILABLE_BASES.append(candidate.rstrip("/"))

st.set_page_config(page_title="Olive Intelligence", layout="wide")
st.session_state.setdefault("active_api_base", AVAILABLE_BASES[0] if AVAILABLE_BASES else API_BASE)

st.markdown(
    """
    <style>
    .stApp {
        background: radial-gradient(90% 90% at 10% 10%, #0f172a 0%, #0b1220 50%, #0b1220 100%);
        color: #e4e9f5;
    }
    section.main > div { padding-top: 8px; }
    .app-header {
        padding: 18px 22px;
        border-radius: 14px;
        background: linear-gradient(135deg, rgba(28,43,64,0.65), rgba(22,31,47,0.9));
        border: 1px solid rgba(126, 193, 94, 0.35);
        box-shadow: 0 16px 40px rgba(0,0,0,0.35);
    }
    .card-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; }
    .kpi-card {
        padding: 14px;
        border-radius: 12px;
        background: #0f1a2c;
        border: 1px solid rgba(255,255,255,0.04);
        box-shadow: 0 10px 30px rgba(0,0,0,0.25);
    }
    .kpi-label { font-size: 12px; color: #9fb1c9; letter-spacing: 0.4px; text-transform: uppercase; }
    .kpi-value { font-size: 22px; font-weight: 700; color: #f7f9ff; }
    .section-card {
        padding: 16px;
        border-radius: 14px;
        background: rgba(12, 18, 32, 0.9);
        border: 1px solid rgba(255,255,255,0.05);
    }
    .status-chip {
        padding: 6px 10px;
        border-radius: 999px;
        border: 1px solid rgba(255,255,255,0.07);
        background: rgba(255,255,255,0.03);
        font-size: 12px;
        display: inline-flex;
        gap: 6px;
        align-items: center;
        color: #e4e9f5;
    }
    .status-dot { width: 10px; height: 10px; border-radius: 999px; display: inline-block; }
    .table-card { border-radius: 12px; padding: 10px; border: 1px solid rgba(255,255,255,0.05); background: rgba(11,17,30,0.8); }
    .muted { color: #8da2c0; font-size: 12px; }
    </style>
    """,
    unsafe_allow_html=True,
)


def get_base_order() -> List[str]:
    bases = AVAILABLE_BASES.copy()
    active = st.session_state.get("active_api_base")
    if active in bases:
        bases = [active] + [b for b in bases if b != active]
    return bases


def set_active_base(base: str) -> None:
    if base:
        st.session_state["active_api_base"] = base.rstrip("/")


def format_badge(label: str, tone: str = "neutral", pill: bool = True) -> str:
    palette = {
        "good": ("#3dd598", "#153329"),
        "warn": ("#f2a900", "#33250f"),
        "error": ("#ff6b6b", "#3a1c1c"),
        "neutral": ("#9fb1c9", "#1e2a3b"),
    }
    color, bg = palette.get(tone, palette["neutral"])
    radius = "999px" if pill else "10px"
    return f"<span style='padding:6px 10px;border-radius:{radius};background:{bg};color:{color};border:1px solid {color}33;font-size:12px;'>{label}</span>"


def severity_from_risk(score: Optional[float]) -> Tuple[str, str]:
    if score is None:
        return "Unknown", "neutral"
    if score >= 0.85:
        return "Critical", "error"
    if score >= 0.65:
        return "High", "warn"
    if score >= 0.35:
        return "Medium", "neutral"
    return "Low", "good"


def digest_preview(digest: Optional[str]) -> str:
    return f"{digest[:12]}..." if isinstance(digest, str) and len(digest) > 14 else str(digest or "")


def tx_explorer_link(tx_hash: Optional[str]) -> str:
    return f"https://www.oklink.com/amoy/tx/{tx_hash}" if isinstance(tx_hash, str) and tx_hash else ""


def perform_request(
    method: str,
    path: str,
    *,
    params: Optional[Dict[str, Any]] = None,
    payload: Optional[Dict[str, Any]] = None,
    timeout: int = 6,
    raise_for_status: bool = True,
) -> Tuple[requests.Response, str]:
    errors: List[str] = []
    for base in get_base_order():
        try:
            url = f"{base}{path}"
            resp = requests.request(method, url, params=params, json=payload, timeout=timeout)
            if raise_for_status:
                resp.raise_for_status()
            set_active_base(base)
            return resp, base
        except Exception as exc:
            errors.append(f"{base}: {exc}")
            continue
    raise RuntimeError("; ".join(errors))


def api_health() -> str:
    try:
        resp, base = perform_request("GET", "/health", timeout=3)
        set_active_base(base)
        if resp.status_code == 200:
            return "healthy"
    except Exception:
        pass
    return "unreachable"


def chain_is_configured() -> bool:
    try:
        resp, base = perform_request("GET", "/chain/status", timeout=4)
        set_active_base(base)
        return bool(resp.json().get("configured"))
    except Exception:
        return False


def cache_ttl_for(interval: int) -> int:
    # Keep cache aligned to refresh cadence; minimum 5s to avoid thrash.
    return max(interval if interval else 0, 5)


def fetch_latest(limit: int, ttl: int) -> pd.DataFrame:
    @st.cache_data(ttl=ttl, show_spinner=False)
    def _inner(limit: int, bases_key: str) -> pd.DataFrame:
        resp, _ = perform_request("GET", TELEMETRY_GET, params={LIMIT_PARAM: limit}, timeout=8)
        df = pd.DataFrame(resp.json())
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        return df

    return _inner(limit, "|".join(get_base_order()))


def fetch_alerts(limit: int, ttl: int) -> pd.DataFrame:
    @st.cache_data(ttl=ttl, show_spinner=False)
    def _inner(limit: int, bases_key: str) -> pd.DataFrame:
        resp, _ = perform_request("GET", ALERTS_GET, params={"n": limit}, timeout=8)
        df = pd.DataFrame(resp.json())
        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        return df

    return _inner(limit, "|".join(get_base_order()))


def filter_telemetry(
    df: pd.DataFrame, plots: List[str], anomalies_only: bool, risk_threshold: float
) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    filtered = df.copy()
    if plots and "plot_id" in filtered.columns:
        filtered = filtered[filtered["plot_id"].isin(plots)]
    if anomalies_only:
        if "anomaly" in filtered.columns:
            filtered = filtered[filtered["anomaly"].astype(bool)]
        elif "risk_score" in filtered.columns:
            filtered = filtered[filtered["risk_score"] >= risk_threshold]
    return filtered


def latest_row(df: pd.DataFrame) -> Optional[pd.Series]:
    if df is None or df.empty:
        return None
    if "timestamp" in df.columns:
        df = df.sort_values("timestamp")
    elif "id" in df.columns:
        df = df.sort_values("id")
    return df.iloc[-1] if not df.empty else None


def format_number(value: Optional[float], suffix: str = "") -> str:
    if value is None or pd.isna(value):
        return "-"
    return f"{float(value):.2f}{suffix}"


def compute_kpis(telemetry_df: pd.DataFrame, alerts_df: pd.DataFrame, risk_threshold: float) -> Dict[str, Any]:
    latest = latest_row(telemetry_df)
    anchored = alerts_df[alerts_df["tx_hash"].astype(bool)] if not alerts_df.empty and "tx_hash" in alerts_df else pd.DataFrame()
    pending = alerts_df[alerts_df["tx_hash"].isna()] if not alerts_df.empty and "tx_hash" in alerts_df else pd.DataFrame()
    anomaly_rate = 0.0
    anomaly_count = 0
    if not telemetry_df.empty and "anomaly" in telemetry_df.columns:
        anomaly_count = int(telemetry_df["anomaly"].astype(bool).sum())
        anomaly_rate = anomaly_count / max(len(telemetry_df), 1) * 100
    elif not telemetry_df.empty and "risk_score" in telemetry_df.columns:
        anomaly_count = int((telemetry_df["risk_score"] >= risk_threshold).sum())
        anomaly_rate = anomaly_count / max(len(telemetry_df), 1) * 100

    return {
        "temp": format_number(latest.get("temp_c") if latest is not None else None, " C"),
        "humidity": format_number(latest.get("rh_pct") if latest is not None else None, " %"),
        "risk": format_number(latest.get("risk_score") if latest is not None else None, ""),
        "alerts": len(alerts_df) if alerts_df is not None else 0,
        "anchored": len(anchored) if anchored is not None else 0,
        "pending": len(pending) if pending is not None else 0,
        "anomaly_count": anomaly_count,
        "anomaly_rate": anomaly_rate,
        "window": len(telemetry_df) if telemetry_df is not None else 0,
    }


def build_risk_chart(df: pd.DataFrame, risk_threshold: float):
    if px is None:
        st.info("Install plotly for interactive charts.")
        return
    if df.empty or "risk_score" not in df.columns:
        st.info("Risk scores unavailable for charting.")
        return
    x_axis = "timestamp" if "timestamp" in df.columns else df.index
    fig = px.line(df, x=x_axis, y="risk_score", markers=False, template="plotly_dark", title="Risk over time")
    if "anomaly" in df.columns:
        anomalies = df[df["anomaly"].astype(bool)]
        if not anomalies.empty:
            fig.add_scatter(
                x=anomalies[x_axis],
                y=anomalies["risk_score"],
                mode="markers",
                marker=dict(color="#ff6b6b", size=8),
                name="Anomalies",
            )
    fig.add_hline(y=risk_threshold, line_dash="dot", line_color="#f2a900", annotation_text="Threshold")
    fig.update_layout(margin=dict(l=10, r=10, t=40, b=10), height=320, showlegend=True)
    st.plotly_chart(fig, use_container_width=True)


def build_temp_humidity_chart(df: pd.DataFrame):
    if px is None:
        st.info("Install plotly for interactive charts.")
        return
    if df.empty or not {"temp_c", "rh_pct"}.intersection(df.columns):
        st.info("Temperature/humidity data unavailable.")
        return
    cols = [c for c in ["temp_c", "rh_pct"] if c in df.columns]
    x_axis = "timestamp" if "timestamp" in df.columns else df.index
    fig = px.line(df, x=x_axis, y=cols, template="plotly_dark", title="Temp and Humidity")
    fig.update_traces(line=dict(width=2))
    fig.update_layout(margin=dict(l=10, r=10, t=40, b=10), height=320, legend_title=None)
    st.plotly_chart(fig, use_container_width=True)


def build_scatter(df: pd.DataFrame):
    if px is None:
        return
    if df.empty or not {"temp_c", "rh_pct", "risk_score"}.issubset(df.columns):
        return
    fig = px.scatter(
        df,
        x="temp_c",
        y="rh_pct",
        color="risk_score",
        color_continuous_scale="Viridis",
        template="plotly_dark",
        title="Temp vs Humidity by Risk",
    )
    fig.update_layout(margin=dict(l=10, r=10, t=40, b=10), height=320)
    st.plotly_chart(fig, use_container_width=True)


def render_kpi_cards(kpis: Dict[str, Any]):
    cards = [
        ("Latest Temp", kpis["temp"]),
        ("Latest Humidity", kpis["humidity"]),
        ("Latest Risk", kpis["risk"]),
        ("Anomalies", f"{kpis['anomaly_count']} ({kpis['anomaly_rate']:.1f}%)"),
        ("Alerts (window)", str(kpis["alerts"])),
        ("Anchored / Pending", f"{kpis['anchored']} / {kpis['pending']}"),
    ]
    st.markdown("<div class='card-grid'>", unsafe_allow_html=True)
    for label, value in cards:
        st.markdown(
            f"<div class='kpi-card'><div class='kpi-label'>{label}</div>"
            f"<div class='kpi-value'>{value}</div></div>",
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)


def format_timestamp(ts: Any) -> str:
    if isinstance(ts, datetime):
        return ts.strftime("%Y-%m-%d %H:%M:%S")
    return str(ts)


def render_alerts_table(alerts_df: pd.DataFrame, chain_up: bool, risk_threshold: float):
    st.subheader("Alerts and Traceability")
    st.caption("Each alert is hashed (SHA-256). Anchoring links appear when Polygon is configured.")

    if alerts_df.empty:
        st.info("No alerts yet. Generate telemetry or trigger a test reading.")
        return

    view = alerts_df.copy()
    view["status_label"] = view["tx_hash"].apply(lambda tx: "Anchored" if isinstance(tx, str) and tx else "Pending")
    view["severity"], view["tone"] = zip(
        *view["risk_score"].apply(lambda x: severity_from_risk(float(x) if pd.notna(x) else None))
    )
    view["digest_preview"] = view["notes"].apply(digest_preview) if "notes" in view.columns else ""
    view["tx_link"] = view["tx_hash"].apply(tx_explorer_link)
    summary_cols = ["id", "plot_id", "risk_score", "severity", "status_label", "tx_hash", "timestamp"]
    summary_cols = [c for c in summary_cols if c in view.columns]

    st.dataframe(
        view[summary_cols].sort_values("id", ascending=False),
        hide_index=True,
        use_container_width=True,
    )

    for _, row in view.sort_values("id", ascending=False).iterrows():
        severity, tone = severity_from_risk(float(row["risk_score"]) if pd.notna(row["risk_score"]) else None)
        label = f"Alert #{int(row['id'])} - {severity} - {format_timestamp(row.get('timestamp'))}"
        with st.expander(label):
            cols = st.columns([2, 2, 2, 2])
            cols[0].markdown(format_badge(f"Severity: {severity}", tone))
            cols[1].markdown(format_badge(f"Status: {row['status_label']}", "good" if row["tx_hash"] else "warn"))
            cols[2].markdown(format_badge(f"Risk: {format_number(row.get('risk_score'))}", "neutral"))
            cols[3].markdown(format_badge(f"Plot: {row.get('plot_id', '-')}", "neutral"))

            st.markdown("**Digest**")
            if "notes" in row and row["notes"]:
                st.code(str(row["notes"]), language="text")
            else:
                st.caption("No digest provided.")

            if row["tx_hash"]:
                link = tx_explorer_link(row["tx_hash"])
                st.markdown(f"**On-chain tx:** [{row['tx_hash']}]({link})")
            else:
                st.caption("Not anchored yet.")

            action_col = st.columns([1, 1, 2])[0]
            if chain_up and not row["tx_hash"]:
                if action_col.button("Anchor now", key=f"anchor_{int(row['id'])}", use_container_width=True):
                    try:
                        resp, base = perform_request(
                            "POST", f"/anchor/{int(row['id'])}", timeout=10, raise_for_status=False
                        )
                        set_active_base(base)
                        if resp.ok:
                            st.success("Anchoring attempted. Refresh to check for tx_hash.")
                            st.cache_data.clear()
                        else:
                            st.warning(f"Backend refused anchoring: {resp.status_code} {resp.text}")
                    except Exception as exc:
                        st.error(f"Error calling /anchor: {exc}")


def render_qr(alerts_df: pd.DataFrame):
    if alerts_df.empty or "tx_hash" not in alerts_df.columns:
        return
    latest = alerts_df.sort_values("id", ascending=False).iloc[0]
    tx_hash = latest.get("tx_hash")
    if not isinstance(tx_hash, str) or not tx_hash:
        return
    link = tx_explorer_link(tx_hash)
    buf = BytesIO()
    qrcode.make(link).save(buf, format="PNG")
    buf.seek(0)
    with st.expander("QR: Latest anchored transaction"):
        st.image(buf, caption=link, use_column_width=False)


def render_demo_tools(active_base: str):
    st.subheader("Demo Tools")
    cols = st.columns([2, 1.5])
    with cols[0]:
        st.markdown("**Inject sample telemetry**")
        st.caption("Posts to /ingest on the active API base.")
        if st.button("Post test reading to /ingest"):
            try:
                payload = {
                    "plot_id": "OLIVE_PLOT_A",
                    "temp_c": 45.0,
                    "rh_pct": 20.0,
                    "risk_score": 0.0,
                    "timestamp": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
                }
                resp, base = perform_request(
                    "POST", "/ingest", payload=payload, timeout=6, raise_for_status=False
                )
                set_active_base(base)
                if resp.ok:
                    st.success("Posted. Refreshing...")
                    st.cache_data.clear()
                else:
                    st.warning(f"Ingest refused: {resp.status_code} {resp.text}")
            except Exception as exc:
                st.error(f"POST /ingest failed: {exc}")

    with cols[1]:
        st.markdown("**Model training**")
        st.caption("Training uses data/olive_sim_data.xlsx.")
        progress = 75 if os.path.exists("ai/models/risk_model.joblib") else 25
        st.progress(progress, text="Model status")
        st.caption("Drop ai/models/risk_model.joblib to enable ML scoring in /ingest.")


def refresh_now():
    st.cache_data.clear()
    try:
        st.rerun()
    except Exception:
        st.experimental_rerun()


# Sidebar controls
st.sidebar.markdown("### Filters")
history_window = st.sidebar.slider("Last N rows", 20, 500, 120, step=10)
risk_threshold = st.sidebar.slider("Risk threshold", 0.0, 1.0, 0.5, step=0.05)
anomalies_only = st.sidebar.checkbox("Show anomalies only", False)

refresh_choice = st.sidebar.selectbox("Auto-refresh", ["Off", "5s", "10s", "20s"], index=0)
refresh_intervals = {"Off": 0, "5s": 5, "10s": 10, "20s": 20}
refresh_interval = refresh_intervals.get(refresh_choice, 0)

if refresh_interval and AUTO_REFRESH_AVAILABLE:
    st_autorefresh(interval=refresh_interval * 1000, limit=None, key="auto_refresh")
elif refresh_interval and not AUTO_REFRESH_AVAILABLE:
    st.sidebar.info("Install streamlit-autorefresh for live updates.")

cache_ttl = cache_ttl_for(refresh_interval)

# Data fetch
health_status = api_health()
CHAIN_UP = chain_is_configured()
try:
    telemetry_df = fetch_latest(history_window, cache_ttl)
except Exception as exc:
    st.error(f"Telemetry API error: {exc}")
    telemetry_df = pd.DataFrame()

plot_options = sorted(telemetry_df["plot_id"].dropna().unique()) if "plot_id" in telemetry_df.columns else []
selected_plots = st.sidebar.multiselect(
    "Plots",
    options=plot_options,
    default=plot_options,
    help="Filter telemetry and charts by plot_id.",
)

try:
    alerts_df = fetch_alerts(100, cache_ttl)
except Exception as exc:
    st.error(f"Alerts API error: {exc}")
    alerts_df = pd.DataFrame()

filtered_telemetry = filter_telemetry(telemetry_df, selected_plots, anomalies_only, risk_threshold)
st.session_state["last_refreshed_at"] = datetime.now(timezone.utc)
active_base = st.session_state.get("active_api_base", API_BASE)

# Header with status and actions
header_cols = st.columns([4, 2])
with header_cols[0]:
    st.markdown(
        """
        <div class="app-header">
            <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap;">
                <div>
                    <div style="font-size:26px;font-weight:700;">Olive Intelligence Console</div>
                    <div class="muted">Live telemetry, anomaly risk, and Polygon anchoring readiness.</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with header_cols[1]:
    st.markdown("##### Controls")
    cols = st.columns([1, 1])
    if cols[0].button("Refresh now", type="primary", use_container_width=True):
        refresh_now()
    cols[1].markdown(
        format_badge(f"Auto: {refresh_choice}", "good" if refresh_interval else "neutral", pill=True),
        unsafe_allow_html=True,
    )

# Status bar
status_cols = st.columns([1.2, 1.2, 1.6, 1.8, 1.4])
status_cols[0].markdown(
    format_badge(f"API: {health_status}", "good" if health_status == "healthy" else "error"), unsafe_allow_html=True
)
status_cols[1].markdown(
    format_badge(f"Chain: {'Configured' if CHAIN_UP else 'Not configured'}", "good" if CHAIN_UP else "warn"),
    unsafe_allow_html=True,
)
last_refresh = st.session_state.get("last_refreshed_at")
status_cols[2].markdown(
    format_badge(
        f"Last refresh: {last_refresh.strftime('%H:%M:%S UTC') if last_refresh else '-'}",
        "neutral",
    ),
    unsafe_allow_html=True,
)
status_cols[3].markdown(
    format_badge(f"API base: {active_base}", "neutral", pill=False),
    unsafe_allow_html=True,
)
status_cols[4].markdown(
    format_badge(
        "Connected" if health_status == "healthy" else "Disconnected",
        "good" if health_status == "healthy" else "error",
    ),
    unsafe_allow_html=True,
)

st.markdown("---")

# Overview
st.markdown("### Overview")
kpis = compute_kpis(filtered_telemetry, alerts_df, risk_threshold)
render_kpi_cards(kpis)

# Telemetry section
st.markdown("### Telemetry")
if filtered_telemetry.empty:
    st.info("No telemetry yet. Start the simulator or post a test row from Demo Tools.")
else:
    col_charts = st.columns([2, 1])
    with col_charts[0]:
        build_risk_chart(filtered_telemetry, risk_threshold)
        build_temp_humidity_chart(filtered_telemetry)
    with col_charts[1]:
        build_scatter(filtered_telemetry)

    st.markdown("#### Raw Telemetry")
    st.dataframe(filtered_telemetry, use_container_width=True, hide_index=True)

# Alerts section
render_alerts_table(alerts_df, CHAIN_UP, risk_threshold)
render_qr(alerts_df)

# Demo tools
st.markdown("### Demo Tools")
render_demo_tools(active_base)
