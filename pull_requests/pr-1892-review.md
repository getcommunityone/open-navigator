---
pr: 1892
branch: chore/1586-clear-baseline-ruff
title: "chore(lint): clear baseline Ruff findings in auth and policy analysis"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: subagent (research) and coordinator
verdict: approve-with-nits
---

# PR Review: chore(lint): clear baseline Ruff findings in auth and policy analysis

## Summary
Clears all 149 pre-existing Ruff lint findings across `api/routes/auth.py` (34), `packages/llm/src/llm/gemini/meeting_transcript_policy.py` (98), and `packages/llm/src/llm/gemini/persist_policy_analysis_bronze.py` (17), and adds a regression test in `tests/test_oauth_account_link.py` verifying naive-UTC DB timestamps and expiration checks. All four touched files pass `ruff check` with zero findings, the `/api/auth/*` OpenAPI schema is byte-for-byte identical before and after the change, no behavior regressions were found, and auth + `packages/llm` + dependent test suites pass. Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 4 (+190 / -141, excluding review file)
- Areas touched: api / packages (`llm`) / tests
- Commits:
  - `c33b1260` chore(lint): clear baseline Ruff findings in auth and policy analysis
- Range reviewed: `a8a105e7..c33b1260`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | Pass |
| Documentation Build (Docusaurus) | Pass |
| Backend Tests (Python) | Pass |
| API Types (OpenAPI -> TypeScript) | Pass |
| PR conventions (linked issue) | Pass |
| Write pull_requests/pr-N-review.md | Pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean — no API keys, DB passwords, tokens, credentialed URLs, `.env` values, or real cookies.
- **Fabricated data in a served path:** clean — no hard-coded or placeholder civic/financial figures.
- **Personal data / privacy & data ethics:** clean — `tests/test_oauth_log_redaction.py` passes; no private personal data or sensitive traits introduced.
- **Destructive or bulky data changes:** clean — no `data/cache/` deletions, bulky files, or warehouse DDL changes.

## Strengths
- `_utcnow_naive()` and `_is_expired()` eliminate `DTZ003` (`datetime.utcnow()`) while preserving full compatibility with SQLAlchemy naive `DateTime` columns (`User.last_login`, `User.updated_at`, `OAuthState.expires_at`).
- OpenAPI schema for `/api/auth/*` verified byte-for-byte identical (`OPENAPI IDENTICAL: True`).
- Zero Ruff findings across all four touched files.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `api/routes/auth.py:413`: `except (ValueError, KeyError, TypeError):` could also include `AttributeError` if an error payload has a non-string `error.message` (non-blocking: outer `except Exception` still redirects cleanly).
- `packages/llm/src/llm/gemini/meeting_transcript_policy.py:156-224`: removed unused `# noqa: E402` comments per current Ruff config (`RUF100`); if `E402` is enabled in the future, move helper functions below imports.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `chore/1586-clear-baseline-ruff`, PR closes #1586, issue has all four sections |
| Conventional Commits | Pass | Conventional commit subject used |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | Pass | Nothing added to `scripts/` |
| dbt / Naming / Keys / Calendar years | N/A | No dbt or wire-schema changes |
| Scope label / Match evidence | N/A | No frontend changes |
| Docs | N/A | Lint-only cleanup; no behavior or contract changes |
| Telemetry and logging | Pass | Keeps `loguru` logging and redaction intact |
| Tests | Pass | Adds `test_oauth_state_expiration_and_naive_timestamps`; 639 + 1,725 tests verified locally + CI green |
| Shared libraries | Pass | `packages/llm` and dependents tested locally and in CI |

## Test Coverage
- Local `ruff check` on all 4 touched files: 0 errors.
- Local `pytest` across auth, OAuth, `packages/llm/tests`, and dependent suites: 639 passed + 1,725 passed.
- GitHub CI (`Backend Tests`, `API Types`, `Frontend Build`, `Documentation Build`, `PR conventions`): all passed.

## Verdict
**approve-with-nits** — ready to squash-merge once CI is green on this review commit.
