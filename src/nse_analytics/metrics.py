"""Technical and risk-adjusted quantitative analytics for NSE equities."""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from src.nse_analytics.config import DEFAULT_RISK_FREE_RATE, DEFAULT_TRADING_DAYS

logger = logging.getLogger(__name__)

MIN_PRICE_OBSERVATIONS = 3
MIN_RETURN_OBSERVATIONS = 2


def compute_moving_averages(
    series: pd.Series,
    short_window: int = 10,
    long_window: int = 50,
) -> pd.DataFrame:
    """Compute short-term and medium-term simple moving averages for a price series.

    Args:
        series: Chronologically ordered price series.
        short_window: Lookback window in trading days for short-term trend.
        long_window: Lookback window in trading days for medium-term trend.

    Returns:
        DataFrame containing Price, MA_<short_window>, and MA_<long_window>.

    Raises:
        ValueError: If series is empty or moving-average windows are invalid.
    """
    if series.empty:
        raise ValueError("Cannot compute moving averages on an empty price series")
    if short_window < 1:
        raise ValueError(f"short_window must be >= 1, got {short_window}")
    if long_window <= short_window:
        raise ValueError(f"long_window ({long_window}) must exceed short_window ({short_window})")

    cleaned = series.dropna().astype(float)
    if cleaned.empty:
        raise ValueError("Price series contains only missing values")

    result = pd.DataFrame(
        {
            "Price": cleaned,
            f"MA_{short_window}": cleaned.rolling(window=short_window).mean(),
            f"MA_{long_window}": cleaned.rolling(window=long_window).mean(),
        },
        index=cleaned.index,
    )
    logger.info(
        "Computed MA_%d and MA_%d over %d observations",
        short_window,
        long_window,
        len(result),
    )
    return result


def compute_daily_returns(
    prices: pd.DataFrame | pd.Series,
    *,
    drop_na: bool = True,
) -> pd.DataFrame | pd.Series:
    """Compute simple percentage daily returns from closing prices.

    Args:
        prices: Closing price Series or multi-ticker DataFrame.
        drop_na: Whether to drop initial NaN rows introduced by pct_change.

    Returns:
        Daily percentage returns matching the input container type.

    Raises:
        ValueError: If input is empty or contains fewer than 2 rows when drop_na=True.
    """
    if prices.empty:
        raise ValueError("Cannot compute daily returns on empty prices")
    if drop_na and len(prices) < MIN_RETURN_OBSERVATIONS:
        raise ValueError("At least 2 price observations are required to compute daily returns")

    returns = prices.pct_change()
    if drop_na:
        returns = returns.dropna()
    logger.info("Computed daily returns (%d observations)", len(returns))
    return returns


def compute_cumulative_returns(
    daily_returns: pd.DataFrame | pd.Series,
) -> pd.DataFrame | pd.Series:
    """Compute cumulative investment growth factor starting from 1.0 capital.

    Args:
        daily_returns: Simple daily return Series or DataFrame.

    Returns:
        Cumulative growth factor (1.0 = initial capital).

    Raises:
        ValueError: If daily_returns is empty.
    """
    if daily_returns.empty:
        raise ValueError("Cannot compute cumulative returns on empty input")

    cleaned = daily_returns.dropna()
    if cleaned.empty:
        raise ValueError("Daily returns contain only missing values")

    growth = (1.0 + cleaned).cumprod()
    logger.info("Computed cumulative growth factor (%d observations)", len(growth))
    return growth


def compute_correlation_matrix(daily_returns: pd.DataFrame) -> pd.DataFrame:
    """Compute pairwise Pearson correlation matrix of daily asset returns.

    Args:
        daily_returns: Multi-column DataFrame of daily returns.

    Returns:
        Symmetric correlation DataFrame across portfolio tickers.

    Raises:
        ValueError: If daily_returns is empty or has fewer than 2 rows.
    """
    if daily_returns.empty or len(daily_returns.columns) < 1:
        raise ValueError("Cannot compute correlation matrix on empty DataFrame")
    cleaned = daily_returns.dropna()
    if len(cleaned) < MIN_RETURN_OBSERVATIONS:
        raise ValueError("At least 2 return observations are required for correlation matrix")

    corr = cleaned.corr()
    logger.info("Computed %dx%d return correlation matrix", corr.shape[0], corr.shape[1])
    return corr


def _validate_portfolio_inputs(
    prices_df: pd.DataFrame,
    risk_free_rate: float,
    trading_days: int,
) -> None:
    """Validate portfolio summary input frame and annualization parameters."""
    if prices_df.empty:
        raise ValueError("prices_df cannot be empty")
    if len(prices_df) < MIN_PRICE_OBSERVATIONS:
        raise ValueError(f"At least {MIN_PRICE_OBSERVATIONS} price rows are required, got {len(prices_df)}")
    if trading_days <= 0:
        raise ValueError(f"trading_days must be positive, got {trading_days}")
    if not -1.0 < risk_free_rate < 1.0:
        raise ValueError(f"risk_free_rate must lie strictly between -1.0 and 1.0, got {risk_free_rate}")


def compute_portfolio_summary(
    prices_df: pd.DataFrame,
    risk_free_rate: float = DEFAULT_RISK_FREE_RATE,
    trading_days: int = DEFAULT_TRADING_DAYS,
) -> pd.DataFrame:
    """Compute annualized return, volatility, and Sharpe Ratio ranked descending.

    Args:
        prices_df: Multi-ticker closing price DataFrame indexed by Date.
        risk_free_rate: Annual risk-free rate proxy (e.g., 0.05 for 5%).
        trading_days: Annual trading-day scaling constant (default 252).

    Returns:
        Summary DataFrame indexed by Ticker with Annualized Return,
        Annualized Risk (Vol), and Sharpe Ratio sorted descending.

    Raises:
        ValueError: If inputs fail validation or contain insufficient rows.
    """
    _validate_portfolio_inputs(prices_df, risk_free_rate, trading_days)
    rets = compute_daily_returns(prices_df, drop_na=True)
    if len(rets) < MIN_RETURN_OBSERVATIONS:
        raise ValueError("Insufficient return observations after cleaning")

    ann_return = rets.mean() * trading_days
    ann_vol = rets.std() * np.sqrt(trading_days)
    zero_vol_tickers = [str(col) for col, vol in ann_vol.items() if float(vol) <= 0.0 or np.isnan(vol)]
    if zero_vol_tickers:
        logger.warning("Zero volatility detected for %s; clamping Sharpe to 0.0", zero_vol_tickers)

    sharpe_values = np.where(ann_vol > 0.0, (ann_return - risk_free_rate) / ann_vol, 0.0)
    summary = pd.DataFrame(
        {
            "Annualized Return": ann_return,
            "Annualized Risk (Vol)": ann_vol,
            "Sharpe Ratio": pd.Series(sharpe_values, index=ann_return.index),
        }
    )
    summary.index.name = "Ticker"
    summary = summary.sort_values(by="Sharpe Ratio", ascending=False)
    logger.info("Computed portfolio summary for %d tickers (rf=%.4f)", len(summary), risk_free_rate)
    return summary


def compute_single_stock_risk_stats(
    df: pd.DataFrame,
    price_col: str = "Adj Close",
) -> dict[str, float]:
    """Compute single-stock daily risk summary statistics and max drawdown.

    Args:
        df: Single-stock DataFrame containing historical prices.
        price_col: Column name containing adjusted or closing prices.

    Returns:
        Dictionary of daily mean return, volatility, extremes, growth, and max drawdown.

    Raises:
        ValueError: If price_col is absent or fewer than 3 valid rows exist.
    """
    if price_col not in df.columns:
        raise ValueError(f"Missing required price column '{price_col}' in DataFrame")
    prices = df[price_col].dropna().astype(float)
    if len(prices) < MIN_PRICE_OBSERVATIONS:
        raise ValueError(f"At least {MIN_PRICE_OBSERVATIONS} observations required, got {len(prices)}")

    daily_rets = compute_daily_returns(prices, drop_na=True)
    growth = compute_cumulative_returns(daily_rets)
    running_peak = growth.cummax()
    drawdown = (growth / running_peak) - 1.0

    stats = {
        "avg_daily_return": float(daily_rets.mean()),
        "daily_volatility": float(daily_rets.std()),
        "worst_day_return": float(daily_rets.min()),
        "best_day_return": float(daily_rets.max()),
        "final_growth_factor": float(growth.iloc[-1]),
        "max_drawdown": float(drawdown.min()),
    }
    logger.info(
        "Computed single-stock risk stats (final_growth=%.4f)",
        stats["final_growth_factor"],
    )
    return stats
