# Operational Runbook — NSE Stock Market Analytics

## 1. Service Overview

- **Package**: `src/nse_analytics/`
- **CLI Entrypoint**: `main.py`
- **API Entrypoint**: `src.nse_analytics.api:app` (port `8000`)
- **Primary Data Files**: `stock_prices_clean.csv`, `Salinan HDFCBANK.NS.csv`, `stock_analysis_summary.csv`

---

## 2. Health & Readiness Checks

### CLI Health Probe
```bash
python main.py --health
```
Expected exit code `0` with JSON `"status": "ok"` and `"portfolio_csv_exists": true`, `"hdfc_csv_exists": true`.

### HTTP Health Probe
```bash
curl -fsS http://127.0.0.1:8000/health
```
Expected HTTP `200` with `"status": "ok"` and `"dataset_available": true`.

---

## 3. Common Failure Modes & Recovery

| Symptom | Root Cause | Resolution |
|---|---|---|
| `GET /health` returns `"status": "degraded"` or `/stocks/summary` returns `404` | Working directory lacks `stock_prices_clean.csv` or `NSE_PORTFOLIO_CSV` points to a missing path | Verify CSVs exist in working directory or update `NSE_PORTFOLIO_CSV` / `NSE_HDFC_CSV` in `.env` |
| `HTTP 422` on `/stocks/summary` or `/analyze` | Unknown ticker symbol or out-of-range `risk_free_rate` (`<= -1.0` or `>= 1.0`) | Inspect `detail` message in JSON response and pass valid `.NS` tickers from `GET /health` |
| `HTTP 500 {"detail": "Internal server error"}` | Unhandled runtime error during metric computation | Inspect structured server logs (`NSE_LOG_LEVEL=DEBUG`) for stack trace context |
| Docker build fails copying `Salinan HDFCBANK.NS.csv` | Space in filename if copied via shell-style `COPY` | Ensure `Dockerfile` uses JSON-array syntax `COPY --chown=appuser:appgroup ["Salinan HDFCBANK.NS.csv", ...]` |
| Notebook fails when offline | `yfinance` unreachable or missing | Ensure `FInanceData_Visualization.ipynb` Cell 16 includes `load_portfolio_prices()` local CSV fallback |

---

## 4. Routine Maintenance & Release Verification

1. Run full local verification:
   ```bash
   make lint && make typecheck && make test
   ```
2. Build and smoke-test the container image:
   ```bash
   docker build -t nse-stock-analytics:verify .
   docker run --rm -p 8000:8000 nse-stock-analytics:verify
   ```
3. Release by creating an annotated semantic tag (`git tag -a v1.x.y -m "Release v1.x.y"`) and pushing tags to trigger `.github/workflows/release.yml`.
