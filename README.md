# NSE Stock Market Analysis & Quantitative Risk Pipeline

[![CI Pipeline](https://img.shields.io/badge/CI-Ruff%20%7C%20Flake8%20%7C%20Mypy%20%7C%20Pytest-2ea44f?style=flat-square)](#quality-assurance--testing)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?style=flat-square)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI%20%2B%20Pydantic%20v2-009688?style=flat-square)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)

An offline-first quantitative finance analytics package, CLI runner, and FastAPI microservice for Indian National Stock Exchange (NSE) equities. Originating from a two-year (2018–2020) historical technical and Sharpe-ratio study across five sector-diverse NSE tickers, the repository pairs a repaired interactive Jupyter notebook with a modular, fully typed Python package (`src/nse_analytics/`), headless visualization exporters, and hardened Docker packaging.

---

## Key Capabilities

- **Single-Stock Technical & Drawdown Analytics**: Loads historical OHLCV data (`Salinan HDFCBANK.NS.csv`), computes 10-day and 50-day Simple Moving Averages (`MA_10`, `MA_50`), daily percentage return distributions, cumulative growth factors, and maximum drawdown.
- **Multi-Ticker Portfolio Risk & Sharpe Ranking**: Computes annualized return, annualized volatility (`252` trading days), pairwise Pearson correlations, and Sharpe Ratio `(Annualized Return - risk_free_rate) / Annualized Volatility` with zero-volatility safety guards.
- **Offline-First Data Reliability**: Reads bundled local CSV datasets cleanly without requiring live network access, provides a deterministic Geometric Brownian Motion (GBM) synthetic generator for unit tests and simulations, and guards optional `yfinance` calls behind `allow_remote=False` and explicit request timeouts.
- **Headless Charting & Multi-Format Exports**: Renders PNG charts via Matplotlib's headless `Agg` backend and exports synchronized `CSV`, `JSON`, and `Markdown` summary reports.
- **REST API Service**: Exposes `/health`, `/stocks/summary`, and `/analyze` endpoints via FastAPI with Pydantic v2 schema validation, bounded in-memory caching, `CORSMiddleware`, and a centralized exception handler that conceals internal stack traces.

---

## NSE 5-Ticker Benchmark Summary (2018–2020)

Calculated from `stock_prices_clean.csv` (`491` trading days, `trading_days=252`, `risk_free_rate=0.05`) and verified to match `stock_analysis_summary.csv`:

| Rank | Ticker | Sector | Annualized Return | Annualized Risk (Vol) | Sharpe Ratio |
|:---:|:---|:---|---:|---:|---:|
| 1 | `JUBLFOOD.NS` | Consumer Discretionary | 36.13% | 33.32% | **0.9341** |
| 2 | `TCS.NS` | Information Technology | 25.96% | 23.68% | **0.8851** |
| 3 | `HDFCBANK.NS` | Banking & Financial Services | 15.77% | 18.43% | **0.5847** |
| 4 | `JINDALSTEL.NS` | Metals & Steel | -3.01% | 53.02% | **-0.1511** |
| 5 | `SUNPHARMA.NS` | Pharmaceuticals | -10.26% | 33.56% | **-0.4548** |

---

## Stage 1 Bug Remediation Summary

Before modularizing the codebase into `src/nse_analytics/`, the original research artifacts were audited and fixed directly:

1. **Critical `NameError` in `FInanceData_Visualization.ipynb` (Cell 23)**: Defined `risk_free_rate = 0.05` immediately prior to computing `(summary['Annualized Return'] - risk_free_rate) / summary['Annualized Risk (Vol)']`. Mathematical back-solving against `stock_analysis_summary.csv` (`(0.361260939 - r) / 0.333227361 = 0.934079777`) confirmed `r = 0.05` (`5.0%`) exactly.
2. **Offline Notebook Crash in `FInanceData_Visualization.ipynb` (Cell 16)**: Wrapped `yf.download(...)` inside `load_portfolio_prices(...)` with explicit `timeout=10`, structured exception handling, and automatic fallback to bundled `stock_prices_clean.csv` when offline or when Yahoo Finance returns empty data.
3. **Non-Inplace DataFrame Cleaning (Cell 8)**: Replaced `df.dropna(inplace=True)` with `df = df.dropna().copy()` to prevent pandas chained-assignment/inplace side effects.
4. **Secret Exclusion Hygiene (`.gitignore`)**: Added `.env`, `.env.*` (`!.env.example`), `*.pem`, `*.key`, `.venv/`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/`, `.coverage`, `coverage.xml`, and `outputs/` while keeping tracked datasets and notebooks intact.

---

## Architecture & Repository Layout

```text
nse-stock-market-analysis/
├── main.py                         # CLI entrypoint (--health, --demo, --serve)
├── FInanceData_Visualization.ipynb # Repaired exploratory & portfolio analysis notebook
├── Salinan HDFCBANK.NS.csv         # Historical HDFC Bank OHLCV dataset (491 rows)
├── stock_prices_clean.csv          # Aligned 5-ticker NSE closing prices (491 x 5)
├── stock_analysis_summary.csv      # Reference Sharpe-ranked portfolio output
├── src/nse_analytics/
│   ├── __init__.py                 # Public package API exports
│   ├── config.py                   # StockConfig dataclass, dotenv loader, structured logging
│   ├── data.py                     # Offline-first CSV loaders, cache, synthetic GBM generator
│   ├── metrics.py                  # Moving averages, daily/cumulative returns, Sharpe, drawdown
│   ├── reporting.py                # Agg PNG chart renderers and CSV/JSON/Markdown exporters
│   └── api.py                      # FastAPI service (/health, /stocks/summary, /analyze)
├── tests/                          # 100% offline unit, API, CLI, and notebook execution tests
├── docs/
│   ├── runbook.md                  # Operational troubleshooting & deployment playbook
│   └── adr/001-nse-quantitative-risk-architecture.md
├── .github/workflows/              # CI (Ruff, Flake8, Mypy, Pytest, Semgrep, Docker, Trivy) & Release
├── Dockerfile                      # Multi-stage python:3.11-slim non-root container
├── docker-compose.yml              # Local API service orchestration
├── Makefile                        # Developer task runner
├── pyproject.toml                  # Ruff, Mypy, and Pytest configuration
├── requirements.txt                # Exact-pinned Python 3.11+ dependencies
└── .env.example                    # Environment configuration template
```

---

## Local Quickstart

### 1. Create Environment & Install Dependencies

```bash
python -m venv .venv
source .venv/bin/activate        # On Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env             # Optional local overrides
```

### 2. Verify Health & Run Offline Pipeline

```bash
python main.py --health
python main.py --demo --risk-free-rate 0.05 --output-dir outputs
```

Generated artifacts in `outputs/`:
- `hdfc_moving_averages.png`, `portfolio_cumulative_returns.png`, `correlation_heatmap.png`, `risk_return_scatter.png`
- `portfolio_summary.csv`, `portfolio_summary.json`, `portfolio_summary.md`

### 3. Run FastAPI Service

```bash
python main.py --serve
# Or directly with Uvicorn:
uvicorn src.nse_analytics.api:app --host 127.0.0.1 --port 8000
```

Example API calls:

```bash
curl -s http://127.0.0.1:8000/health
curl -s "http://127.0.0.1:8000/stocks/summary?risk_free_rate=0.05&trading_days=252"
curl -s -X POST http://127.0.0.1:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"tickers":["JUBLFOOD.NS","TCS.NS","HDFCBANK.NS"],"risk_free_rate":0.05,"use_synthetic":false}'
```

---

## Docker & Compose Quickstart

```bash
docker build -t nse-stock-analytics:latest .
docker run --rm -p 8000:8000 nse-stock-analytics:latest

# Or via Docker Compose:
docker compose up --build
```

The container runs on `python:3.11-slim` as non-root `appuser` (`UID 10001`), bundles the CSV datasets safely via JSON-array `COPY`, exposes port `8000`, and defines a native `HEALTHCHECK` against `/health`.

---

## Configuration Reference

All settings can be overridden via environment variables or a local `.env` file (see [`.env.example`](.env.example)):

| Variable | Default | Description |
|---|---|---|
| `NSE_RISK_FREE_RATE` | `0.05` | Annualized risk-free rate proxy (`-1.0 < x < 1.0`) |
| `NSE_TRADING_DAYS` | `252` | Annualization trading days per year |
| `NSE_DEFAULT_TICKERS` | `HDFCBANK.NS,...` | Comma-separated default NSE tickers |
| `NSE_PORTFOLIO_CSV` | `stock_prices_clean.csv` | Local multi-stock price dataset path |
| `NSE_HDFC_CSV` | `Salinan HDFCBANK.NS.csv` | Local single-stock OHLCV dataset path |
| `NSE_OUTPUT_DIR` | `outputs` | Directory for exported charts and summaries |
| `NSE_LOG_LEVEL` | `INFO` | Structured logging threshold |
| `NSE_API_HOST` | `127.0.0.1` | FastAPI bind host (`0.0.0.0` inside Docker) |
| `NSE_API_PORT` | `8000` | FastAPI listening port |
| `NSE_CORS_ORIGINS` | `http://localhost:3000,...` | Allowed CORS origins |

---

## Quality Assurance & Testing

All checks run 100% offline with zero external network calls:

```bash
make lint       # Runs ruff check, ruff format --check, and flake8
make typecheck  # Runs mypy --explicit-package-bases src main.py --ignore-missing-imports
make test       # Runs pytest with >= 75% coverage gate
```

---

## Governance & Documentation

- [MIT License](LICENSE)
- [Changelog](CHANGELOG.md)
- [Contributing Guide](CONTRIBUTING.md)
- [Security Policy](SECURITY.md)
- [Operational Runbook](docs/runbook.md)
- [ADR-001: Quantitative Risk & Offline-First Architecture](docs/adr/001-nse-quantitative-risk-architecture.md)
