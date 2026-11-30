"""Offline unit tests for NSE stock data loaders and synthetic generator."""

from __future__ import annotations

import builtins
from pathlib import Path

import pandas as pd
import pytest

from src.nse_analytics.data import (
    clear_data_cache,
    generate_synthetic_stock_prices,
    get_cached_portfolio_prices,
    load_portfolio_prices,
    load_single_stock_ohlcv,
)


def test_load_single_stock_ohlcv_cleans_missing_rows() -> None:
    """Loading bundled HDFC OHLCV drops missing row cleanly without inplace mutation."""
    # Arrange
    csv_path = Path("Salinan HDFCBANK.NS.csv")

    # Act
    df = load_single_stock_ohlcv(csv_path, drop_na=True)

    # Assert
    assert isinstance(df.index, pd.DatetimeIndex)
    assert len(df) == 490
    assert df.isna().sum().sum() == 0
    assert "Adj Close" in df.columns


def test_load_single_stock_ohlcv_missing_file_raises(tmp_path: Path) -> None:
    """Missing OHLCV CSV file raises explicit FileNotFoundError."""
    # Arrange
    missing = tmp_path / "does_not_exist.csv"

    # Act & Assert
    with pytest.raises(FileNotFoundError):
        load_single_stock_ohlcv(missing)


def test_load_portfolio_prices_bundled_csv() -> None:
    """Bundled multi-stock CSV loads all 5 NSE tickers offline with zero nulls."""
    # Arrange
    csv_path = Path("stock_prices_clean.csv")

    # Act
    prices = load_portfolio_prices(csv_path, allow_remote=False)

    # Assert
    assert prices.shape == (491, 5)
    assert list(prices.columns) == [
        "HDFCBANK.NS",
        "JINDALSTEL.NS",
        "JUBLFOOD.NS",
        "SUNPHARMA.NS",
        "TCS.NS",
    ]
    assert prices.isna().sum().sum() == 0


def test_load_portfolio_prices_filters_and_rejects_unknown() -> None:
    """Ticker filtering preserves requested symbols and rejects unknown tickers."""
    # Arrange
    csv_path = Path("stock_prices_clean.csv")

    # Act
    subset = load_portfolio_prices(csv_path, tickers=["TCS.NS", "HDFCBANK.NS"])

    # Assert
    assert list(subset.columns) == ["TCS.NS", "HDFCBANK.NS"]
    with pytest.raises(ValueError, match="Unknown ticker"):
        load_portfolio_prices(csv_path, tickers=["INVALID.NS"])


def test_load_portfolio_prices_synthetic_fallback_and_strict_error(
    tmp_path: Path,
) -> None:
    """Missing portfolio CSV either fails loudly or uses synthetic fallback when enabled."""
    # Arrange
    missing = tmp_path / "missing_prices.csv"

    # Act & Assert
    with pytest.raises(FileNotFoundError):
        load_portfolio_prices(missing, fallback_synthetic=False)

    synthetic = load_portfolio_prices(
        missing,
        tickers=["TCS.NS", "INFY.NS"],
        fallback_synthetic=True,
    )
    assert synthetic.shape == (252, 2)
    assert list(synthetic.columns) == ["TCS.NS", "INFY.NS"]
    assert (synthetic > 0.0).all().all()


def test_load_portfolio_prices_remote_failure_uses_local_csv(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When allow_remote=True fails offline, loader gracefully falls back to local CSV."""
    # Arrange
    real_import = builtins.__import__

    def blocked_yfinance(name: str, *args: object, **kwargs: object) -> object:
        if name == "yfinance":
            raise ImportError("Simulated offline environment without yfinance")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked_yfinance)

    # Act
    prices = load_portfolio_prices(
        Path("stock_prices_clean.csv"),
        allow_remote=True,
        timeout_seconds=2.0,
    )

    # Assert
    assert prices.shape == (491, 5)


def test_generate_synthetic_stock_prices_deterministic_and_guarded() -> None:
    """Synthetic GBM generator is deterministic by seed and guards invalid params."""
    # Arrange & Act
    first = generate_synthetic_stock_prices(tickers=["A.NS", "B.NS"], periods=30, seed=7)
    second = generate_synthetic_stock_prices(tickers=["A.NS", "B.NS"], periods=30, seed=7)

    # Assert
    pd.testing.assert_frame_equal(first, second)
    with pytest.raises(ValueError, match="periods"):
        generate_synthetic_stock_prices(periods=1)
    with pytest.raises(ValueError, match="tickers"):
        generate_synthetic_stock_prices(tickers=[])
    with pytest.raises(ValueError, match="initial_price"):
        generate_synthetic_stock_prices(initial_price=-5.0)


def test_get_cached_portfolio_prices_returns_defensive_copy() -> None:
    """Mutating a returned cached frame does not corrupt subsequent cache hits."""
    # Arrange
    clear_data_cache()
    first = get_cached_portfolio_prices("stock_prices_clean.csv")
    first.iloc[0, 0] = -999.0

    # Act
    second = get_cached_portfolio_prices("stock_prices_clean.csv")

    # Assert
    assert second.iloc[0, 0] > 0.0
    clear_data_cache()
