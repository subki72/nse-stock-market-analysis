"""Offline-first data loaders and synthetic stock generator for NSE analytics."""

from __future__ import annotations

from collections.abc import Sequence
import logging
from pathlib import Path

import numpy as np
import pandas as pd

from src.nse_analytics.config import (
    DEFAULT_END_DATE,
    DEFAULT_HDFC_CSV,
    DEFAULT_PORTFOLIO_CSV,
    DEFAULT_START_DATE,
    DEFAULT_TICKERS,
)

logger = logging.getLogger(__name__)

CACHE_MAX_ENTRIES = 16
MIN_PERIODS = 2
TRADING_DAYS_PER_YEAR = 252
DEFAULT_ANNUAL_DRIFT = 0.12
DEFAULT_ANNUAL_VOL = 0.25
SYNTHETIC_PRICE_DECIMALS = 4

_PORTFOLIO_CACHE: dict[str, pd.DataFrame] = {}


def clear_data_cache() -> None:
    """Clear the bounded in-memory portfolio DataFrame cache."""
    _PORTFOLIO_CACHE.clear()
    logger.info("Cleared in-memory portfolio dataset cache")


def _simulate_gbm_path(
    rng: np.random.Generator,
    periods: int,
    idx: int,
    initial_price: float,
) -> np.ndarray:
    """Simulate a single ticker Geometric Brownian Motion closing price path."""
    dt = 1.0 / TRADING_DAYS_PER_YEAR
    drift = DEFAULT_ANNUAL_DRIFT + (idx * 0.02)
    vol = DEFAULT_ANNUAL_VOL + (idx * 0.015)
    shocks = rng.normal(loc=(drift - 0.5 * vol**2) * dt, scale=vol * np.sqrt(dt), size=periods)
    shocks[0] = 0.0
    base = initial_price * (1.0 + 0.1 * idx)
    return np.round(base * np.exp(np.cumsum(shocks)), SYNTHETIC_PRICE_DECIMALS)


def generate_synthetic_stock_prices(
    tickers: Sequence[str] = DEFAULT_TICKERS,
    periods: int = TRADING_DAYS_PER_YEAR,
    start_date: str = DEFAULT_START_DATE,
    seed: int = 42,
    initial_price: float = 500.0,
) -> pd.DataFrame:
    """Generate deterministic Geometric Brownian Motion stock price paths.

    Args:
        tickers: Ordered ticker symbols for generated columns.
        periods: Number of business days to simulate (minimum 2).
        start_date: ISO start date for the business-day index.
        seed: Random generator seed for reproducibility.
        initial_price: Positive starting asset price before drift/volatility.

    Returns:
        DataFrame indexed by Date with one simulated price column per ticker.

    Raises:
        ValueError: If tickers is empty, periods < 2, or initial_price <= 0.
    """
    ticker_list = [t.strip() for t in tickers if t.strip()]
    if not ticker_list:
        raise ValueError("tickers must contain at least one non-empty symbol")
    if periods < MIN_PERIODS:
        raise ValueError(f"periods must be at least {MIN_PERIODS}, got {periods}")
    if initial_price <= 0.0:
        raise ValueError(f"initial_price must be positive, got {initial_price}")

    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start=start_date, periods=periods, name="Date")
    series_map = {
        symbol: _simulate_gbm_path(rng, periods, idx, initial_price) for idx, symbol in enumerate(ticker_list)
    }
    df = pd.DataFrame(series_map, index=dates)
    logger.info("Generated synthetic GBM prices (%d rows, %d tickers, seed=%d)", len(df), len(df.columns), seed)
    return df


def _read_csv_with_date_index(csv_path: Path) -> pd.DataFrame:
    """Read a CSV file and parse its Date column into a sorted DatetimeIndex."""
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    df = pd.read_csv(csv_path)
    if "Date" not in df.columns:
        raise ValueError(f"CSV {csv_path} is missing mandatory 'Date' column")

    df["Date"] = pd.to_datetime(df["Date"])
    df = df.set_index("Date").sort_index()
    return df


def load_single_stock_ohlcv(
    csv_path: Path | str = DEFAULT_HDFC_CSV,
    *,
    drop_na: bool = True,
) -> pd.DataFrame:
    """Load single-ticker historical OHLCV data cleanly from a local CSV.

    Args:
        csv_path: Path to the single-stock OHLCV CSV file.
        drop_na: Whether to drop rows containing any missing values.

    Returns:
        Cleaned OHLCV DataFrame indexed by Date.

    Raises:
        FileNotFoundError: If csv_path does not exist.
        ValueError: If price columns are missing or cleaned dataset is empty.
    """
    path = Path(csv_path)
    df = _read_csv_with_date_index(path)
    if "Adj Close" not in df.columns and "Close" not in df.columns:
        raise ValueError(f"OHLCV CSV {path} must contain 'Adj Close' or 'Close'")

    before_rows = len(df)
    if drop_na:
        df = df.dropna().copy()
    dropped = before_rows - len(df)
    if dropped > 0:
        logger.warning("Dropped %d incomplete row(s) from %s", dropped, path.name)

    if df.empty:
        raise ValueError(f"Dataset {path} contains no valid rows after cleaning")

    logger.info("Loaded single-stock OHLCV from %s (%d rows)", path.name, len(df))
    return df


def _filter_tickers(df: pd.DataFrame, tickers: Sequence[str] | None) -> pd.DataFrame:
    """Select requested ticker columns and fail loudly if any symbol is missing."""
    if tickers is None:
        return df.copy()
    requested = [t.strip() for t in tickers if t.strip()]
    if not requested:
        raise ValueError("Requested tickers list cannot be empty")
    missing = [t for t in requested if t not in df.columns]
    if missing:
        raise ValueError(f"Unknown ticker(s) requested: {missing}. Available: {list(df.columns)}")
    return df[requested].copy()


def _fetch_remote_yfinance(
    tickers: Sequence[str],
    start_date: str,
    end_date: str,
    timeout_seconds: float,
) -> pd.DataFrame:
    """Optionally download Close prices via yfinance with explicit timeout guard."""
    if timeout_seconds <= 0.0:
        raise ValueError(f"timeout_seconds must be positive, got {timeout_seconds}")
    try:
        import yfinance as yf  # type: ignore[import-untyped]

        raw = yf.download(
            list(tickers),
            start=start_date,
            end=end_date,
            progress=False,
            timeout=timeout_seconds,
        )
        if raw is not None and not raw.empty and "Close" in raw:
            close_df = raw["Close"]
            if isinstance(close_df, pd.Series):
                close_df = close_df.to_frame(name=tickers[0])
            cleaned = close_df.dropna(how="all").copy()
            if not cleaned.empty:
                logger.info("Fetched remote Yahoo Finance prices (%d rows)", len(cleaned))
                return cleaned
    except (
        ImportError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
        TimeoutError,
        RuntimeError,
    ) as exc:
        logger.warning("Remote Yahoo Finance download failed (%s); using offline fallback", exc)
    return pd.DataFrame()


def _load_local_portfolio_csv(path: Path, tickers: Sequence[str] | None) -> pd.DataFrame:
    """Load, filter, and clean a local multi-stock closing price CSV."""
    df = _filter_tickers(_read_csv_with_date_index(path), tickers).dropna().copy()
    if df.empty:
        raise ValueError(f"Portfolio CSV {path} contains no valid rows")
    logger.info("Loaded portfolio prices from %s (%d rows, %d tickers)", path.name, len(df), len(df.columns))
    return df


def load_portfolio_prices(
    csv_path: Path | str = DEFAULT_PORTFOLIO_CSV,
    tickers: Sequence[str] | None = None,
    *,
    allow_remote: bool = False,
    fallback_synthetic: bool = False,
    start_date: str = DEFAULT_START_DATE,
    end_date: str = DEFAULT_END_DATE,
    timeout_seconds: float = 10.0,
) -> pd.DataFrame:
    """Load multi-stock closing prices offline-first with safe fallback options.

    Args:
        csv_path: Local multi-stock CSV path (defaults to bundled dataset).
        tickers: Optional subset of ticker columns to retain.
        allow_remote: When True, attempts yfinance download before local fallback.
        fallback_synthetic: When True and local CSV is absent, generates GBM series.
        start_date: Remote download or synthetic series start date.
        end_date: Remote download end date.
        timeout_seconds: Network timeout passed to optional yfinance fetch.

    Returns:
        DataFrame of aligned closing prices indexed by Date.

    Raises:
        FileNotFoundError: If local CSV is missing and fallback_synthetic is False.
        ValueError: If requested tickers are invalid or dataset is empty.
    """
    selected = tuple(tickers) if tickers is not None else DEFAULT_TICKERS
    if allow_remote:
        remote_df = _fetch_remote_yfinance(selected, start_date, end_date, timeout_seconds)
        if not remote_df.empty:
            return _filter_tickers(remote_df, tickers)

    path = Path(csv_path)
    if path.exists():
        return _load_local_portfolio_csv(path, tickers)

    if fallback_synthetic:
        logger.warning("Local CSV %s not found; generating deterministic synthetic stock data", path)
        return generate_synthetic_stock_prices(tickers=selected, start_date=start_date)

    raise FileNotFoundError(f"Portfolio CSV not found at {path}")


def get_cached_portfolio_prices(
    csv_path: Path | str = DEFAULT_PORTFOLIO_CSV,
    tickers: Sequence[str] | None = None,
) -> pd.DataFrame:
    """Load and cache local portfolio closing prices safely by path and tickers.

    Args:
        csv_path: Local portfolio CSV path.
        tickers: Optional subset of ticker symbols.

    Returns:
        Defensive copy of the cached portfolio DataFrame.
    """
    resolved = str(Path(csv_path).resolve())
    ticker_key = ",".join(tickers) if tickers else "*"
    cache_key = f"{resolved}|{ticker_key}"
    if cache_key in _PORTFOLIO_CACHE:
        logger.info("Portfolio cache hit for key %s", Path(csv_path).name)
        return _PORTFOLIO_CACHE[cache_key].copy()

    if len(_PORTFOLIO_CACHE) >= CACHE_MAX_ENTRIES:
        oldest_key = next(iter(_PORTFOLIO_CACHE))
        _PORTFOLIO_CACHE.pop(oldest_key, None)

    df = load_portfolio_prices(csv_path=csv_path, tickers=tickers, allow_remote=False)
    _PORTFOLIO_CACHE[cache_key] = df
    return df.copy()
