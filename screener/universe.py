"""
Fetches constituent ticker lists for Nifty 500 (NSE) and S&P 500 (NYSE/NASDAQ).
"""

import logging
import requests
import pandas as pd

logger = logging.getLogger(__name__)

_NSE_CSV_URL = (
    "https://archives.nseindia.com/content/indices/ind_nifty500list.csv"
)
_SP500_WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"

_NSE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/",
}


def get_nifty500_tickers() -> list[str]:
    """Return Nifty 500 tickers in yfinance format (SYMBOL.NS)."""
    try:
        resp = requests.get(_NSE_CSV_URL, headers=_NSE_HEADERS, timeout=15)
        resp.raise_for_status()
        df = pd.read_csv(pd.io.common.StringIO(resp.text))
        symbols = df["Symbol"].dropna().str.strip().tolist()
        tickers = [f"{s}.NS" for s in symbols if s and not s.upper().startswith("DUMMY")]
        logger.info("Loaded %d Nifty 500 tickers from NSE archives", len(tickers))
        return tickers
    except Exception as exc:
        logger.warning("NSE CSV fetch failed (%s); falling back to Wikipedia", exc)
        return _nifty500_from_wikipedia()


def _nifty500_from_wikipedia() -> list[str]:
    """Fallback: scrape Nifty 500 from Wikipedia."""
    try:
        tables = pd.read_html("https://en.wikipedia.org/wiki/NIFTY_500")
        for tbl in tables:
            cols = [c.lower() for c in tbl.columns]
            symbol_col = next(
                (tbl.columns[i] for i, c in enumerate(cols) if "symbol" in c), None
            )
            if symbol_col and len(tbl) > 50:
                symbols = tbl[symbol_col].dropna().str.strip().tolist()
                tickers = [f"{s}.NS" for s in symbols if s]
                logger.info(
                    "Loaded %d Nifty 500 tickers from Wikipedia fallback", len(tickers)
                )
                return tickers
    except Exception as exc:
        logger.error("Wikipedia Nifty 500 fallback also failed: %s", exc)
    return []


def get_sp500_tickers() -> list[str]:
    """Return S&P 500 tickers from Wikipedia (with User-Agent to avoid 403)."""
    try:
        resp = requests.get(
            _SP500_WIKI_URL,
            headers=_NSE_HEADERS,
            timeout=15,
        )
        resp.raise_for_status()
        tables = pd.read_html(pd.io.common.StringIO(resp.text))
        df = tables[0]
        tickers = df["Symbol"].str.replace(".", "-", regex=False).tolist()
        logger.info("Loaded %d S&P 500 tickers from Wikipedia", len(tickers))
        return tickers
    except Exception as exc:
        logger.error("S&P 500 Wikipedia fetch failed: %s", exc)
        return []
