# Release Radar API

FastAPI backend and scan worker for Release Radar.

## Setup

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env        # then fill in credentials
alembic upgrade head
```

Database options:

- **Supabase** (recommended): set `DATABASE_URL` to your Supabase Postgres URL.
- **Local Docker**: `docker compose -f ../../infra/docker/docker-compose.yml up -d`
  and keep the default `DATABASE_URL`.

## Run

```bash
uvicorn app.main:app --reload          # API on http://localhost:8000
python -m app.workers.scan_worker      # scan worker (poll loop)
python -m app.workers.scan_worker --once   # process one job and exit
```

Submit a scan:

```bash
curl -X POST http://localhost:8000/api/v1/scans \
  -H "Content-Type: application/json" \
  -d '{"repo_url": "https://github.com/vercel/next.js"}'
```

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` `/ready` `/version` | probes |
| POST | `/api/v1/scans` | submit a public GitHub repo URL |
| GET | `/api/v1/scans/{scan_id}` | scan status + step progress |
| GET | `/api/v1/scans/{scan_id}/findings` | deterministic risk findings |
| GET | `/api/v1/scans/{scan_id}/evidence` | stored evidence chunks |
| GET | `/api/v1/scans/{scan_id}/report` | full report (markdown + JSON) |
| GET | `/api/v1/scans/{scan_id}/report.md` | markdown export |
| POST | `/api/v1/evals/run` | run quality evals for a scan |
| GET | `/docs` | OpenAPI UI |

## Checks

```bash
ruff check .
ruff format --check .
mypy app
pytest
```

Integration tests need a reachable `DATABASE_URL` and are skipped otherwise.
Evals: `python ../../scripts/run_evals.py --latest`.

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

> **Supabase tip:** the direct `db.<ref>.supabase.co` host is IPv6-only. If your
> network lacks IPv6 connectivity, use the IPv4 session pooler instead:
> `postgresql+psycopg://postgres.<ref>:<password>@aws-1-<region>.pooler.supabase.com:5432/postgres`

## Cost & safety caps

Hard limits (override via environment) defined in
[app/core/config.py](app/core/config.py):

- `MAX_FILES_PER_SCAN` (200), `MAX_FILE_SIZE_BYTES` (200 KB),
  `MAX_TOTAL_FETCH_BYTES` (5 MB)
- `MAX_DEPENDENCIES_PER_SCAN` (150)
- `MAX_RELEASE_SOURCES_PER_DEPENDENCY` (5)
- `MAX_EVIDENCE_CHUNKS_PER_DEPENDENCY` (20), `MAX_EVIDENCE_CHUNKS_PER_SCAN` (800)
- `EXTERNAL_API_TIMEOUT_SECONDS` (20)
- request bodies over 64 KB are rejected

Safety rules: only public repos are fetched; repository code is never
executed; scanned content is treated as untrusted evidence (prompt-injection
guard in the report prompt).

## Deployment notes

- The API and worker are separate processes sharing the same database; the
  job queue is the `scan_jobs` table (no Redis needed).
- Recommended first deployment: backend on a small container host or AWS
  Lambda + API Gateway, database on Supabase free tier, worker as a
  scheduled/long-running process.
- Set an AWS Budget alert and CloudWatch retention before public exposure.
- CORS origins are restricted via `CORS_ORIGINS`.
