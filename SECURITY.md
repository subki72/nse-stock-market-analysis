# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 1.0.x   | :white_check_mark: |
| < 1.0   | :x:                |

## Reporting a Vulnerability

If you discover a security vulnerability in this repository:

1. **Do NOT open a public GitHub issue** for undisclosed vulnerabilities.
2. Submit a private report via GitHub Security Advisories (`Security -> Advisories -> Report a vulnerability`).
3. Include affected file paths, line numbers, reproduction steps, and estimated severity.
4. Initial acknowledgement will be provided within **48 hours**.

## Security Controls

- **Secret Hygiene**: `.env`, `.env.*`, and `*.pem`/`*.key` files are excluded via `.gitignore`; zero credentials are committed to source control.
- **Error Boundary Hardening**: The FastAPI global exception handler returns sanitized HTTP 500 JSON responses without leaking internal tracebacks or file paths.
- **Offline-First Network Guard**: Optional `yfinance` calls are disabled by default (`allow_remote=False`) and enforced with explicit timeouts.
- **Automated Scanning & Container Hardening**: Weekly Dependabot alerts (`semver-major` ignored), Semgrep SAST, Trivy container scanning in CI, and multi-stage non-root Docker builds (`USER appuser`).
