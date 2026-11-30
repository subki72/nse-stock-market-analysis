# Contributing Guide

Contributions that improve analytical rigor, test coverage, performance, or documentation are welcome.

## Development Setup

1. Fork and clone the repository.
2. Create a Python 3.11+ virtual environment and install pinned dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   pip install ruff flake8 mypy pre-commit
   pre-commit install
   ```

## Coding Standards

- Follow PEP 8 with a maximum line length of `120` characters.
- Add explicit type hints on all functions and methods (`mypy` clean).
- Write Google-style docstrings on all public modules, classes, and functions.
- Use `logging.getLogger(__name__)` for diagnostic logs rather than raw `print()` in library modules.
- Keep unit and integration tests 100% offline (never call live Yahoo Finance endpoints inside `tests/`).

## Verification Before Opening a Pull Request

Run the full local verification suite:

```bash
python -m ruff check src tests main.py
python -m ruff format --check src tests main.py
python -m flake8 --max-line-length=120 src tests main.py
python -m mypy --explicit-package-bases src main.py --ignore-missing-imports
python -m pytest tests/ -v --cov=src --cov-report=term-missing --cov-fail-under=75
python main.py --health
python main.py --demo
```

All commits should use concise, descriptive messages (e.g., `feat(metrics): add Sortino ratio helper`).
