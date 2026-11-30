## Summary

Describe the problem solved, quantitative impact, or architectural enhancement in this pull request.

## Type of Change

- [ ] Bug fix (non-breaking change resolving an issue)
- [ ] New feature (non-breaking addition to analytics, CLI, or API)
- [ ] Documentation or operational runbook update
- [ ] CI/CD, dependency, or container hardening update

## Verification Checklist

- [ ] `python -m ruff check src tests main.py` and `ruff format --check` pass
- [ ] `python -m flake8 --max-line-length=120 src tests main.py` passes
- [ ] `python -m mypy --explicit-package-bases src main.py --ignore-missing-imports` passes
- [ ] `python -m pytest tests/ -v --cov=src --cov-fail-under=75` passes offline
- [ ] `python main.py --health` and `python main.py --demo` pass offline
- [ ] No secrets, `.env` files, or generated artifacts committed
