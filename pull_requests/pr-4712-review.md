---
pr: 4712
branch: feat/4442-jurisdiction-approval-limit
title: "feat(dbt): replace default 50k limit with sourced jurisdiction_approval_limit (#4442)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: df6de5fb33e0fe5c142c737855b33c65027a047b
verdict: approve-with-nits
---

# PR Review: feat(dbt): replace default 50k limit with sourced jurisdiction_approval_limit (#4442)

## Summary
Adds the contracted header-only seed `jurisdiction_approval_limit` (zero fabricated or default amounts; PK `(jurisdiction_id, limit_kind)`, FK to `jurisdictions`, `accepted_values: ['council_approval', 'formal_bid']`, all `not_null`), updates `item_flags.sql` to join only governments with a verified sourced limit (plus dbt unit test `item_flags_requires_sourced_jurisdiction_limit`), re-enables `SERVE_THRESHOLD_FLAGS = True` in `api/routes/lenses.py` behind an explicit SQL guard requiring `evidence ? 'source_url'`, non-empty `source_url`, and `evidence ? 'approval_limit'`, replaces hardcoded `"Near a $50,000 amount"` with the sourced limit/kind/`source_url`/`as_of`, updates tests (`8 passed`) and `code-walkthrough.md`. Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 9 (+158 / -33, excluding bot review file)
- Areas touched: dbt_project / api / tests / web_docs
- Commits: `df6de5fb3` feat(dbt): replace default 50k limit with sourced jurisdiction_approval_limit (#4442)

## CI Status
| Check | Status |
|---|---|
| Trusted author | Pass |
| PR conventions (`Write pull_requests/pr-N-review.md`) | Pass |
| Frontend Build / Documentation Build / Backend Tests / API Types / PR conventions (`linked issue`) / CodeQL | Pending on follow-up commit (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. Eliminates the global `$50,000` default limit; header-only seed until real ordinances are verified; SQL guard blocks legacy unsourced rows.
- **Personal data / Privacy and data ethics:** clean.
- **Nonprofit and neutral:** clean (neutral `"Unverified review prompt"` and sourced limit citation).
- **Destructive or bulky data changes:** clean.

## Strengths
- Exact match to `#4442`'s Contract (`jurisdiction_approval_limit` columns, PK, FK, `accepted_values`).
- Defense-in-depth SQL guard in `api/routes/lenses.py:831-835` prevents serving any legacy `$50,000`-default rows.
- `distinct on (f.event_financial_item_id)` guarantees PK uniqueness when multiple limit kinds exist.
- Zero overlap with open PR `#4711`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- `dbt_project/models/marts/item_flags.sql`: joining `jurisdictions` by `(state_code, lower(btrim(name)), jurisdiction_type)` without `j.is_government` could match a non-government row sharing a name with a government; **addressed in follow-up commit** by adding `and j.is_government` (and `is_government: true` in the dbt unit test mock rows).

### 🔵 Nits / suggestions (Minor)
- `dbt_project/dbt_project.yml:778` (and root `dbt_project.yml:96`): `civic_approval_limit: 50000` is now unused; optional removal in a follow-up.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/4442-jurisdiction-approval-limit` (slug 27 chars <= 40); `Refs #4442`; Jira Attributes table (`CORE` / `CORE-4.1`) |
| Conventional Commits | Yes | `feat(dbt): ...` |
| No fabricated data | Yes | Header-only seed; SQL guard blocks legacy default rows |
| Keys | Yes | PK `(jurisdiction_id, limit_kind)`, FK to `jurisdictions`, `accepted_values`, `not_null` |
| Docs | Yes | Updates `web_docs/docs/development/code-walkthrough.md` |
| Tests | Yes | `pytest` `8 passed`, dbt unit test added, `dbt parse` exit 0 |
| Author trust | Yes | `jcbowyer` (`Trusted author` passed) |

## Test Coverage
- Reported locally: `pytest tests/test_api_lenses_neutral_4440.py tests/test_api_lenses_approval_limit_4442.py` (`8 passed`), `ruff` clean, `dbt parse --no-partial-parse` exit 0.
- Pending: CI checks green, and `dbt build --select jurisdiction_approval_limit item_flags` after `hosting.dbt_guard` clears.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.
