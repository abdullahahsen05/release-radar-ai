# Release Radar Roadmap

## ✅ Shipped — Full-stack MVP

**Backend (phases 0–13)**

- FastAPI backend with versioned API, structured logging, request IDs, and
  hardened error handling
- Supabase Postgres + pgvector schema (12 tables) with clean Alembic migrations
- GitHub adapter: metadata, file trees, targeted file fetching with cost caps
  and rate-limit-aware retries
- Dependency scanner: `package.json` groups + npm/pnpm/yarn lockfile resolution
  + package categorization (framework/auth/payments/database/...)
- Intelligence layer: npm registry, GitHub releases, and OSV vulnerability
  adapters with TTL-based DB caching
- Usage scanner: import/require detection plus framework-aware detectors
  (Stripe webhooks/checkout, Prisma, Supabase auth, NextAuth, Zod,
  Next.js middleware/route handlers/server actions)
- RAG layer: heading-aware chunking, dedupe by hash, pgvector similarity
  retrieval, provider abstraction (Gemini + mock)
- Deterministic risk engine with explainable per-signal scoring
- Evidence-backed report generation (markdown + JSON) with prompt-injection
  guards and a strict "AI explains, never invents" contract
- Postgres-backed job queue + worker with safe claiming (SKIP LOCKED),
  progress tracking, and idempotent retries
- Evaluation harness: evidence coverage, unsupported-claims guard, report
  completeness, risk consistency, vulnerability recall — run after every scan
- GitHub Actions CI (ruff, mypy, pytest against a pgvector service container)

**Frontend (phases 14–15)**

- Next.js 16 + React 19 + Tailwind v4 + shadcn/ui dark dashboard
- Scan submission, live 8-step progress stepper, overview dashboard with risk
  distribution, sortable risk queue, per-finding evidence drawer, rendered
  markdown report with copy/download export

## 🔜 Next — Ship a public demo (phase 16–17)

- [ ] Deploy frontend to Vercel (Hobby tier)
- [ ] Deploy backend + worker to a low-cost host (AWS Lambda + API Gateway, or
      a small container host); Supabase stays as the database
- [ ] AWS Budget alert + CloudWatch retention caps before anything is public
- [ ] Rate limiting and scan quotas for anonymous demo users
- [ ] README screenshots/GIF, architecture diagram image, demo video
- [ ] Seeded demo scan so first-time visitors see a full report instantly

## 🧭 Expansion plans (post-MVP)

**Deeper GitHub integration**

- GitHub App installation flow → private repository support
- Scheduled scans with diff-aware alerts ("new critical advisory affects you")
- Auto-created GitHub issues per high/critical finding
- Draft upgrade PR generation with migration checklists
- Dependabot/Renovate PR review mode: comment risk analysis directly on their PRs

**More ecosystems**

- Python/PyPI (requirements.txt, poetry.lock, uv.lock)
- Dockerfile base-image and GitHub Actions workflow scanning
- Go modules / Rust crates as demand appears

**Intelligence quality**

- OpenSSF Scorecard integration as an additional supply-chain signal
- Changelog fetching beyond GitHub releases (CHANGELOG.md, release blogs)
- Cross-dependency impact analysis (peer-dependency conflict prediction)
- Tree-sitter based usage analysis when regex detection hits its limits
- Richer eval suite (LLM-as-judge factuality checks, golden-report regression)

**Product surface**

- CLI (`npx release-radar scan .`) for local and CI use
- MCP server so AI agents can request scans and consume findings
- SARIF export for GitHub code scanning integration
- Team workspaces, scan history, and alert subscriptions
- "AI Quality" panel surfacing eval scores in the dashboard

**Provider flexibility**

- OpenAI/Anthropic providers behind the existing abstraction
- Optional local inference via Ollama (embeddings dimension-compatible:
  `nomic-embed-text` at 768) for fully offline scanning
