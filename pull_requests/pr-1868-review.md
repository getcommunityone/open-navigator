---
pr: 1868
branch: fix/1751-trending-sensitive-guard
title: "fix(trends): add error-severity dbt privacy guards for sensitive trending terms"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: subagent (research) and coordinator
verdict: approve
---

# PR Review: fix(trends): add error-severity dbt privacy guards for sensitive trending terms

## Summary
Adds two `error`-severity singular dbt tests (`assert_trending_term_sensitive_matches_candidate` and `assert_trending_term_evidence_no_speaker_on_sensitive`) so a stale `is_sensitive` flag on `trending_term` or any `speaker_display_name` on a sensitive term's evidence stops a build or publish before rows leave the warehouse. Also documents the pre-publish check in `.claude/commands/nightly-crawl.md` and explains both guards, the ordered rebuild rule, and the expected production 503 on `/api/trends/*` in `web_docs/docs/development/trending-terms-and-hot-words.md`. Both SQL tests were verified against the local warehouse (read-only) and caught the exact stale local rows (544 mart rows and 1 evidence row). The non-blocking review findings (clarifying `sync_public_to_neon`'s `--only` behavior, exact 503 messages per route, and moving `Path` to top-level imports) were addressed in the follow-up commit. Verdict: **approve**.

## Scope of Change
- Files changed: 5 (+82 / -4, excluding review file)
- Areas touched: dbt_project / tests / web_docs / agents
- Commits:
  - `bd52df62` fix(trends): add error-severity dbt privacy guards for sensitive trending terms
  - `9707beec` docs(pr-1868): auto-write rubric review [skip review]
  - follow-up polish + review commit on this branch
- Range reviewed: `de4afa6c..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | Pass (prior head; re-running on polish commit) |
| Documentation Build (Docusaurus) | Pass (prior head; re-running on polish commit) |
| Backend Tests (Python) | Pass (prior head; re-running on polish commit) |
| API Types (OpenAPI -> TypeScript) | Pass (prior head; re-running on polish commit) |
| PR conventions (linked issue) | Pass |
| Write pull_requests/pr-N-review.md | Pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean — no keys, tokens, passwords, or `.env` values in any changed file.
- **Fabricated data in a served path:** clean — `api/` and `web_app/src/` are untouched.
- **Personal data / privacy & data ethics:** clean — strengthens privacy enforcement on sensitive trending terms; `assert_trending_term_evidence_no_speaker_on_sensitive.sql` intentionally omits `speaker_display_name` from its `SELECT` list so failing test output never prints a speaker name alongside a sensitive term.
- **Destructive or bulky data changes:** clean — 5 small text files, no `data/cache/` or warehouse mutations (per owner's December 4 decision on #1751, no table rebuild is run).

## Strengths
- Both dbt assertions check the exact drift failure mode (`int_trending_term__candidate.is_sensitive` vs `trending_term.is_sensitive`) and fail at `severity='error'`.
- Verified directly against the live local warehouse (read-only): `assert_trending_term_evidence_no_speaker_on_sensitive` fails on the 1 leaking evidence row and `assert_trending_term_sensitive_matches_candidate` fails on the 544 stale scope×term rows.
- Static regression test in `tests/test_trending_terms.py` runs in CI without requiring a Postgres login.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- `.claude/commands/nightly-crawl.md:161-163` (resolved): clarified that `sync_public_to_neon` includes both tables in `CIVIC_SERVING` and has no `--exclude` flag, so leaving them out requires an explicit `--only` list without them.

### 🔵 Nits / suggestions (Minor)
- `web_docs/docs/development/trending-terms-and-hot-words.md:142-143` (resolved): documented the exact 503 detail messages for `/api/trends/terms` and `/api/trends/terms/{term_id}/evidence`.
- `tests/test_trending_terms.py:162` (resolved): moved `from pathlib import Path` to module-level imports.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/1751-trending-sensitive-guard`, PR closes #1751, issue has all four sections plus owner's December 4 decision |
| Conventional Commits | Pass | Conventional commit titles used |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | N/A | Test only in `tests/test_trending_terms.py`; nothing added to `scripts/` |
| dbt for transformations | Pass | Both guards are singular dbt SQL tests using `ref(...)` |
| Naming | N/A | No new models/columns |
| Keys | N/A | No new models exposed in `public` |
| Calendar years | N/A | Untouched |
| Scope label matches filter | N/A | No `web_app/` changes |
| Match evidence on filtered tiles | N/A | No `web_app/` or search SQL changes |
| Docs | Pass | Updated `web_docs/docs/development/trending-terms-and-hot-words.md`; Docusaurus build passed |
| Telemetry and logging | N/A | No FastAPI or `packages/` changes |
| Tests | Pass | 2 error-severity dbt tests verified against local warehouse + pytest static guard (8 passed, 5 live-DB skipped) |
| Shared libraries | N/A | `packages/` untouched |

## Test Coverage
- Local `pytest tests/test_trending_terms.py -v`: 8 passed, 5 skipped (live DB skipped in sandbox).
- Local `ruff check tests/test_trending_terms.py`: all checks passed.
- Local `dbt ls` + read-only `dbt test --select assert_trending_term_sensitive_matches_candidate assert_trending_term_evidence_no_speaker_on_sensitive`: parsed cleanly and caught `FAIL 1` evidence row and `FAIL 544` stale mart rows on the un-rebuilt local warehouse.
- Local `cd web_docs && npm run build`: succeeded.

## Verdict
**approve** — ready to squash-merge once required CI checks are green on the latest commit.
