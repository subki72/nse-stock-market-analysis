"""NSE Stock Market Analytics package."""

from __future__ import annotations

from src.nse_analytics.config import StockConfig, configure_logging, load_settings

__version__ = "1.0.0"

__all__ = [
    "StockConfig",
    "__version__",
    "configure_logging",
    "load_settings",
]
