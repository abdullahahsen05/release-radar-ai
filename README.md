# Release Radar

Release Radar is an agentic DevSecOps intelligence tool. It scans a public GitHub
repository, understands its dependencies and how they are used, watches release,
changelog, and security data, and produces an evidence-backed upgrade risk report.

> Given a public Next.js / TypeScript GitHub repository, Release Radar detects
> important dependency updates, security issues, breaking-change signals, and
> repo-specific usage risk, then generates a clear upgrade report with evidence
> and recommended migration steps.

## How it works

```txt
GitHub repo URL
   │
   ▼
FastAPI backend ── creates scan job ──► Postgres-backed job queue
   │                                        │
   ▼                                        ▼
Scan worker ──► fetch files ──► parse dependencies ──► enrich (npm / releases / OSV)
   │                                        │
   ▼                                        ▼
usage detection ──► evidence chunks ──► pgvector embeddings ──► deterministic risk score
   │
   ▼
Evidence-backed AI report (markdown + JSON)
```

The pipeline is deterministic-first: dependency extraction, version comparison,
vulnerability lookup, usage detection, and risk scoring are plain code. AI is used
only for summarization, classification, and evidence-backed explanation.

## Repository layout

```txt
release-radar/
  apps/
    api/        FastAPI backend (Python)
    web/        Next.js frontend (built after backend MVP)
  packages/
    shared/     shared types/contracts
  infra/
    aws/        AWS deployment templates
    docker/     docker-compose for local Postgres + pgvector
  docs/         product plan, phases, architecture
  examples/
    fixture-repos/  demo/fixture repositories for tests and evals
  scripts/      dev and eval scripts
```

## Documentation

- [MVP Plan](docs/RELEASE_RADAR_MVP_PLAN.md)
- [Build Phases](docs/RELEASE_RADAR_PHASES.md)
- [Architecture & System Design](docs/RELEASE_RADAR_ARCHITECTURE_SYSTEM.md)

## Backend quickstart

See [apps/api/README.md](apps/api/README.md) once the backend skeleton lands
(Phase 1+). In short:

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

## Status

Backend MVP in active development. Frontend starts only after the backend MVP is
complete and tested.

## License

MIT — see [LICENSE](LICENSE).
