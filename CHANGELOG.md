# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-11-30

### Added
- Modular Python analytics package under `src/nse_analytics/` (`config.py`, `data.py`, `metrics.py`, `reporting.py`, `api.py`).
- Offline-first CLI entrypoint `main.py` supporting `--health`, `--demo`, `--serve`, `--risk-free-rate`, `--trading-days`, and `--output-dir`.
- FastAPI REST service exposing `GET /health`, `GET /stocks/summary`, and `POST /analyze` with Pydantic v2 validation, CORS middleware, and centralized error handling.
- Deterministic synthetic Geometric Brownian Motion (GBM) generator for offline simulation and testing.
- Headless Matplotlib (`Agg`) PNG chart generation and `CSV`/`JSON`/`Markdown` summary exporters.
- Five offline test suites under `tests/` verifying data loaders, quantitative metrics against `stock_analysis_summary.csv`, reporting exports, FastAPI endpoints, CLI execution, and patched notebook cells.
- Multi-stage non-root `Dockerfile`, `docker-compose.yml`, `Makefile`, `pyproject.toml`, `.flake8`, `.pre-commit-config.yaml`, Dependabot config, and GitHub Actions CI/Release workflows.
- Complete documentation suite (`README.md`, `LICENSE`, `CONTRIBUTING.md`, `SECURITY.md`, `docs/runbook.md`, `docs/adr/001-nse-quantitative-risk-architecture.md`).

### Fixed
- Resolved undefined `risk_free_rate` `NameError` crash in `FInanceData_Visualization.ipynb` Cell 23 by defining `risk_free_rate = 0.05` prior to Sharpe Ratio calculation.
- Added network-safe `load_portfolio_prices` helper with `timeout=10` and local `stock_prices_clean.csv` fallback in `FInanceData_Visualization.ipynb` Cell 16 so the notebook runs reliably offline.
- Replaced `df.dropna(inplace=True)` in `FInanceData_Visualization.ipynb` Cell 8 with non-inplace `df = df.dropna().copy()`.
- Hardened `.gitignore` to exclude `.env`, `.env.*` (except `.env.example`), private keys, tool caches, and runtime outputs.
