"""
Composite scoring and ranking of filter-passed stocks.

Score = (vol_ratio_norm × 0.4) + (rsi_norm × 0.3) + (pe_norm × 0.3)

  vol_ratio_norm = min(vol_ratio / VOLUME_NORM_CAP, 1.0)
  rsi_norm       = (RSI - 50) / 50          [0 at RSI=50, 1 at RSI=100]
  pe_norm        = (PE_THRESHOLD - PE) / PE_THRESHOLD  [0 at PE=threshold, 1 at PE=0]
"""

import pandas as pd

from .config import (
    PE_THRESHOLD,
    SCORE_WEIGHT_PE,
    SCORE_WEIGHT_RSI,
    SCORE_WEIGHT_VOLUME,
    VOLUME_NORM_CAP,
)


def score_and_rank(df: pd.DataFrame) -> pd.DataFrame:
    """
    Adds a 'score' column to the passed-filter DataFrame and returns it
    sorted descending by score.
    """
    if df.empty:
        return df

    df = df.copy()

    vol_norm = (df["volume_ratio"] / VOLUME_NORM_CAP).clip(upper=1.0)
    rsi_norm = ((df["rsi"] - 50) / 50).clip(lower=0.0, upper=1.0)
    pe_norm = ((PE_THRESHOLD - df["pe"]) / PE_THRESHOLD).clip(lower=0.0, upper=1.0)

    df["score"] = (
        SCORE_WEIGHT_VOLUME * vol_norm
        + SCORE_WEIGHT_RSI * rsi_norm
        + SCORE_WEIGHT_PE * pe_norm
    ).round(4)

    return (
        df.sort_values("score", ascending=False)
        .reset_index(drop=True)
        .assign(rank=lambda d: d.index + 1)
    )
