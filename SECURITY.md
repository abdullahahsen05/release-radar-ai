# Security Policy

## Reporting a vulnerability

If you discover a security vulnerability in Release Radar, please report it
privately via GitHub Security Advisories on this repository (or by email to the
maintainer) rather than opening a public issue.

Please include:

- a description of the issue and its impact
- steps to reproduce
- affected component (API, worker, scanner, etc.)

You should receive an acknowledgement within a few days.

## Scope notes

Release Radar scans third-party repositories as untrusted input:

- It never executes scanned repository code.
- It never installs dependencies from scanned repositories.
- Release notes, changelogs, and repo files are treated as untrusted content
  and must not be able to influence system behavior beyond being quoted as
  evidence (prompt-injection hardening).

Reports about weaknesses in any of these guarantees are especially welcome.

## Secrets

The project uses environment variables for all credentials. If you find a
committed secret in the repository history, report it immediately.
