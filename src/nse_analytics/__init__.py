"""NSE Stock Market Analytics package."""

from __future__ import annotations

from src.nse_analytics.config import StockConfig, configure_logging, load_settings
from src.nse_analytics.data import (
    clear_data_cache,
    generate_synthetic_stock_prices,
    get_cached_portfolio_prices,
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
from src.nse_analytics.reporting import (
    export_summary_reports,
    plot_correlation_heatmap,
    plot_cumulative_returns,
    plot_price_with_moving_averages,
    plot_risk_return_scatter,
)

__version__ = "1.0.0"

__all__ = [
    "StockConfig",
    "__version__",
    "clear_data_cache",
    "compute_correlation_matrix",
    "compute_cumulative_returns",
    "compute_daily_returns",
    "compute_moving_averages",
    "compute_portfolio_summary",
    "compute_single_stock_risk_stats",
    "configure_logging",
    "export_summary_reports",
    "generate_synthetic_stock_prices",
    "get_cached_portfolio_prices",
    "load_portfolio_prices",
    "load_settings",
    "load_single_stock_ohlcv",
    "plot_correlation_heatmap",
    "plot_cumulative_returns",
    "plot_price_with_moving_averages",
    "plot_risk_return_scatter",
]
