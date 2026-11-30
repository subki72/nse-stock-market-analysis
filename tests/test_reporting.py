"""Offline unit tests for headless Matplotlib chart generation and report exports."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.nse_analytics.data import generate_synthetic_stock_prices
from src.nse_analytics.metrics import (
    compute_correlation_matrix,
    compute_cumulative_returns,
    compute_daily_returns,
    compute_moving_averages,
    compute_portfolio_summary,
)
from src.nse_analytics.reporting import (
    export_summary_reports,
    plot_correlation_heatmap,
    plot_cumulative_returns,
    plot_price_with_moving_averages,
    plot_risk_return_scatter,
)

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def test_plot_generators_create_valid_png_artifacts(tmp_path: Path) -> None:
    """All four headless chart functions emit valid non-empty PNG files."""
    # Arrange
    prices = generate_synthetic_stock_prices(periods=80, seed=11)
    ma_df = compute_moving_averages(prices["HDFCBANK.NS"], short_window=10, long_window=30)
    rets = compute_daily_returns(prices)
    cum_rets = compute_cumulative_returns(rets)
    corr = compute_correlation_matrix(rets)
    summary = compute_portfolio_summary(prices, risk_free_rate=0.05)

    # Act
    chart_paths = [
        plot_price_with_moving_averages(ma_df, "HDFCBANK.NS", tmp_path / "ma.png"),
        plot_cumulative_returns(cum_rets, tmp_path / "cum.png"),
        plot_correlation_heatmap(corr, tmp_path / "corr.png"),
        plot_risk_return_scatter(summary, tmp_path / "scatter.png"),
    ]

    # Assert
    for chart in chart_paths:
        assert chart.exists()
        raw = chart.read_bytes()
        assert len(raw) > 1024
        assert raw.startswith(PNG_SIGNATURE)


def test_plot_generators_reject_empty_inputs(tmp_path: Path) -> None:
    """Charting helpers raise explicit ValueError on empty DataFrames."""
    # Arrange
    empty_df = pd.DataFrame()

    # Act & Assert
    with pytest.raises(ValueError, match="non-empty"):
        plot_price_with_moving_averages(empty_df, "HDFC", tmp_path / "a.png")
    with pytest.raises(ValueError, match="empty"):
        plot_cumulative_returns(empty_df, tmp_path / "b.png")
    with pytest.raises(ValueError, match="empty"):
        plot_correlation_heatmap(empty_df, tmp_path / "c.png")
    with pytest.raises(ValueError, match="non-empty"):
        plot_risk_return_scatter(empty_df, tmp_path / "d.png")


def test_export_summary_reports_writes_csv_json_and_markdown(tmp_path: Path) -> None:
    """Report exporter writes synchronized CSV, JSON, and Markdown files."""
    # Arrange
    prices = generate_synthetic_stock_prices(periods=60, seed=21)
    rets = compute_daily_returns(prices)
    corr = compute_correlation_matrix(rets)
    summary = compute_portfolio_summary(prices, risk_free_rate=0.05)

    # Act
    outputs = export_summary_reports(
        summary,
        tmp_path,
        risk_free_rate=0.05,
        correlation_df=corr,
    )

    # Assert
    assert outputs["csv"].exists()
    assert outputs["json"].exists()
    assert outputs["markdown"].exists()

    payload = json.loads(outputs["json"].read_text(encoding="utf-8"))
    assert payload["risk_free_rate"] == 0.05
    assert len(payload["tickers"]) == len(summary)
    assert "correlation_matrix" in payload

    md_text = outputs["markdown"].read_text(encoding="utf-8")
    assert "# NSE Portfolio Quantitative Summary" in md_text
    assert "| Rank | Ticker |" in md_text
