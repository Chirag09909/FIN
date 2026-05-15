"""
Screening pipeline: applies the three filters and orchestrates the two-phase
fetch strategy (bulk OHLCV → pre-filter → targeted PE fetch → final filter).
"""

import logging

import pandas as pd

from .config import PE_THRESHOLD, RSI_THRESHOLD, VOLUME_SPIKE_MULTIPLIER
from .fetcher import fetch_ohlcv, fetch_pe_ratios, get_latest_price
from .indicators import compute_indicators

logger = logging.getLogger(__name__)


def run_screen(tickers: list[str]) -> pd.DataFrame:
    """
    Full screening pipeline for the given ticker list.

    Returns a DataFrame with columns:
        ticker, price, pe, volume_ratio, rsi
    containing only stocks that pass all three filters.
    """
    if not tickers:
        return _empty_result()

    # Phase 1: bulk OHLCV download
    ohlcv_map = fetch_ohlcv(tickers)
    if not ohlcv_map:
        logger.warning("No OHLCV data returned — aborting screen")
        return _empty_result()

    # Phase 2: compute indicators and pre-filter (RSI + volume)
    pre_filtered: list[dict] = []
    for ticker, df in ohlcv_map.items():
        ind = compute_indicators(df)
        rsi = ind["rsi"]
        vol_ratio = ind["volume_ratio"]

        if rsi is None or vol_ratio is None:
            continue
        if rsi <= RSI_THRESHOLD:
            continue
        if vol_ratio < VOLUME_SPIKE_MULTIPLIER:
            continue

        price = get_latest_price(df)
        pre_filtered.append(
            {
                "ticker": ticker,
                "price": price,
                "volume_ratio": vol_ratio,
                "rsi": rsi,
            }
        )

    logger.info(
        "Pre-filter (RSI+Volume): %d/%d passed", len(pre_filtered), len(ohlcv_map)
    )

    if not pre_filtered:
        return _empty_result()

    # Phase 3: fetch PE only for surviving tickers
    surviving_tickers = [row["ticker"] for row in pre_filtered]
    pe_map = fetch_pe_ratios(surviving_tickers)

    # Phase 4: apply PE filter
    passed: list[dict] = []
    for row in pre_filtered:
        pe = pe_map.get(row["ticker"])
        if pe is None or pe >= PE_THRESHOLD:
            continue
        passed.append({**row, "pe": pe})

    logger.info("PE filter (PE<%d): %d/%d passed", PE_THRESHOLD, len(passed), len(pre_filtered))

    if not passed:
        return _empty_result()

    return pd.DataFrame(passed)[["ticker", "price", "pe", "volume_ratio", "rsi"]]


def _empty_result() -> pd.DataFrame:
    return pd.DataFrame(columns=["ticker", "price", "pe", "volume_ratio", "rsi"])
