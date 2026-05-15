"""
Technical indicator calculations: RSI (14-period) and volume ratio.
"""

import numpy as np
import pandas as pd

from .config import RSI_PERIOD, VOLUME_AVG_PERIOD


def calculate_rsi(close: pd.Series, period: int = RSI_PERIOD) -> float | None:
    """
    Wilder's smoothed RSI. Returns the most recent RSI value, or None if
    there is insufficient data.
    """
    close = close.dropna()
    if len(close) < period + 1:
        return None

    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))

    val = rsi.dropna().iloc[-1] if not rsi.dropna().empty else None
    return float(val) if val is not None else None


def calculate_volume_ratio(volume: pd.Series, period: int = VOLUME_AVG_PERIOD) -> float | None:
    """
    Ratio of the most recent session's volume to the rolling N-day average.
    Returns None if there is insufficient data.
    """
    volume = volume.dropna()
    if len(volume) < period + 1:
        return None

    avg = volume.iloc[-period - 1 : -1].mean()
    if avg == 0:
        return None

    return float(volume.iloc[-1] / avg)


def compute_indicators(ohlcv: pd.DataFrame) -> dict[str, float | None]:
    """
    Given an OHLCV DataFrame, return a dict with keys 'rsi' and 'volume_ratio'.
    """
    return {
        "rsi": calculate_rsi(ohlcv["Close"]),
        "volume_ratio": calculate_volume_ratio(ohlcv["Volume"]),
    }
