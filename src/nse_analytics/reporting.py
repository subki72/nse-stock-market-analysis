"""Headless chart generation and structured report exporters for NSE analytics."""

from __future__ import annotations

from datetime import UTC, datetime
import json
import logging
from pathlib import Path

import matplotlib
from matplotlib.axes import Axes
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
import pandas as pd
import seaborn as sns

logger = logging.getLogger(__name__)

DPI_DEFAULT = 150


def _ensure_agg_backend() -> None:
    """Configure Matplotlib to use the headless Agg backend safely."""
    if matplotlib.get_backend().lower() != "agg":
        matplotlib.use("Agg", force=True)


def _save_figure(fig: Figure, output_path: Path) -> Path:
    """Render a Matplotlib Figure via Agg canvas to disk without GUI windows."""
    _ensure_agg_backend()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    FigureCanvasAgg(fig)
    fig.tight_layout()
    fig.savefig(output_path, dpi=DPI_DEFAULT, bbox_inches="tight")
    fig.clear()
    logger.info("Saved chart artifact to %s", output_path)
    return output_path


def plot_price_with_moving_averages(
    ma_df: pd.DataFrame,
    ticker: str,
    output_path: Path | str,
) -> Path:
    """Plot closing price alongside short-term and medium-term moving averages.

    Args:
        ma_df: DataFrame returned by compute_moving_averages.
        ticker: Stock symbol label for the chart title.
        output_path: Destination PNG file path.

    Returns:
        Path to the saved PNG image.

    Raises:
        ValueError: If ma_df is empty or lacks a Price column.
    """
    if ma_df.empty or "Price" not in ma_df.columns:
        raise ValueError("ma_df must be non-empty and contain a 'Price' column")

    fig = Figure(figsize=(12, 6))
    ax = fig.add_subplot(111)
    ax.plot(
        ma_df.index,
        ma_df["Price"],
        label=f"{ticker} Price",
        color="#64748b",
        alpha=0.6,
        linewidth=1.4,
    )
    for col in ma_df.columns:
        if col != "Price":
            linestyle = "--" if "50" in col else "-"
            ax.plot(ma_df.index, ma_df[col], label=col, linewidth=2.0, linestyle=linestyle)

    ax.set_title(f"{ticker}: Price Trend and Moving Averages")
    ax.set_xlabel("Date")
    ax.set_ylabel("Price (INR)")
    ax.legend(loc="best")
    ax.grid(True, alpha=0.3)
    return _save_figure(fig, Path(output_path))


def plot_cumulative_returns(cum_returns: pd.DataFrame, output_path: Path | str) -> Path:
    """Plot cumulative portfolio growth trajectories across multiple NSE tickers.

    Args:
        cum_returns: DataFrame of cumulative growth factors indexed by Date.
        output_path: Destination PNG file path.

    Returns:
        Path to the saved PNG image.

    Raises:
        ValueError: If cum_returns is empty.
    """
    if cum_returns.empty:
        raise ValueError("cum_returns cannot be empty")

    fig = Figure(figsize=(12, 6))
    ax = fig.add_subplot(111)
    for col in cum_returns.columns:
        ax.plot(
            cum_returns.index,
            cum_returns[col],
            label=str(col).replace(".NS", ""),
            linewidth=2.0,
        )

    ax.axhline(
        y=1.0,
        color="#0f172a",
        linestyle="--",
        linewidth=1.0,
        label="Initial Capital (1.0x)",
    )
    ax.set_title("NSE Portfolio Cumulative Growth Comparison")
    ax.set_xlabel("Date")
    ax.set_ylabel("Growth Factor (1.0 = Start)")
    ax.legend(loc="best")
    ax.grid(True, alpha=0.3)
    return _save_figure(fig, Path(output_path))


def plot_correlation_heatmap(corr_df: pd.DataFrame, output_path: Path | str) -> Path:
    """Plot annotated Pearson correlation heatmap of daily stock returns.

    Args:
        corr_df: Square correlation DataFrame.
        output_path: Destination PNG file path.

    Returns:
        Path to the saved PNG image.

    Raises:
        ValueError: If corr_df is empty.
    """
    if corr_df.empty:
        raise ValueError("corr_df cannot be empty")

    _ensure_agg_backend()
    fig = Figure(figsize=(8, 7))
    ax = fig.add_subplot(111)
    sns.heatmap(
        corr_df,
        annot=True,
        cmap="coolwarm",
        linewidths=0.5,
        fmt=".2f",
        ax=ax,
        vmin=-1.0,
        vmax=1.0,
    )
    ax.set_title("Correlation Matrix of NSE Daily Returns")
    return _save_figure(fig, Path(output_path))


def _annotate_scatter_points(ax: Axes, summary_df: pd.DataFrame, x_vol: pd.Series, y_ret: pd.Series) -> None:
    """Attach clean ticker labels and mean-reference crosshairs to risk-return axes."""
    for idx, ticker in enumerate(summary_df.index):
        ax.annotate(
            str(ticker).replace(".NS", ""),
            (float(x_vol.iloc[idx]), float(y_ret.iloc[idx])),
            xytext=(8, 8),
            textcoords="offset points",
        )
    ax.axvline(x=float(x_vol.mean()), color="#dc2626", linestyle="--", alpha=0.4, label="Avg Volatility")
    ax.axhline(y=float(y_ret.mean()), color="#16a34a", linestyle="--", alpha=0.4, label="Avg Return")


def plot_risk_return_scatter(summary_df: pd.DataFrame, output_path: Path | str) -> Path:
    """Plot annualized volatility vs return scatter colored by Sharpe Ratio.

    Args:
        summary_df: Output DataFrame from compute_portfolio_summary.
        output_path: Destination PNG file path.

    Returns:
        Path to the saved PNG image.

    Raises:
        ValueError: If summary_df is empty or missing required columns.
    """
    required = {"Annualized Return", "Annualized Risk (Vol)", "Sharpe Ratio"}
    if summary_df.empty or not required.issubset(summary_df.columns):
        raise ValueError(f"summary_df must be non-empty and contain columns {sorted(required)}")

    fig = Figure(figsize=(10, 6))
    ax = fig.add_subplot(111)
    x_vol = summary_df["Annualized Risk (Vol)"]
    y_ret = summary_df["Annualized Return"]
    scatter = ax.scatter(
        x_vol,
        y_ret,
        s=160,
        alpha=0.85,
        c=summary_df["Sharpe Ratio"],
        cmap="viridis",
        edgecolors="#0f172a",
    )
    fig.colorbar(scatter, ax=ax, label="Sharpe Ratio")
    _annotate_scatter_points(ax, summary_df, x_vol, y_ret)
    ax.set_title("Annualized Risk vs Return (Color-Coded by Sharpe Ratio)")
    ax.set_xlabel("Annualized Volatility (Risk)")
    ax.set_ylabel("Annualized Return")
    ax.legend(loc="best")
    ax.grid(True, alpha=0.3)
    return _save_figure(fig, Path(output_path))


def _build_report_records(summary_df: pd.DataFrame) -> list[dict[str, float | str]]:
    """Convert summary DataFrame rows into rounded serializable dictionaries."""
    return [
        {
            "ticker": str(idx),
            "annualized_return": round(float(row["Annualized Return"]), 6),
            "annualized_volatility": round(float(row["Annualized Risk (Vol)"]), 6),
            "sharpe_ratio": round(float(row["Sharpe Ratio"]), 6),
        }
        for idx, row in summary_df.iterrows()
    ]


def _render_markdown_summary(records: list[dict[str, float | str]], risk_free_rate: float) -> str:
    """Render portfolio ranking records as a Markdown table document."""
    lines = [
        "# NSE Portfolio Quantitative Summary",
        "",
        f"- **Risk-Free Rate**: `{risk_free_rate:.2%}`",
        f"- **Tickers Evaluated**: {len(records)}",
        "",
        "| Rank | Ticker | Annualized Return | Annualized Risk (Vol) | Sharpe Ratio |",
        "|:---:|:---|---:|---:|---:|",
    ]
    for rank, item in enumerate(records, start=1):
        lines.append(
            f"| {rank} | `{item['ticker']}` | {float(item['annualized_return']):.2%} "
            f"| {float(item['annualized_volatility']):.2%} | {float(item['sharpe_ratio']):.4f} |"
        )
    return "\n".join(lines) + "\n"


def export_summary_reports(
    summary_df: pd.DataFrame,
    output_dir: Path | str,
    *,
    risk_free_rate: float,
    correlation_df: pd.DataFrame | None = None,
) -> dict[str, Path]:
    """Export portfolio performance summary to CSV, JSON, and Markdown formats.

    Args:
        summary_df: Ranked portfolio summary DataFrame.
        output_dir: Directory where report artifacts will be written.
        risk_free_rate: Risk-free rate used during Sharpe computation.
        correlation_df: Optional return correlation matrix to embed in JSON output.

    Returns:
        Mapping of artifact format keys ('csv', 'json', 'markdown') to Paths.

    Raises:
        ValueError: If summary_df is empty.
    """
    if summary_df.empty:
        raise ValueError("Cannot export reports for an empty summary DataFrame")

    target_dir = Path(output_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    csv_path, json_path, md_path = (
        target_dir / "portfolio_summary.csv",
        target_dir / "portfolio_summary.json",
        target_dir / "portfolio_summary.md",
    )
    summary_df.to_csv(csv_path)

    records = _build_report_records(summary_df)
    payload: dict[str, object] = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "risk_free_rate": risk_free_rate,
        "tickers": records,
    }
    if correlation_df is not None and not correlation_df.empty:
        payload["correlation_matrix"] = {
            str(r): {str(c): round(float(correlation_df.loc[r, c]), 6) for c in correlation_df.columns}
            for r in correlation_df.index
        }
    json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
    md_path.write_text(_render_markdown_summary(records, risk_free_rate), encoding="utf-8", newline="\n")

    logger.info("Exported portfolio reports (csv, json, markdown) to %s", target_dir)
    return {"csv": csv_path, "json": json_path, "markdown": md_path}
