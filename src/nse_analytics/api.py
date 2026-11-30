"""FastAPI REST service for NSE portfolio and technical risk analytics."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import pandas as pd
from pydantic import BaseModel, Field

from src.nse_analytics.config import StockConfig, configure_logging, load_settings
from src.nse_analytics.data import (
    generate_synthetic_stock_prices,
    get_cached_portfolio_prices,
)
from src.nse_analytics.metrics import (
    compute_correlation_matrix,
    compute_daily_returns,
    compute_portfolio_summary,
)

logger = logging.getLogger(__name__)

API_VERSION = "1.0.0"


class HealthResponse(BaseModel):
    """Schema returned by the liveness and readiness probe endpoint."""

    status: str
    service: str
    version: str
    risk_free_rate: float
    default_tickers: list[str]
    dataset_available: bool


class AnalyzeRequest(BaseModel):
    """Input payload for POST /analyze portfolio evaluation."""

    tickers: list[str] | None = Field(default=None, min_length=1, max_length=20)
    risk_free_rate: float = Field(default=0.05, gt=-1.0, lt=1.0)
    trading_days: int = Field(default=252, ge=1, le=366)
    use_synthetic: bool = Field(default=False)
    periods: int = Field(default=252, ge=10, le=2520)


class TickerMetric(BaseModel):
    """Risk-adjusted annual performance metrics for a single ticker."""

    ticker: str
    annualized_return: float
    annualized_volatility: float
    sharpe_ratio: float


class AnalyzeResponse(BaseModel):
    """Response payload for portfolio risk, Sharpe ranking, and correlations."""

    risk_free_rate: float
    trading_days: int
    observations: int
    summary: list[TickerMetric]
    correlation_matrix: dict[str, dict[str, float]]
    best_sharpe_ticker: str
    lowest_volatility_ticker: str


def _build_analysis_response(
    prices_df: pd.DataFrame,
    risk_free_rate: float,
    trading_days: int,
) -> AnalyzeResponse:
    """Compute portfolio metrics and assemble a validated AnalyzeResponse."""
    summary_df = compute_portfolio_summary(
        prices_df,
        risk_free_rate=risk_free_rate,
        trading_days=trading_days,
    )
    daily_rets = compute_daily_returns(prices_df, drop_na=True)
    corr_df = compute_correlation_matrix(daily_rets)

    items = [
        TickerMetric(
            ticker=str(ticker),
            annualized_return=round(float(row["Annualized Return"]), 6),
            annualized_volatility=round(float(row["Annualized Risk (Vol)"]), 6),
            sharpe_ratio=round(float(row["Sharpe Ratio"]), 6),
        )
        for ticker, row in summary_df.iterrows()
    ]
    corr_dict = {
        str(row_idx): {str(col): round(float(corr_df.loc[row_idx, col]), 6) for col in corr_df.columns}
        for row_idx in corr_df.index
    }
    lowest_vol = str(summary_df["Annualized Risk (Vol)"].idxmin())
    return AnalyzeResponse(
        risk_free_rate=risk_free_rate,
        trading_days=trading_days,
        observations=len(prices_df),
        summary=items,
        correlation_matrix=corr_dict,
        best_sharpe_ticker=items[0].ticker,
        lowest_volatility_ticker=lowest_vol,
    )


def _run_portfolio_query(
    cfg: StockConfig,
    tickers: list[str] | None,
    risk_free_rate: float,
    trading_days: int,
    *,
    use_synthetic: bool = False,
    periods: int = 252,
) -> AnalyzeResponse:
    """Execute portfolio loading and metric calculation with consistent HTTP error mapping."""
    try:
        if use_synthetic:
            target = tickers or list(cfg.default_tickers)
            prices_df = generate_synthetic_stock_prices(tickers=target, periods=periods)
        else:
            prices_df = get_cached_portfolio_prices(cfg.portfolio_csv, tickers=tickers)
        return _build_analysis_response(prices_df, risk_free_rate, trading_days)
    except FileNotFoundError as exc:
        logger.error("Dataset missing during portfolio request: %s", exc)
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        logger.warning("Invalid portfolio request parameters: %s", exc)
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _register_routes(service: FastAPI, cfg: StockConfig) -> None:
    """Register REST endpoints and centralized error handler on the FastAPI app."""

    @service.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error processing request %s: %s", request.url.path, exc)
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    @service.get("/health", response_model=HealthResponse)
    def health_check() -> HealthResponse:
        dataset_ready = cfg.portfolio_csv.exists() and cfg.hdfc_csv.exists()
        logger.info("Health check executed (dataset_available=%s)", dataset_ready)
        return HealthResponse(
            status="ok" if dataset_ready else "degraded",
            service="nse-stock-market-analysis",
            version=API_VERSION,
            risk_free_rate=cfg.risk_free_rate,
            default_tickers=list(cfg.default_tickers),
            dataset_available=dataset_ready,
        )

    @service.get("/stocks/summary", response_model=AnalyzeResponse)
    def stocks_summary(
        risk_free_rate: Annotated[float, Query(gt=-1.0, lt=1.0)] = cfg.risk_free_rate,
        trading_days: Annotated[int, Query(ge=1, le=366)] = cfg.trading_days,
        tickers: Annotated[str | None, Query(description="Comma-separated ticker list")] = None,
    ) -> AnalyzeResponse:
        selected = [t.strip() for t in tickers.split(",") if t.strip()] if tickers else None
        return _run_portfolio_query(cfg, selected, risk_free_rate, trading_days)

    @service.post("/analyze", response_model=AnalyzeResponse)
    def analyze_portfolio(payload: AnalyzeRequest) -> AnalyzeResponse:
        return _run_portfolio_query(
            cfg,
            payload.tickers,
            payload.risk_free_rate,
            payload.trading_days,
            use_synthetic=payload.use_synthetic,
            periods=payload.periods,
        )


def create_app(config: StockConfig | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance.

    Args:
        config: Optional preloaded StockConfig for deterministic test injection.

    Returns:
        Configured FastAPI service with health, analytics endpoints, CORS, and error handling.
    """
    cfg = config or load_settings()
    configure_logging(cfg.log_level)

    service = FastAPI(
        title="NSE Stock Market Analytics API",
        version=API_VERSION,
        description="Offline-first technical and Sharpe-ratio quantitative analytics for NSE equities.",
    )
    service.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    _register_routes(service, cfg)
    logger.info("Initialized FastAPI app v%s", API_VERSION)
    return service


app = create_app()
