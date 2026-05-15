# Stock Screener

A real-time stock screening dashboard built with Python, yfinance, and Streamlit.

Screens either **Nifty 500** (NSE India) or **S&P 500** (NYSE/NASDAQ US) stocks against three momentum/value filters, ranks survivors by a composite score, and refreshes automatically every 5 minutes.

---

## Filters Applied

| Filter | Condition | Purpose |
|---|---|---|
| P/E Ratio | < 20 | Value screen — avoid overvalued stocks |
| Volume Spike | > 2× 20-day average | Momentum confirmation |
| RSI (14-period) | > 50 | Upward price momentum |

---

## Ranking (Composite Score)

Stocks passing all three filters are ranked by a weighted composite:

```
score = (vol_ratio_norm × 0.4) + (rsi_norm × 0.3) + (pe_norm × 0.3)

where:
  vol_ratio_norm = min(vol_ratio / 5, 1.0)    # capped at 5× for fairness
  rsi_norm       = (RSI - 50) / 50            # 0 at RSI=50, 1 at RSI=100
  pe_norm        = (20 - PE) / 20             # 0 at PE=20, 1 at PE=0
```

---

## Project Structure

```
stock-screener/
├── app.py                  # Streamlit UI entry point
├── requirements.txt
├── README.md
└── screener/
    ├── __init__.py
    ├── universe.py         # Fetches Nifty500 / S&P500 ticker lists
    ├── fetcher.py          # Bulk OHLCV download + parallel PE fetch
    ├── indicators.py       # RSI and volume ratio calculations
    ├── filters.py          # Applies the three screening filters
    └── scorer.py           # Composite score + ranking
```

---

## Installation

### Prerequisites
- Python 3.10 or higher
- pip

### Setup

```bash
# Clone or download the project
cd stock-screener

# Create a virtual environment (recommended)
python -m venv venv

# Activate it
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## Usage

```bash
streamlit run app.py
```

The browser opens automatically at `http://localhost:8501`.

1. Select market in the sidebar: **Nifty 500 (NSE)** or **S&P 500 (NYSE)**
2. Click **Run Scan Now** for an immediate scan, or wait for the 5-minute auto-refresh
3. Results table shows: Ticker, Price, P/E, Volume Ratio, RSI, Composite Score

---

## Data Source

All data is fetched from **Yahoo Finance** via the [yfinance](https://github.com/ranaroussi/yfinance) library.

- NSE tickers use the `.NS` suffix (e.g., `RELIANCE.NS`)
- Nifty 500 constituent list is sourced from the NSE India archives CSV
- S&P 500 constituent list is sourced from Wikipedia

### Rate Limits

yfinance relies on Yahoo Finance's public API which has no official SLA. If you see errors:
- Reduce scan frequency or universe size
- Wait a few minutes and retry
- The app automatically skips tickers that fail to fetch

---

## Configuration

All tuneable constants are in [screener/config.py](screener/config.py):

| Constant | Default | Description |
|---|---|---|
| `PE_THRESHOLD` | 20 | Maximum P/E to pass filter |
| `VOLUME_SPIKE_MULTIPLIER` | 2.0 | Minimum volume ratio vs 20-day avg |
| `RSI_THRESHOLD` | 50 | Minimum RSI to pass filter |
| `RSI_PERIOD` | 14 | Lookback period for RSI |
| `VOLUME_AVG_PERIOD` | 20 | Rolling window for average volume |
| `REFRESH_INTERVAL_SECONDS` | 300 | Auto-refresh interval (5 min) |
| `PE_FETCH_WORKERS` | 10 | Parallel threads for PE fetching |
| `HISTORY_PERIOD` | `"60d"` | yfinance history window |

---

## Limitations

- **Market hours**: yfinance returns the latest available data; outside market hours this is the prior close
- **PE availability**: Some stocks (negative earnings, recent IPOs) have no PE — they are excluded
- **Nifty 500 list**: Fetched from NSE archives; may lag index reconstitutions by a few days
- **No real-time tick data**: yfinance provides delayed/EOD data, not live tick-by-tick prices
