# Contributing to Release Radar

Thanks for your interest in contributing.

## Ground rules

- Backend lives in `apps/api` (Python + FastAPI). Frontend lives in `apps/web`
  (Next.js) and is built only after the backend MVP is stable.
- Deterministic-first: risk scores, dependency extraction, and vulnerability
  lookups are plain code. AI is used only for summarization and evidence-backed
  explanation. Do not move deterministic logic into prompts.
- Every AI-generated claim in a report must map back to stored evidence.
- Never commit secrets. Use `.env` locally and keep `.env.example` updated.
- Do not execute code from scanned repositories or install their dependencies.

## Development setup

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

## Before submitting a PR

```bash
cd apps/api
ruff check .
ruff format --check .
mypy app
pytest
```

All four must pass.

## Commit style

Small, focused commits using conventional-commit prefixes:

```txt
feat(api): add scan job endpoints
feat(scanner): parse npm dependencies and lockfiles
fix(risk): clamp risk score to 0-100
test(api): cover scan creation and status endpoints
docs: add backend setup guide
chore: update CI workflow
```

Avoid vague messages like "changes", "fix stuff", or "final update".

## Reporting security issues

See [SECURITY.md](SECURITY.md). Please do not open public issues for
vulnerabilities.
