"""Offline CLI and Jupyter notebook integrity verification tests."""

from __future__ import annotations

import ast
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys

import matplotlib
import matplotlib.pyplot as plt
import pytest

from main import main as cli_main
from src.nse_analytics.config import StockConfig


def test_cli_version_and_health_flags(capsys: pytest.CaptureFixture[str]) -> None:
    """CLI --version and --health exit cleanly with valid structured output."""
    # Arrange & Act
    ver_code = cli_main(["--version"])
    ver_out = capsys.readouterr().out
    health_code = cli_main(["--health"])
    health_out = capsys.readouterr().out

    # Assert
    assert ver_code == 0
    assert "1.0.0" in ver_out
    assert health_code == 0
    payload = json.loads(health_out)
    assert payload["status"] == "ok"
    assert payload["portfolio_csv_exists"] is True


def test_cli_demo_runs_offline_and_writes_artifacts(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI --demo executes full offline workflow and exports charts and reports."""
    # Arrange
    out_dir = tmp_path / "cli_outputs"

    # Act
    exit_code = cli_main(["--demo", "--risk-free-rate", "0.05", "--output-dir", str(out_dir)])
    stdout_text = capsys.readouterr().out

    # Assert
    assert exit_code == 0
    assert "JUBLFOOD.NS" in stdout_text
    for filename in (
        "hdfc_moving_averages.png",
        "portfolio_cumulative_returns.png",
        "correlation_heatmap.png",
        "risk_return_scatter.png",
        "portfolio_summary.csv",
        "portfolio_summary.json",
        "portfolio_summary.md",
    ):
        assert (out_dir / filename).exists()


def test_cli_demo_returns_nonzero_when_csv_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CLI --demo exits with code 1 when required CSV dataset is missing."""
    # Arrange
    bad_cfg = StockConfig(
        portfolio_csv=tmp_path / "absent_prices.csv",
        hdfc_csv=tmp_path / "absent_hdfc.csv",
        output_dir=tmp_path / "out",
    )
    monkeypatch.setattr("main.load_settings", lambda: bad_cfg)

    # Act
    exit_code = cli_main(["--demo"])

    # Assert
    assert exit_code == 1


def test_notebook_patches_and_offline_execution(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify patched notebook syntax, bug fixes, and offline cell execution."""
    # Arrange
    repo_root = Path.cwd()
    nb_path = repo_root / "FInanceData_Visualization.ipynb"
    notebook = json.loads(nb_path.read_text(encoding="utf-8"))
    code_cells = ["".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code"]

    assert "df = df.dropna().copy()" in "".join(notebook["cells"][7]["source"])
    assert "stock_prices_clean.csv" in "".join(notebook["cells"][15]["source"])
    cell22_src = "".join(notebook["cells"][22]["source"])
    assert "risk_free_rate = 0.05" in cell22_src
    assert cell22_src.index("risk_free_rate = 0.05") < cell22_src.index("summary['Sharpe Ratio']")

    for idx, src in enumerate(code_cells):
        ast.parse(src, filename=f"notebook_cell_{idx}.py")

    shutil.copy(repo_root / "Salinan HDFCBANK.NS.csv", tmp_path / "Salinan HDFCBANK.NS.csv")
    shutil.copy(repo_root / "stock_prices_clean.csv", tmp_path / "stock_prices_clean.csv")

    matplotlib.use("Agg", force=True)
    monkeypatch.setattr(plt, "show", lambda *args, **kwargs: None)
    monkeypatch.setitem(sys.modules, "yfinance", None)

    script_path = tmp_path / "notebook_offline_runner.py"
    script_path.write_text("\n\n".join(code_cells) + "\n", encoding="utf-8")
    spec = importlib.util.spec_from_file_location("notebook_offline_runner", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)

    # Act
    orig_cwd = Path.cwd()
    try:
        os.chdir(tmp_path)
        spec.loader.exec_module(module)
    finally:
        os.chdir(orig_cwd)

    # Assert
    summary = module.summary
    assert summary.loc["JUBLFOOD.NS", "Sharpe Ratio"] == pytest.approx(0.934079776978876, rel=1e-6)
    assert (tmp_path / "stock_analysis_summary.csv").exists()
