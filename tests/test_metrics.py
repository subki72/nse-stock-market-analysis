"""Offline unit tests for quantitative risk, return, and technical metrics."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.nse_analytics.data import (
    generate_synthetic_stock_prices,
    load_portfolio_prices,
    load_single_stock_ohlcv,
)
from src.nse_analytics.metrics import (
    compute_correlation_matrix,
    compute_cumulative_returns,
    compute_daily_returns,
    compute_moving_averages,
    compute_portfolio_summary,
    compute_single_stock_risk_stats,
)


def test_compute_portfolio_summary_matches_benchmark_csv() -> None:
    """Sharpe ratio with risk_free_rate=0.05 reproduces stock_analysis_summary.csv."""
    # Arrange
    prices_df = load_portfolio_prices(Path("stock_prices_clean.csv"))
    expected = pd.read_csv(Path("stock_analysis_summary.csv")).set_index("Ticker")

    # Act
    summary = compute_portfolio_summary(prices_df, risk_free_rate=0.05, trading_days=252)

    # Assert
    assert list(summary.index) == list(expected.index)
    assert summary.loc["JUBLFOOD.NS", "Sharpe Ratio"] == pytest.approx(0.934079776978876, rel=1e-9)
    max_diff = float((summary - expected).abs().max().max())
    assert max_diff < 1e-12


def test_compute_portfolio_summary_zero_volatility_guard() -> None:
    """Constant price series produces Sharpe Ratio 0.0 without division errors."""
    # Arrange
    dates = pd.bdate_range("2020-01-01", periods=10)
    prices = pd.DataFrame(
        {
            "FLAT.NS": [100.0] * 10,
            "TRENDING.NS": [100.0 + i * 2.0 for i in range(10)],
        },
        index=dates,
    )

    # Act
    summary = compute_portfolio_summary(prices, risk_free_rate=0.05, trading_days=252)

    # Assert
    assert summary.loc["FLAT.NS", "Annualized Risk (Vol)"] == 0.0
    assert summary.loc["FLAT.NS", "Sharpe Ratio"] == 0.0
    assert np.isfinite(summary["Sharpe Ratio"]).all()


def test_compute_portfolio_summary_rejects_invalid_inputs() -> None:
    """Guard clauses fail loudly on empty frames, tiny series, or invalid parameters."""
    # Arrange
    synthetic = generate_synthetic_stock_prices(periods=20)

    # Act & Assert
    with pytest.raises(ValueError, match="empty"):
        compute_portfolio_summary(pd.DataFrame())
    with pytest.raises(ValueError, match="At least 3"):
        compute_portfolio_summary(synthetic.iloc[:2])
    with pytest.raises(ValueError, match="trading_days"):
        compute_portfolio_summary(synthetic, trading_days=0)
    with pytest.raises(ValueError, match="risk_free_rate"):
        compute_portfolio_summary(synthetic, risk_free_rate=1.25)


def test_compute_moving_averages_windows_and_guards() -> None:
    """Moving averages match expected rolling window counts and validate window ordering."""
    # Arrange
    hdfc = load_single_stock_ohlcv(Path("Salinan HDFCBANK.NS.csv"))

    # Act
    ma_df = compute_moving_averages(hdfc["Adj Close"], short_window=10, long_window=50)

    # Assert
    assert list(ma_df.columns) == ["Price", "MA_10", "MA_50"]
    assert ma_df["MA_10"].isna().sum() == 9
    assert ma_df["MA_50"].isna().sum() == 49
    with pytest.raises(ValueError, match="short_window"):
        compute_moving_averages(hdfc["Adj Close"], short_window=0, long_window=10)
    with pytest.raises(ValueError, match="long_window"):
        compute_moving_averages(hdfc["Adj Close"], short_window=20, long_window=20)
    with pytest.raises(ValueError, match="empty"):
        compute_moving_averages(pd.Series(dtype=float))


def test_compute_daily_and_cumulative_returns_math() -> None:
    """Daily returns and cumulative compounding match closed-form math."""
    # Arrange
    prices = pd.Series([100.0, 110.0, 99.0], index=pd.bdate_range("2020-01-01", periods=3))

    # Act
    daily = compute_daily_returns(prices)
    growth = compute_cumulative_returns(daily)

    # Assert
    assert daily.iloc[0] == pytest.approx(0.10)
    assert daily.iloc[1] == pytest.approx(-0.10)
    assert growth.iloc[-1] == pytest.approx(0.99)


def test_compute_correlation_matrix_properties() -> None:
    """Correlation matrix is symmetric with 1.0 diagonal entries."""
    # Arrange
    prices = generate_synthetic_stock_prices(tickers=["A.NS", "B.NS", "C.NS"], periods=60)
    rets = compute_daily_returns(prices)

    # Act
    corr = compute_correlation_matrix(rets)

    # Assert
    assert corr.shape == (3, 3)
    assert np.allclose(np.diag(corr.to_numpy()), 1.0)
    assert ((corr >= -1.0) & (corr <= 1.0)).all().all()


def test_compute_single_stock_risk_stats_on_hdfc() -> None:
    """Single-stock risk stats match HDFC 2018-2020 historical performance bounds."""
    # Arrange
    hdfc = load_single_stock_ohlcv(Path("Salinan HDFCBANK.NS.csv"))

    # Act
    stats = compute_single_stock_risk_stats(hdfc, price_col="Adj Close")

    # Assert
    assert stats["final_growth_factor"] == pytest.approx(1.315174, rel=1e-4)
    assert stats["max_drawdown"] < 0.0
    assert stats["worst_day_return"] < 0.0 < stats["best_day_return"]
