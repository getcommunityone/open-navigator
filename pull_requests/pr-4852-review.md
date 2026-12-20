---
pr: 4852
branch: feat/4770-partner-feedback-triage
title: "feat(partners): store partner feedback for triage and GitHub issue filing"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: feat(partners): store partner feedback for triage and GitHub issue filing

## Summary
Adds the app-owned `partner_feedback` model (`api/models.py` +39) and all 4 runtime/PII mirrors (`api/data_version.py`, `sync_public_to_neon.py`, `119_revoke_public_reader_runtime_tables.sql`, `Makefile`), partner endpoints (`POST`/`GET /api/partners/feedback`, own rows only) and moderator API (`GET`/`POST /api/admin/partner-feedback`, `require_admin` + `get_admin_db`, idempotent GitHub issue creation with no PII), `PartnerFeedbackSection` + Vitest on `/profile` (`NEUTRAL_LINE` verbatim), regenerated `api.types.ts` (`+225/-0`), and `site-map.md`. No admin screen added here (filed `getcommunityone/agile-navigator#67`). Leaves `research-and-partners.md` open until `#4762` lands (`Refs #4770`).

## Scans
- **Secrets / Security / `AGENTS.md` admin rule:** Clean. Admin endpoints enforce `require_admin` + `get_admin_db`; UI lives in `agile-navigator#67`; `GITHUB_TOKEN` and request bodies are never logged (`from None`); GitHub issue bodies carry zero partner email, name, or `user_id`.
- **Privacy & neutrality:** Clean. `PartnerFeedbackOut` omits `user_id`/email/name even in the admin queue; `partner_feedback` is in `RUNTIME_OWNED`, `RUNTIME_WRITTEN_TABLES`, `119_revoke_public_reader_runtime_tables.sql`, and `PII_EXCLUDE_TABLES`; `NEUTRAL_LINE` shown verbatim on `/profile`.
- **Conventions & sync:** Clean. Branch `feat/4770-partner-feedback-triage` (slug 23 chars), `Refs #4770`, Jira Attributes table (`CIV` / `CIV-3.2` / `SCRUM-2832` / `SCRUM-1592`), `jcbowyer`, docs updated in `site-map.md`, no overlap with open PRs `#4761`/`#4763`/`#4851`.

## Verification
- Full diff, issue #4770, and open PR list inspected directly.
- Author reported: `pytest` (`54 passed`), `ruff check --select F,E9,W6` clean.
- CI (`Frontend Build (TypeScript + Vite)`, `API Types`, `Backend Tests`, `CodeQL`) must pass green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `api/routes/partners.py`: Strip/reject backticks in `about_path` so Markdown inline code spans in the GitHub issue body cannot break out.
- `api/routes/partners.py`: Concurrent `accept` requests could open duplicate issues without row locking (low risk for single-owner triage).
- Re-run idempotent `119_revoke_public_reader_runtime_tables.sql` on local/Neon dev DBs once `partner_feedback` is created.
