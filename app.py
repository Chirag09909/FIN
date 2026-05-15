"""
Stock Screener — Streamlit UI
Run with:  streamlit run app.py
"""

import logging
import time
from datetime import datetime

import pandas as pd
import streamlit as st
from streamlit_autorefresh import st_autorefresh

from screener.config import (
    PE_THRESHOLD,
    REFRESH_INTERVAL_SECONDS,
    RSI_THRESHOLD,
    VOLUME_SPIKE_MULTIPLIER,
)
from screener.filters import run_screen
from screener.scorer import score_and_rank
from screener.universe import get_nifty500_tickers, get_sp500_tickers

logging.basicConfig(level=logging.INFO)

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Stock Screener",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Auto-refresh (5 min) ─────────────────────────────────────────────────────
_refresh_count = st_autorefresh(
    interval=REFRESH_INTERVAL_SECONDS * 1000,
    limit=None,
    key="autorefresh",
)

# ── Session state defaults ────────────────────────────────────────────────────
if "results" not in st.session_state:
    st.session_state.results = pd.DataFrame()
if "last_scan_time" not in st.session_state:
    st.session_state.last_scan_time = None
if "scan_duration" not in st.session_state:
    st.session_state.scan_duration = None
if "total_scanned" not in st.session_state:
    st.session_state.total_scanned = 0
if "is_scanning" not in st.session_state:
    st.session_state.is_scanning = False
if "market" not in st.session_state:
    st.session_state.market = "S&P 500 (NYSE/NASDAQ)"


# ── Ticker loader (cached per market, 1h TTL) ─────────────────────────────────
@st.cache_data(ttl=3600, show_spinner=False)
def load_tickers(market: str) -> list[str]:
    if market.startswith("Nifty"):
        return get_nifty500_tickers()
    return get_sp500_tickers()


# ── Core scan (cached 5 min) ──────────────────────────────────────────────────
@st.cache_data(ttl=REFRESH_INTERVAL_SECONDS, show_spinner=False)
def cached_scan(market: str, _cache_key: int) -> tuple[pd.DataFrame, int, float]:
    """Returns (ranked_df, total_tickers_scanned, elapsed_seconds)."""
    tickers = load_tickers(market)
    t0 = time.perf_counter()
    raw = run_screen(tickers)
    ranked = score_and_rank(raw)
    elapsed = time.perf_counter() - t0
    return ranked, len(tickers), elapsed


def trigger_scan(market: str, cache_key: int) -> None:
    with st.spinner("Scanning… this may take 30–90 seconds"):
        df, total, elapsed = cached_scan(market, cache_key)
    st.session_state.results = df
    st.session_state.last_scan_time = datetime.now()
    st.session_state.scan_duration = elapsed
    st.session_state.total_scanned = total


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("📈 Stock Screener")
    st.markdown("---")

    market = st.radio(
        "Select Market",
        options=["S&P 500 (NYSE/NASDAQ)", "Nifty 500 (NSE India)"],
        index=0 if st.session_state.market.startswith("S") else 1,
    )
    if market != st.session_state.market:
        st.session_state.market = market
        st.session_state.results = pd.DataFrame()
        st.session_state.last_scan_time = None
        cached_scan.clear()

    st.markdown("---")
    st.subheader("Active Filters")
    st.markdown(
        f"""
| Filter | Threshold |
|---|---|
| P/E Ratio | < **{PE_THRESHOLD}** |
| Volume Spike | > **{VOLUME_SPIKE_MULTIPLIER}×** 20-day avg |
| RSI (14) | > **{RSI_THRESHOLD}** |
"""
    )
    st.markdown("---")
    st.subheader("Composite Score Weights")
    st.markdown(
        """
| Signal | Weight |
|---|---|
| Volume Ratio | 40 % |
| RSI | 30 % |
| P/E (inverse) | 30 % |
"""
    )
    st.markdown("---")

    if st.button("🔄 Run Scan Now", use_container_width=True, type="primary"):
        cached_scan.clear()
        trigger_scan(market, int(time.time()))

    st.markdown("---")
    st.caption(f"Auto-refreshes every {REFRESH_INTERVAL_SECONDS // 60} min")
    if st.session_state.last_scan_time:
        st.caption(
            f"Last scan: {st.session_state.last_scan_time.strftime('%H:%M:%S')}  "
            f"({st.session_state.scan_duration:.0f}s)"
        )


# ── Auto-trigger scan on first load or after market change ────────────────────
if st.session_state.results.empty and not st.session_state.is_scanning:
    st.session_state.is_scanning = True
    trigger_scan(market, _refresh_count)
    st.session_state.is_scanning = False


# ── Main content ──────────────────────────────────────────────────────────────
st.header(f"Stock Screener — {market}")

results: pd.DataFrame = st.session_state.results

# ── Summary metrics row ───────────────────────────────────────────────────────
col1, col2, col3, col4 = st.columns(4)
col1.metric("Universe", f"{st.session_state.total_scanned:,} stocks")
col2.metric("Passed All Filters", len(results))
col3.metric(
    "Last Refreshed",
    st.session_state.last_scan_time.strftime("%H:%M:%S")
    if st.session_state.last_scan_time
    else "—",
)
col4.metric(
    "Scan Duration",
    f"{st.session_state.scan_duration:.0f}s"
    if st.session_state.scan_duration
    else "—",
)

st.markdown("---")

# ── Results table ─────────────────────────────────────────────────────────────
if results.empty:
    st.info(
        "No stocks currently pass all three filters. "
        "This is normal during low-volatility or pre-market sessions. "
        "The screen will refresh automatically every 5 minutes."
    )
else:
    st.subheader(f"Top {len(results)} Ranked Results")

    display = results.copy()

    # Format columns for display
    currency = "₹" if market.startswith("Nifty") else "$"
    display["Price"] = display["price"].apply(
        lambda x: f"{currency}{x:,.2f}" if x else "—"
    )
    display["P/E"] = display["pe"].apply(lambda x: f"{x:.1f}")
    display["Vol Ratio"] = display["volume_ratio"].apply(lambda x: f"{x:.2f}×")
    display["RSI"] = display["rsi"].apply(lambda x: f"{x:.1f}")
    display["Score"] = display["score"].apply(lambda x: f"{x:.4f}")
    display["Rank"] = display["rank"]
    display["Ticker"] = display["ticker"]

    table = display[["Rank", "Ticker", "Price", "P/E", "Vol Ratio", "RSI", "Score"]]

    # Colour-code via pandas Styler
    def colour_rsi(val: str) -> str:
        v = float(val)
        if v >= 65:
            return "background-color: #1a6b3c; color: white"
        if v >= 55:
            return "background-color: #2d8a50; color: white"
        return "background-color: #e6f4ea; color: black"

    def colour_vol(val: str) -> str:
        v = float(val.replace("×", ""))
        if v >= 4:
            return "background-color: #1a6b3c; color: white"
        if v >= 2.5:
            return "background-color: #2d8a50; color: white"
        return "background-color: #e6f4ea; color: black"

    def colour_pe(val: str) -> str:
        v = float(val)
        if v < 10:
            return "background-color: #1a6b3c; color: white"
        if v < 15:
            return "background-color: #2d8a50; color: white"
        return "background-color: #fff8e1; color: black"

    def colour_score(val: str) -> str:
        v = float(val)
        if v >= 0.7:
            return "background-color: #1a3c6b; color: white"
        if v >= 0.5:
            return "background-color: #2d508a; color: white"
        return "background-color: #e8eaf6; color: black"

    styled = (
        table.style.applymap(colour_rsi, subset=["RSI"])
        .applymap(colour_vol, subset=["Vol Ratio"])
        .applymap(colour_pe, subset=["P/E"])
        .applymap(colour_score, subset=["Score"])
        .set_properties(**{"text-align": "center"})
        .set_table_styles(
            [
                {
                    "selector": "th",
                    "props": [
                        ("background-color", "#0e1117"),
                        ("color", "white"),
                        ("font-weight", "bold"),
                        ("text-align", "center"),
                        ("padding", "8px 12px"),
                    ],
                },
                {
                    "selector": "td",
                    "props": [("padding", "6px 12px")],
                },
            ]
        )
        .hide(axis="index")
    )

    st.dataframe(styled, use_container_width=True, height=min(600, 60 + len(table) * 38))

    # ── Legend ────────────────────────────────────────────────────────────────
    with st.expander("Colour Legend"):
        leg_col1, leg_col2, leg_col3 = st.columns(3)
        with leg_col1:
            st.markdown("**RSI**")
            st.markdown("🟩 Dark green ≥ 65 | 🟢 Green ≥ 55 | Light = 50–55")
        with leg_col2:
            st.markdown("**Volume Ratio**")
            st.markdown("🟩 Dark green ≥ 4× | 🟢 Green ≥ 2.5× | Light = 2–2.5×")
        with leg_col3:
            st.markdown("**P/E Ratio**")
            st.markdown("🟩 Dark green < 10 | 🟢 Green < 15 | Yellow = 15–20")

    # ── Score formula explanation ─────────────────────────────────────────────
    with st.expander("How the composite score is calculated"):
        st.latex(
            r"""
            \text{score} =
            0.4 \times \min\!\left(\frac{\text{VolRatio}}{5},\,1\right)
            +\; 0.3 \times \frac{\text{RSI} - 50}{50}
            +\; 0.3 \times \frac{20 - \text{PE}}{20}
            """
        )
        st.caption(
            "All three components are normalised to [0, 1] before weighting. "
            "Higher score = stronger combined signal."
        )

    # ── CSV download ──────────────────────────────────────────────────────────
    csv = results.to_csv(index=False)
    st.download_button(
        label="⬇ Download results as CSV",
        data=csv,
        file_name=f"screener_{market.split()[0]}_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
        mime="text/csv",
    )

# ── Footer ────────────────────────────────────────────────────────────────────
st.markdown("---")
st.caption(
    "Data sourced from Yahoo Finance via yfinance. "
    "Delayed/EOD data — not real-time tick prices. "
    "Not financial advice."
)
