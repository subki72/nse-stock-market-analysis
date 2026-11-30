"""CLI entrypoint for offline NSE stock technical and portfolio risk analytics."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
import sys

import uvicorn

from src.nse_analytics import __version__
from src.nse_analytics.config import StockConfig, configure_logging, load_settings
from src.nse_analytics.data import load_portfolio_prices, load_single_stock_ohlcv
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

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser for NSE stock analytics."""
    parser = argparse.ArgumentParser(
        prog="nse-analytics",
        description="Offline-first NSE stock technical and portfolio Sharpe analytics CLI.",
    )
    parser.add_argument(
        "--health",
        action="store_true",
        help="Verify datasets and runtime configuration",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run full offline analysis pipeline on bundled CSVs",
    )
    parser.add_argument("--serve", action="store_true", help="Start the FastAPI analytics server")
    parser.add_argument(
        "--risk-free-rate",
        type=float,
        default=None,
        help="Override annual risk-free rate (e.g. 0.05)",
    )
    parser.add_argument(
        "--trading-days",
        type=int,
        default=None,
        help="Override annual trading days (default 252)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory for generated charts and summaries",
    )
    parser.add_argument("--version", action="store_true", help="Display package version and exit")
    return parser


def run_health_check(config: StockConfig) -> int:
    """Verify bundled CSV datasets and output readiness status as JSON."""
    portfolio_ok = config.portfolio_csv.exists()
    hdfc_ok = config.hdfc_csv.exists()
    healthy = portfolio_ok and hdfc_ok

    payload = {
        "status": "ok" if healthy else "degraded",
        "version": __version__,
        "risk_free_rate": config.risk_free_rate,
        "trading_days": config.trading_days,
        "portfolio_csv_exists": portfolio_ok,
        "hdfc_csv_exists": hdfc_ok,
    }
    sys.stdout.write(json.dumps(payload, indent=2) + "\n")
    logger.info("CLI health check finished with status=%s", payload["status"])
    return 0 if healthy else 1


def run_demo(
    config: StockConfig,
    *,
    risk_free_rate: float,
    trading_days: int,
    output_dir: Path,
) -> int:
    """Execute the complete offline HDFC + 5-stock portfolio analytics workflow."""
    hdfc_df = load_single_stock_ohlcv(config.hdfc_csv)
    ma_df = compute_moving_averages(hdfc_df["Adj Close"], short_window=10, long_window=50)
    hdfc_stats = compute_single_stock_risk_stats(hdfc_df, price_col="Adj Close")

    prices_df = load_portfolio_prices(config.portfolio_csv, allow_remote=False)
    daily_rets = compute_daily_returns(prices_df, drop_na=True)
    cum_rets = compute_cumulative_returns(daily_rets)
    corr_df = compute_correlation_matrix(daily_rets)
    summary_df = compute_portfolio_summary(
        prices_df,
        risk_free_rate=risk_free_rate,
        trading_days=trading_days,
    )

    plot_price_with_moving_averages(ma_df, "HDFCBANK.NS", output_dir / "hdfc_moving_averages.png")
    plot_cumulative_returns(cum_rets, output_dir / "portfolio_cumulative_returns.png")
    plot_correlation_heatmap(corr_df, output_dir / "correlation_heatmap.png")
    plot_risk_return_scatter(summary_df, output_dir / "risk_return_scatter.png")
    artifacts = export_summary_reports(
        summary_df,
        output_dir,
        risk_free_rate=risk_free_rate,
        correlation_df=corr_df,
    )

    sys.stdout.write("=== HDFC Bank Single-Stock Risk Stats ===\n")
    sys.stdout.write(
        f"Rows: {len(hdfc_df)} | Final Growth: {hdfc_stats['final_growth_factor']:.4f}x | "
        f"Max Drawdown: {hdfc_stats['max_drawdown']:.2%}\n\n"
    )
    sys.stdout.write(f"=== NSE Portfolio Summary (rf={risk_free_rate:.2%}, days={trading_days}) ===\n")
    sys.stdout.write(summary_df.to_string() + "\n\n")
    sys.stdout.write(f"Artifacts saved to: {output_dir} ({', '.join(sorted(artifacts))})\n")
    logger.info(
        "Offline demo completed cleanly with %d artifacts in %s",
        len(artifacts),
        output_dir,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """Parse CLI arguments and dispatch the requested analytics action."""
    parser = build_parser()
    args = parser.parse_args(argv)
    config = load_settings()
    configure_logging(config.log_level)

    if args.version:
        sys.stdout.write(f"nse-stock-market-analysis {__version__}\n")
        return 0
    if args.health:
        return run_health_check(config)
    if args.serve:
        logger.info("Starting FastAPI server on %s:%d", config.api_host, config.api_port)
        uvicorn.run(
            "src.nse_analytics.api:app",
            host=config.api_host,
            port=config.api_port,
            log_level=config.log_level.lower(),
        )
        return 0

    risk_free = args.risk_free_rate if args.risk_free_rate is not None else config.risk_free_rate
    days = args.trading_days if args.trading_days is not None else config.trading_days
    out_dir = args.output_dir if args.output_dir is not None else config.output_dir

    if args.demo or argv is None or not any((args.health, args.serve, args.version)):
        try:
            return run_demo(config, risk_free_rate=risk_free, trading_days=days, output_dir=out_dir)
        except (FileNotFoundError, ValueError, OSError) as exc:
            logger.error("Demo execution failed: %s", exc)
            sys.stderr.write(f"Error: {exc}\n")
            return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
