# Release Radar API

FastAPI backend and scan worker for Release Radar.

## Setup

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env        # then fill in credentials
```

## Run

```bash
uvicorn app.main:app --reload
```

Endpoints:

- `GET /health` — liveness
- `GET /ready` — readiness
- `GET /version` — app name/version/environment
- `GET /docs` — OpenAPI UI
- `/api/v1/...` — product API (added phase by phase)

## Checks

```bash
ruff check .
ruff format .
mypy app
pytest
```

## Environment

See [.env.example](.env.example). Key variables:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | SQLAlchemy/psycopg Postgres URL |
| `SUPABASE_URL` / keys | Supabase project (optional if using local Postgres) |
| `GITHUB_TOKEN` | optional; raises GitHub API rate limits |
| `GEMINI_API_KEY` | embeddings + report generation |
| `LLM_PROVIDER` / `EMBEDDING_PROVIDER` | `gemini`, `openai`, or `mock` |
| `EMBEDDING_DIMENSIONS` | pgvector column dimension (default 768) |

Scan cost caps (`MAX_FILES_PER_SCAN`, `MAX_FILE_SIZE_BYTES`, ...) are defined in
[app/core/config.py](app/core/config.py) and can be overridden via environment.
