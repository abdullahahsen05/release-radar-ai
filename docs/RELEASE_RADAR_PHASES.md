# Release Radar Build Phases

This file is the implementation roadmap for Claude Code. Build backend first, then frontend, then deployment and polish.

Each phase should end with:

- passing tests relevant to that phase
- docs updated if needed
- a clean Git commit or a small set of sensible commits
- no broken main branch

---

## Phase 0 — Repository Foundation

### Goal

Create a professional monorepo foundation that can grow into an open-source SaaS.

### Tasks

- Initialize Git repo if not already initialized.
- Create monorepo structure:

```txt
release-radar/
  apps/
    api/
    web/
  packages/
    shared/
  infra/
    aws/
    docker/
  docs/
  examples/
    fixture-repos/
  scripts/
  .github/
    workflows/
```

- Add root README.
- Add license.
- Add `.gitignore`.
- Add `.editorconfig`.
- Add `CONTRIBUTING.md`.
- Add `SECURITY.md`.
- Add `CODE_OF_CONDUCT.md` if open-source ready.
- Add root docs references.
- Add GitHub issue templates later if time.

### Commit

```bash
git commit -m "chore: initialize release radar monorepo"
```

### Done when

- Repo has clean structure.
- Docs exist.
- No app code is mixed into root randomly.

---

## Phase 1 — Backend App Skeleton

### Goal

Create a clean FastAPI backend with config, health checks, logging, and project conventions.

### Tasks

- Create `apps/api` FastAPI project.
- Add dependency management.
- Add environment config through Pydantic Settings.
- Add structured logging.
- Add CORS config.
- Add API router versioning.
- Add health endpoints:
  - `GET /health`
  - `GET /ready`
  - `GET /version`
- Add global error handler.
- Add request ID middleware.
- Add `.env.example`.
- Add `README.md` inside `apps/api`.

### Suggested structure

```txt
apps/api/app/
  main.py
  core/
    config.py
    logging.py
    errors.py
  api/
    router.py
    v1/
      routes_health.py
  db/
  models/
  schemas/
  services/
  workers/
  tests/
```

### Tests

- Health endpoint works.
- Config loads.
- Test client starts app.

### Commit

```bash
git commit -m "feat(api): add FastAPI skeleton and health checks"
```

---

## Phase 2 — Database and Migrations

### Goal

Set up Postgres, SQLAlchemy, Alembic, and initial schema.

### Tasks

- Add SQLAlchemy database session.
- Add Alembic.
- Add Docker Compose for local Postgres with pgvector.
- Add initial models:
  - Repo
  - ScanJob
  - RepoFile
  - Dependency
  - DependencyUsage
  - ReleaseSource
  - EvidenceChunk
  - Vulnerability
  - RiskFinding
  - Report
  - EvalRun
- Add UUID primary keys.
- Add timestamps.
- Add indexes.
- Add pgvector extension migration.
- Add initial migration.

### Tests

- Migration runs from empty DB.
- Models can be inserted/read.
- Test DB connection works.

### Commit

```bash
git commit -m "feat(db): add initial schema and migrations"
```

---

## Phase 3 — Scan Job API

### Goal

Create the API contract for scans before building intelligence internals.

### Tasks

- Add schemas:
  - `CreateScanRequest`
  - `CreateScanResponse`
  - `ScanStatusResponse`
- Add routes:
  - `POST /api/v1/scans`
  - `GET /api/v1/scans/{scan_id}`
  - `GET /api/v1/scans/{scan_id}/findings`
  - `GET /api/v1/scans/{scan_id}/evidence`
  - `GET /api/v1/scans/{scan_id}/report`
  - `GET /api/v1/scans/{scan_id}/report.md`
- Validate public GitHub URLs.
- Create repo record.
- Create queued scan job.
- Add simple job progress tracking fields.

### Tests

- Invalid URL rejected.
- Valid GitHub URL creates repo and scan job.
- Status endpoint returns queued job.
- Missing scan returns 404.

### Commit

```bash
git commit -m "feat(api): add scan job endpoints"
```

---

## Phase 4 — GitHub Repository Adapter

### Goal

Fetch only the repository files needed for MVP scanning without cloning huge repos.

### Tasks

- Add GitHub URL parser.
- Add GitHub API client using `httpx`.
- Support optional `GITHUB_TOKEN`.
- Fetch repo metadata.
- Fetch default branch.
- Fetch file tree.
- Fetch target files:
  - `package.json`
  - lockfiles
  - `next.config.*`
  - `tsconfig.json`
  - `app/**`
  - `pages/**`
  - `src/**`
  - `components/**`
  - `lib/**`
  - `server/**`
  - `.github/workflows/**`
- Add rate-limit aware retry/backoff.
- Store selected file excerpts/hashes.

### Cost/performance rules

- Do not clone full repo in MVP unless GitHub API fails.
- Do not fetch binary files.
- Cap total fetched file content per scan.
- Skip `node_modules`, `.next`, `dist`, `build`, lockfile giant parsing where needed.

### Tests

- URL parser.
- GitHub client mocked responses.
- File filtering.
- Rate-limit error handling.

### Commit

```bash
git commit -m "feat(github): fetch repository metadata and target files"
```

---

## Phase 5 — Dependency Scanner

### Goal

Extract dependency data from package manifests and lockfiles.

### Tasks

- Parse `package.json`.
- Extract:
  - dependencies
  - devDependencies
  - peerDependencies
  - optionalDependencies
- Parse package manager type:
  - npm
  - pnpm
  - yarn best-effort
- Extract current installed/resolved version from lockfile when possible.
- Categorize known packages:
  - Next.js
  - React
  - Prisma
  - Stripe
  - Supabase
  - Auth.js/NextAuth
  - Tailwind
  - Zod
  - TypeScript
  - ESLint
  - testing tools
- Store dependencies.

### Tests

- package.json parse.
- dependency groups.
- lockfile best-effort parse.
- package categorization.

### Commit

```bash
git commit -m "feat(scanner): parse npm dependencies and lockfiles"
```

---

## Phase 6 — npm, Release, and Security Intelligence

### Goal

Enrich dependencies with package metadata, latest versions, release/changelog sources, and vulnerability data.

### Tasks

- Add npm registry adapter.
- Fetch latest version.
- Fetch package repository URL if available.
- Fetch package homepage/changelog if available.
- Add GitHub releases adapter for packages with GitHub repo.
- Add OSV adapter.
- Store vulnerabilities.
- Store release sources.
- Add caching layer in DB:
  - cache npm package metadata
  - cache release responses
  - cache OSV responses
- Add TTL rules.

### Cost/performance rules

- Use free public APIs.
- Cache aggressively.
- Do not repeatedly fetch same package metadata inside one scan.
- Batch OSV queries where possible.

### Tests

- npm adapter mocked.
- OSV adapter mocked.
- release source extraction.
- caching works.

### Commit

```bash
git commit -m "feat(intel): enrich dependencies with releases and vulnerabilities"
```

---

## Phase 7 — Repo Usage Scanner

### Goal

Detect where dependencies are actually used inside the codebase.

### Tasks

- Add lightweight TypeScript/JavaScript import scanner.
- Detect:
  - `import ... from "package"`
  - `require("package")`
  - dynamic import best-effort
  - framework-specific usage patterns
- Store file path, line numbers, snippets, usage type.
- Add special detectors:
  - Next.js middleware
  - Next.js server actions/routes
  - Stripe checkout/webhook usage
  - Prisma client usage
  - Supabase client/auth usage
  - NextAuth/Auth.js usage
  - Zod schema usage
- Keep scanner deterministic and testable.

### Optional

- Add Tree-sitter later if regex/parser approach becomes weak.

### Tests

- import detection.
- require detection.
- usage snippets.
- package alias mapping.
- special detectors.

### Commit

```bash
git commit -m "feat(scanner): detect dependency usage in repository files"
```

---

## Phase 8 — Evidence Ingestion and Embeddings

### Goal

Chunk release notes, advisories, and code snippets into searchable evidence.

### Tasks

- Add evidence chunking service.
- Add embedding provider abstraction.
- Add Gemini embedding provider.
- Add mock embedding provider for tests.
- Store vectors in pgvector.
- Add semantic retrieval function.
- Add keyword fallback retrieval.
- Add evidence metadata:
  - package name
  - version
  - source type
  - source URL
  - file path
  - scan ID

### Cost/performance rules

- Batch embedding calls.
- Deduplicate chunks by hash.
- Skip embedding huge irrelevant text.
- Cap max chunks per dependency in MVP.
- Use mock provider in tests.

### Tests

- chunking.
- deduplication.
- mock embeddings.
- vector search returns relevant evidence.

### Commit

```bash
git commit -m "feat(rag): add evidence chunks and embedding retrieval"
```

---

## Phase 9 — Risk Engine

### Goal

Generate deterministic dependency risk findings.

### Tasks

- Add risk scoring service.
- Score using:
  - version gap
  - major/minor/patch update type
  - vulnerability severity
  - release note breaking-change terms
  - migration/deprecation terms
  - dependency category
  - usage count
  - usage location criticality
  - evidence confidence
- Store risk findings.
- Add explainable scoring details in JSON.

### Tests

- safe patch update = low risk.
- major framework update with usage = high/medium.
- vulnerability = high/critical depending severity.
- unused package reduces risk.
- auth/payment/database usage increases risk.

### Commit

```bash
git commit -m "feat(risk): implement deterministic risk scoring"
```

---

## Phase 10 — AI Report Generation

### Goal

Generate a useful, evidence-backed report for each scan.

### Tasks

- Add LLM provider abstraction.
- Add Gemini provider.
- Add mock provider.
- Add report prompt templates.
- Generate:
  - executive summary
  - top risks
  - package-by-package findings
  - affected files
  - evidence snippets
  - recommended migration steps
  - test plan
  - confidence notes
- Store markdown and JSON report.
- Add report export endpoint.

### Prompt rules

The report prompt must say:

- Do not invent facts.
- Use only provided evidence.
- Cite source URLs and file snippets.
- If evidence is missing, say confidence is low.
- Keep migration steps practical.
- Separate deterministic score from AI reasoning.

### Tests

- mock report generation.
- report saved.
- report endpoint returns markdown.
- no report before scan completed returns meaningful status.

### Commit

```bash
git commit -m "feat(report): generate evidence-backed release risk reports"
```

---

## Phase 11 — Worker Orchestration

### Goal

Make the full backend scan pipeline reliable.

### Tasks

- Implement worker process.
- Claim queued jobs safely.
- Run steps in order:
  1. fetch repo
  2. parse dependencies
  3. enrich metadata
  4. scan usage
  5. ingest evidence
  6. score risk
  7. generate report
  8. run basic eval checks
- Add job progress updates.
- Add failure handling.
- Add retry strategy.
- Add idempotency guards.

### MVP deployment choice

For local/backend-first:

```bash
python -m app.workers.scan_worker
```

For deployed MVP later:

- Option A: manual worker process on cheap/free host.
- Option B: AWS Lambda worker for individual scan tasks.
- Option C: GitHub Actions/manual worker for demo scans only.

### Tests

- full scan with mocked external APIs.
- failed step marks job failed.
- retry does not duplicate records badly.

### Commit

```bash
git commit -m "feat(worker): orchestrate repository scan pipeline"
```

---

## Phase 12 — Evaluation Harness

### Goal

Show this is serious AI engineering, not just a wrapper.

### Tasks

- Add eval fixture cases.
- Add metrics:
  - evidence coverage
  - hallucination guard check
  - report completeness
  - risk score consistency
  - vulnerability detection recall on fixture
- Add `scripts/run_evals.py`.
- Store eval runs in DB.
- Add endpoint:
  - `POST /api/v1/evals/run`
- Generate eval summary JSON.

### Tools

Start simple. Do not over-engineer.

Possible later additions:

- Promptfoo
- DeepEval
- Ragas
- Arize Phoenix
- Langfuse

For MVP, a custom lightweight eval harness is enough and more controllable.

### Commit

```bash
git commit -m "feat(evals): add backend evaluation harness"
```

---

## Phase 13 — Backend Hardening

### Goal

Make the backend safe, documented, and demo-ready.

### Tasks

- Add rate limits if easy.
- Add request size limits.
- Add scan caps:
  - max files
  - max file size
  - max dependencies
  - max evidence chunks
- Add timeout handling.
- Add structured error messages.
- Add API README.
- Add OpenAPI tag descriptions.
- Add deployment notes.
- Add GitHub Actions CI:
  - lint
  - type check
  - tests
- Add code coverage if not too heavy.

### Commit

```bash
git commit -m "chore(api): harden backend and add CI checks"
```

---

## Phase 14 — Frontend Foundation

### Goal

Create the Next.js frontend only after backend is stable.

### Tasks

- Create `apps/web`.
- Add Next.js App Router.
- Add TypeScript.
- Add Tailwind.
- Add shadcn/ui.
- Add Framer Motion.
- Add chart library:
  - Recharts or Tremor-style custom charts
- Add API client.
- Add design tokens.
- Add layout shell.

### Commit

```bash
git commit -m "feat(web): initialize premium dashboard frontend"
```

---

## Phase 15 — Frontend Product Screens

### Goal

Build a premium, useful, non-generic UI.

### Screens

1. Landing / repo scan entry
2. Scan progress screen
3. Dashboard overview
4. Risk queue
5. Dependency detail
6. Evidence drawer
7. Report view
8. Markdown export view
9. Eval/dev insights page

### UI quality bar

Must include:

- polished dashboard shell
- strong typography
- tasteful motion
- meaningful empty states
- analytics cards with real backend data
- no fake AI filler text
- charts/timelines where useful
- dark premium tech feel

### Commit examples

```bash
git commit -m "feat(web): add scan submission and progress UI"
git commit -m "feat(web): add risk dashboard and findings views"
git commit -m "feat(web): add evidence drawer and report export"
```

---

## Phase 16 — Deployment MVP

### Goal

Ship a public demo at minimal cost.

### Recommended deployment path

Frontend:

- Vercel Hobby.

Database:

- Supabase free Postgres/pgvector.

Backend options:

Option 1 — simplest demo:

- Render/Railway/Fly free/cheap backend if available.
- Watch costs carefully.

Option 2 — AWS portfolio-friendly:

- AWS Lambda + API Gateway HTTP API.
- Supabase remains DB.
- CloudWatch log retention set to 7 days.
- AWS Budget alert enabled.

Option 3 — hybrid for first ship:

- Frontend on Vercel.
- Backend local for development.
- Backend deployed to AWS when stable.

### Must do before deployment

- Set AWS Budget alert.
- Restrict CloudWatch retention.
- Ensure API keys are environment variables.
- Disable expensive background loops.
- Add scan caps.
- Use demo repository first.

### Commit

```bash
git commit -m "chore(deploy): add production deployment configuration"
```

---

## Phase 17 — Open-source Polish

### Goal

Make the repo impressive to recruiters and contributors.

### Tasks

- Improve README with screenshots/GIF.
- Add architecture diagram.
- Add demo video link placeholder.
- Add roadmap.
- Add contribution guide.
- Add env setup guide.
- Add “Why this exists” section.
- Add “How it differs from Dependabot/Renovate” section.
- Add limitations section.
- Add cost-aware deployment guide.

### Commit

```bash
git commit -m "docs: polish open-source project documentation"
```

---

## Phase 18 — Post-MVP Features

Only after MVP is shipped.

Potential next features:

- GitHub App installation.
- Private repo support.
- Scheduled scans.
- GitHub issue creation.
- Pull request draft generation.
- GitHub Actions integration.
- CLI tool.
- MCP server.
- Python/PyPI support.
- Dockerfile/GitHub Actions workflow risk scanning.
- OpenSSF Scorecard deeper integration.
- SARIF export.
- Team workspaces.
- Alert subscriptions.
- Dependabot/Renovate PR review mode.

---

## Phase Priority Summary

Backend first:

1. Repo foundation
2. FastAPI skeleton
3. DB/migrations
4. Scan API
5. GitHub adapter
6. Dependency scanner
7. Release/security intelligence
8. Usage scanner
9. Evidence/embeddings
10. Risk engine
11. AI report generation
12. Worker orchestration
13. Eval harness
14. Backend hardening

Then frontend:

15. Web foundation
16. Product screens
17. Deployment
18. Open-source polish
19. Post-MVP integrations

