# Release Radar MVP Plan

## 1. Project Goal

**Release Radar** is an agentic DevSecOps intelligence tool for modern software teams. It scans a GitHub repository, understands its dependencies and package usage, watches release/changelog/security data, and produces an evidence-backed upgrade risk report.

The MVP must prove one strong thing first:

> Given a public Next.js / TypeScript GitHub repository, Release Radar can detect important dependency updates, security issues, breaking-change signals, and repo-specific usage risk, then generate a clear upgrade report with evidence and recommended migration steps.

This is not a generic AI dashboard. It must feel like a serious developer/security product that a senior engineer would trust.

---

## 2. Build Strategy

### Backend-first rule

The backend must be built fully before the frontend polish phase.

Reason:
- The main value is the intelligence pipeline, not the UI.
- The frontend should display real backend outputs, not fake cards.
- The API, database, job flow, scan reports, evidence model, and eval hooks must be stable before design work starts.

### Claude Code execution rule

Claude Code will handle the implementation from A-Z with broad permissions. Claude should:

1. Read these docs first.
2. Build incrementally.
3. Create clean, production-level code.
4. Run linting, formatting, type checks, and tests before commits.
5. Create sensible Git commits after each meaningful unit of work.
6. Avoid huge “everything changed” commits.
7. Keep docs updated when architecture, commands, schemas, or assumptions change.
8. Stop only when it needs API keys, env vars, account credentials, secrets, deployment tokens, or explicit product decisions.
9. Otherwise continue implementing and report progress only when paused by the user.

### Commit style

Use small clean commits, for example:

```bash
git commit -m "chore: initialize monorepo and tooling"
git commit -m "feat(api): add repository scan job model"
git commit -m "feat(scanner): parse package manifests and lockfiles"
git commit -m "feat(intel): add release note retrieval service"
git commit -m "feat(risk): implement initial dependency risk scoring"
git commit -m "test(api): cover scan creation and status endpoints"
git commit -m "docs: add backend setup and env guide"
```

Avoid:

```bash
git commit -m "updates"
git commit -m "final"
git commit -m "big changes"
```

---

## 3. MVP Scope

### Supported in MVP

Release Radar MVP supports:

- Public GitHub repository URL input.
- Next.js / React / TypeScript repositories first.
- `package.json` scanning.
- Lockfile scanning for:
  - `package-lock.json`
  - `pnpm-lock.yaml`
  - `yarn.lock` if practical, but this can be best-effort in MVP.
- Dependency categories:
  - framework
  - runtime
  - database/ORM
  - auth
  - payments
  - styling/UI
  - validation
  - testing/build tooling
  - security-sensitive package
- npm registry metadata lookup.
- GitHub releases lookup where repo metadata is available.
- OSV vulnerability lookup.
- Basic OpenSSF Scorecard integration or placeholder interface if full integration is too slow.
- Release note / changelog ingestion.
- Embedding release notes and evidence chunks through a low-cost API.
- pgvector semantic search over release evidence.
- Static repo usage detection through lightweight parsing.
- Risk scoring.
- AI-generated report with citations/evidence.
- Markdown export.
- Backend API endpoints ready for frontend integration.
- Basic admin/dev API docs through OpenAPI.
- Test suite and seed/demo fixture.

### Not supported in MVP

Do not build these in the first MVP:

- Private GitHub repo installation flow.
- GitHub App marketplace setup.
- Auto PR creation.
- Auto code modification.
- Multi-language ecosystem support beyond npm/Node.
- Enterprise team management.
- Billing/subscriptions.
- Real-time websockets.
- Complex AST engine for every language.
- Self-hosted model inference.
- Heavy vector database cluster.
- Paid search/scraping APIs.

These can come after the first shipped demo.

---

## 4. Recommended MVP Stack

### Backend

Use **Python + FastAPI**.

Why:
- Best fit for RAG, agent workflows, evals, data pipelines, and security tooling.
- Easy to integrate LangGraph, Pydantic, HTTP clients, parsers, and eval frameworks.
- Recruiter-friendly for AI engineering roles.
- Backend can later run as Docker, AWS Lambda, ECS, or a cheap VPS.

Core backend packages:

```txt
fastapi
uvicorn
pydantic
pydantic-settings
sqlalchemy
alembic
psycopg[binary]
httpx
tenacity
structlog
python-dotenv
orjson
```

### Agent / workflow layer

Use **LangGraph** only where a real multi-step workflow is needed.

For MVP, keep it controlled:

- Scanner step
- Release retrieval step
- Vulnerability step
- Evidence retrieval step
- Risk scoring step
- Report generation step
- Evaluation/critic step

Do not create fake agents that only add complexity. The workflow should be deterministic-first with AI used for summarization, classification, migration reasoning, and evidence-backed explanation.

### AI model provider

Primary MVP provider:

- **Gemini API** for low-cost/free model usage and embeddings.

Recommended models:

- Embeddings: `gemini-embedding-001` or currently recommended Gemini embedding model available in API.
- Report generation: lowest-cost Gemini Flash/Flash-Lite class model available from the API.

Reason:
- Avoid local inference and compute costs.
- Free tier/penny-cost usage is enough for MVP demos.
- Easy to swap later through a provider abstraction.

Create a provider abstraction from day one:

```python
class LLMProvider:
    async def generate_report(...): ...
    async def classify_release(...): ...

class EmbeddingProvider:
    async def embed_texts(...): ...
```

Supported providers in code:

1. `gemini` as default.
2. `openai` optional fallback.
3. `mock` provider for tests and offline development.

Never hardcode provider logic directly inside scanner or report services.

### Database

Use **Supabase Postgres + pgvector** for MVP.

Why:
- Managed Postgres.
- Free tier is enough for a demo/MVP if usage is controlled.
- pgvector avoids paying for a separate vector DB.
- Supabase Auth can be used later for frontend auth.
- Easy local dev with Docker Postgres if needed.

Use Alembic migrations. Claude must own migrations and keep them clean.

### Vector search

Use `pgvector` inside Postgres.

Why not Pinecone/Qdrant Cloud/Weaviate Cloud for MVP:
- More moving parts.
- More vendor accounts.
- More cost risk.
- pgvector is enough for release notes, changelog chunks, and evidence retrieval.

### Background jobs

MVP should avoid paid queue infrastructure.

Use a **Postgres-backed job table** first:

- `scan_jobs`
- status: `queued`, `running`, `succeeded`, `failed`, `cancelled`
- worker claim pattern with transaction locking where supported
- local worker process for development
- deployable worker later

Do not introduce Redis/BullMQ/Celery/RabbitMQ yet unless absolutely needed.

### API docs

Use FastAPI OpenAPI automatically.

Add:

- `/health`
- `/ready`
- `/version`
- `/api/v1/scans`
- `/api/v1/scans/{scan_id}`
- `/api/v1/scans/{scan_id}/report`
- `/api/v1/scans/{scan_id}/findings`
- `/api/v1/scans/{scan_id}/evidence`
- `/api/v1/evals/run`

### Frontend later

Use **Next.js + TypeScript + Tailwind + shadcn/ui + Framer Motion** after backend is stable.

Frontend should feel:

- premium
- dark tech dashboard
- sassy but professional
- not AI-generated generic card grid
- analytics-heavy
- productized
- DevSecOps/SaaS quality

Avoid the generic AI look:

- no random 3 cards only
- no bland blue-purple gradient everywhere
- no empty fake dashboard
- no generic “AI-powered insights” copy

Good UI direction:

- dark graphite / black / electric green / amber / cyan accents
- terminal-inspired details
- high-quality dependency graph view
- risk queue
- evidence drawer
- report preview
- analytics charts
- changelog timeline
- “why this matters” panels

---

## 5. Cost Rules

### Monthly target

- Ideal: **$0/month** during MVP development.
- Acceptable: **$0–10/month** for hosted demo.
- AWS credits available: approximately **$100**, but do not burn them unnecessarily.

### Cost-safe defaults

Use:

- Supabase free Postgres/pgvector initially.
- Vercel Hobby for frontend later.
- GitHub API free/authenticated quota.
- npm registry free package metadata.
- OSV API free vulnerability data.
- Gemini free/low-cost API for embeddings and summarization.
- Local worker during backend development.
- GitHub Actions for CI.

Avoid initially:

- AWS Bedrock for all calls.
- Always-on EC2.
- RDS unless absolutely needed.
- ECS/Fargate for idle demo.
- OpenSearch.
- Pinecone paid tier.
- Paid scraping APIs like Firecrawl/Tavily unless a specific feature requires them.
- Hosted Redis just for queues.

### AWS usage policy

Use AWS only for portfolio value and minimal spend.

Recommended AWS usage after backend works locally:

- Lambda for backend API or selected scan worker tasks.
- API Gateway HTTP API for public backend endpoints.
- S3 for exported reports or cached raw scan artifacts if needed.
- EventBridge for scheduled dependency refresh later.
- CloudWatch logs with retention limits.
- AWS Budgets alarm before deployment.

Do not use RDS for MVP unless Supabase becomes a blocker.

---

## 6. MVP User Flow

### Backend MVP flow

1. User submits public GitHub repo URL.
2. API validates URL.
3. API creates `repo` and `scan_job` records.
4. Worker starts scan.
5. Worker fetches repository metadata and relevant files.
6. Scanner parses package files.
7. Dependency service resolves package metadata from npm.
8. Release service fetches latest releases/changelogs where available.
9. Security service checks OSV vulnerabilities.
10. Repo usage scanner detects imports and usage locations.
11. Evidence ingestion chunks release notes, advisories, changelog sections, and usage snippets.
12. Embedding service embeds evidence chunks.
13. Retriever fetches relevant evidence per dependency.
14. Risk engine calculates deterministic risk score.
15. LLM generates evidence-backed risk explanation and migration plan.
16. Report service stores final report.
17. API exposes report/findings/evidence to frontend.
18. Markdown export can be downloaded/copied.

---

## 7. MVP Data Model

Core tables:

### `repos`

- `id`
- `provider`
- `owner`
- `name`
- `url`
- `default_branch`
- `last_scanned_at`
- `created_at`
- `updated_at`

### `scan_jobs`

- `id`
- `repo_id`
- `status`
- `trigger_type`
- `started_at`
- `finished_at`
- `error_message`
- `created_at`
- `updated_at`

### `repo_files`

- `id`
- `scan_id`
- `path`
- `file_type`
- `content_hash`
- `content_excerpt`
- `created_at`

### `dependencies`

- `id`
- `scan_id`
- `package_name`
- `current_version`
- `latest_version`
- `ecosystem`
- `dependency_type`
- `category`
- `source_file`
- `created_at`

### `dependency_usages`

- `id`
- `dependency_id`
- `file_path`
- `line_start`
- `line_end`
- `snippet`
- `usage_type`
- `created_at`

### `release_sources`

- `id`
- `dependency_id`
- `source_type`
- `title`
- `url`
- `version`
- `published_at`
- `raw_text`
- `created_at`

### `evidence_chunks`

- `id`
- `scan_id`
- `dependency_id`
- `source_type`
- `source_url`
- `chunk_text`
- `embedding`
- `metadata`
- `created_at`

### `vulnerabilities`

- `id`
- `dependency_id`
- `osv_id`
- `summary`
- `severity`
- `affected_range`
- `fixed_version`
- `references`
- `created_at`

### `risk_findings`

- `id`
- `scan_id`
- `dependency_id`
- `risk_level`
- `risk_score`
- `finding_type`
- `title`
- `summary`
- `reasoning`
- `recommended_action`
- `confidence`
- `created_at`

### `reports`

- `id`
- `scan_id`
- `title`
- `executive_summary`
- `markdown_report`
- `json_report`
- `created_at`

### `eval_runs`

- `id`
- `scan_id`
- `eval_type`
- `score`
- `details`
- `created_at`

---

## 8. Risk Scoring MVP

Risk score should be deterministic-first.

Suggested score inputs:

| Signal | Weight |
|---|---:|
| Major version update available | +20 |
| Minor version update available | +8 |
| Patch/security update available | +5 |
| OSV vulnerability found | +25 to +40 |
| Release notes include breaking-change terms | +15 |
| Release notes include migration/deprecation terms | +10 |
| Dependency is heavily used in repo | +5 to +20 |
| Dependency used in auth/payment/database/runtime path | +10 to +25 |
| Low confidence or missing release notes | +5 |
| Recent stable patch available after major release | -5 |
| Package appears unused | -10 |

Risk levels:

- `critical`: 80–100
- `high`: 60–79
- `medium`: 35–59
- `low`: 10–34
- `info`: 0–9

The AI can explain the risk, but it must not invent the score. The score comes from deterministic signals stored in the database.

---

## 9. Evidence Rules

Every important AI-generated claim must be tied to evidence.

Evidence types:

- release note snippet
- changelog snippet
- npm metadata
- GitHub release URL
- OSV advisory
- repo usage snippet
- package manifest line
- lockfile version

Report format must include:

- finding title
- affected package
- current version
- target/latest version
- risk level
- why it matters
- evidence snippets
- affected files
- recommended steps
- confidence

Never allow the report to say vague things like:

> This may affect your app.

Instead:

> This package is imported in `app/api/billing/route.ts` and used in checkout session creation. The release notes mention webhook/API typing changes, so billing flows should be tested before upgrading.

---

## 10. Backend API Contract

### Create scan

`POST /api/v1/scans`

Request:

```json
{
  "repo_url": "https://github.com/example/repo",
  "branch": "main"
}
```

Response:

```json
{
  "scan_id": "uuid",
  "repo_id": "uuid",
  "status": "queued"
}
```

### Get scan status

`GET /api/v1/scans/{scan_id}`

Response:

```json
{
  "scan_id": "uuid",
  "status": "running",
  "progress": {
    "current_step": "release_analysis",
    "completed_steps": 4,
    "total_steps": 8
  }
}
```

### Get findings

`GET /api/v1/scans/{scan_id}/findings`

### Get report

`GET /api/v1/scans/{scan_id}/report`

### Export markdown

`GET /api/v1/scans/{scan_id}/report.md`

---

## 11. Testing Requirements

Backend tests are mandatory.

Use:

- `pytest`
- `pytest-asyncio`
- `respx` or HTTP mocking
- test database or transaction rollbacks
- mock LLM provider
- fixture repos/files

Minimum tests:

1. URL validation.
2. GitHub URL parsing.
3. package.json dependency extraction.
4. lockfile version extraction.
5. npm metadata adapter with mocked response.
6. OSV adapter with mocked response.
7. release/changelog chunking.
8. embedding provider mock.
9. risk scoring logic.
10. scan job creation.
11. report creation.
12. API status/report endpoints.

Claude must not skip tests because the user is in a hurry. Tests can be focused and fast, but the repo must look production-level.

---

## 12. Development Commands

Expected backend commands:

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
pytest
ruff check .
ruff format .
mypy app
```

Expected Docker command:

```bash
docker compose up --build
```

Expected migration command:

```bash
cd apps/api
alembic revision --autogenerate -m "create initial release radar schema"
alembic upgrade head
```

---

## 13. Environment Variables

Create `.env.example` with:

```bash
APP_ENV=development
APP_NAME=Release Radar
API_BASE_URL=http://localhost:8000
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/release_radar
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
GITHUB_TOKEN=
GEMINI_API_KEY=
LLM_PROVIDER=gemini
EMBEDDING_PROVIDER=gemini
OPENAI_API_KEY=
LOG_LEVEL=INFO
CORS_ORIGINS=http://localhost:3000
```

Claude must never commit real secrets.

---

## 14. Definition of Done for MVP Backend

The backend MVP is done when:

- A public GitHub repo URL can be submitted.
- A scan job is created.
- The worker can fetch relevant repo files.
- Dependencies are extracted.
- npm metadata is resolved.
- OSV vulnerabilities are checked.
- Release/changelog evidence is collected.
- Evidence chunks are embedded and stored in pgvector.
- Dependency usage is detected in repo files.
- Risk findings are generated and stored.
- A markdown report is generated with evidence.
- API endpoints expose scan status, findings, evidence, and report.
- Tests pass.
- Migrations are clean.
- README setup is clear.
- Commits are clean and meaningful.

---

## 15. First Demo Target

Use a demo repo containing:

- old Next.js version
- React dependency
- Prisma dependency
- Stripe dependency
- Supabase dependency
- Zod dependency
- one known vulnerable or outdated npm package
- usage files that make the report interesting

The first public demo should show:

1. Submit repo URL.
2. Scan runs.
3. Findings generated.
4. Risk report appears.
5. Evidence shown.
6. Markdown exported.

