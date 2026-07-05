# Release Radar

[![api-ci](https://github.com/abdullahahsen05/release-radar-ai/actions/workflows/api-ci.yml/badge.svg)](https://github.com/abdullahahsen05/release-radar-ai/actions/workflows/api-ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](apps/api)
[![Next.js 16](https://img.shields.io/badge/next.js-16-black.svg)](apps/web)

**Know what an upgrade will break before you ship it.**

Release Radar is an agentic DevSecOps intelligence tool. Point it at a public
GitHub repository and it scans the dependency tree, cross-references every
package against release notes and security advisories, maps each one to the
files that actually use it, and produces an **evidence-backed upgrade risk
report** — with deterministic scores the AI explains but can never invent.

> Given a public Next.js / TypeScript repository, Release Radar detects
> important dependency updates, security issues, breaking-change signals, and
> repo-specific usage risk, then generates a clear upgrade report with evidence
> and recommended migration steps.

## Why this exists

Dependabot tells you *a new version exists*. Renovate opens the PR. Neither
answers the question a senior engineer actually asks:

> *"This bump touches our Stripe webhook handler and our auth middleware —
> what breaks, and what do we test?"*

Release Radar answers it by combining three things most tools keep separate:

1. **What changed upstream** — npm metadata, GitHub release notes, OSV advisories
2. **Where you actually use it** — import scanning plus framework-aware
   detectors (Stripe webhooks, Prisma clients, Supabase auth, Next.js
   middleware/route handlers)
3. **Deterministic risk math** — explicit weighted signals, stored and
   inspectable, never hallucinated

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
Evidence-backed AI report (markdown + JSON) ──► quality eval checks
```

**Deterministic-first, AI-second.** Dependency extraction, version comparison,
vulnerability lookup, usage detection, and risk scoring are plain code. The
LLM only summarizes stored evidence and writes migration narratives — and an
eval harness verifies every report (evidence coverage, hallucination guard,
risk consistency, vulnerability recall) after each scan.

## What a scan produces

- **Risk queue** — every dependency ranked by a 0–100 deterministic score
  (`critical / high / medium / low / info`), with a full per-signal breakdown
  (`+40 known_vulnerability`, `+20 major_update_available`, ...)
- **Evidence drawer** — release note excerpts, OSV advisories, and usage
  snippets with source URLs for every claim
- **Affected files** — the exact paths and lines where each risky package is used
- **AI narrative** — executive summary and per-package "why this matters here"
  notes, generated strictly from stored evidence
- **Markdown + JSON export** — paste the report into a PR or feed it to CI

## Repository layout

```txt
release-radar/
  apps/
    api/        FastAPI backend + scan worker (Python 3.12)
    web/        Next.js 16 dashboard (React 19, Tailwind v4, shadcn/ui)
  infra/
    docker/     docker-compose for local Postgres + pgvector
    aws/        deployment templates (planned)
  docs/         product plan, build phases, architecture, roadmap
  examples/
    fixture-repos/  intentionally-outdated demo repo for tests and evals
  scripts/      eval runner and dev scripts
```

## Quickstart

Prerequisites: Python 3.12+, Node 20+, and a Postgres with pgvector
(free [Supabase](https://supabase.com) project or
`docker compose -f infra/docker/docker-compose.yml up -d`).

**1. Backend**

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env             # fill in DATABASE_URL + GEMINI_API_KEY
alembic upgrade head
uvicorn app.main:app --port 8000
```

**2. Worker** (second terminal — this is what runs the scans)

```bash
cd apps/api
python -m app.workers.scan_worker
```

**3. Frontend** (third terminal)

```bash
cd apps/web
npm install
npm run dev                      # http://localhost:3000
```

Paste a public GitHub repo URL and hit **scan**. API docs live at
`http://localhost:8000/docs`.

### Key environment variables

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Postgres + pgvector (Supabase or local Docker) |
| `GEMINI_API_KEY` | embeddings + report narrative (free tier works) |
| `GITHUB_TOKEN` | optional; 60 → 5,000 GitHub requests/hour |
| `LLM_PROVIDER` / `EMBEDDING_PROVIDER` | `gemini` or `mock` (offline/tests) |
| `FORCE_IPV4` | set `true` on networks with a broken IPv6 route |

Full reference: [apps/api/README.md](apps/api/README.md).

## Cost & safety by design

- Hard caps on files, file size, dependencies, evidence chunks, and tokens per scan
- Aggressive DB-backed caching of npm/GitHub/OSV responses (TTL-based)
- Scanned repositories are **never executed** and their dependencies never installed
- Release notes and repo files are treated as untrusted content
  (prompt-injection guard in every report prompt)
- Secrets live in environment variables only — nothing sensitive in this repo
- Runs comfortably at **$0/month** (free tiers) during development

## Testing & quality

```bash
cd apps/api
ruff check . && ruff format --check . && mypy app && pytest
```

120+ tests (unit + integration), strict mypy, and CI via GitHub Actions with a
real pgvector service container. The eval harness
(`POST /api/v1/evals/run` or `scripts/run_evals.py`) scores every scan on five
quality metrics and stores the results.

## Status & roadmap

**The full-stack MVP is complete** — backend pipeline, worker, eval harness,
and dashboard are all working end-to-end against real repositories.

See [docs/ROADMAP.md](docs/ROADMAP.md) for what's shipped, what's next
(deployment, demo hosting), and the expansion plan (GitHub App, private repos,
PR review mode, more ecosystems, CLI/MCP server).

## Documentation

- [MVP Plan](docs/RELEASE_RADAR_MVP_PLAN.md)
- [Build Phases](docs/RELEASE_RADAR_PHASES.md)
- [Architecture & System Design](docs/RELEASE_RADAR_ARCHITECTURE_SYSTEM.md)
- [Roadmap](docs/ROADMAP.md)
- [Backend API guide](apps/api/README.md)
- [Contributing](CONTRIBUTING.md) · [Security policy](SECURITY.md)

## License

MIT — see [LICENSE](LICENSE).
