"""Configuration management and structured logging setup for NSE analytics."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

DEFAULT_TICKERS: tuple[str, ...] = (
    "HDFCBANK.NS",
    "JINDALSTEL.NS",
    "JUBLFOOD.NS",
    "SUNPHARMA.NS",
    "TCS.NS",
)
DEFAULT_RISK_FREE_RATE = 0.05
DEFAULT_TRADING_DAYS = 252
DEFAULT_START_DATE = "2018-02-15"
DEFAULT_END_DATE = "2020-02-15"
DEFAULT_PORTFOLIO_CSV = "stock_prices_clean.csv"
DEFAULT_HDFC_CSV = "Salinan HDFCBANK.NS.csv"
DEFAULT_SUMMARY_CSV = "stock_analysis_summary.csv"
DEFAULT_CORS_ORIGINS: tuple[str, ...] = (
    "http://localhost:3000",
    "http://127.0.0.1:8000",
)
MIN_PORT = 1
MAX_PORT = 65535


@dataclass(frozen=True)
class StockConfig:
    """Immutable runtime settings for NSE quantitative stock analysis."""

    risk_free_rate: float = DEFAULT_RISK_FREE_RATE
    trading_days: int = DEFAULT_TRADING_DAYS
    default_tickers: tuple[str, ...] = DEFAULT_TICKERS
    portfolio_csv: Path = Path(DEFAULT_PORTFOLIO_CSV)
    hdfc_csv: Path = Path(DEFAULT_HDFC_CSV)
    output_dir: Path = Path("outputs")
    log_level: str = "INFO"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: tuple[str, ...] = DEFAULT_CORS_ORIGINS
    remote_timeout_seconds: float = 10.0

    def __post_init__(self) -> None:
        """Validate configuration bounds immediately after initialization."""
        if not -1.0 < self.risk_free_rate < 1.0:
            raise ValueError(
                f"risk_free_rate must lie strictly between -1.0 and 1.0, got {self.risk_free_rate}"
            )
        if self.trading_days <= 0:
            raise ValueError(f"trading_days must be positive, got {self.trading_days}")
        if not self.default_tickers:
            raise ValueError("default_tickers cannot be empty")
        if not MIN_PORT <= self.api_port <= MAX_PORT:
            raise ValueError(
                f"api_port must be between {MIN_PORT} and {MAX_PORT}, got {self.api_port}"
            )
        if self.remote_timeout_seconds <= 0.0:
            raise ValueError(
                f"remote_timeout_seconds must be positive, got {self.remote_timeout_seconds}"
            )


def _parse_float(env_name: str, default: float) -> float:
    """Parse a float environment variable with clear error context."""
    raw = os.getenv(env_name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid float for {env_name}: {raw!r}") from exc


def _parse_int(env_name: str, default: int) -> int:
    """Parse an integer environment variable with clear error context."""
    raw = os.getenv(env_name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid integer for {env_name}: {raw!r}") from exc


def _parse_csv_tuple(env_name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    """Parse a comma-separated environment variable into a stripped tuple."""
    raw = os.getenv(env_name)
    if raw is None or not raw.strip():
        return default
    items = tuple(item.strip() for item in raw.split(",") if item.strip())
    return items or default


def configure_logging(level: str = "INFO") -> None:
    """Configure structured leveled logging across the package.

    Args:
        level: Logging level name such as INFO, DEBUG, or WARNING.
    """
    normalized = level.strip().upper()
    numeric_level = getattr(logging, normalized, logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        force=True,
    )
    logger.info(
        "Structured logging configured at level %s", logging.getLevelName(numeric_level)
    )


def load_settings(env_file: Path | None = None) -> StockConfig:
    """Load validated settings from optional .env file and process environment.

    Args:
        env_file: Optional path to a dotenv file to load before reading variables.

    Returns:
        Validated StockConfig instance.
    """
    target_env = env_file if env_file is not None else Path(".env")
    if target_env.exists():
        load_dotenv(dotenv_path=target_env, override=False)

    config = StockConfig(
        risk_free_rate=_parse_float("NSE_RISK_FREE_RATE", DEFAULT_RISK_FREE_RATE),
        trading_days=_parse_int("NSE_TRADING_DAYS", DEFAULT_TRADING_DAYS),
        default_tickers=_parse_csv_tuple("NSE_DEFAULT_TICKERS", DEFAULT_TICKERS),
        portfolio_csv=Path(os.getenv("NSE_PORTFOLIO_CSV", DEFAULT_PORTFOLIO_CSV)),
        hdfc_csv=Path(os.getenv("NSE_HDFC_CSV", DEFAULT_HDFC_CSV)),
        output_dir=Path(os.getenv("NSE_OUTPUT_DIR", "outputs")),
        log_level=os.getenv("NSE_LOG_LEVEL", "INFO").strip().upper() or "INFO",
        api_host=os.getenv("NSE_API_HOST", "127.0.0.1").strip() or "127.0.0.1",
        api_port=_parse_int("NSE_API_PORT", 8000),
        cors_origins=_parse_csv_tuple("NSE_CORS_ORIGINS", DEFAULT_CORS_ORIGINS),
        remote_timeout_seconds=_parse_float("NSE_REMOTE_TIMEOUT_SECONDS", 10.0),
    )
    logger.info(
        "Loaded StockConfig (rf=%.4f, trading_days=%d, tickers=%d)",
        config.risk_free_rate,
        config.trading_days,
        len(config.default_tickers),
    )
    return config
