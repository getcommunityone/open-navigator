---
pr: 4163
branch: feat/3912-from-government
title: "feat(api): a verified claimant adds the government's own links and description, shown as From [government]"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 1) with an api-specialist read-only reviewer
verdict: approve-with-nits
---

# PR Review: feat(api): a verified claimant adds the government's own links and description, shown as From [government]

## Summary
Adds the "From [government]" slice of #3912: `PUT /api/community-sites/{id}/statement` lets a user with a verified
claim on a government's page save a short description (≤ 400 characters) and up to 5 https links in the app-owned
`community_site_statement` table; `GET /api/community-sites/{id}` returns it as `from_government` only while that
claim is still verified, and the hosted page shows it in its own labelled section. The reviewer found no blocking
issue; four nits are fixed in the second commit. Verdict: approve-with-nits.

## Scope of Change
- api: `api/models.py` (table), `api/routes/community_site_claims.py` (PUT), `api/routes/community_sites.py`
  (models, read, detail field), `api/data_version.py`
- packages/hosting: Neon sync `RUNTIME_OWNED`, migration 119 revoke list; `Makefile` backup exclusions
- web_app: `CommunitySite.tsx`, `communitySites.ts`, regenerated `api.types.ts`, tests
- web_docs: `hosted-community-websites-design.md`, "Built: From [government]"

## CI Status
| Check | Status |
|---|---|
| Backend Tests | pending at review time; `pytest tests packages/hosting/tests` passed locally (3824 passed, 95 skipped) |
| Frontend Build, Documentation Build, API Types | pending at review time; vitest 13 passed, `tsc` clean, types regenerated |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The section shows only what a verified claimant saved; nothing otherwise.
- Personal data: clean. No email, name or user id is stored on the statement or served; it is the government's own
  public text, labelled as theirs. The table is excluded from backups, the Neon sync and the public reader like the
  claim table.
- Destructive data changes: none (new table, created by the app).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- Fixed: two first saves for the same place at once raised a 500 on the unique key; now rolled back and re-applied.
- Fixed: duplicate link URLs gave a React duplicate-key warning; the key now includes the index.
- Fixed: the module docstring paragraph is reflowed.
- Fixed: a link with userinfo (`https://a@b/`) that hides its real host is refused; test added.
- Migration 119 is edited in place, as #4112 did; it is idempotent and re-run on the local warehouse and Neon dev.
- A verified claim keeps write access after the official leaves office (the existing claim design, not new here).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `feat/3912-...`, `Refs #3912`; contract as a dated line on the issue |
| Conventional Commits | Pass | co-author trailer present |
| Keys | Pass | PK `community_site_statement_id`, FK to `community_site_claim` |
| Privacy | Pass | no personal data stored or served |
| Admin pages in agile-navigator | Pass | no admin page added |
| Docs with the change | Pass | design page updated |
| Tests | Pass | 15 API tests, 2 page tests |
