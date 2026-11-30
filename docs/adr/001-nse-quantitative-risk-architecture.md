# ADR-001: Quantitative Risk Methodology and Offline-First Architecture

- **Status**: Accepted
- **Date**: 2026-11-30
- **Context**: `nse-stock-market-analysis`

---

## Context

The repository originated as a single exploratory Jupyter notebook (`FInanceData_Visualization.ipynb`) analyzing five Indian NSE equities (`HDFCBANK.NS`, `JINDALSTEL.NS`, `JUBLFOOD.NS`, `SUNPHARMA.NS`, `TCS.NS`) from February 2018 to February 2020. Static auditing identified two runtime defects in the notebook:
1. Cell 16 executed an unguarded `yf.download(...)` call that failed in offline or rate-limited environments.
2. Cell 23 referenced an undefined variable `risk_free_rate` when calculating the annualized Sharpe Ratio, raising `NameError`.

Additionally, the codebase lacked modular Python boundaries, typed configuration, input validation, automated tests, and containerized service delivery.

---

## Decisions

1. **Standardize Annualized Risk-Free Rate Proxy at `0.05` (`5.0%`)**:
   Mathematical reconciliation against the committed benchmark artifact `stock_analysis_summary.csv` proved that all five Sharpe ratios satisfy `(Annualized Return - 0.05) / Annualized Risk (Vol)` to floating-point precision (`< 1e-14`), with `JUBLFOOD.NS` yielding `0.934080`. We adopted `0.05` as the default `risk_free_rate` (configurable via `StockConfig` / `NSE_RISK_FREE_RATE` / API query & body payloads) and `252` trading days for annualization.

2. **Offline-First Data Loading with Explicit Remote Opt-In**:
   `load_portfolio_prices()` defaults to `allow_remote=False` and reads bundled `stock_prices_clean.csv` directly. Optional Yahoo Finance fetches require `allow_remote=True`, enforce an explicit `timeout_seconds` guard, and fall back gracefully to local CSVs on network failure. A deterministic Geometric Brownian Motion (`generate_synthetic_stock_prices`) fallback supports isolated unit tests and zero-dependency simulations.

3. **Zero-Volatility Sharpe Guard**:
   When an asset exhibits zero sample volatility (`ann_vol <= 0.0`), `compute_portfolio_summary()` logs a structured warning and clamps its Sharpe Ratio to `0.0` rather than propagating `inf` or `NaN`.

4. **Layered Modular Package (`src/nse_analytics/`) + Headless Rendering**:
   Extracted pure domain logic (`config`, `data`, `metrics`, `reporting`, `api`) under `src/nse_analytics/` and rendered all Matplotlib charts via the non-GUI `Agg` backend so CLI, pytest, and Docker runtime execute deterministically in headless Linux environments.

---

## Consequences

- Automated test suites, CI pipelines, and Docker builds run 100% deterministically without internet access or Yahoo Finance API instability.
- Historical benchmark results in `stock_analysis_summary.csv` remain bit-for-bit reproducible (`< 1e-12` absolute error).
- Consumers can invoke the analytics either programmatically (`nse_analytics`), via CLI (`main.py`), or over HTTP (`FastAPI`).
