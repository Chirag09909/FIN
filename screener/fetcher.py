"""
Data fetching: bulk OHLCV via yfinance.download(), then parallel PE fetch
only for the pre-filtered subset to minimise API calls.
"""

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd
import yfinance as yf

from .config import HISTORY_PERIOD, PE_FETCH_WORKERS

logger = logging.getLogger(__name__)


def fetch_ohlcv(tickers: list[str]) -> dict[str, pd.DataFrame]:
    """
    Bulk-download OHLCV history for all tickers.
    Returns {ticker: DataFrame(columns=[Open,High,Low,Close,Volume])}.
    """
    if not tickers:
        return {}

    logger.info("Downloading OHLCV for %d tickers…", len(tickers))
    raw = yf.download(
        tickers,
        period=HISTORY_PERIOD,
        auto_adjust=True,
        progress=False,
        threads=True,
        group_by="ticker",
    )

    result: dict[str, pd.DataFrame] = {}

    if len(tickers) == 1:
        ticker = tickers[0]
        if not raw.empty:
            result[ticker] = raw[["Open", "High", "Low", "Close", "Volume"]].copy()
        return result

    for ticker in tickers:
        try:
            df = raw[ticker].dropna(how="all")
            if len(df) >= 25:
                result[ticker] = df[["Open", "High", "Low", "Close", "Volume"]].copy()
        except (KeyError, TypeError):
            pass

    logger.info("OHLCV fetch complete: %d/%d tickers have usable data", len(result), len(tickers))
    return result


def _fetch_single_pe(ticker: str) -> tuple[str, float | None]:
    """Fetch trailingPE for one ticker; returns (ticker, pe_or_None)."""
    try:
        info = yf.Ticker(ticker).fast_info
        pe = getattr(info, "pe_ratio", None)
        if pe is None or np.isnan(pe) or pe <= 0:
            return ticker, None
        return ticker, float(pe)
    except Exception:
        return ticker, None


def fetch_pe_ratios(tickers: list[str]) -> dict[str, float]:
    """
    Fetch P/E ratios for the given tickers in parallel.
    Returns {ticker: pe_value}; tickers with no valid PE are omitted.
    """
    if not tickers:
        return {}

    logger.info("Fetching PE ratios for %d pre-filtered tickers…", len(tickers))
    pe_map: dict[str, float] = {}

    with ThreadPoolExecutor(max_workers=PE_FETCH_WORKERS) as pool:
        futures = {pool.submit(_fetch_single_pe, t): t for t in tickers}
        for future in as_completed(futures):
            ticker, pe = future.result()
            if pe is not None:
                pe_map[ticker] = pe

    logger.info("PE fetch complete: %d/%d tickers returned a valid PE", len(pe_map), len(tickers))
    return pe_map


def get_latest_price(ohlcv: pd.DataFrame) -> float | None:
    """Return the most recent closing price from an OHLCV DataFrame."""
    try:
        return float(ohlcv["Close"].dropna().iloc[-1])
    except (IndexError, KeyError):
        return None
