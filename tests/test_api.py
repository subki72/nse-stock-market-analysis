"""Integration tests for FastAPI NSE analytics endpoints and error boundaries."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from src.nse_analytics.api import create_app
from src.nse_analytics.config import StockConfig


def test_health_endpoint_reports_ok() -> None:
    """GET /health returns status ok when bundled CSV datasets are present."""
    # Arrange
    client = TestClient(create_app())

    # Act
    response = client.get("/health")

    # Assert
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["dataset_available"] is True
    assert body["risk_free_rate"] == 0.05
    assert "JUBLFOOD.NS" in body["default_tickers"]


def test_stocks_summary_endpoint_matches_benchmark() -> None:
    """GET /stocks/summary returns benchmark-accurate Sharpe ranking."""
    # Arrange
    client = TestClient(create_app())

    # Act
    response = client.get("/stocks/summary", params={"risk_free_rate": 0.05, "trading_days": 252})

    # Assert
    assert response.status_code == 200
    body = response.json()
    assert body["best_sharpe_ticker"] == "JUBLFOOD.NS"
    assert body["lowest_volatility_ticker"] == "HDFCBANK.NS"
    assert body["observations"] == 491
    assert body["summary"][0]["sharpe_ratio"] == pytest.approx(0.934080, abs=1e-5)


def test_stocks_summary_rejects_unknown_ticker() -> None:
    """GET /stocks/summary returns HTTP 422 for an unknown ticker symbol."""
    # Arrange
    client = TestClient(create_app())

    # Act
    response = client.get("/stocks/summary", params={"tickers": "UNKNOWN.NS"})

    # Assert
    assert response.status_code == 422


def test_analyze_endpoint_supports_synthetic_and_bundled_modes() -> None:
    """POST /analyze computes metrics for both synthetic and bundled subsets."""
    # Arrange
    client = TestClient(create_app())

    # Act
    synthetic_resp = client.post(
        "/analyze",
        json={
            "tickers": ["TCS.NS", "HDFCBANK.NS"],
            "risk_free_rate": 0.05,
            "trading_days": 252,
            "use_synthetic": True,
            "periods": 120,
        },
    )
    bundled_resp = client.post(
        "/analyze",
        json={
            "tickers": ["TCS.NS", "HDFCBANK.NS"],
            "risk_free_rate": 0.05,
            "use_synthetic": False,
        },
    )

    # Assert
    assert synthetic_resp.status_code == 200
    syn_body = synthetic_resp.json()
    assert syn_body["observations"] == 120
    assert len(syn_body["summary"]) == 2
    assert set(syn_body["correlation_matrix"].keys()) == {"TCS.NS", "HDFCBANK.NS"}

    assert bundled_resp.status_code == 200
    bun_body = bundled_resp.json()
    assert bun_body["best_sharpe_ticker"] == "TCS.NS"


def test_analyze_endpoint_rejects_invalid_risk_free_rate() -> None:
    """Pydantic input validation returns 422 when risk_free_rate >= 1.0."""
    # Arrange
    client = TestClient(create_app())

    # Act
    response = client.post("/analyze", json={"risk_free_rate": 1.5})

    # Assert
    assert response.status_code == 422


def test_missing_dataset_and_global_exception_handler(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing CSV returns 404 and unexpected exceptions return sanitized 500 JSON."""
    # Arrange
    missing_cfg = StockConfig(
        portfolio_csv=tmp_path / "missing.csv",
        hdfc_csv=tmp_path / "missing_hdfc.csv",
    )
    missing_client = TestClient(create_app(missing_cfg))

    # Act & Assert 404
    health_resp = missing_client.get("/health")
    assert health_resp.json()["status"] == "degraded"
    summary_resp = missing_client.get("/stocks/summary")
    assert summary_resp.status_code == 404

    # Arrange unhandled 500
    def crash_summary(*args: object, **kwargs: object) -> object:
        raise RuntimeError("sensitive internal trace")

    monkeypatch.setattr("src.nse_analytics.api.compute_portfolio_summary", crash_summary)
    live_client = TestClient(create_app(), raise_server_exceptions=False)

    # Act & Assert 500
    err_resp = live_client.post("/analyze", json={"use_synthetic": True, "periods": 60})
    assert err_resp.status_code == 500
    assert err_resp.json() == {"detail": "Internal server error"}
