# nextjs-saas-outdated (fixture)

Intentionally outdated Next.js SaaS fixture used for Release Radar demos,
tests, and evals. It contains:

- an old Next.js 13.4 / React 18.2 stack
- Prisma, Stripe, Supabase, NextAuth, Zod dependencies
- an old `lodash` version with known advisories
- Stripe checkout + webhook routes, Prisma/Supabase clients, and middleware
  so usage detection produces interesting findings

Do not update these dependencies — being outdated is the point.
